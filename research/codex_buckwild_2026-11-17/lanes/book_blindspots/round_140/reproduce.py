#!/usr/bin/env python3
"""Reproduce R139 published selected-price arithmetic without touching old files."""
import collections
import json
import math
from pathlib import Path

here = Path(__file__).resolve().parent
source = here.parent / 'round_139' / 'capture.json'
data = json.loads(source.read_text())
rows = data['pairs']
assert len(rows) == data['counts']['pairs']
fee = lambda p: 0.07 * p * (1-p)
result = {'source': str(source.relative_to(here.parent.parent.parent.parent.parent)),
          'rows': len(rows), 'families': {}, 'maximum_saved_arithmetic_difference': 0,
          'scope': 'Reproduction from selected rows; no completeness, quote timestamp, depth, fill, rules or settlement validation.'}
for family in sorted({r['family'] for r in rows}):
    group = [r for r in rows if r['family'] == family]
    out = {'pairs': len(group), 'games': len({r['game_id'] for r in group})}
    results = collections.defaultdict(list)
    for r in group:
        lo, hi = r['lower'], r['higher']
        for side, a, b in [('A',lo['yes_ask'],1-hi['yes_bid']),('B',hi['yes_ask'],1-lo['yes_bid'])]:
            cost = a+b+fee(a)+fee(b)
            margin = 1-cost
            stress = 1-(a+.01+b+.01+fee(a+.01)+fee(b+.01))
            for key, value in [('cost',cost),('margin',margin),('stress_margin',stress)]:
                difference = abs(r[side][key]-value)
                result['maximum_saved_arithmetic_difference'] = max(result['maximum_saved_arithmetic_difference'], difference)
                assert difference < 1e-9
            results[side].append((margin,stress,cost))
    for side in ('A','B'):
        x=results[side]
        out[side]={'positive_margin_count':sum(v[0]>0 for v in x),
                   'positive_stressed_count':sum(v[1]>0 for v in x),
                   'best_margin':max(v[0] for v in x),
                   'best_stressed_margin':max(v[1] for v in x),
                   'worst_margin':min(v[0] for v in x)}
    if family == 'KXNCAAMBSPREAD':
        for name, pred in [('narrow',lambda gap:gap<=2),('wide',lambda gap:gap>=5)]:
            sel=[r for r in group if pred(r['higher']['strike']-r['lower']['strike'])]
            out[name]={'pairs':len(sel),'games':len({r['game_id'] for r in sel}),
                       'mean_reverse_cost':sum(r['B']['cost'] for r in sel)/len(sel)}
        out['wide_minus_narrow_reverse_cost'] = out['wide']['mean_reverse_cost']-out['narrow']['mean_reverse_cost']
    result['families'][family]=out
(here/'reproduction.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
