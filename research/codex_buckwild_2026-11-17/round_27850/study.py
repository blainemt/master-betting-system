"""One-shot historical research; static, previously exposed archives only."""
import collections
import datetime as dt
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
SCORED = LEDGER / 'EPL_R27850_SCORED.jsonl'
ABORT = LEDGER / 'EPL_R27850_ABORT.jsonl'
HELPER = ROOT / 'research/codex_buckwild_2026-11-17/round_27845/study.py'
HASHES = ROOT / 'research/codex_buckwild_2026-11-17/round_27843/SHA256SUMS'
FAMILY = 'soccer_epl|home_team_goals_ge2|recent_form'
SAMPLE = 'EPL-HOME-GOALS-2019-2021-ESPN'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prob(mu):
    return 1 - math.exp(-mu) * (1 + mu)


def predict(rows):
    dates = collections.defaultdict(list)
    for row in rows:
        dates[dt.date.fromisoformat(row['date'])].append(row)
    days = sorted(dates)
    teams = collections.defaultdict(lambda: collections.deque(maxlen=10))
    league_goals = league_teams = 0
    j = 0
    output = []
    for day in days:
        while j < len(days) and days[j] <= day - dt.timedelta(days=2):
            for r in dates[days[j]]:
                teams[r['home']].append(r['hg'])
                teams[r['away']].append(r['ag'])
                league_goals += r['hg'] + r['ag']
                league_teams += 2
            j += 1
        for r in dates[day]:
            h = teams[r['home']]
            if r['season'] in (2019, 2020) and len(h) >= 5 and league_teams >= 200:
                league_mean = league_goals / league_teams
                base = sum(h) / len(h)
                shrunk = (sum(h) + 5 * league_mean) / (len(h) + 5)
                output.append((r['id'], r['season'], prob(base), prob(shrunk), int(r['hg'] >= 2)))
    return output


def score(rows):
    n = len(rows)
    if n < 100:
        raise ValueError('fewer than 100 evaluation matches')
    y = np.array([r[4] for r in rows], float)
    if set(y) != {0., 1.}:
        raise ValueError('evaluation outcomes lack both classes')
    p = np.array([r[2] for r in rows], float)
    q = np.array([r[3] for r in rows], float)
    pp = np.clip(p, .001, .999)
    qq = np.clip(q, .001, .999)
    pairs = [((p-y)**2, (q-y)**2),
             (-(y*np.log(pp)+(1-y)*np.log1p(-pp)), -(y*np.log(qq)+(1-y)*np.log1p(-qq)))]
    rng = np.random.default_rng(27850)
    idx = rng.integers(0, n, size=(5000, n))
    metrics, pvalues = {}, []
    for name, (a, b) in zip(('brier', 'log_loss'), pairs):
        d = b-a
        estimate = float(d.mean())
        boot = d[idx].mean(axis=1)
        pvalues.append(float((1+np.count_nonzero(np.abs(boot-estimate) >= abs(estimate))) / 5001))
        metrics[name] = dict(baseline=float(a.mean()), candidate=float(b.mean()), difference=estimate,
                             ci95=np.quantile(boot, [.025,.975]).tolist())
    order = np.argsort(pvalues)
    adjusted = [0., 0.]
    running = 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (2-rank)*pvalues[i]))
        adjusted[i] = float(running)
    for i, name in enumerate(('brier', 'log_loss')):
        metrics[name]['holm_p'] = adjusted[i]
    band = (q >= .7) & (q <= .9)
    return dict(n=n, by_season=dict(collections.Counter(str(r[1]) for r in rows)),
                baseline_mean=float(p.mean()), candidate_mean=float(q.mean()), hit_rate=float(y.mean()),
                candidate_70_90=dict(n=int(band.sum()), mean=float(q[band].mean()) if band.any() else None,
                                     hit_rate=float(y[band].mean()) if band.any() else None), metrics=metrics)


def main():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise SystemExit('look already closed')
    if digest(HELPER) != '318738e9dda131fb15c108daa782a3928483db8bb1aa27abdc72ca156f3516ca':
        raise ValueError('helper hash mismatch')
    if digest(HASHES) != 'de4b65e918dc940ce27fdad8c48f736eb93b82bc62a709e4337e08ece4ea2cef':
        raise ValueError('hash manifest mismatch')
    spec = importlib.util.spec_from_file_location('r27845_helper', HELPER)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    hashes = HASHES.read_text().splitlines()
    if len(hashes) != 4:
        raise ValueError('missing archive hashes')
    rows, excluded = [], 0
    for item in hashes:
        expected, path = item.split(maxsplit=1)
        data = (ROOT/path.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('archive hash mismatch')
        obj = json.loads(gzip.decompress(data))
        if not isinstance(obj.get('events'), list) or len(obj['events']) >= 1000:
            raise ValueError('invalid or capped archive')
        for event in obj['events']:
            r = helper.parse_event(event)
            if r is None:
                excluded += 1
            else:
                rows.append(r)
    helper.validate(rows)
    result = score(predict(rows))
    result.update(source_eligible_matches=len(rows), excluded_other_seasons=excluded, source_sha256=hashes,
                  prereg_commit='71623c6b1')
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    record = dict(record_type='scored_look', status='SCORED', round=27850, family_id=FAMILY,
                  family_look_index=2, sample_id=SAMPLE, sample_look_index=3, sample_status='CLOSED',
                  max_scored_looks=3, planned_look_path='research/codex_manager/look_ledger/EPL_R27850_LOOK.jsonl',
                  results_path='research/codex_buckwild_2026-11-17/round_27850/results.json',
                  prereg_commit='71623c6b1', holm_p=[result['metrics'][x]['holm_p'] for x in ('brier','log_loss')])
    with SCORED.open('x') as f:
        f.write(json.dumps(record)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        if not SCORED.exists() and not (HERE/'results.json').exists() and not ABORT.exists():
            record = dict(record_type='aborted_look', status='ABORTED_UNSCORED', round=27850,
                          family_id=FAMILY, sample_id=SAMPLE, reason=str(exc), scored_look_count_increment=0)
            with ABORT.open('x') as f:
                f.write(json.dumps(record)+'\n')
        raise
