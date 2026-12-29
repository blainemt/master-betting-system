#!/usr/bin/env python3
"""Describe the unpriced effect of restoring previously excluded replay records."""
import collections
import csv
import gzip
import json
import math
from pathlib import Path

root = Path('research/model_continuous')
out = root / 'round_160'
def rows(path):
    with gzip.open(path, 'rt', newline='') as f:
        return list(csv.DictReader(f))
def key(row):
    return row['gid'], row['pid'], row['market']
transitions = rows(root / 'round_157/structured_rows.csv.gz')
mapping = {key(r): r for r in transitions}
assert len(mapping) == len(transitions)
snapshots = rows(root / 'round_158/corrected_rows.csv.gz')
groups = collections.defaultdict(list)
occurrences = collections.Counter()
for row in snapshots:
    k = key(row)
    assert k in mapping
    transition = mapping[k]
    assert transition['after_excluded'] == '0'
    group = 'restored' if transition['before_excluded'] == '1' else 'previously_included'
    assert row['bucket'] in ('Q1', 'Q2', 'Q3', 'Q4_last6')
    occurrences[k, row['bucket']] += 1
    y = int(row['y'])
    p, q = float(row['p_clock']), float(row['p_ignore'])
    assert y in (0, 1) and 0 <= p <= 1 and 0 <= q <= 1
    def ll(x):
        x = min(.999, max(.001, x))
        return -math.log(x if y else 1-x)
    row['db'] = (p-y)**2 - (q-y)**2
    row['dl'] = ll(p)-ll(q)
    groups[group].append(row)
assert all(n == 1 for n in occurrences.values())
actual_keys = {k for k, bucket in occurrences}
expected_keys = {key(r) for r in transitions if r['after_excluded'] == '0'}
assert actual_keys == expected_keys
assert all(sum((k, b) in occurrences for b in ('Q1','Q2','Q3','Q4_last6')) == 4 for k in actual_keys)
def summarize(rr):
    if not rr: return {'snapshots': 0, 'records': 0, 'games': 0}
    return {'snapshots': len(rr), 'records': len({key(r) for r in rr}),
            'games': len({r['gid'] for r in rr}),
            'clock_minus_ignore_brier': math.fsum(r['db'] for r in rr)/len(rr),
            'clock_minus_ignore_log_loss': math.fsum(r['dl'] for r in rr)/len(rr)}
all_rows = groups['previously_included'] + groups['restored']
summary = {'groups': {name:summarize(rr) for name,rr in groups.items()},
           'all': summarize(all_rows),
           'markets': {market:{name:summarize([r for r in rr if r['market']==market]) for name,rr in groups.items()}
                       for market in sorted({r['market'] for r in all_rows})},
           'restored_games': sorted({r['gid'] for r in groups['restored']}),
           'note': 'Same 40 exposed games, fixed existing forecasts and outcomes, zero synchronized asks; records and snapshots overlap.'}
base, overall = summary['groups']['previously_included'], summary['all']
summary['aggregate_change'] = {metric: overall[metric]-base[metric] for metric in ('clock_minus_ignore_brier','clock_minus_ignore_log_loss')}
(out/'selection_results.json').write_text(json.dumps(summary, indent=2)+'\n')
print(json.dumps(summary, indent=2))
