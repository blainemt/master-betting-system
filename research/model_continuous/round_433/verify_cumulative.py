#!/usr/bin/env python3
"""Recompute aggregate and bucket point scores independently from saved deltas."""
import gzip
import json
import math
from pathlib import Path

base = Path(__file__).resolve().parents[1]
out = Path(__file__).resolve().parent
recorded = json.loads((out / 'cumulative.json').read_text())
raw = []
for number in (372, 425):
    with gzip.open(base / f'round_{number}/delta.json.gz', 'rt') as f:
        raw.extend(json.load(f)['scores'])
raw.extend(json.loads((base / 'round_426/verified_delta.json').read_text())['scores'])
raw.extend(json.loads((base / 'round_431/verified_delta.json').read_text())['scores'])
raw.extend(json.loads((out / 'verified_delta.json').read_text())['scores'])
assert raw == recorded['scores'] and len({r['game_id'] for r in raw}) == len(raw)
groups = {'overall': raw}
groups.update({key: [r for r in raw if r['bucket'] == key] for key in {r['bucket'] for r in raw}})
for key, rows in groups.items():
    actual = recorded['overall'] if key == 'overall' else recorded['by_bucket'][key]
    n = len(rows)
    assert actual['n'] == n and actual['hits'] == sum(r['y'] for r in rows)
    checks = {'mean_p': sum(r['model_p'] for r in rows) / n,
              'mean_ask': sum(r['ask'] for r in rows) / n,
              'hit_minus_p': sum(r['y'] - r['model_p'] for r in rows) / n,
              'model_minus_ask_brier': sum((r['model_p'] - r['y']) ** 2 - (r['ask'] - r['y']) ** 2 for r in rows) / n,
              'model_minus_ask_log_loss': sum((math.log(r['ask']) - math.log(r['model_p'])) if r['y'] else
                                              (math.log1p(-r['ask']) - math.log1p(-r['model_p'])) for r in rows) / n}
    for metric, expected in checks.items():
        assert math.isclose(actual[metric], expected, rel_tol=1e-12, abs_tol=1e-12), (key, metric)
fees = [math.ceil(7 * r['ask'] * (1 - r['ask']) - 1e-12) / 100 for r in raw]
fee_result = recorded['paper_fee_sensitivity']
assert math.isclose(fee_result['mean_fee'], sum(fees) / len(raw), abs_tol=1e-12)
assert math.isclose(fee_result['mean_net_per_contract'],
                    sum(r['y'] - r['ask'] - f for r, f in zip(raw, fees)) / len(raw), abs_tol=1e-12)
print(f'Independently reconciled {len(raw)} unique game scores and {len(groups)-1} buckets.')
