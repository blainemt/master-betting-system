#!/usr/bin/env python3
"""Independent integer-cent check of fixed descriptive outputs."""
import json
from decimal import Decimal
from pathlib import Path
from statistics import median

p=Path(__file__).resolve().parent
rows=json.loads((p.parent/'round_137'/'frozen_cohort_2026-12-01.json').read_text(),parse_float=Decimal)['rows']
out=json.loads((p/'hurdles.json').read_text())
checks=0
for family, series in [('spread','KXNCAAMBSPREAD'),('total','KXNCAAMBTOTAL')]:
    for side in ('yes','no'):
        g=out['groups'][family+'_'+side]
        a=[int(Decimal(r[side+'_ask'])*100) for r in rows if r['series']==series and r[side+'_ask_size']>=1 and r['book_start_utc'] and r['book_end_utc'] and r['book_sha256'] and Decimal('.01') <= Decimal(r[side+'_ask']) <= Decimal('.99')]
        # 1,000,000 units per dollar; each cent = 10,000 units.
        h=lambda c:10000*c+7*c*(100-c)
        b=list(map(h,a)); feasible=[x for x in a if x<=98]
        assert (len(a),len(feasible))==(g['eligible'],g['stress_feasible'])
        for key,val in [('ask_median',Decimal(median(a))/100),('hurdle_min',Decimal(min(b))/1000000),('hurdle_median',Decimal(median(b))/1000000),('hurdle_max',Decimal(max(b))/1000000)]:
            assert Decimal(g[key]) == val, (family,side,key)
            checks+=1
        for q,s in g['scenarios'].items():
            target=int(Decimal(q)*1000000)
            assert [sum(v<target for v in b),sum(v==target for v in b),sum(v>target for v in b)]==[s['all_above_breakeven'],s['all_at_breakeven'],s['all_below_breakeven']]
            assert [sum(h(c)<target for c in feasible),sum(h(c+1)<target for c in feasible),sum(h(c)<target<=h(c+1) for c in feasible)]==[s['feasible_base_positive'],s['feasible_stress_positive'],s['positive_lost_to_stress']]
            checks+=6
print(f'PASS: {checks} grouped summary and scenario assertions independently recomputed using integer cents; same source, not independent data')
