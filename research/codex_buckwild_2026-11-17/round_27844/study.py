"""Single preregistered exposed-history comparison; frozen archives only."""
import collections
import gzip
import hashlib
import json
import math
from pathlib import Path
import runpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREV = ROOT / 'research/codex_buckwild_2026-11-17/round_27842'
SCORED = ROOT / 'research/codex_manager/look_ledger/EPL_R27844_SCORED.jsonl'
ABORT = ROOT / 'research/codex_manager/look_ledger/EPL_R27844_ABORT.jsonl'
prior = runpy.run_path(str(PREV / 'study.py'))


def parse(event):
    row = prior['parse_event'](event)
    if row is None or row['season'] not in (2023, 2024):
        return None
    sides = {x['homeAway']: x for x in event['competitions'][0]['competitors']}
    row['hg'] = int(sides['home']['score'])
    row['ag'] = int(sides['away']['score'])
    return row


def predict(rows):
    history = collections.defaultdict(list)
    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[r['date']].append(r)
    out = []
    for day in sorted(by_day):
        for r in by_day[day]:
            h = history[(r['season'], r['away'])]
            if len(h) >= 5:
                baseline = 1 - math.exp(-sum(h) / len(h))
                candidate = 1 - math.exp(-sum(h[-5:]) / 5)
                out.append((r['id'], r['season'], baseline, candidate, int(r['ag'] >= 1)))
        for r in by_day[day]:
            history[(r['season'], r['home'])].append(r['hg'])
            history[(r['season'], r['away'])].append(r['ag'])
    return out


def score(rows):
    p = np.array([r[2] for r in rows]); q = np.array([r[3] for r in rows]); y = np.array([r[4] for r in rows])
    n = len(y)
    if n < 100 or set(y) != {0, 1}:
        raise ValueError('insufficient outcome classes')
    pa = np.clip(p, .001, .999); qa = np.clip(q, .001, .999)
    losses = [((p-y)**2, (q-y)**2), (-(y*np.log(pa)+(1-y)*np.log1p(-pa)), -(y*np.log(qa)+(1-y)*np.log1p(-qa)))]
    indices = np.random.default_rng(27844).integers(0, n, size=(5000, n))
    metrics = {}; ps = []
    for name, (base, cand) in zip(('brier', 'log_loss'), losses):
        d = cand-base; est = float(d.mean()); boot = d[indices].mean(axis=1)
        ps.append(float((1 + np.count_nonzero(np.abs(boot-est) >= abs(est))) / 5001))
        metrics[name] = dict(baseline=float(base.mean()), candidate=float(cand.mean()), difference=est, ci95=np.quantile(boot, [.025,.975]).tolist())
    order = np.argsort(ps); adjusted = np.empty(2); running = 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (2-rank)*ps[i])); adjusted[i] = running
    for i, name in enumerate(('brier','log_loss')): metrics[name]['holm_p'] = float(adjusted[i])
    band = (q >= .7) & (q <= .9)
    return dict(n=n, by_season=dict(collections.Counter(str(r[1]) for r in rows)), baseline_mean=float(p.mean()), candidate_mean=float(q.mean()), hit_rate=float(y.mean()), candidate_70_90=dict(n=int(band.sum()), mean=float(q[band].mean()) if band.any() else None, hit_rate=float(y[band].mean()) if band.any() else None), metrics=metrics)


def main():
    if SCORED.exists() or ABORT.exists() or (HERE / 'results.json').exists():
        raise SystemExit('look already closed; refusing repeat')
    lines = (PREV / 'SHA256SUMS').read_text().splitlines()
    entries = [line.split(maxsplit=1) for line in lines if any(f'archive_{year}.json.gz' in line for year in (2023,2024,2025))]
    if len(entries) != 3: raise ValueError('missing archive hashes')
    rows = []; excluded = 0
    for digest, path in entries:
        data = (ROOT / path.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest: raise ValueError('hash mismatch')
        obj = json.loads(gzip.decompress(data))
        if not isinstance(obj.get('events'), list) or len(obj['events']) >= 1000: raise ValueError('invalid or capped archive')
        for event in obj['events']:
            row = parse(event)
            if row is None: excluded += 1
            else: rows.append(row)
    prior['validate_schedule'](rows)
    result = score(predict(rows)); result.update(source_eligible_matches=len(rows), excluded_other_seasons=excluded, source_sha256=entries)
    (HERE / 'results.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__': main()
