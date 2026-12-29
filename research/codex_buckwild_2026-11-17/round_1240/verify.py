#!/usr/bin/env python3
"""Rebuild the data and independently check every grid fit and held-out score."""
from pathlib import Path
import sys, json, gzip, math
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
out=Path(__file__).resolve().parent
result=json.loads((out/'results.json').read_text())
base=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params(); rows=[]
for d in range(6,28):
 date=f'2026-11-{d:02d}'; files=list((base/date).glob('leg_grades*.json.gz'))
 if not files: continue
 assert len(files)==1
 for r in json.load(gzip.open(files[0],'rt')):
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p,a=float(r['model_p']),float(r['ask'])
  except (KeyError,TypeError,ValueError): continue
  if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  inc=cal_prob(p,a,r['league'],r['market'],params)
  rows.append((date,p,a,float(inc),int(r['grade']=='win')))
def calc(p,y):
 p=np.clip(p,.001,.999)
 return -(y*np.log(p)+(1-y)*np.log1p(-p))
scored=[]; caps={}; changed=0; changed_fallback=0
for d in range(19,28):
 date=f'2026-11-{d:02d}'
 tr=[r for r in rows if r[0]<date and r[1]>.9]
 y=np.array([r[4] for r in tr]); caps[date]={}
 for name,j in [('incumbent_cap',3),('raw_cap',1)]:
  p=np.array([r[j] for r in tr]); obj=[]
  for k in range(500,1000): obj.append(float(np.sum(calc(np.minimum(p,k/1000),y))))
  m=min(obj); cap=max(k/1000 for k,v in zip(range(500,1000),obj) if abs(v-m)<=1e-10)
  assert abs(cap-result['fits'][date][name]['cap'])<1e-12
  assert abs(m-result['fits'][date][name]['objective'])<1e-8
  caps[date][name]=cap
 for r in rows:
  if r[0]!=date or r[1]<=.9: continue
  q=min(r[3],caps[date]['incumbent_cap']); rawcap=min(r[1],caps[date]['raw_cap'])
  changed+=q<r[3]; changed_fallback+=q<r[3] and abs(r[3]-r[2])<1e-12
  scored.append((r[1],r[2],r[3],r[4],q,rawcap))
y=np.array([r[3] for r in scored]); assert len(y)==result['high']['n'] and int(y.sum())==result['high']['wins']
for label,j in [('raw',0),('ask',1),('incumbent',2),('candidate',4),('pooled',5)]:
 p=np.array([r[j] for r in scored]); s=result['high'][label]
 assert abs(float(np.mean(calc(p,y)))-s['logloss'])<1e-12
 assert abs(float(np.mean((p-y)**2))-s['brier'])<1e-12
 assert abs(float(np.mean(y-p))-s['hit_minus_p'])<1e-12
ask=np.array([r[1] for r in scored]); cost=sum(float(a)+math.ceil(100*.07*float(a)*(1-float(a))-1e-12)/100 for a in ask)
assert abs(cost-result['high']['paper_0']['cost'])<1e-8
ref=json.loads((out.parent/'round_1239/results.json').read_text())
for name in ['raw','ask','incumbent']:
 for metric in ['brier','logloss','mean_p']:
  assert abs(ref['high'][name][metric]-result['high'][name][metric])<1e-12
record={'n':len(y),'wins':int(y.sum()),'grid_fits_verified':18,'all_high_band_scores_verified':True,'ask_fee_cost_verified':cost,'reference_baselines_match_R1239':True,'candidate_changed':int(changed),'candidate_changed_where_incumbent_equals_ask':int(changed_fallback),'caps':caps}
(out/'verification.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
print(json.dumps(record,indent=2))
