#!/usr/bin/env python3
"""Pre-registered re-test of the under|nba ask-offset blend candidate. See PREREG_RETEST.md / PREREG_RETEST_FREEZE.json.

Model: logit(p) = logit(ask) + a + b*(logit(model_p) - logit(ask)), reusing the frozen refit.py fit/bootstrap code unchanged.
Cell: under|nba = forward-tracker legs with sport == 'nba' and side == 'no' (graded, last pre-tip snapshot).
Train: game date (Kalshi ticker date, PT) <= 2026-12-11.  Test: game date >= 2026-12-12 (open-ended; the test end is cut at
run time at the last date that counts as graded, so later reruns cannot cherry-pick a later end).

Guards (hard):
  * refuses to run before 2026-12-13 00:00 PT;
  * refuses unless Dec 12 counts as graded (>= 90% of logged pre-tip under|nba legs dated 2026-12-12 in results.jsonl);
  * refuses if PREREG_RETEST_FREEZE.json hashes (this file, refit.py, build_dataset.py) do not match;
  * one look: if RETEST_RESULT.json exists it is not overwritten.
Read-only on repo data; writes only RETEST_RESULT.json in this folder. No DB access, no network.
Usage: python3 retest.py            (real run, on/after Dec 13 PT)
"""
import hashlib, json, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import refit as R              # frozen: fit, boot_ab, boot_diff, brier, ll, lg, sg, load, cur_blend
import build_dataset as BD     # frozen: build_tracker, parse_ticker

PT = ZoneInfo('America/Los_Angeles')
RUN_NOT_BEFORE = datetime(2026, 12, 13, 0, 0, tzinfo=PT)
TRAIN_END = '2026-12-11'
TEST_START = '2026-12-12'
CELL = 'under|nba'
MVAR = 'model_p'               # raw model_p (cal_p / p_pre is NOT part of this re-test)
MIN_TRAIN_GAMES = 15           # REPORT.md under|nba candidate clause
SEED_B, SEED_DIFF = 1, 2       # same seeds as refit.analyze (boot_ab seed=1, test brier diff seed+1)
# A date counts as "graded" when >= GRADED_MIN_SHARE of its logged pre-tip under|nba legs are in results.jsonl.
# Past dates keep a few never-settled legs (Dec 5: 192/200, Dec 6: 568/581, Dec 7: 364/381 at freeze time), so requiring 0 pending
# would block forever; those legs are simply absent from the dataset (build_tracker drops ungraded tickers), as in the discovery fit.
GRADED_MIN_SHARE = 0.90
FREEZE = HERE / 'PREREG_RETEST_FREEZE.json'
RESULT = HERE / 'RETEST_RESULT.json'
TRK_LOG = BD.ROOT / 'research/forward_tracker/log.jsonl'
TRK_RES = BD.ROOT / 'research/forward_tracker/results.jsonl'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_freeze():
    fz = json.load(open(FREEZE))
    bad = []
    for name, want in fz['script_sha256'].items():
        got = sha(HERE / name)
        if got != want:
            bad.append(f'{name}: {got} != frozen {want}')
    return bad


def tracker_under_nba_coverage():
    """Outcome-free coverage check: per ticker date, number of distinct pre-tip tracker under|nba legs and how many are
    still pending (ticker absent from results.jsonl). Does not read any result value."""
    res = set()
    for l in open(TRK_RES):
        res.add(json.loads(l)['ticker'])
    last = {}
    for l in open(TRK_LOG):
        r = json.loads(l)
        if r['logged_at'] >= r['tip']:
            continue
        if r.get('sport') != 'nba' or r.get('side') != 'no':
            continue
        k = r['leg']
        if k not in last or r['logged_at'] >= last[k]['logged_at']:
            last[k] = r
    cov = {}
    for k, r in last.items():
        if r.get('model_p') is None or r.get('ask') is None:
            continue
        _, d = BD.parse_ticker(r['ticker'])
        c = cov.setdefault(d, dict(legs=0, graded=0, pending=0))
        c['legs'] += 1
        if r['ticker'] in res:
            c['graded'] += 1
        else:
            c['pending'] += 1
    return dict(sorted(cov.items(), key=lambda kv: str(kv[0])))


def date_graded(c):
    return bool(c) and c['legs'] > 0 and c['graded'] / c['legs'] >= GRADED_MIN_SHARE


def rows_from_tracker():
    """Same rows/typing as refit.load('legs_tracker.csv') would give, built in memory from build_dataset.build_tracker()."""
    rows = []
    for r in BD.build_tracker():
        r = dict(r)
        for k in ('ask', 'model_p', 'y'):
            r[k] = float(r[k])
        r['p_pre'] = float(r['p_pre']) if r.get('p_pre') not in (None, '') else None
        r['fee'] = float(r['fee']) if r.get('fee') not in (None, '') else 0.0
        r['gk'] = r['game'] + '|' + r['date']
        r['key'] = ('over' if r['side'] == 'yes' else 'under') + '|' + r['sport']
        rows.append(r)
    return [r for r in rows if r['key'] == CELL]


