#!/usr/bin/env python3
"""Independent continuous optimizer and arithmetic reconciliation."""
import gzip,json,math
from collections import Counter
from pathlib import Path
from scipy.optimize import minimize_scalar
D=Path('/workspace/master-betting/data/paper_trial_2026-11-06_to_2026-12-05/days')
O=Path(__file__).resolve().parent
r=json.loads((O/'results.json').read_text()); rows=[]
for day in range(21,28):
 date=f'2026-11-{day:02}'; paths=list((D/date).glob('leg_grades*.json.gz')); assert len(paths)==1
 with gzip.open(paths[0],'rt') as f: vals=json.load(f)
 seen=set()
 for x in vals:
  key=(x.get('ticker'),x.get('side')); assert key not in seen; seen.add(key)
  if not str(x.get('market','')).startswith('PROP:') or x.get('grade') not in ('win','loss'):continue
  try:p=float(x['model_p']);a=float(x['ask'])
  except (ValueError,TypeError,KeyError):continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):continue
  rows.append((date,x['league'],p,a,int(x['grade']=='win')))
train=[x for x in rows if x[0]<='2026-11-24' and x[2]>.9]; test=[x for x in rows if x[0]>='2026-11-25' and x[2]>.9]
def fun(w,rs,prior=None):
 vals=[]
 for _,_,p,a,y in rs:
  p=min(.999,max(.001,p)); q=min(.999,max(.001,a+w*(p-a)))
  vals.append(-math.log(q if y else 1-q))
 return sum(vals)/len(vals)+(0 if prior is None else .05*(w-prior)**2)
pool=minimize_scalar(fun,bounds=(0,1),method='bounded',args=(train,)).x
assert abs(pool-r['pooled_weight'])<.0006,(pool,r['pooled_weight'])
for sport,w in r['league_weights'].items():
 opt=minimize_scalar(fun,bounds=(0,1),method='bounded',args=([x for x in train if x[1]==sport],r['pooled_weight'])).x
 assert abs(opt-w)<.0006,(sport,opt,w)
b=r['bands']['above_90']; assert len(test)==b['n']==215 and sum(x[4] for x in test)==b['wins']==178
loss=fun(0,[],None) if False else 0.; bs=0.; net=0.;total=0.
for _,sport,p,a,y in test:
 q=a+r['league_weights'].get(sport,r['pooled_weight'])*(min(.999,max(.001,p))-a); q=min(.999,max(.001,q))
 loss-=math.log(q if y else 1-q); bs+=(q-y)**2
 fee=math.ceil(100*.07*a*(1-a)-1e-12)/100; net+=y-a-fee; total+=a+fee
assert abs(loss/len(test)-b['candidate']['logloss'])<1e-12
assert abs(bs/len(test)-b['candidate']['brier'])<1e-12
assert abs(net-b['cost']['net'])<1e-9 and abs(total-b['cost']['cost'])<1e-9
assert sum(v['n'] for v in r['by_league'].values())==len(test)
assert sum(v['wins'] for v in r['by_market'].values())==b['wins']
print('PASS independent optimizer, counts, candidate scores, sport/market totals, fee accounting')
