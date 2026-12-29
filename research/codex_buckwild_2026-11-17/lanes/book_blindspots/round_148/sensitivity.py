#!/usr/bin/env python3
"""Exposed quote-only sensitivity; does not load outcome data."""
import json
from collections import defaultdict
from pathlib import Path

base = Path(__file__).resolve().parent
source = base.parent / 'round_139' / 'capture.json'
rows = json.loads(source.read_text())['pairs']
scenarios = (0.0, .01, .025, .05, .10)
tol = 1e-10

def margin(prices):
    return 1 - sum(p + .07*p*(1-p) for p in prices)

groups = defaultdict(list)
for pair in rows:
    asks = pair['B']['asks']
    assert len(asks) == 2 and all(0 < p <= .99 for p in asks)
    original = margin(asks)
    stressed = margin([p + .01 for p in asks])
    assert abs(original - pair['B']['margin']) < 1e-9
    assert abs(stressed - pair['B']['stress_margin']) < 1e-9
    tie = (pair['event'], pair['group'], pair['lower']['ticker'], pair['higher']['ticker'])
    groups[(pair['family'], pair['game_id'])].append((original, stressed, tie))

selected = {k: sorted(v, key=lambda x: (-x[0], x[2]))[0] for k, v in groups.items()}
for k, v in groups.items():
    assert selected[k][0] == max(z[0] for z in v)
    assert selected[k][2] == min(z[2] for z in v if z[0] == selected[k][0])
# Equal-size reverse pair pays one outside the gap and zero within it.
for theta in scenarios:
    assert abs(((1-theta)*1 + theta*0) - (1-theta)) < 1e-12

out = {'source': 'round_139/capture.json', 'input_pairs':len(rows),
       'selection': 'one highest base margin pair per game and family; stress retains same pair',
       'middle_probability_scenarios':scenarios, 'families':{}}
for family in sorted({k[0] for k in groups}):
    records = [v for k,v in selected.items() if k[0] == family]
    entry = {'games':len(records), 'scenarios':{}}
    for theta in scenarios:
        entry['scenarios'][str(theta)] = {
            'base_count_positive': sum(r[0] - theta > tol for r in records),
            'stress_count_positive': sum(r[1] - theta > tol for r in records),
            'base_mean_profit_dollars': sum(r[0] - theta for r in records)/len(records),
            'stress_mean_profit_dollars': sum(r[1] - theta for r in records)/len(records),
        }
    out['families'][family]=entry
(base / 'sensitivity.json').write_text(json.dumps(out, indent=2, sort_keys=True)+'\n')
print(json.dumps(out, indent=2, sort_keys=True))
