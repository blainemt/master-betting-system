#!/usr/bin/env python3
"""Fixed R132 developmental replay. Reads only R131's 2022–26 feature extract."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'; os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
P=Path(__file__).resolve().parent; ROOT=P.parents[4]
protocol=P/'PREREG.md'; rel=protocol.relative_to(ROOT)
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(rel)],cwd=ROOT,text=True).strip()
assert commit and subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=ROOT)==protocol.read_bytes()
source=P.parent/'round_131/features.csv.gz'; digest=hashlib.sha256(source.read_bytes()).hexdigest()
d=pd.read_csv(source,dtype={'gid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']; assert set(d.season)==set(seasons)
train=d.season.isin(seasons[:2]).to_numpy(); valid=d.season.isin(seasons[2:]).to_numpy()
fields=['prior_pts','prior_minutes','days','home','margin','concentration','volatility']
raw=d[fields].to_numpy(float); assert np.isfinite(raw).all()
mu=raw[train].mean(axis=0); sd=raw[train].std(axis=0); assert (sd>0).all()
z=(raw-mu)/sd; X=np.column_stack([np.ones(len(d)),z])
def fit(x,y):
 penalty=np.r_[0.,np.full(x.shape[1]-1,.01)]
 def fun(b):
  t=x@b
  return np.logaddexp(0,t).mean()-np.mean(y*t)+.5*np.dot(penalty*b,b), x.T@(expit(t)-y)/len(y)+penalty*b
 res=minimize(fun,np.zeros(x.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 grad=np.max(np.abs(fun(res.x)[1])); assert grad<1e-6
 return res.x,float(grad)
def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def cluster(values,groups,seed):
 _,inv=np.unique(groups,return_inverse=True); sums=np.bincount(inv,weights=values); counts=np.bincount(inv)
 rng=np.random.default_rng(seed); draws=[]; exceed=0
 for _ in range(40):
  ix=rng.integers(0,len(sums),size=(250,len(sums)))
  draws.extend((sums[ix].sum(axis=1)/counts[ix].sum(axis=1)).tolist())
  signs=rng.choice(np.array([-1,1]),size=(250,len(sums)))
  exceed+=np.count_nonzero(np.abs(signs@sums)>=abs(sums.sum())-1e-14)
 return [float(v) for v in np.quantile(draws,[.025,.975])],float((exceed+1)/10001)
def metrics(mask,y,p,q):
 return dict(n=int(mask.sum()),games=int(d.loc[mask,'gid'].nunique()),dates=int(d.loc[mask,'date'].nunique()),observed=float(y[mask].mean()),baseline_mean=float(p[mask].mean()),challenger_mean=float(q[mask].mean()),baseline_ll=float(ll(y[mask],p[mask]).mean()),challenger_ll=float(ll(y[mask],q[mask]).mean()),baseline_brier=float(np.mean((y[mask]-p[mask])**2)),challenger_brier=float(np.mean((y[mask]-q[mask])**2)),gain=float(np.mean(ll(y[mask],p[mask])-ll(y[mask],q[mask]))))
masks={'2024-25':d.season.eq('2024-25').to_numpy(),'2025-26':d.season.eq('2025-26').to_numpy(),'pooled':valid,'nov2025':d.date.between('2025-11-01','2025-11-30').to_numpy()}
out={'prereg_commit':commit,'source':str(source.relative_to(ROOT)),'source_sha256':digest,'training_n':int(train.sum()),'tests':{}}
keys=[]; pvalues=[]
for ti,threshold in enumerate([10,20]):
 y=(d.pts.to_numpy()>=threshold).astype(int)
 beta,bg=fit(X[train],y[train]); p=np.clip(expit(X@beta),.001,.999)
 for fi,name in enumerate(['prior_minutes','days','margin']):
  interaction=z[:,fields.index('volatility')]*z[:,fields.index(name)]
  coef=np.linalg.lstsq(X[train],interaction[train],rcond=None)[0]
  resid=interaction-X@coef; rm=resid[train].mean(); rs=resid[train].std(); assert rs>1e-12
  R=np.column_stack([X,(resid-rm)/rs]); b,cg=fit(R[train],y[train]); q=np.clip(expit(R@b),.001,.999)
  key=f'{threshold}_{name}';keys.append(key);diff=ll(y,p)-ll(y,q)
  v={k:metrics(m,y,p,q) for k,m in masks.items()}
  seed=132000+1000*ti+100*fi
  gci,gp=cluster(diff[valid],d.loc[valid,'gid'].to_numpy(),seed);dci,dp=cluster(diff[valid],d.loc[valid,'date'].to_numpy(),seed+1)
  eligible=all(v[s]['games']>=200 and resid[masks[s]].std()>1e-12 for s in seasons[2:])
  pv=max(gp,dp) if eligible else 1.;pvalues.append(pv)
  v['pooled'].update(game_ci=gci,date_ci=dci,game_p=gp,date_p=dp,p=pv,eligible=bool(eligible));v['fit_gradient_max']=[bg,cg];out['tests'][key]=v
pvals=np.array(pvalues+[1.]*6);order=np.argsort(pvals);n=len(pvals)
def adjust(mult):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((pvals[order]*n*mult/np.arange(1,n+1))[::-1])[::-1]);return q.tolist()
out['multiplicity']={'actual_predictive_tests':6,'actual_economic_tests':0,'slots':12,'keys':keys,'p':pvals.tolist(),'BH':adjust(1),'BY':adjust(sum(1/i for i in range(1,n+1)))}
for i,key in enumerate(keys):
 v=out['tests'][key]; pooled=v['pooled'];pooled['BH']=out['multiplicity']['BH'][i];pooled['BY']=out['multiplicity']['BY'][i]
 v['development_pass']=bool(v['2024-25']['gain']>0 and v['2025-26']['gain']>0 and pooled['game_ci'][0]>0 and pooled['date_ci'][0]>0 and pooled['BY']<.05 and pooled['eligible'])
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
