#!/usr/bin/env python3
import hashlib, json, math
from pathlib import Path

root=Path('/workspace/master-betting')
out=root/'research/model_continuous/round_198'
files={'legs':root/'research/model_continuous/round_194/legs.jsonl','tickets':root/'research/model_continuous/round_197/tickets.json','prereg':out/'PREREG.md'}
hashes={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in files.items()}
tickets=json.loads(files['tickets'].read_text())
selected=[t for t in tickets if t['status']=='included']
assert len(selected)==1
t=selected[0]
legs=[]
with files['legs'].open() as f:
 for line in f:
  r=json.loads(line)
  if r['ticket']==t['ticket'] and r['legs_file']==t['legs_file']:
   legs.append(r)
legs.sort(key=lambda r:r['leg_index'])
assert len(legs)==t['n_legs'] and len({r['leg_index'] for r in legs})==len(legs)
assert all(r['status']=='graded' and r['hit'] in (0,1) and isinstance(r['ask'],(int,float)) and 0<r['ask']<1 for r in legs)
assert all('26NOV29' not in r['ticker'] for r in legs)
stages=[]
for n in range(0,len(legs),4):
 group=legs[n:n+4]
 price=min(1,1.011*math.prod(r['ask'] for r in group))
 fee=math.ceil(100*0.07*price*(1-price))/100
 stages.append({'leg_indices':[r['leg_index'] for r in group], 'games':sorted({r['game'] for r in group}), 'price':price,'fee_per_contract':fee,'hit':int(all(r['hit'] for r in group)), 'gross_factor':1/(price+fee)})
valid=[r for r in legs if isinstance(r.get('p'),(float,int)) and math.isfinite(r['p']) and 0<=r['p']<=1]
def score(k):
 brier=sum((r[k]-r['hit'])**2 for r in valid)/len(valid)
 ll=sum(-r['hit']*math.log(max(.001,min(.999,r[k])))-(1-r['hit'])*math.log1p(-max(.001,min(.999,r[k]))) for r in valid)/len(valid)
 return {'mean':sum(r[k] for r in valid)/len(valid),'brier':brier,'log_loss':ll}
assert int(all(s['hit'] for s in stages))==t['hit']
results={'sha256':hashes,'ticket':{k:t[k] for k in ['ticket','date','n_legs','cost','payout','price','hit']},'individual':{'n':len(valid),'games':len({r['game'] for r in valid}),'dates':len({r['ticket_date_pt'] for r in valid}),'hits':sum(r['hit'] for r in valid),'model':score('p') if valid else None,'ask':score('ask') if valid else None},'stages':stages,'chain':{'n_stages':len(stages),'wins':sum(s['hit'] for s in stages),'gross_factor_if_all_hit':math.prod(s['gross_factor'] for s in stages),'realized_factor':math.prod(s['gross_factor'] for s in stages) if all(s['hit'] for s in stages) else 0,'actual_combo_factor_pre_fee':t['payout']/t['cost'] if t['hit'] else 0}}
(out/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print(json.dumps(results,indent=2))
