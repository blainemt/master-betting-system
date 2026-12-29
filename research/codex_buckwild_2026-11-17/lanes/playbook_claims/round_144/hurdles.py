#!/usr/bin/env python3
"""One-sided conditional quote hurdle; no outcome or API access."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from statistics import median

base = Path(__file__).resolve().parent
source = base.parent / 'round_137' / 'frozen_cohort_2026-12-01.json'
raw = source.read_bytes()
sha = hashlib.sha256(raw).hexdigest()
assert sha == '3a75d9c5f406e76dc19db84e3039bb21044bc59e906d7f1d5ef6d241c52068c3'
data = json.loads(raw, parse_float=Decimal)
assert data['outcomes_accessed'] is False and data['date'] == '2026-12-01'
assert len(data['rows']) == 94
D = Decimal
one_cent = D('.01')
fee_rate = D('.07')
scenarios = [D('.60'), D('.75'), D('.90'), D('.95')]

def hurdle(ask):
    return ask + fee_rate * ask * (1-ask)

def strings(value):
    if isinstance(value, Decimal): return str(value)
    if isinstance(value, dict): return {k: strings(v) for k,v in value.items()}
    if isinstance(value, list): return [strings(v) for v in value]
    return value

out = {'source_sha256': sha, 'groups': {}}
for family, series in [('spread','KXNCAAMBSPREAD'), ('total','KXNCAAMBTOTAL')]:
    for side in ('yes','no'):
        source_rows = [r for r in data['rows'] if r.get('series') == series]
        eligible=[]
        for r in source_rows:
            a = r.get(side+'_ask')
            size = r.get(side+'_ask_size')
            if not isinstance(a,(int,Decimal)) or isinstance(a,bool): continue
            if not isinstance(size,(int,Decimal)) or isinstance(size,bool): continue
            a = D(a)
            if not (one_cent <= a <= D('.99') and size >= 1): continue
            if not (r.get('game_id') and r.get('book_start_utc') and r.get('book_end_utc') and r.get('book_sha256')): continue
            eligible.append((r,a))
        asks = [a for _,a in eligible]
        bs = [hurdle(a) for a in asks]
        feasible = [a for a in asks if a <= D('.98')]
        group={'source_rows':len(source_rows),'eligible':len(asks),'excluded':len(source_rows)-len(asks),
               'games':len({r['game_id'] for r,_ in eligible}),
               'ask_median':median(asks),'hurdle_min':min(bs),'hurdle_median':median(bs),'hurdle_max':max(bs),
               'stress_feasible':len(feasible),'stress_infeasible':len(asks)-len(feasible),'scenarios':{}}
        for q in scenarios:
            b0=[hurdle(a) for a in feasible]
            b1=[hurdle(a+one_cent) for a in feasible]
            group['scenarios'][str(q)]={'all_above_breakeven':sum(b<q for b in bs),
                'all_at_breakeven':sum(b==q for b in bs),'all_below_breakeven':sum(b>q for b in bs),
                'feasible_base_positive':sum(b<q for b in b0),'feasible_stress_positive':sum(b<q for b in b1),
                'positive_lost_to_stress':sum(x<q and y>=q for x,y in zip(b0,b1))}
        out['groups'][family+'_'+side]=group
(base / 'hurdles.json').write_text(json.dumps(strings(out),sort_keys=True,indent=2)+'\n')
print(json.dumps(strings(out),sort_keys=True,indent=2))
