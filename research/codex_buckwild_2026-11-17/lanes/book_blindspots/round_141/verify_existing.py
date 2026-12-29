#!/usr/bin/env python3
"""Recompute the fixed R139 price-only screens; never load outcomes."""
import hashlib, json
from collections import defaultdict
from pathlib import Path
from statistics import mean

BASE=Path(__file__).resolve().parent
source=BASE.parent/'round_139'/'capture.json'
raw=source.read_bytes()
rows=json.loads(raw)['pairs']
groups=defaultdict(list)
max_error=0.0
for row in rows:
    lo,hi=row['lower'],row['higher']
    a=(lo['yes_ask'],1-hi['yes_bid'])
    b=(hi['yes_ask'],1-lo['yes_bid'])
    def cost(q):
        return sum(p+0.07*p*(1-p) for p in q)
    record={'game_id':row['game_id'],'gap':abs(hi['strike']-lo['strike'])}
    for name,prices in (('A',a),('B',b)):
        margin=1-cost(prices)
        stress=1-cost([p+0.01 for p in prices])
        for v,w in zip(prices,row[name]['asks']): max_error=max(max_error,abs(v-w))
        max_error=max(max_error,abs(cost(prices)-row[name]['cost']),abs(margin-row[name]['margin']),abs(stress-row[name]['stress_margin']))
        record[name+'_margin']=margin
        record[name+'_stress']=stress
        record[name+'_cost']=cost(prices)
    groups[row['family']].append(record)
output={'source_sha256':hashlib.sha256(raw).hexdigest(),'n_rows':len(rows),'max_saved_field_abs_error':max_error,'groups':{},'quote_size':'not present in retained selected pair fields; cannot independently verify from this file','inferential_tests':0}
for family,rr in sorted(groups.items()):
    a=[r['A_margin'] for r in rr]; st=[r['A_stress'] for r in rr]; b=[r['B_margin'] for r in rr]
    output['groups'][family]={'pairs':len(rr),'games':len({r['game_id'] for r in rr}), 'A_positive':sum(v>0 for v in a),'A_stress_positive':sum(v>0 for v in st),'A_best':max(a),'A_stress_best':max(st),'B_min':min(b),'B_max':max(b)}
    if family=='KXNCAAMBSPREAD':
        narrow=[r for r in rr if r['gap']<=2]
        wide=[r for r in rr if r['gap']>=5]
        output['groups'][family]['F138_1']={'narrow_n':len(narrow),'narrow_games':len({r['game_id'] for r in narrow}),'narrow_mean_B_cost':mean(r['B_cost'] for r in narrow),'wide_n':len(wide),'wide_games':len({r['game_id'] for r in wide}),'wide_mean_B_cost':mean(r['B_cost'] for r in wide),'wide_minus_narrow':mean(r['B_cost'] for r in wide)-mean(r['B_cost'] for r in narrow)}
assert max_error < 1e-12, f'Prior saved arithmetic mismatch: {max_error}'
(BASE/'verification.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
print(json.dumps(output,indent=2,sort_keys=True))
