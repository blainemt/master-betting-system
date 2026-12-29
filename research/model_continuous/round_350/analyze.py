#!/usr/bin/env python3
"""Previously exposed referee-history proxy; never loads live databases."""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/model_continuous/round_168/cohort.csv'
SUMMARIES = ROOT / 'data/cbb/summaries'
EXCLUDED = [ROOT/'research/model_continuous/round_171/cohort.csv',
            ROOT/'research/nightly_deep_2026-12-01/experiment_predictions.csv',
            ROOT/'research/nightly_deep_2026-12-02/experiment_predictions.csv']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def loss(p, y):
    q = min(.999, max(.001, p))
    return (p-y)**2, -(y*math.log(q)+(1-y)*math.log1p(-q))


def main():
    src = SOURCE.read_bytes()
    rows = list(csv.DictReader(src.decode().splitlines()))
    counts = Counter(source=len(rows))
    excluded = set()
    excluded_hashes = {}
    for path in EXCLUDED:
        raw = path.read_bytes()
        excluded_hashes[str(path.relative_to(ROOT))] = digest(raw)
        excluded.update(r['game_id'] for r in csv.DictReader(raw.decode().splitlines()))
    assert len({r['game_id'] for r in rows}) == len(rows)
    files, ready = {}, []
    for r in rows:
        p = SUMMARIES / (r['game_id'] + '.json')
        if not p.is_file():
            counts['missing_summary'] += 1
            continue
        b = p.read_bytes()
        files[r['game_id']] = digest(b)
        try:
            d = json.loads(b)
            if str(d['header']['id']) != r['game_id']:
                counts['wrong_game'] += 1
                continue
            officials = d['gameInfo']['officials']
            if not isinstance(officials, list) or len(officials) != 3:
                raise ValueError('three officials required')
            names = [' '.join(o['fullName'].casefold().split()) for o in officials]
            if any(not x for x in names) or len(set(names)) != 3:
                raise ValueError('three distinct official names required')
            mid, ask, y = float(r['mid']), float(r['yes_ask']), int(r['y'])
            if not (0 < mid < 1 and 0 < ask < 1 and y in (0, 1)):
                raise ValueError('bad price or outcome')
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            counts['bad_crew_or_data'] += 1
            continue
        ready.append({**r, 'mid': mid, 'yes_ask': ask, 'y': y, 'officials': names})
    counts['valid_crew'] = len(ready)
    by_date = defaultdict(list)
    for r in ready:
        by_date[r['date_pt']].append(r)
    history = defaultdict(list)
    out = []
    for date in sorted(by_date):
        for r in by_date[date]:
            if not '2026-11-21' <= date <= '2026-11-28':
                continue
            if r['game_id'] in excluded:
                counts['previously_examined_target'] += 1
                continue
            prior = [history[name] for name in r['officials']]
            if any(len(a) < 5 for a in prior):
                counts['test_insufficient_prior'] += 1
                continue
            values = [sum(z['residual'] for z in a)/(10+len(a)) for a in prior]
            x = sum(values)/3
            lp = math.log(r['mid']/(1-r['mid']))
            positive = 1/(1+math.exp(-(lp+.5*x)))
            negative = 1/(1+math.exp(-(lp-.5*x)))
            out.append({**r, 'prior': prior, 'official_residuals': values,
                        'x': x, 'plus': positive, 'minus': negative})
        for r in by_date[date]:
            for name in r['officials']:
                history[name].append({'game_id': r['game_id'], 'date': date,
                                      'residual': r['y']-r['mid']})
    counts['scored'] = len(out)
    dates = sorted({r['date_pt'] for r in out})
    metrics = {}
    for name in ('plus', 'minus', 'mid', 'yes_ask'):
        if out:
            losses = [loss(r[name], r['y']) for r in out]
            metrics[name] = {'mean': sum(r[name] for r in out)/len(out),
                             'brier': sum(z[0] for z in losses)/len(out),
                             'logloss': sum(z[1] for z in losses)/len(out)}
    comparisons = {}
    for candidate in ('plus', 'minus'):
        for metric, i in [('brier', 0), ('logloss', 1)]:
            diffs = [loss(r[candidate], r['y'])[i] - loss(r['yes_ask'], r['y'])[i] for r in out]
            if not diffs:
                continue
            v = {'effect': sum(diffs)/len(diffs), 'ci': None}
            if len(dates) >= 10:
                chunks = {d: [x for x, r in zip(diffs, out) if r['date_pt'] == d] for d in dates}
                rng = np.random.default_rng(350)
                draws = []
                for _ in range(10000):
                    sample = [chunks[dates[i]] for i in rng.integers(0, len(dates), len(dates))]
                    draws.append(sum(map(sum, sample))/sum(map(len, sample)))
                v['ci'] = list(map(float, np.quantile(draws, [.025, .975])))
            comparisons[candidate+'-ask-'+metric] = v
    result = {'source_sha256': digest(src), 'exclusion_hashes': excluded_hashes, 'summary_hashes': files,
              'counts': dict(counts), 'dates': dates, 'hits': sum(r['y'] for r in out),
              'games': len({r['game_id'] for r in out}), 'metrics': metrics,
              'comparisons': comparisons,
              'feature_range': [min(r['x'] for r in out), max(r['x'] for r in out)] if out else None,
              'prior_count_range': [min(len(p) for r in out for p in r['prior']),
                                    max(len(p) for r in out for p in r['prior'])] if out else None}
    (OUT/'rows.jsonl').write_text(''.join(json.dumps(r, sort_keys=True)+'\n' for r in out))
    (OUT/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'summary_hashes'}, indent=2))


if __name__ == '__main__':
    main()
