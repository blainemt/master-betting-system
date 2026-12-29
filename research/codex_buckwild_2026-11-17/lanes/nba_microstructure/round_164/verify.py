#!/usr/bin/env python3
import gzip,json,math,sys
from collections import Counter
from pathlib import Path
from scipy.optimize import minimize_scalar
ROOT=Path(__file__).resolve().parents[5]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
saved=json.loads((OUT/'results.json').read_text()); w=saved['weight']; params=load_params(); train=[]; test=[]
for day in range(21,28):
 date=f'2026-11-{day:02d}'
 path=next((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 with gzip.open(path,'rt') as f: data=json.load(f)
 for r in data:
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p,a=float(r['model_p']),float(r['ask'])
  except (ValueError,TypeError,KeyError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  q=(p,a,int(r['grade']=='win'),date+':'+r['ticker'].split('-')[1],r['league'],r['market'],cal_prob(p,a,r['league'],r['market'],params))
  (train if day<=24 else test).append(q)
train=[r for r in train if r[0]>.9]; high=[r for r in test if r[0]>.9]
def candidate(r,z): return max(.01,min(.99,r[1]+z*(r[0]-r[1])))
def logloss(y,p):
 p=max(.000001,min(.999999,p)); return -math.log(p if y else 1-p)
def objective(z): return sum(logloss(r[2],candidate(r,z)) for r in train)/len(train)
opt=minimize_scalar(objective,bounds=(-1,1),method='bounded',options={'xatol':1e-12}); assert abs(opt.x-w)<.00051
assert len(high)==saved['bands']['above_90']['n']==215 and sum(r[2] for r in high)==178 and len(train)==381
for name,fn in [('raw',lambda r:r[0]),('ask',lambda r:r[1]),('candidate',lambda r:candidate(r,w)),('incumbent',lambda r:r[6])]:
 loss=sum(logloss(r[2],fn(r)) for r in high)/len(high)
 brier=sum((r[2]-fn(r))**2 for r in high)/len(high)
 assert abs(loss-saved['bands']['above_90'][name]['logloss'])<1e-12
 assert abs(brier-saved['bands']['above_90'][name]['brier'])<1e-12
sel=[r for r in high if candidate(r,w)>r[1]+math.ceil(100*.07*r[1]*(1-r[1])-1e-12)/100]
assert len(sel)==saved['selected_policy']['n']
for s in (0,1):
 costs=[min(r[1]+.01*s,.99)+math.ceil(100*.07*min(r[1]+.01*s,.99)*(1-min(r[1]+.01*s,.99))-1e-12)/100 for r in sel]
 assert abs(sum(costs)-saved['selected_policy'][f'all_ask_plus_{s}c']['cost'])<1e-10
 assert abs(sum(r[2] for r in sel)-sum(costs)-saved['selected_policy'][f'all_ask_plus_{s}c']['net'])<1e-10
verify={'continuous_optimum':opt.x,'grid_weight':w,'n_train':len(train),'n_test':len(high),'test_wins':sum(r[2] for r in high),'selected_n':len(sel),'selected_wins':sum(r[2] for r in sel),'sport_counts':dict(Counter(r[4] for r in high)),'passed':True}
(OUT/'verification.json').write_text(json.dumps(verify,indent=2)+'\n');print(json.dumps(verify,indent=2))
