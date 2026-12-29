#!/usr/bin/env python3
"""Independent arithmetic and grid-optimum check using the original grade archives."""
import gzip, json, math
from pathlib import Path
from collections import defaultdict
from scipy.optimize import minimize_scalar
R=Path(__file__).resolve().parents[3]
d=json.loads((Path(__file__).parent/'results.json').read_text())
old=json.loads((R/'research/codex_buckwild_2026-11-17/round_1208/results.json').read_text())
rows=[]
for i in range(21,28):
 day=f'2026-11-{i:02}'
 f=next((R/'data/paper_trial_2026-11-06_to_2026-12-05/days'/day).glob('leg_grades*.json.gz'))
 with gzip.open(f,'rt') as z: data=json.load(z)
 for r in data:
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (TypeError,ValueError,KeyError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  rows.append((day,p,a,int(r['grade']=='win'),r['league'],r['market']))
train=[r for r in rows if r[0]<='2026-11-24' and r[1]>.9]
test=[r for r in rows if r[0]>='2026-11-25' and r[1]>.9]
def logloss(q,y):
 q=max(1e-6,min(1-1e-6,q))
 return -(y*math.log(q)+(1-y)*math.log1p(-q))
def objective(w): return sum(logloss(a+w*(p-a),y) for _,p,a,y,_,_ in train)/len(train)
opt=minimize_scalar(objective,bounds=(0,1),method='bounded')
assert abs(round(opt.x,3)-d['w'])<1e-9, (opt.x,d['w'])
assert len(test)==d['test']['n']==old['test_bands']['above_90']['n']==215
assert sum(x[3] for x in test)==178
for typ in ['ask','raw','candidate','cap']:
 pred=lambda p,a: {'ask':a,'raw':p,'candidate':a+d['w']*(p-a),'cap':min(p,d['cap'])}[typ]
 ll=sum(logloss(pred(p,a),y) for _,p,a,y,_,_ in test)/len(test)
 br=sum((pred(p,a)-y)**2 for _,p,a,y,_,_ in test)/len(test)
 assert abs(ll-d['test'][typ]['logloss'])<1e-12
 assert abs(br-d['test'][typ]['brier'])<1e-12
fees=[math.ceil(100*.07*a*(1-a)-1e-12)/100 for _,p,a,y,s,m in test]
assert abs(sum(y-a-fee for (_,p,a,y,s,m),fee in zip(test,fees))-d['test']['paper']['net'])<1e-10
assert abs(old['test_bands']['above_90']['candidate_logloss']-d['test']['cap']['logloss'])<1e-12
for sport in sorted(set(x[4] for x in test)):
 xs=[x for x in test if x[4]==sport]; n=len(xs)
 vals=lambda k:sum(logloss(({'raw':p,'ask':a,'candidate':a+d['w']*(p-a)})[k],y) for _,p,a,y,s,m in xs)/n
 fee=lambda a: math.ceil(100*.07*a*(1-a)-1e-12)/100
 cost=sum(a+fee(a) for _,p,a,y,s,m in xs)
 print(sport, 'n',n,'wins',sum(x[3] for x in xs),'raw/candidate/ask LL',*[round(vals(k),6) for k in ['raw','candidate','ask']],'net',round(sum(x[3] for x in xs)-cost,2),'cost',round(cost,2))
print('verified continuous optimum',opt.x,'grid optimum',d['w'],'R1208 cap reproduced',d['cap'])
