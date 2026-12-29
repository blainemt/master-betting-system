#!/usr/bin/env python3
"""R129 matched-penalty retrospective control: never reads current-season or sealed data."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

P=Path(__file__).resolve().parent
ROOT=P.parents[4]
protocol=P/'PREREG.md'
relative=protocol.relative_to(ROOT)
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(relative)],cwd=ROOT,text=True).strip()
assert commit and subprocess.check_output(['git','show',f'{commit}:{relative}'],cwd=ROOT)==protocol.read_bytes()
source=P.parent/'round_127/features.csv.gz'
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
d=pd.read_csv(source, dtype={'gid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']
assert source_hash=='9242f3f8df5ec9c570ab867574f4afe015a1ec26e515350c5530c7c91806c03b'
assert set(d.season)==set(seasons)
train=d.season.isin(seasons[:2]).to_numpy()
valid=d.season.isin(seasons[2:]).to_numpy()
fields=['prior_pts','prior_minutes','days','home','margin','concentration']
raw=d[fields].to_numpy(float)
mu=raw[train].mean(axis=0)
sd=raw[train].std(axis=0)
assert np.all(sd>0) and np.isfinite(raw).all()
A=np.column_stack([np.ones(len(d)),(raw-mu)/sd])

def fit(X,y,alpha):
 penalty=np.r_[0.,np.full(X.shape[1]-1,alpha)]
 def fn(b):
  z=X@b
  return (np.mean(np.logaddexp(0,z)-y*z)+.5*np.dot(penalty*b,b), X.T@(expit(z)-y)/len(y)+penalty*b)
 r=minimize(fn,np.zeros(X.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.max(np.abs(fn(r.x)[1]))<1e-6
 return r.x

def loss(y,p): return -y*np.log(p)-(1-y)*np.log1p(-p)
def cluster(values,groups,seed):
 _,inverse=np.unique(groups,return_inverse=True)
 sums=np.bincount(inverse,weights=values); counts=np.bincount(inverse)
 rng=np.random.default_rng(seed); draws=[]; exceed=0
 for i in range(40):
  ix=rng.integers(0,len(sums),size=(250,len(sums)))
  draws.extend((sums[ix].sum(axis=1)/counts[ix].sum(axis=1)).tolist())
  signs=rng.choice(np.array([-1,1]),size=(250,len(sums)))
  exceed+=int(np.count_nonzero(np.abs(signs@sums)>=abs(sums.sum())-1e-14))
 return [float(x) for x in np.quantile(draws,[.025,.975])],(exceed+1)/10001

def metrics(y,p,q,mask,x):
 return {'n':int(mask.sum()),'games':int(d.loc[mask,'gid'].nunique()),'dates':int(d.loc[mask,'date'].nunique()),'positive_games':int(d.loc[mask & (x>0),'gid'].nunique()),'hit':float(y[mask].mean()),'baseline_mean':float(p[mask].mean()),'challenger_mean':float(q[mask].mean()),'baseline_ll':float(loss(y[mask],p[mask]).mean()),'challenger_ll':float(loss(y[mask],q[mask]).mean()),'baseline_brier':float(np.mean((y[mask]-p[mask])**2)),'challenger_brier':float(np.mean((y[mask]-q[mask])**2)),'gain':float(np.mean(loss(y[mask],p[mask])-loss(y[mask],q[mask])))}

out={'prereg_commit':commit,'source':str(source.relative_to(ROOT)),'source_sha256':source_hash,'train_n':int(train.sum()),'tests':{}}
pvalues=[];keys=[]
masks={'2024-25':d.season.eq('2024-25').to_numpy(),'2025-26':d.season.eq('2025-26').to_numpy(),'pooled':valid,'nov2025':d.date.between('2025-11-01','2025-11-30').to_numpy()}
for ti,threshold in enumerate([10,20]):
 y=(d.pts.to_numpy()>=threshold).astype(int)
 p02=np.clip(expit(A@fit(A[train],y[train],.01)),.001,.999)
 p01=np.clip(expit(A@fit(A[train],y[train],.01)),.001,.999)
 for fi,name in enumerate(['volatility','max_win','max_loss']):
  x=d[name].to_numpy(float)
  xmu=x[train].mean();xsd=x[train].std()
  assert xsd>0
  coef=np.linalg.lstsq(A[train],x[train],rcond=None)[0]
  resid=x-A@coef; rmu=resid[train].mean();rsd=resid[train].std()
  assert rsd>1e-12
  R=np.column_stack((A,(resid-rmu)/rsd))
  X=np.column_stack((A,(x-xmu)/xsd))
  pres=np.clip(expit(R@fit(R[train],y[train],.01)),.001,.999)
  praw=np.clip(expit(X@fit(X[train],y[train],.02)),.001,.999)
  for ci,(kind,p,q) in enumerate([('matched_orthogonal',p02,pres)]):
   key=f'{name}_{threshold}_{kind}';keys.append(key)
   diff=loss(y,p)-loss(y,q)
   values={k:metrics(y,p,q,m,x) for k,m in masks.items()}
   seed=129000+ti*1000+fi*100+ci*10
   gci,gp=cluster(diff[valid],d.loc[valid,'gid'].to_numpy(),seed)
   dci,dp=cluster(diff[valid],d.loc[valid,'date'].to_numpy(),seed+1)
   eligible=all(values[s]['games']>=200 and values[s]['positive_games']>=20 for s in seasons[2:])
   pv=max(gp,dp) if eligible else 1.0
   values['pooled'].update(game_ci=gci,date_ci=dci,game_p=gp,date_p=dp,p=pv,eligible=eligible)
   out['tests'][key]=values;pvalues.append(pv)
rawp=np.array(pvalues+[1.]*8);order=np.argsort(rawp);n=len(rawp)
def adjust(mult):
 q=np.empty(n); q[order]=np.minimum(1,np.minimum.accumulate((rawp[order]*n*mult/np.arange(1,n+1))[::-1])[::-1]);return q.tolist()
out['multiplicity']={'slots':n,'keys':keys,'p':rawp.tolist(),'BH':adjust(1),'BY':adjust(sum(1/j for j in range(1,n+1)))}
for i,key in enumerate(keys):
 v=out['tests'][key]; v['pooled']['BH']=out['multiplicity']['BH'][i];v['pooled']['BY']=out['multiplicity']['BY'][i]
 v['development_pass']=bool(v['2024-25']['gain']>0 and v['2025-26']['gain']>0 and v['pooled']['game_ci'][0]>0 and v['pooled']['date_ci'][0]>0 and v['pooled']['BY']<.05 and v['pooled']['eligible'])
(P/'predictive.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
