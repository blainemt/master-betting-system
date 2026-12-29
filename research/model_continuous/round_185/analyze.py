#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
D=Path(__file__).resolve().parent
source=D.parent/'round_184/cohort.json'
raw=source.read_bytes(); src=json.loads(raw)
out={};excluded={}
for group in ('train','test'):
 out[group]=[];excluded[group]=0
 for row in src[group]:
  vals=[float(q[2]) for q in row['prior']]
  if len(vals)<2 or row.get('visitor_attendance') is None:
   excluded[group]+=1;continue
  assert all(q[0]<row['date'] for q in row['prior'])
  r=dict(row);r['host_crowd_sd']=float(np.std(vals,ddof=0));out[group].append(r)
def X(rows,extra):
 x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);s=np.array([r['host_crowd_sd']/10000 for r in rows])
 return np.column_stack([np.ones(len(rows)),x,z,s]+([s*z] if extra else []))
def fit(rows,extra):
 A=X(rows,extra);y=np.array([r['y'] for r in rows]);off=logit([r['mid'] for r in rows])
 def obj(b):
  t=off+A@b;return float(np.logaddexp(0,t).sum()-y@t+0.5*(b@b))
 def grad(b):return A.T@(expit(off+A@b)-y)+b
 opt=minimize(obj,np.zeros(A.shape[1]),jac=grad,method='BFGS',tol=1e-10)
 norm=float(np.linalg.norm(grad(opt.x)))
 if norm>=1e-6:raise RuntimeError('failed gradient '+str(norm))
 return opt.x,norm
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
train,test=out['train'],out['test'];res={'source_sha256':hashlib.sha256(raw).hexdigest(),'exclusions':excluded}
for group,rows in out.items():
 res[group]={'n':len(rows),'games':len({r['game_id'] for r in rows}),'dates':sorted({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows)}
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train):
 bc,gc=fit(train,True);ba,ga=fit(train,False);res['fit']={'candidate':bc.tolist(),'additive':ba.tolist(),'candidate_grad':gc,'additive_grad':ga}
 off=logit([r['mid'] for r in test]);y=np.array([r['y'] for r in test]);ps={'candidate':expit(off+X(test,True)@bc),'additive':expit(off+X(test,False)@ba),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])}
 res['metrics']={};res['candidate_minus']={};scores={}
 for name,p in ps.items():
  scores[name]=losses(p,y);res['metrics'][name]={'mean_p':float(p.mean()),'brier':float(scores[name][0].mean()),'logloss':float(scores[name][1].mean())}
 for r,p,q in zip(test,ps['candidate'],ps['additive']):r['candidate']=float(p);r['additive']=float(q)
 for name in ('additive','mid','ask'):
  db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1];d={'brier':float(db.mean()),'logloss':float(dl.mean())}
  dates=res['test']['dates']
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==date]) for date in dates];rng=np.random.default_rng(185);arr=[]
   for _ in range(10000):
    ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);arr.append([db[ix].mean(),dl[ix].mean()])
   d['brier_ci95']=np.quantile(arr,[.025,.975],axis=0)[:,0].tolist();d['logloss_ci95']=np.quantile(arr,[.025,.975],axis=0)[:,1].tolist()
  res['candidate_minus'][name]=d
 res['test_feature_medians']={k:float(np.median([r[k] for r in test])) for k in ('attendance','visitor_attendance','host_crowd_sd')}
else:res['fit']='insufficient data'
(D/'cohort.json').write_text(json.dumps(out,separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
