#!/usr/bin/env python3
import gzip,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[5]
D=Path(__file__).resolve().parent
with (D/'results.json').open() as f: output=json.load(f)
rows=[]
for i in range(21,28):
 date=f'2026-11-{i:02}'
 files=list((R/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 assert len(files)==1
 with gzip.open(files[0],'rt') as f: source=json.load(f)
 seen=set()
 for r in source:
  key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p,a=float(r['model_p']),float(r['ask'])
  except (KeyError,ValueError,TypeError): continue
  if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  rows.append((date,p,a,int(r['grade']=='win')))
train=[r for r in rows if r[0]<='2026-11-24' and r[1]>.9]
test=[r for r in rows if r[0]>='2026-11-25' and r[1]>.9]
def calc(ab,r):
 p,a=r[1:3]; z=logit(np.clip(a,.001,.999))+ab[0]+ab[1]*(logit(np.clip(p,.001,.999))-logit(np.clip(a,.001,.999)))
 return float(expit(z))
def fun(ab):
 total=0
 for r in train:
  p=np.clip(calc(ab,r),1e-12,1-1e-12); total+=-(r[3]*math.log(p)+(1-r[3])*math.log1p(-p))
 return total+5*np.dot(ab,ab)
fit=minimize(fun,[0.,0.],method='Nelder-Mead',options={'xatol':1e-10,'fatol':1e-10,'maxiter':10000})
assert fit.success
ab=np.array(output['fit']['coefficients']); assert np.max(np.abs(fit.x-ab))<1e-5
assert len(train)==output['train']['n'] and sum(r[3] for r in train)==output['train']['wins']
y=np.array([r[3] for r in test]); a=np.array([r[2] for r in test]); pred=np.array([calc(ab,r) for r in test]); hi=output['test']['above_90']
assert len(y)==hi['n'] and int(y.sum())==hi['wins']
for key,p in [('candidate',pred),('ask',a)]:
 assert abs(np.mean((p-y)**2)-hi[key]['brier'])<1e-10
 assert abs(np.mean(-(y*np.log(p)+(1-y)*np.log1p(-p)))-hi[key]['logloss'])<1e-10
selected=pred-a>=.07*a*(1-a)+.01
selected &= pred>=.75
fee=lambda x: np.ceil(100*.07*x*(1-x)-1e-12)/100
cost=float(np.sum(a[selected]+fee(a[selected]))); profit=float(y[selected].sum()-cost)
assert int(selected.sum())==output['selected']['n'] and int(y[selected].sum())==output['selected']['wins']
assert abs(cost-output['selected']['paper']['cost'])<1e-9 and abs(profit-output['selected']['paper']['net'])<1e-9
stress=selected & (a+.01<1); stresscost=float(np.sum(a[stress]+.01+fee(a[stress]+.01)))
assert abs(stresscost-output['selected_stress']['summary']['paper']['cost'])<1e-9
print(json.dumps({'verified':True,'independent_coefficients':fit.x.tolist(),'selected_n':int(selected.sum()),'selected_cost':cost,'stress_cost':stresscost}))
