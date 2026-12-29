"""Paired event bootstrap, exact-cohort reliability, and fail-closed promotion gates."""
import numpy as np
import pandas as pd

def losses(y,p):
 p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
 return (p-y)**2,-(y*np.log(p)+(1-y)*np.log1p(-p))

def reliability(y,p):
 y=np.asarray(y);p=np.asarray(p);bins=[];ece=0.
 for i in range(10):
  mask=(p>=i/10)&((p<(i+1)/10) if i<9 else p<=1);n=int(mask.sum());pred=float(p[mask].mean()) if n else None;hit=float(y[mask].mean()) if n else None
  bins.append(dict(decile=i,n=n,predicted=pred,observed=hit))
  if n:ece+=n*abs(pred-hit)/len(y)
 return dict(ece=ece,deciles=bins)

def cluster_ci(values,games,draws=5000,seed=10302027):
 values=np.asarray(values,float)
 if values.ndim==1:values=values[:,None]
 ids,codes=np.unique(np.asarray(games),return_inverse=True)
 if len(ids)<2:return [None]*values.shape[1]
 sums=np.zeros((len(ids),values.shape[1]+1));np.add.at(sums,codes,np.c_[values,np.ones(len(values))]);rng=np.random.default_rng(seed);samples=[]
 for start in range(0,draws,100):
  drawsums=sums[rng.integers(len(ids),size=(min(100,draws-start),len(ids)))].sum(axis=1);samples.append(drawsums[:,:-1]/drawsums[:,-1:])
 return np.quantile(np.concatenate(samples),[.025,.975],axis=0).T.tolist()

def evaluate(frame,before='incumbent',after='full',affected=True,*,seed=10302027):
 d=frame[np.isfinite(frame[before])&np.isfinite(frame[after])].copy()
 if affected:d=d[(d[before]-d[after]).abs()>1e-12]
 if not len(d):return dict(n=0,games=0,dates=0,brier_gain=None,ll_gain=None,brier_ci=None,ll_ci=None,before=None,after=None,loss_gate=False)
 y=d.truth.to_numpy();b=d[before].to_numpy();a=d[after].to_numpy();bb,bl=losses(y,b);ab,al=losses(y,a);gb=bb-ab;gl=bl-al;ci=cluster_ci(np.c_[gb,gl],d.game_id.to_numpy(),seed=seed)
 def absolute(p,brier,ll):return dict(brier=float(brier.mean()),logloss=float(ll.mean()),More=reliability(y,p),Less=reliability(1-y,1-p))
 gate=bool(ci[0] is not None and ci[1] is not None and ci[0][0]>0 and ci[1][0]>0)
 return dict(n=len(d),games=int(d.game_id.nunique()),dates=int(d.date.nunique()),start=d.date.min(),end=d.date.max(),brier_gain=float(gb.mean()),ll_gain=float(gl.mean()),brier_ci=ci[0],ll_ci=ci[1],before=absolute(b,bb,bl),after=absolute(a,ab,al),loss_gate=gate)

def promotion_allowed(pooled,fresh,certified):
 return bool(certified and pooled.get('loss_gate') and pooled.get('n',0)>fresh.get('n',0)>0 and fresh['brier_gain']>=0 and fresh['ll_gain']>=0)
