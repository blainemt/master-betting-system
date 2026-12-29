#!/usr/bin/env python3
"""Independent row-wise reconstruction of the fitted decision and paper accounting."""
from pathlib import Path
from collections import defaultdict
import gzip,json,math,sys
from scipy.optimize import minimize_scalar
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
here=Path(__file__).resolve().parent
saved=json.loads((here/'results.json').read_text())
params=load_params(); rows=[]
for day in range(6,28):
 date=f'2026-11-{day:02d}'; fs=list((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
 if not fs: continue
 assert len(fs)==1
 with gzip.open(fs[0],'rt') as f: data=json.load(f)
 seen=set()
 for r in data:
  key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
  if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'):continue
  try: p=float(r['model_p']);a=float(r['ask'])
  except (ValueError,KeyError,TypeError):continue
  if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):continue
  parts=r['ticker'].split('-');assert len(parts)>=3
  inc=float(cal_prob(p,a,r['league'],r['market'],params))
  rows.append({'date':date,'event':date+':'+parts[1],'sport':r['league'],'market':r['market'],'p':p,'a':a,'inc':inc,'y':int(r['grade']=='win')})

def ll(y,p):
 p=min(.999,max(.001,p))
 return -(y*math.log(p)+(1-y)*math.log1p(-p))
def fweight(tr):
 if not tr:return 0.
 def obj(w):return sum(ll(r['y'],r['a']+w*(r['inc']-r['a'])) for r in tr)
 if max(abs(r['inc']-r['a']) for r in tr)<1e-12:return 0.
 opt=minimize_scalar(obj,bounds=(0,1),method='bounded',options={'xatol':1e-13})
 return min([0.,1.,opt.x], key=lambda w:(obj(w),w))
weights={};test=[]
for day in range(19,28):
 date=f'2026-11-{day:02d}'; weights[date]={}
 for sport in ('nba','nfl','nhl'):
  tr=[r for r in rows if r['date']<date and r['sport']==sport and r['p']>.9]
  w=fweight(tr); weights[date][sport]=w
  for r in rows:
   if r['date']==date and r['sport']==sport:
    q=dict(r);q['candidate']=r['a']+w*(r['inc']-r['a']) if r['p']>.9 else r['inc'];test.append(q)
assert len([r for r in test if r['p']>.9])==saved['high']['n']==731
maxdiff=max(abs(w-saved['fits'][dt]['sports'][s]['weight']) for dt, ws in weights.items() for s,w in ws.items())
assert maxdiff<1e-6,maxdiff
checks={}
for shift in (0.,.01):
 for kind in ('candidate','inc'):
  sel=[]
  for r in test:
   if r['p']<=.9:continue
   price=min(.99,r['a']+shift);fee=math.ceil(100*.07*price*(1-price)-1e-12)/100
   if r[kind]>price+fee:sel.append((r,price,fee))
  got=saved['fee_selection'][str(shift)][kind]['total'];assert len(sel)==got['n']
  if not sel:continue
  n=len(sel);wins=sum(x[0]['y'] for x in sel);cost=sum(p+fee for _,p,fee in sel)
  assert wins==got['wins'] and abs(cost-got['cost'])<1e-8
  assert len({r['event'] for r,_,_ in sel})==got['events_proxy']
  assert abs(sum(ll(r['y'],r[kind]) for r,_,_ in sel)/n-got['logloss_prediction'])<1e-9
  assert abs(sum(ll(r['y'],r['a']) for r,_,_ in sel)/n-got['logloss_ask'])<1e-9
  assert abs(wins-cost-got['net'])<1e-8
  checks[f'{shift}:{kind}']={'n':n,'wins':wins,'cost':cost,'net':wins-cost}
ref=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_1230/results.json').read_text())
assert ref['high']['n']==saved['high']['n'] and ref['high']['wins']==saved['high']['wins']
for k in ('candidate','raw','incumbent','ask'):
 assert abs(ref['high'][k]['logloss']-saved['high'][k]['logloss'])<1e-10
out={'max_weight_difference':maxdiff,'selection_checks':checks,'baseline_n':731,'baseline_wins':saved['high']['wins'],'limitations':'No independent authentication of game identity, grade, timing, fees or fills.'}
(here/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
