#!/usr/bin/env python3
"""Summarize already independently verified December 2 paper scores."""
import gzip
import importlib.util
import json
import math
from collections import defaultdict
from pathlib import Path

root = Path(__file__).resolve().parents[3]
base = root / 'research/model_continuous'
spec = importlib.util.spec_from_file_location('grader', base / 'cbb_identity_grader.py')
grader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grader)
sources = [base / 'round_372/delta.json.gz', base / 'round_425/delta.json.gz']
rows = []
for path in sources:
    with gzip.open(path, 'rt') as f:
        rows.extend(json.load(f)['scores'])
rows.extend(json.loads((base / 'round_426/verified_delta.json').read_text())['scores'])
rows.extend(json.loads((base / 'round_431/verified_delta.json').read_text())['scores'])
rows.extend(json.loads((base / 'round_433/verified_delta.json').read_text())['scores'])
assert len(rows) == len({r['game_id'] for r in rows})
assert all(.05 < r['model_p'] < .95 and 0 < r['ask'] < 1 and r['y'] in (0, 1) for r in rows)
groups = defaultdict(list)
for r in rows:
    groups[r['bucket']].append(r)

# Hypothetical one-contract taker fee sensitivity, not execution evidence.
def taker_fee(price):
    return math.ceil(100 * .07 * price * (1 - price) - 1e-12) / 100

report = {'scores': rows, 'overall': grader.metrics(rows),
          'by_bucket': {k: grader.metrics(v) for k, v in sorted(groups.items())},
          'paper_fee_sensitivity': {'fee_formula': 'ceil(100 * 0.07 * ask * (1-ask)) / 100',
                                    'mean_fee': sum(taker_fee(r['ask']) for r in rows) / len(rows),
                                    'mean_net_per_contract': sum(r['y'] - r['ask'] - taker_fee(r['ask']) for r in rows) / len(rows)}}
Path(__file__).with_name('cumulative.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'scores'}, indent=2))
