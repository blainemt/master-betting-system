#!/usr/bin/env python3
"""Independent reconstruction and constrained optimization; exposed data only."""
import gzip,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params,PARAMS
D=Path(__file__).parent
params=load_params(); rows=[]; hashes={}
for day in range(6,28):
 date=f'2026-11-{day:02d}'
 files=list((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 if not files: continue
 assert len(files)==1
 file=files[0]; hashes[str(file.relative_to(ROOT))]=hashlib.sha256(file.read_bytes()).hexdigest()
 with gzip.open(file,'rt') as f: items=json.load(f)
 seen=set()
 for r in items:
  key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (KeyError,TypeError,ValueError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  rows.append({'date':date,'sport':r['league'],'market':r['market'],'game':date+':'+str(r['ticker']).split('-')[1],'p':p,'ask':a,'inc':float(cal_prob(p,a,r['league'],r['market'],params)),'y':int(r['grade']=='win')})
def loss(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
x=json.loads((D/'results.json').read_text()); assert x['input_hashes']==hashes
prior=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_1230/results.json').read_text()); assert prior['input_hashes']==hashes
sport=['nba','nfl','nhl']; sample=[]; max_diff=0.
for day in range(19,28):
 date=f'2026-11-{day:02d}'; tr=[r for r in rows if r['date']<date and r['p']>.9]
 def obj(w): return sum(loss(r['ask']+w[sport.index(r['sport'])]*(r['inc']-r['ask']),r['y']) for r in tr)+.5*sum((w[i]-w[3])**2 for i in range(3))
 sol=minimize(obj,[.1,.1,.1,.1],method='SLSQP',bounds=[(0,1)]*4,options={'ftol':1e-11,'maxiter':2000}); assert sol.success,sol.message
 fitted=x['fits'][date]; a=[fitted['sports'][s]['weight'] for s in sport]+[fitted['pool']]
 max_diff=max(max_diff,max(abs(a[i]-sol.x[i]) for i in range(4)))
 assert abs(obj(a)-obj(sol.x))<1e-8
 for r in rows:
  if r['date']==date and r['p']>.9:
   z=r.copy(); z['candidate']=r['ask']+sol.x[sport.index(r['sport'])]*(r['inc']-r['ask']); sample.append(z)
assert len(sample)==x['high']['n']==731 and sum(r['y'] for r in sample)==x['high']['wins']==608
for name,key in [('raw','p'),('candidate','candidate'),('ask','ask'),('incumbent','inc')]:
 ll=sum(loss(r[key],r['y']) for r in sample)/len(sample); bs=sum((r[key]-r['y'])**2 for r in sample)/len(sample)
 assert abs(ll-x['high'][name]['logloss'])<1e-7 and abs(bs-x['high'][name]['brier'])<1e-7
for shift in (0,.01):
 cost=sum((p:=min(.99,r['ask']+shift))+math.ceil(100*.07*p*(1-p)-1e-12)/100 for r in sample)
 assert abs(cost-x['high']['paper_'+str(shift)]['cost'])<1e-8
assert abs(prior['high']['candidate']['logloss']-x['high']['unweighted_sport']['logloss'])<1e-12
for name in ('raw','ask','incumbent'):
 for metric in ('brier','logloss','mean_p'): assert abs(prior['high'][name][metric]-x['high'][name][metric])<1e-12
for s in sport:
 assert sum(r['sport']==s for r in sample)==x['sports'][s]['n']
 assert sum(r['y'] for r in sample if r['sport']==s)==x['sports'][s]['wins']
for lo,hi,label in [(.7,.8,'70_80'),(.8,.900000000000001,'80_90')]:
 band=[r for r in rows if '2026-11-19'<=r['date']<='2026-11-27' and lo<=r['p']<hi]
 assert len(band)==x['bands'][label]['n'] and sum(r['y'] for r in band)==x['bands'][label]['wins']
out={'n':len(sample),'wins':sum(r['y'] for r in sample),'max_weight_difference':max_diff,'engine_sha256':hashlib.sha256((ROOT/'engine/alt_ladder.py').read_bytes()).hexdigest(),'params_sha256':hashlib.sha256(PARAMS.read_bytes()).hexdigest(),'protocol_sha256':hashlib.sha256((D/'PREREG.md').read_bytes()).hexdigest(),'verified':'source hashes, independent SLSQP objective, aggregate losses and Brier, sport and control counts, paper costs, R1230 baselines','limitations':'Event identity, quote times, availability, settlement, fee applicability and fills not independently authenticated.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
