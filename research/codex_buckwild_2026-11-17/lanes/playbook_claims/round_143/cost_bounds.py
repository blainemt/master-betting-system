#!/usr/bin/env python3
"""Conditional paired-quote arithmetic; reads no market results."""
import hashlib
import json
import math
import statistics
from pathlib import Path

base = Path(__file__).resolve().parent
source = base.parent / 'round_137' / 'frozen_cohort_2026-12-01.json'
raw = source.read_bytes()
data = json.loads(raw)
assert data['outcomes_accessed'] is False
assert data['date'] == '2026-12-01'
rows = data['rows']
assert len({r['ticker'] for r in rows}) == len(rows)

def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def stats(xs):
    if not xs:
        return None
    return {'min': min(xs), 'median': statistics.median(xs), 'mean': statistics.mean(xs), 'max': max(xs)}

def calculate(a, b):
    return a + b + 0.07 * a * (1 - a) + 0.07 * b * (1 - b)

out = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'input_count': len(rows), 'groups': {}}
for family, series in [('spread', 'KXNCAAMBSPREAD'), ('total', 'KXNCAAMBTOTAL')]:
    group = [r for r in rows if r.get('series') == series]
    usable = []
    for r in group:
        a, b = r.get('yes_ask'), r.get('no_ask')
        if number(a) and number(b) and 0 <= a <= 1 and 0 <= b <= 1 and r.get('book_start_utc') and r.get('book_end_utc') and r.get('book_sha256'):
            usable.append(r)
    cost = [calculate(r['yes_ask'], r['no_ask']) for r in usable]
    stressed = [calculate(r['yes_ask'] + .01, r['no_ask'] + .01) for r in usable]
    feasible = [r for r in usable if r['yes_ask'] <= .98 + 1e-9 and r['no_ask'] <= .98 + 1e-9]
    fcost = [calculate(r['yes_ask'], r['no_ask']) for r in feasible]
    fstress = [calculate(r['yes_ask'] + .01, r['no_ask'] + .01) for r in feasible]
    out['groups'][family] = {
        'rows': len(group), 'valid_priced_rows': len(usable), 'invalid_or_missing': len(group)-len(usable),
        'both_displayed_sizes_at_least_1': sum(number(r.get('yes_ask_size')) and number(r.get('no_ask_size')) and r['yes_ask_size'] >= 1 and r['no_ask_size'] >= 1 for r in usable),
        'cost': stats(cost), 'guaranteed_net': stats([1-c for c in cost]),
        'negative_bound': sum(c > 1 + 1e-9 for c in cost), 'zero_bound': sum(abs(c-1)<=1e-9 for c in cost), 'positive_bound': sum(c < 1 - 1e-9 for c in cost),
        'all_rows_stressed_cost': stats(stressed), 'feasible_stress_n': len(feasible), 'infeasible_stress_n': len(usable)-len(feasible),
        'feasible_original_cost': stats(fcost), 'feasible_stressed_cost': stats(fstress),
    }
assert sum(x['rows'] for x in out['groups'].values()) == len(rows)
(base / 'quote_bounds.json').write_text(json.dumps(out, indent=2, sort_keys=True)+'\n')
print(json.dumps(out, indent=2, sort_keys=True))
