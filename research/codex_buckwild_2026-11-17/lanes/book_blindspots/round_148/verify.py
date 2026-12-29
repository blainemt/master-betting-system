#!/usr/bin/env python3
"""Independent Decimal reconstruction of aggregate quote sensitivity."""
import json
from decimal import Decimal as D
from pathlib import Path
from collections import defaultdict
p = Path(__file__).resolve().parent
source = json.loads((p.parent / 'round_139/capture.json').read_text())['pairs']
expected = json.loads((p / 'sensitivity.json').read_text())
candidates = defaultdict(list)
for row in source:
    prices = [D(str(v)) for v in row['B']['asks']]
    def c(ps):
        return sum((x + D('.07') * x * (1-x) for x in ps), D(0))
    tie = (row['event'],row['group'],row['lower']['ticker'],row['higher']['ticker'])
    candidates[(row['family'],row['game_id'])].append((D(1)-c(prices), D(1)-c([x+D('.01') for x in prices]), tie))
for family, summary in expected['families'].items():
    items=[]
    for (fam,_), options in candidates.items():
        if fam != family: continue
        # Two-pass maximum and tie-break, independent of production sort.
        best = max(z[0] for z in options)
        items.append(min((z for z in options if z[0] == best), key=lambda z:z[2]))
    assert len(items) == summary['games']
    for label, values in summary['scenarios'].items():
        t = D(label)
        for j, key in enumerate(('base','stress')):
            assert sum(x[j]-t > D('1e-10') for x in items) == values[key+'_count_positive']
            mean = sum((x[j]-t for x in items), D(0))/len(items)
            assert abs(float(mean)-values[key+'_mean_profit_dollars']) < 1e-12
print('PASS: decimal recomputation and one-per-game selection; all scenario counts and means match')
