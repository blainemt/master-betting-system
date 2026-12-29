#!/usr/bin/env python3
"""Independent recency-weight objective and accounting check; no protected cohorts."""
import gzip, json, math, sys, hashlib
from datetime import date as dtdate
from pathlib import Path
from collections import Counter
from scipy.optimize import minimize_scalar
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root))
from engine.alt_ladder import cal_prob,load_params,PARAMS
pars=load_params(); rows=[]; hashes={}
for day in range(6,28):
 date=f'2026-11-{day:02d}'
 files=list((root/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 if not files: continue
 assert len(files)==1
 path=files[0]; hashes[str(path.relative_to(root))]=hashlib.sha256(path.read_bytes()).hexdigest()
 with gzip.open(path,'rt') as f: data=json.load(f)
 for r in data:
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (KeyError,ValueError,TypeError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  rows.append(dict(date=date,game=date+':'+str(r['ticker']).split('-')[1],sport=r['league'],raw=p,ask=a,inc=float(cal_prob(p,a,r['league'],r['market'],pars)),y=int(r['grade']=='win')))
def ll(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
def fit(tr, testdate):
 if not tr or all(r['ask']==r['inc'] for r in tr): return 0.
 counts=Counter(r['game'] for r in tr)
 def objective(w): return sum(ll(r['ask']+w*(r['inc']-r['ask']),r['y'])*2**(-(dtdate.fromisoformat(testdate)-dtdate.fromisoformat(r['date'])).days/4) for r in tr)
 o=minimize_scalar(objective,bounds=(0,1),method='bounded',options={'xatol':1e-12})
 return min([0.,1.,o.x],key=objective)
x=json.loads((Path(__file__).parent/'results.json').read_text()); assert hashes==x['input_hashes']
sample=[]; err=0.
for day in range(19,28):
 date=f'2026-11-{day:02d}'
 for sport in ('nba','nfl','nhl'):
  tr=[r for r in rows if r['date']<date and r['raw']>.9 and r['sport']==sport]
  w=fit(tr,date); saved=x['fits'][date]['sports'][sport]
  err=max(err,abs(w-saved['weight'])); assert len(tr)==saved['n'] and abs(w-saved['weight'])<2e-6
  for r in rows:
   if r['date']==date and r['sport']==sport and r['raw']>.9:
    rr=r.copy(); rr['candidate']=r['ask']+w*(r['inc']-r['ask']); sample.append(rr)
assert len(sample)==x['high']['n']==731 and sum(r['y'] for r in sample)==x['high']['wins']==608
for name,key in [('raw','raw'),('candidate','candidate'),('ask','ask'),('incumbent','inc')]:
 l=sum(ll(r[key],r['y']) for r in sample)/len(sample); b=sum((r[key]-r['y'])**2 for r in sample)/len(sample)
 assert abs(l-x['high'][name]['logloss'])<1e-8 and abs(b-x['high'][name]['brier'])<1e-8
for shift in [0,.01]:
 cost=sum((p:=min(.99,r['ask']+shift))+math.ceil(100*.07*p*(1-p)-1e-12)/100 for r in sample)
 assert abs(cost-x['high']['paper_'+str(shift)]['cost'])<1e-8
prior=json.loads((root/'research/codex_buckwild_2026-11-17/round_1230/results.json').read_text())
assert prior['input_hashes']==hashes
for name in ('raw','ask','incumbent'):
 for k in ('brier','logloss','mean_p'):
  assert abs(prior['high'][name][k]-x['high'][name][k])<1e-12
assert abs(prior['high']['candidate']['logloss']-x['high']['unweighted_sport']['logloss'])<1e-12
prior2=json.loads((root/'research/codex_buckwild_2026-11-17/round_1233/results.json').read_text())
assert prior2['input_hashes']==hashes
assert abs(prior2['high']['candidate']['logloss']-x['high']['balanced_sport']['logloss'])<1e-12
out={'high_n':len(sample),'wins':sum(r['y'] for r in sample),'max_weight_error':err,'engine_sha256':hashlib.sha256((root/'engine/alt_ladder.py').read_bytes()).hexdigest(),'params_sha256':hashlib.sha256(PARAMS.read_bytes()).hexdigest(),'checked':['source hashes','separate bounded optimization','counts','high-band brier and log loss','both paper costs','R1230 and R1233 baseline reconciliation'],'limitations':'No authentication of quotes, event identity, grade availability, fees or fills.'}
(Path(__file__).parent/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
