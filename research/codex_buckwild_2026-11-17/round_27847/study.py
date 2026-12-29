"""One-shot registered empirical-residual comparison; static historical data only."""
import collections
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
SCORED = LEDGER / 'EPL_R27847_SCORED.jsonl'
ABORT = LEDGER / 'EPL_R27847_ABORT.jsonl'
spec = importlib.util.spec_from_file_location('r27842', HERE.parent / 'round_27842/study.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def validate(rows):
    if len({x['id'] for x in rows}) != len(rows):
        raise ValueError('duplicate event id')
    for season in (2022, 2023, 2024):
        matches = [r for r in rows if r['season'] == season]
        home = collections.Counter(r['home'] for r in matches)
        away = collections.Counter(r['away'] for r in matches)
        pairs = {(r['home'], r['away']) for r in matches}
        if (len(matches) != 380 or len(home) != 20 or home.keys() != away.keys()
                or len(pairs) != 380 or any(home[t] != 19 or away[t] != 19 for t in home)):
            raise ValueError(f'incomplete schedule season {season}: {len(matches)} matches')


def probabilities(anchor, residuals):
    n = len(residuals)
    arr = np.asarray(residuals, dtype=float)
    sd = float(arr.std())
    if n < 100 or sd < .1:
        return None
    threshold = 2.5 - anchor
    normal = .5 * math.erfc((threshold-float(arr.mean()))/(sd*math.sqrt(2)))
    empirical = (1 + int(np.count_nonzero(arr > threshold))) / (n + 2)
    return normal, empirical


def predict(rows):
    histories = collections.defaultdict(lambda: collections.deque(maxlen=10))
    dates = collections.defaultdict(list)
    for row in rows:
        dates[row['date']].append(row)
    residuals = []
    result = []
    for day in sorted(dates):
        pending = []
        for row in dates[day]:
            h, a = histories[row['home']], histories[row['away']]
            if min(len(h), len(a)) < 5:
                continue
            anchor = (sum(h)/len(h) + sum(a)/len(a))/2
            if row['season'] in (2023, 2024):
                p = probabilities(anchor, residuals)
                if p is not None:
                    result.append((row['id'], row['season'], p[0], p[1], int(row['goals'] >= 3)))
            pending.append(row['goals'] - anchor)
        for row in dates[day]:
            histories[row['home']].append(row['goals'])
            histories[row['away']].append(row['goals'])
        residuals.extend(pending)
    return result


def score(rows):
    if len(rows) < 100:
        raise ValueError('insufficient matches')
    y = np.array([r[4] for r in rows], dtype=float)
    if len(set(y)) != 2:
        raise ValueError('missing outcome class')
    baseline = np.array([r[2] for r in rows]); candidate = np.array([r[3] for r in rows])
    a, b = np.clip(baseline, .001, .999), np.clip(candidate, .001, .999)
    metrics = [((baseline-y)**2, (candidate-y)**2),
               (-(y*np.log(a)+(1-y)*np.log1p(-a)), -(y*np.log(b)+(1-y)*np.log1p(-b)))]
    rng = np.random.default_rng(27847)
    indices = rng.integers(0, len(y), size=(5000, len(y)))
    result = {}; pvalues = []
    for name, (base, cand) in zip(('brier','log_loss'), metrics):
        diff = cand-base; est = float(diff.mean()); boot = diff[indices].mean(axis=1)
        pvalues.append(float((1+np.count_nonzero(np.abs(boot-est)>=abs(est)))/5001))
        result[name] = {'baseline':float(base.mean()),'candidate':float(cand.mean()),'difference':est,'ci95':np.quantile(boot,[.025,.975]).tolist()}
    adjusted = np.empty(2); current = 0.
    for rank, index in enumerate(np.argsort(pvalues)):
        current = max(current, min(1., (2-rank)*pvalues[index])); adjusted[index] = current
    for i, name in enumerate(('brier','log_loss')):
        result[name]['holm_p'] = float(adjusted[i])
    band = (candidate >= .70) & (candidate <= .90)
    return {'n':len(y),'by_season':dict(collections.Counter(str(r[1]) for r in rows)),
            'baseline_mean':float(baseline.mean()),'candidate_mean':float(candidate.mean()),'hit_rate':float(y.mean()),
            'candidate_70_90':{'n':int(band.sum()),'mean':float(candidate[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'metrics':result}


def main():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise SystemExit('look already closed')
    lines = (HERE.parent/'round_27842/SHA256SUMS').read_text().splitlines()
    if len(lines) != 4:
        raise ValueError('missing source hashes')
    rows = []; excluded = 0
    for line in lines:
        digest, path = line.split(maxsplit=1)
        data = (ROOT/path.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('source hash mismatch')
        obj = json.loads(gzip.decompress(data))
        if not isinstance(obj.get('events'), list) or len(obj['events']) >= 1000:
            raise ValueError('malformed or capped archive')
        for event in obj['events']:
            row = prior.parse_event(event)
            if row is None: excluded += 1
            else: rows.append(row)
    validate(rows)
    result = score(predict(rows))
    result.update(source_eligible_matches=len(rows),excluded_other_seasons=excluded,source_sha256=lines)
    with (HERE/'results.json').open('x') as f: f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    record = {'record_type':'scored_look','status':'SCORED','round':27847,'family_id':'soccer_epl|match_total_goals_3|empirical_residual_cdf_vs_normal','family_look_index':1,'sample_id':'EPL-TOTAL-GOALS-2023-2025-ESPN','sample_look_index':3,'sample_status':'CLOSED','max_scored_looks':3,'planned_look_path':'research/codex_manager/look_ledger/EPL_R27847_LOOK.jsonl','results_path':'research/codex_buckwild_2026-11-17/round_27847/results.json','prereg_commit':'8d3bbc9c6','holm_p':[result['metrics'][m]['holm_p'] for m in ('brier','log_loss')],'note':'Third and final look on overlapping exposed sample; no market or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        if not SCORED.exists() and not (HERE/'results.json').exists():
            record = {'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27847,'family_id':'soccer_epl|match_total_goals_3|empirical_residual_cdf_vs_normal','sample_id':'EPL-TOTAL-GOALS-2023-2025-ESPN','reason':str(exc),'scored_look_count_increment':0}
            with ABORT.open('x') as f: f.write(json.dumps(record)+'\n')
        raise
