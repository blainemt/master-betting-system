#!/usr/bin/env python3
"""Joint game bootstrap of existing selected, unpriced clock-replay records."""
import collections
import csv
import gzip
import json
import math
import random
from pathlib import Path

root = Path('research/model_continuous')
def read(path):
    with gzip.open(root / path, 'rt', newline='') as f:
        return list(csv.DictReader(f))
def key(row):
    return row['gid'], row['pid'], row['market']

transitions = read('round_157/structured_rows.csv.gz')
lookup = {key(r): r for r in transitions}
assert len(lookup) == len(transitions)
snapshots = read('round_158/corrected_rows.csv.gz')
summaries = collections.defaultdict(lambda: [0, 0.0, 0.0])
seen = collections.Counter()
records = collections.defaultdict(set)
for r in snapshots:
    k = key(r)
    t = lookup[k]
    assert t['after_excluded'] == '0' and t['before_excluded'] in ('0', '1')
    group = 'restored' if t['before_excluded'] == '1' else 'previously_included'
    assert r['bucket'] in ('Q1', 'Q2', 'Q3', 'Q4_last6')
    seen[k, r['bucket']] += 1
    records[group].add(k)
    y, p, q = int(r['y']), float(r['p_clock']), float(r['p_ignore'])
    assert y in (0, 1) and 0 <= p <= 1 and 0 <= q <= 1
    def loss(v):
        v = min(.999, max(.001, v))
        return -math.log(v if y else 1-v)
    s = summaries[r['gid'], group]
    s[0] += 1
    s[1] += (p-y)**2 - (q-y)**2
    s[2] += loss(p) - loss(q)
assert all(v == 1 for v in seen.values())
assert {k for k, b in seen} == {key(t) for t in transitions if t['after_excluded'] == '0'}
assert all(sum((k, b) in seen for b in ('Q1', 'Q2', 'Q3', 'Q4_last6')) == 4 for k, _ in seen)
games = sorted({gid for gid, group in summaries})
groups = ('restored', 'previously_included')
def compute(sample):
    result = {}
    for group in groups:
        totals = [sum(summaries[g, group][i] for g in sample) for i in range(3)]
        if not totals[0]:
            return None
        result[group] = [totals[1]/totals[0], totals[2]/totals[0]]
    result['restored_minus_previous'] = [result['restored'][i]-result['previously_included'][i] for i in range(2)]
    return result

point = compute(games)
prior = json.loads((root/'round_160/selection_results.json').read_text())
for group in groups:
    assert len(records[group]) == prior['groups'][group]['records']
    assert sum(summaries[g, group][0] for g in games) == prior['groups'][group]['snapshots']
    assert sum(summaries[g, group][0] > 0 for g in games) == prior['groups'][group]['games']
    for i, field in enumerate(('clock_minus_ignore_brier', 'clock_minus_ignore_log_loss')):
        assert abs(point[group][i] - prior['groups'][group][field]) < 1e-12
rng = random.Random(161)
draws = {g: [[], []] for g in (*groups, 'restored_minus_previous')}
omitted = 0
for _ in range(10000):
    estimate = compute([rng.choice(games) for _ in games])
    if estimate is None:
        omitted += 1
        continue
    for group in draws:
        for i in range(2):
            draws[group][i].append(estimate[group][i])
def percentile(values, p):
    values = sorted(values)
    index = (len(values)-1)*p
    lo = math.floor(index)
    hi = math.ceil(index)
    return values[lo]*(hi-index) + values[hi]*(index-lo) if hi != lo else values[lo]
output = {'seed': 161, 'replicates': 10000, 'omitted_zero_group_draws': omitted, 'games': len(games), 'groups': {}}
for group in draws:
    output['groups'][group] = {}
    for i, metric in enumerate(('brier', 'log_loss')):
        output['groups'][group][metric] = {'estimate': point[group][i], 'ci95': [percentile(draws[group][i], .025), percentile(draws[group][i], .975)]}
    if group in groups:
        output['groups'][group].update({'snapshots': sum(summaries[g, group][0] for g in games), 'records': len(records[group]), 'games': sum(summaries[g, group][0] > 0 for g in games)})
output['note'] = 'Joint game-cluster resampling; snapshot-weighted; exposed, selected, unpriced retrospective calibration only.'
(root/'round_161/clock_uncertainty.json').write_text(json.dumps(output, indent=2)+'\n')
print(json.dumps(output, indent=2))
