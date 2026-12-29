#!/usr/bin/env python3
import gzip, json, math
from pathlib import Path
import numpy as np
from scipy.optimize import isotonic_regression
D=Path(__file__).resolve().parent
ROOT=D.parents[4]
base=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
rows=[]
for i in range(21,28):
 date=f'2026-11-{i:02}'
 files=list((base/date).glob('leg_grades*.json.gz')); assert len(files)==1
 with gzip.open(files[0],'rt') as f: data=json.load(f)
 for r in data:
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (ValueError,TypeError,KeyError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1 and p>=.7): continue
  rows.append((date,p,a,int(r['grade']=='win')))
train=[r for r in rows if r[0]<='2026-11-24']; test=[r for r in rows if r[0]>='2026-11-25']
unique=np.unique([r[1] for r in train]); sums=np.zeros(len(unique)); weights=np.zeros(len(unique))
for _,p,_,y in train:
 i=np.searchsorted(unique,p); sums[i]+=y; weights[i]+=1
fitted=isotonic_regression(sums/weights,weights=weights).x

def check(sub, got):
 p=np.array([r[1] for r in sub]); ask=np.array([r[2] for r in sub]); y=np.array([r[3] for r in sub]); cand=np.interp(p,unique,fitted)
 assert len(sub)==got['n'] and int(y.sum())==got['wins']
 for name,pred in [('raw',p),('candidate',cand),('ask',ask)]:
  z=np.clip(pred,.001,.999); ll=np.mean(-y*np.log(z)-(1-y)*np.log1p(-z))
  assert abs(np.mean(pred)-got[name]['mean'])<1e-10
  assert abs(np.mean((pred-y)**2)-got[name]['brier'])<1e-10
  assert abs(ll-got[name]['logloss'])<1e-10
 fee=np.ceil(100*.07*ask*(1-ask)-1e-12)/100
 assert abs(float(sum(y-ask-fee))-got['paper']['net'])<1e-9
 return cand
out=json.loads((D/'results.json').read_text())
assert len(train)==out['train']['n']
high=[r for r in test if r[1]>.9]
check(high,out['test']['above_90']); check([r for r in test if r[1]<=.9],out['test']['70_to_90'])
selected=[]
for r in high:
 c=float(np.interp(r[1],unique,fitted)); a=r[2]
 if c>=.75 and c-a>=.07*a*(1-a)+.01: selected.append(r)
check(selected,out['selected'])
stressed=[(d,p,a+.01,y) for d,p,a,y in selected if a+.01<1]
check(stressed,out['selected_stress']['summary'])
print('Verified independent SciPy isotonic fit, band and policy counts, losses, and fee/stress dollars.')
