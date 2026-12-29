#!/usr/bin/env python3
"""Exposed chronological score of the previously published R199 legs only."""
import hashlib, json, math
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

here=Path(__file__).resolve().parent
source=here.parent.parent/'model_continuous/round_199/rows.jsonl'
rows=[json.loads(line) for line in source.read_text().splitlines() if line]
assert len(rows)==94 and all(r['game_date']<'2026-11-29' for r in rows)
assert len({(r['ticket_date_pt'],r['ticker'],r['side']) for r in rows})==len(rows)
for r in rows:
 assert 0<=r['p']<=1 and 0<r['ask']<1 and r['hit'] in (0,1)
 assert len(r['prior_games'])==3 and 0<=r['prior_short']<=1
 r['x_prior']=float(r['prior_short']);r['x_current']=float(r['current_short']);r['x_interaction']=(float(r['share'])-.2)*float(r['prior_short'])
train=[r for r in rows if r['game_date']<='2026-11-22']
test=[r for r in rows if '2026-11-25'<=r['game_date']<='2026-11-27']
assert train and test and all(r['game_date']<min(z['game_date'] for z in test) for r in train)
assert len({r['hit'] for r in train})==2

def fit(name):
 x=np.ones((len(train),1)) if name=='intercept' else np.array([[1.,r[name]] for r in train])
 if name!='intercept' and np.ptp(x[:,1])<1e-12:return None
 p=np.clip([r['p'] for r in train],.001,.999);y=np.array([r['hit'] for r in train]);offset=logit(p)
 def objective(b):
  z=offset+x@b
  return float(np.logaddexp(0,z).sum()-np.dot(y,z)+5*np.dot(b,b)),x.T@(expit(z)-y)+10*b
 v=minimize(objective,np.zeros(x.shape[1]),jac=True,method='BFGS',options={'gtol':1e-9,'maxiter':2000})
 assert np.max(np.abs(objective(v.x)[1]))<1e-6, str(v)
 return v.x
fits={k:fit(k) for k in ['intercept','x_prior','x_current','x_interaction']}
for r in test:
 p=np.clip(r['p'],.001,.999)
 for k,b in fits.items():
  if b is not None:r[k]=float(expit(logit(p)+b[0]+(b[1]*r[k] if k!='intercept' else 0)))

def loss(p,y):
 p=np.clip(p,.001,.999)
 return (p-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)

def ci(vals,cluster):
 ids,inv=np.unique(cluster,return_inverse=True)
 if len(ids)<2:return None
 sums=np.bincount(inv,weights=vals);ns=np.bincount(inv)
 rng=np.random.default_rng(1209);ix=rng.integers(0,len(ids),size=(5000,len(ids)))
 b=sums[ix].sum(axis=1)/ns[ix].sum(axis=1)
 return np.quantile(b,[.025,.975]).tolist()

def score(a,intervals=False):
 if not a:return {'n':0}
 y=np.array([r['hit'] for r in a]);ask=np.array([r['ask'] for r in a]);out={'n':len(a),'games':len({r['event'] for r in a}),'dates':len({r['game_date'] for r in a}),'wins':int(y.sum()),'hit':float(y.mean()),'predictions':{}}
 models={'raw':'p','ask':'ask',**{k:k for k,b in fits.items() if b is not None}}
 for label,key in models.items():
  p=np.array([r[key] for r in a]);b,l=loss(p,y);out['predictions'][label]={'mean':float(p.mean()),'hit_minus_p':float((y-p).mean()),'brier':float(b.mean()),'logloss':float(l.mean())}
  if intervals and label not in ('raw','ask'):
   out['predictions'][label]['paired_differences']={}
   for base,bkey in [('raw','p'),('ask','ask'),('intercept','intercept')]:
    if base==label or (base=='intercept' and fits['intercept'] is None):continue
    bb,ll=loss(np.array([r[bkey] for r in a]),y);delta=l-ll;db=b-bb
    out['predictions'][label]['paired_differences'][base]={'brier':float(db.mean()),'logloss':float(delta.mean()),'logloss_game_ci95':ci(delta,[r['event'] for r in a]),'logloss_date_ci95':ci(delta,[r['game_date'] for r in a])}
 fee=np.ceil(100*.07*ask*(1-ask)-1e-12)/100;cost=ask+fee
 out['paper']={'net':float((y-cost).sum()),'cost':float(cost.sum()),'roi':float((y-cost).sum()/cost.sum())}
 eligible=ask+.01<1
 if eligible.any():
  q=ask[eligible]+.01; f=np.ceil(100*.07*q*(1-q)-1e-12)/100; c=q+f
  out['paper']['plus_1c']={'n':int(eligible.sum()),'net':float((y[eligible]-c).sum()),'cost':float(c.sum()),'roi':float((y[eligible]-c).sum()/c.sum())}
 return out
out={'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'prereg_sha256':hashlib.sha256((here/'PREREG.md').read_bytes()).hexdigest(),'train':{'n':len(train),'games':len({r['event'] for r in train}),'dates':sorted({r['game_date'] for r in train}),'wins':sum(r['hit'] for r in train),'feature_values':{k:sorted({r[k] for r in train}) for k in ['x_prior','x_current','x_interaction']}},'coefficients':{k:(None if b is None else b.tolist()) for k,b in fits.items()},'test':score(test,True),'buckets':{},'markets':{}}
for label,lo,hi in [('70_to_80',.7,.8),('80_to_90',.8,.9),('70_to_90',.7,.9),('above_90',.9,1.00001)]:out['buckets'][label]=score([r for r in test if lo<=r['p']<hi])
for prefix in ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC'):
 out['markets'][prefix]=score([r for r in test if r['ticker'].split('-')[0]==prefix])
(here/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))
