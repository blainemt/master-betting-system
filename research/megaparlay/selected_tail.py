"""Selection-level challenger using existing strictly earlier-date OOF evidence.

Streams the props workstream's compact scored rows; never refits its models or
loads its raw cache. Separate synthetic, book and target-venue results. Selection
does not see outcomes; a cap learned before Jan 2026 never updates on test labels.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import math
from pathlib import Path
import sys
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, digest, now, wilson, write

SOURCE = ROOT/'research/overnight_nov3/props_round_1/evidence/scored.jsonl.gz'
STATS = {'nba': ('points', 'rebounds', 'assists', 'threes', 'pra'), 'nhl': ('sog', 'points')}


def qualifies(r):
    return (r.get('stat') in STATS.get(r.get('sport'), ()) and r.get('side') == 'over'
            and r.get('risk') == 'stable' and .90 <= r.get('p', 0) < 1
            and r.get('mean', 0) > 0 and r['line']/r['mean'] <= .45)


def choose(old, new):
    """Outcome-blind ranking shared by validation and holdout, one per game."""
    rank = lambda r: (-r['p'], str(r['pid']), r['stat'], r['line'])
    return new if old is None or rank(new) < rank(old) else old


def metrics(rows, field='p'):
    n = len(rows)
    if not n:
        return dict(n=0, dates=0, wins=0, hit=None, mean_p=None, wilson95=wilson(0, 0),
                    date_block95=[0., 1.], brier=None, logloss=None)
    p = np.clip([r[field] for r in rows], 1e-8, 1-1e-8)
    y = np.array([r['y'] for r in rows]); groups = defaultdict(lambda: [0, 0])
    for r in rows:
        groups[r['date']][0] += r['y']; groups[r['date']][1] += 1
    a = np.array(list(groups.values())); rng = np.random.default_rng(20261105)
    if len(a) >= 2:
        ix = rng.integers(0, len(a), (2000, len(a)))
        ci = np.quantile(a[ix, 0].sum(1)/a[ix, 1].sum(1), [.025, .975]).tolist()
    else:
        ci = [0., 1.]
    return dict(n=n, dates=len(a), wins=int(y.sum()), hit=float(y.mean()), mean_p=float(p.mean()),
                wilson95=wilson(int(y.sum()), n), date_block95=ci,
                brier=float(np.mean((p-y)**2)), logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))))


def run(out, source=SOURCE):
    out = Path(out)
    write(out/'protocol.json', dict(frozen_at=now(), marker='megaparlay_round_1',
        validation='2025-10-01 through 2025-12-31', test='2026-01-01 through 2026-11-03',
        recent_test='2026-10-01 through 2026-11-03', p_floor=.90, low_rung_ratio=.45,
        selection='Stable prior role; Over only; highest p then player ID/stat/line; one leg per physical game per cell',
        cap='Validation hit rate with 20 equivalent trials centered on validation mean p; cap test p above this level only',
        fit_min_games=100, min_validation_and_test_games=100, min_dates=20,
        source=str(source.relative_to(ROOT)), source_sha256=digest(source), code_sha256=digest(__file__),
        limitation='Retrospective OOF diagnostic; source seasons already inspected; synthetic participants conditional on playing. No target-venue certification transfer.'))
    keep = {}; counts = Counter()
    with gzip.open(source, 'rt') as f:
        import json
        for line in f:
            r = json.loads(line); counts['streamed'] += 1
            if not '2025-10-01' <= r['date'] <= '2026-11-03' or not qualifies(r):
                continue
            counts['qualified_rows'] += 1
            for family in (r['stat'], 'all_stats'):
                k = (r['sport'], r['venue'], r['kind'], family, r['gid'])
                keep[k] = choose(keep.get(k), r)
    cells = defaultdict(list)
    for k, r in keep.items():
        cells[k[:4]].append(r)
    results = []; selected = []
    for (sport, venue, kind, stat), rows in sorted(cells.items()):
        validation = [r for r in rows if r['date'] <= '2025-12-31']
        test = [r.copy() for r in rows if r['date'] >= '2026-01-01']
        vm = metrics(validation); cap = None
        if len(validation) >= 100:
            cap = min(.99, (vm['wins']+20*vm['mean_p'])/(vm['n']+20))
        for r in test:
            r['capped_p'] = min(r['p'], cap) if cap is not None else r['p']
        recent = [r for r in test if r['date'] >= '2026-10-01']
        tm = metrics(test, 'capped_p')
        enough = vm['n'] >= 100 and tm['n'] >= 100 and min(vm['dates'], tm['dates']) >= 20
        # Diagnostic only. Registry remains empty even if historical evidence
        # passes: target-venue clocks, current model and prices must also match.
        lower = min(tm['wilson95'][0], tm['date_block95'][0])
        passed = bool(enough and lower >= tm['mean_p']-.02 and abs(tm['hit']-tm['mean_p']) <= .02)
        results.append(dict(sport=sport, venue=venue, kind=kind, stat=stat,
            cap=cap, fitted=cap is not None, validation=vm, test_original=metrics(test), test_capped=tm,
            recent_original=metrics(recent), recent_capped=metrics(recent, 'capped_p'),
            historical_pointwise_diagnostic_pass=passed, certified=False,
            reasons=['No current-model target-venue validation and test with at least 100 distinct games each',
                     'Pointwise diagnostic; no multiplicity-adjusted promotion',
                     'No participation, archived injury or executable-price validation']))
        for r in test:
            selected.append(dict(r, cell='|'.join((sport, venue, kind, stat)), fitted_cap=cap))
    write(out/'selected_test.json.gz', selected)
    write(out/'results.json', dict(created_at=now(), counts=dict(counts), cells=results,
        deployable_certificates=0, note='All-stats cells overlap stat cells; never pool their N. No claimed betting ROI.'))
    print(dict(counts=dict(counts), cells=len(results), fitted_caps=sum(r['fitted'] for r in results),
               deployable_certificates=0), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True)
    run(ap.parse_args().out)
