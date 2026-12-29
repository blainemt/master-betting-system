#!/usr/bin/env python3
"""Independent row-by-row and bisection reconciliation; no protected dates."""
import gzip, json, math, sys, hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root))
from engine.alt_ladder import cal_prob,load_params,PARAMS
pars=load_params(); rows=[]
for day in range(6,28):
 date=f'2026-11-{day:02d}'
 files=list((root/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 if not files: continue
 assert len(files)==1
 with gzip.open(files[0],'rt') as f: data=json.load(f)
 for r in data:
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
  try: p=float(r['model_p']); a=float(r['ask'])
  except (KeyError,ValueError,TypeError): continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
  rows.append(dict(date=date,sport=r['league'],raw=p,ask=a,inc=float(cal_prob(p,a,r['league'],r['market'],pars)),y=int(r['grade']=='win')))
from scipy.optimize import minimize_scalar
def fit(rows):
 if not rows: return 0.
 def f(w):
  total=0.
  for r in rows:
   p=max(.001,min(.999,r['ask']+w*(r['inc']-r['ask'])))
   total-=r['y']*math.log(p)+(1-r['y'])*math.log1p(-p)
  return total
 if all(abs(r['inc']-r['ask'])<1e-14 for r in rows): return 0.
 res=minimize_scalar(f,bounds=(0.,1.),method='bounded',options={'xatol':1e-12})
 candidates=[(f(0.),0.),(f(1.),1.),(res.fun,float(res.x))]
 return min(candidates)[1]
x=json.loads((Path(__file__).parent/'results.json').read_text()); sample=[]; maxerr=0.
for day in range(19,28):
 date=f'2026-11-{day:02d}'
 for sport in ('nba','nfl','nhl'):
  tr=[r for r in rows if r['date']<f'2026-11-{day-6:02d}' and r['raw']>.9 and r['sport']==sport]
  w=fit(tr); saved=x['fits'][date]['seven_day_sports'][sport]
  maxerr=max(maxerr,abs(w-saved['weight'])); assert len(tr)==saved['n'] and abs(w-saved['weight'])<1e-5
  for r in rows:
   if r['date']==date and r['sport']==sport and r['raw']>.9:
    rr=r.copy(); rr['candidate']=r['ask']+w*(r['inc']-r['ask']); sample.append(rr)
assert len(sample)==x['high']['n']==731 and sum(r['y'] for r in sample)==x['high']['wins']==608
def ll(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
for name,key in [('raw','raw'),('candidate','candidate'),('ask','ask'),('incumbent','inc')]:
 l=sum(ll(r[key],r['y']) for r in sample)/len(sample)
 b=sum((r[key]-r['y'])**2 for r in sample)/len(sample)
 assert abs(l-x['high'][name]['logloss'])<1e-8 and abs(b-x['high'][name]['brier'])<1e-8
for shift in [0,.01]:
 cost=sum((p:=min(.99,r['ask']+shift))+math.ceil(100*.07*p*(1-p)-1e-12)/100 for r in sample)
 assert abs(cost-x['high']['paper_'+str(shift)]['cost'])<1e-8
out={'high_n':len(sample),'wins':sum(r['y'] for r in sample),'max_weight_error':maxerr,'engine_sha256':hashlib.sha256((root/'engine/alt_ladder.py').read_bytes()).hexdigest(),'params_sha256':hashlib.sha256(PARAMS.read_bytes()).hexdigest(),'checked':['independent bounded scalar optimization fit','counts','high-band brier and log loss','both paper costs'],'limitations':'No authentication of quotes, event identity, grade availability, fees or fills.'}
(Path(__file__).parent/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
