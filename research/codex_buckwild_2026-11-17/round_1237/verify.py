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
  rows.append(dict(date=date,sport=r['league'],market=r['market'],raw=p,ask=a,inc=float(cal_prob(p,a,r['league'],r['market'],pars)),y=int(r['grade']=='win')))
def derivative(rows,w):
 total=0.
 for r in rows:
  d=r['inc']-r['ask']; q=r['ask']+w*d
  total+=d*(q-r['y'])/(q*(1-q))
 return total
def fit(rows):
 if not rows or derivative(rows,0)>=-1e-12: return 0.
 if derivative(rows,1)<=0: return 1.
 lo,hi=0.,1.
 for _ in range(75):
  mid=(lo+hi)/2
  if derivative(rows,mid)>0: hi=mid
  else: lo=mid
 return (lo+hi)/2
x=json.loads((Path(__file__).parent/'results.json').read_text()); sample=[]; maxerr=0.
for day in range(19,28):
 date=f'2026-11-{day:02d}'
 for key,saved in x['fits'][date].items():
  sport,market=key.split('|',1)
  tr=[r for r in rows if r['date']<date and r['raw']>.9 and r['sport']==sport and r['market']!=market]
  w=fit(tr)
  maxerr=max(maxerr,abs(w-saved['weight'])); assert len(tr)==saved['n'] and abs(w-saved['weight'])<1e-8
  for r in rows:
   if r['date']==date and r['sport']==sport and r['market']==market and r['raw']>.9:
    rr=r.copy(); rr['candidate']=r['ask']+w*(r['inc']-r['ask']); sample.append(rr)
assert len(sample)==x['high']['n']==731 and sum(r['y'] for r in sample)==x['high']['wins']==608
def ll(p,y):
 p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
for name,key in [('raw','raw'),('candidate','candidate'),('ask','ask'),('incumbent','inc')]:
 l=sum(ll(r[key],r['y']) for r in sample)/len(sample)
 b=sum((r[key]-r['y'])**2 for r in sample)/len(sample)
 assert abs(l-x['high'][name]['logloss'])<1e-12 and abs(b-x['high'][name]['brier'])<1e-12
for shift in [0,.01]:
 cost=sum((p:=min(.99,r['ask']+shift))+math.ceil(100*.07*p*(1-p)-1e-12)/100 for r in sample)
 assert abs(cost-x['high']['paper_'+str(shift)]['cost'])<1e-8
baseline=json.loads((root/'research/codex_buckwild_2026-11-17/round_1230/results.json').read_text())
for k in ('raw','ask','incumbent'):
 for m in ('brier','logloss'):
  assert abs(x['high'][k][m]-baseline['high'][k][m])<1e-12
for k in ('70_80','80_90'):
 assert x['bands'][k]['n']==baseline['bands'][k]['n'] and x['bands'][k]['wins']==baseline['bands'][k]['wins']
out={'high_n':len(sample),'wins':sum(r['y'] for r in sample),'max_weight_error':maxerr,'engine_sha256':hashlib.sha256((root/'engine/alt_ladder.py').read_bytes()).hexdigest(),'params_sha256':hashlib.sha256(PARAMS.read_bytes()).hexdigest(),'checked':['independent bisection fit per sport and excluded market','counts','high-band brier and log loss','both paper costs'],'limitations':'No authentication of quotes, event identity, grade availability, fees or fills.'}
(Path(__file__).parent/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
