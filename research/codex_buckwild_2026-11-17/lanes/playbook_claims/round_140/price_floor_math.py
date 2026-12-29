#!/usr/bin/env python3
"""Descriptive arithmetic on previously published R139 quote-only cohort; no outcomes."""
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
import statistics

root = Path(__file__).resolve().parents[1]
source = root / 'round_139/frozen_cohort_v3_2026-12-01.json'
raw = source.read_bytes()
cohort = json.loads(raw)
assert cohort['outcomes_accessed'] is False
rows = cohort['rows']
assert len(rows) == 94
assert len({x['game'] for x in rows}) == 47
fee = lambda a: Decimal('0.07') * a * (1-a)
break_even = []
for row in rows:
    a, b = Decimal(row['yes_ask']), Decimal(row['no_ask'])
    lower_bound = Decimal(1) - a - b - fee(a) - fee(b)
    assert lower_bound == Decimal(row['bound'])
    # Y_lower + N_upper = 1 + indicator(middle) for compatible binary outcomes.
    threshold = -lower_bound
    assert Decimal(0) < threshold < Decimal(1)
    break_even.append(threshold)
stress = []
for row in rows:
    a, b = Decimal(row['yes_ask']) + Decimal('.01'), Decimal(row['no_ask']) + Decimal('.01')
    if max(a,b) <= Decimal('.99'):
        threshold = a+b+fee(a)+fee(b)-1
        assert -threshold == Decimal(row['stress'])
        stress.append(threshold)
assert len(stress) == 88
out = {
    'source_sha256': sha256(raw).hexdigest(),
    'pairs': len(rows), 'games': 47, 'dates': 1,
    'base_required_middle_probability_min': str(min(break_even)),
    'base_required_middle_probability_median': str(statistics.median(break_even)),
    'base_required_middle_probability_mean': str(sum(break_even)/len(break_even)),
    'base_required_middle_probability_max': str(max(break_even)),
    'stressed_pairs': len(stress),
    'stress_required_middle_probability_mean': str(sum(stress)/len(stress)),
    'settlement_rows_accessed': 0,
    'inference_tests_run': 0,
}
print(json.dumps(out, indent=2))