def evaluate(rows, test_end=None):
    rr, ask, m, y, g = R.arr(rows, MVAR)
    dd = np.array([r['date'] for r in rr])
    tr = dd <= TRAIN_END
    te = dd >= TEST_START
    if test_end:
        te &= dd <= test_end
    o = dict(cell=CELL, model_var=MVAR, train_end=TRAIN_END, test_start=TEST_START, test_end=test_end or (max(dd[te]) if te.any() else None),
             n_train=int(tr.sum()), games_train=int(len(set(g[tr]))), n_test=int(te.sum()), games_test=int(len(set(g[te]))),
             train_dates=sorted(set(dd[tr])), test_dates=sorted(set(dd[te])))
    if tr.sum() < 40 or len(set(g[tr])) < 5 or te.sum() < 10:
        o['verdict'] = 'NOT_EVALUABLE'
        o['reason'] = 'train <40 legs or <5 games, or test <10 legs (same minimums as refit.py)'
        return o
    zq, zm = R.lg(ask), R.lg(m)
    th = R.fit(zq[tr], zm[tr], y[tr])
    ci, _ = R.boot_ab(zq[tr], zm[tr], y[tr], g[tr], np.random.default_rng(SEED_B))
    b_ci = [float(ci[0, 1]), float(ci[1, 1])]
    pf = R.sg(zq[te] + th[0] + th[1] * (zm[te] - zq[te]))
    bd, _ = R.boot_diff(pf, ask[te], y[te], g[te], np.random.default_rng(SEED_DIFF))
    bdiff = R.brier(pf, y[te]) - R.brier(ask[te], y[te])
    c1 = bool(th[1] > 0 and b_ci[0] > 0)
    c2 = bool(bdiff < 0 and bd[1] < 0)
    c3 = bool(len(set(g[tr])) >= MIN_TRAIN_GAMES)
    o.update(a=float(th[0]), b=float(th[1]), a_ci=[float(ci[0, 0]), float(ci[1, 0])], b_ci=b_ci,
             test_hit=float(y[te].mean()), test_mean_ask=float(ask[te].mean()),
             test_brier=dict(ask=R.brier(ask[te], y[te]), offset=R.brier(pf, y[te])),
             test_brier_diff_offset_minus_ask=bdiff, test_brier_diff_ci=bd,
             test_logloss=dict(ask=R.ll(ask[te], y[te]), offset=R.ll(pf, y[te])),
             criteria=dict(b_pos_ci_excludes_0=c1, test_brier_beats_ask_ci_excludes_0=c2,
                           train_games_ge_15=c3))
    if c1 and c2 and c3:
        o['verdict'] = 'PASS_SHIP_CANDIDATE'
    elif c1 and c2 and not c3:
        o['verdict'] = 'PASS_STAT_CRITERIA_BUT_TRAIN_LT_15_GAMES'
    else:
        o['verdict'] = 'FAIL_NO_SHIP'
    return o


def main():
    now = datetime.now(PT)
    if now < RUN_NOT_BEFORE:
        sys.exit(f'REFUSED: re-test opens {RUN_NOT_BEFORE.isoformat()} (now {now.isoformat(timespec="seconds")}). No outcomes read.')
    if RESULT.exists():
        sys.exit('REFUSED: RETEST_RESULT.json already exists; this re-test is one look and is not rerun.')
    bad = check_freeze()
    if bad:
        sys.exit('REFUSED: frozen script hash mismatch:\n  ' + '\n  '.join(bad))
    cov = tracker_under_nba_coverage()
    d12 = cov.get(TEST_START)
    if not date_graded(d12):
        sys.exit(f'NOT_READY: Dec 12 under|nba tracker legs not graded (>= {GRADED_MIN_SHARE:.0%} required): {d12}. Coverage: {json.dumps(cov)}')
    # Test end: the latest date >= Dec 12 before the first later date that is not yet graded.
    later_pending = sorted(d for d, c in cov.items() if d and d > TEST_START and not date_graded(c))
    if later_pending:
        ds = sorted(d for d in cov if d and d >= TEST_START and d < later_pending[0])
        test_end = ds[-1]
    else:
        test_end = max(d for d in cov if d and d >= TEST_START)
    rows = rows_from_tracker()
    o = evaluate(rows, test_end)
    o['run_pt'] = now.isoformat(timespec='seconds')
    o['coverage_under_nba'] = cov
    o['freeze_sha256'] = json.load(open(FREEZE))['script_sha256']
    o['bootstrap'] = 'game-clustered (cluster = game|date), 2000 draws, seed 1 for (a,b), seed 2 for test Brier diff'
    RESULT.write_text(json.dumps(o, indent=1, default=str))
    print(json.dumps(o, indent=1, default=str))


if __name__ == '__main__':
    main()
