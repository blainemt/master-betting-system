#!/usr/bin/env python3
"""Independent reconstruction of selected training rows, folds and metrics."""
import collections, hashlib, itertools, json, math, re
from pathlib import Path
import numpy as np
from scipy.optimize import minimize, minimize_scalar
H=Path(__file__).resolve().parent
R=H.parent
stored=json.loads((H/'training_results.json').read_text())
rows=json.loads((R/'round_104/results.json').read_text())['rows']
seen={}
for x in rows:
 if (x.get('sport'),x.get('market'),x.get('side'))!=('nhl','KXNHLPTS','no'):continue
 if not all(isinstance(x.get(k),str) and x[k] for k in ('date','ticker','game')):continue
 a=x.get('ask');y=x.get('hit')
 if type(a) not in (int,float) or not math.isfinite(a) or not 0<a<1 or type(y) is not int or y not in (0,1):continue
 if not re.search(r'-([A-Z0-9]+)-(\d+)$',x['ticker']):continue
 k=(x['date'],x['ticker'],x['side'])
 if k in seen and seen[k]!=x:raise ValueError('duplicate')
 seen[k]=x
groups=collections.defaultdict(list)
for x in seen.values():groups[(x['date'],x['game'])].append(x)
pairgroups=[]
for k,rs in sorted(groups.items()):
 pairs=[]
 for a,b in itertools.combinations(sorted(rs,key=lambda x:x['ticker']),2):
  ta=re.search(r'-([A-Z0-9]+)-(\d+)$',a['ticker'])[1];tb=re.search(r'-([A-Z0-9]+)-(\d+)$',b['ticker'])[1]
  if ta!=tb:pairs.append((a['ask'],b['ask'],a['hit']*b['hit']))
 if pairs:pairgroups.append((k,pairs))
def probability(a,b,beta):
 z=min(2,abs(math.log(a/(1-a))-math.log(b/(1-b))));t=max(-2,min(2,beta[0]+beta[1]*z));o=math.exp(t)
 lo=max(0.,a+b-1);hi=min(a,b)
 for _ in range(70):
  x=(lo+hi)/2
  if x*(1-a-b+x)-o*(a-x)*(b-x)>0:hi=x
  else:lo=x
 return (lo+hi)/2
def ll(p,y):return -math.log(p if y else 1-p)
def objective(gs,b):return sum(sum(ll(probability(a,c,b),y) for a,c,y in ps)/len(ps) for _,ps in gs)/len(gs)+b[0]**2/200+b[1]**2/20
def fit(gs,extended):
 if extended:
  r=minimize(lambda x:objective(gs,x),(0.,0.),method='L-BFGS-B',bounds=[(-2.,2.),(-2.,2.)],options={'ftol':1e-12,'maxiter':1000})
  if not r.success:raise ValueError(r.message)
  return r.x
 r=minimize_scalar(lambda x:objective(gs,[x,0.]),bounds=(-2,2),method='bounded',options={'xatol':1e-10})
 if not r.success:raise ValueError(r.message)
 return [r.x,0.]
base=fit(pairgroups,False);alt=fit(pairgroups,True);d=[];b=[]
for key,pairs in pairgroups:
 train=[x for x in pairgroups if x[0]!=key];p0=fit(train,False);p1=fit(train,True)
 d.append(sum(ll(probability(a,c,p0),y)-ll(probability(a,c,p1),y) for a,c,y in pairs)/len(pairs))
 b.append(sum((probability(a,c,p0)-y)**2-(probability(a,c,p1)-y)**2 for a,c,y in pairs)/len(pairs))
rng=np.random.default_rng(202);ix=rng.integers(0,len(d),size=(10000,len(d)));ci=np.quantile(np.asarray(d)[ix].mean(axis=1),[.05,.95])
t=stored['training']; assert len(seen)==stored['leg_count'] and len(pairgroups)==t['games'] and sum(len(p) for _,p in pairgroups)==t['pairs']
assert abs(np.mean(d)-t['logloss_baseline_minus_challenger'])<2e-7
assert abs(np.mean(b)-t['brier_baseline_minus_challenger'])<2e-7
assert np.allclose(ci,t['bootstrap_90_logloss'],atol=2e-7,rtol=0)
assert np.allclose(base,t['baseline_coefficients'],atol=2e-5,rtol=0)
assert np.allclose(alt,t['challenger_coefficients'],atol=2e-5,rtol=0)
out={'verified':True,'utc':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),'legs':len(seen),'games':len(pairgroups),'pairs':sum(len(p) for _,p in pairgroups),'mean_ll_difference':float(np.mean(d)),'ci90':ci.tolist(),'scope':'independent reconstruction of training fit and scores; does not authenticate source chronology, source settlement or future predictions'}
with (H/'verification.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out))
