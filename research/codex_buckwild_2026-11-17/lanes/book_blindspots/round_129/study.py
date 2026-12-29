#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'; os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import hashlib,json,subprocess
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.optimize import minimize
D=Path(__file__).resolve().parent
pr='research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_129/PREREG.md'
assert subprocess.check_output(['git','show','221e03aca:'+pr])==(D/'PREREG.md').read_bytes()
src=D.parent/'round_126/features.csv.gz'; f=pd.read_csv(src,dtype={'gid':str,'pid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']; assert set(f.season.unique())<=set(seasons)
assert not f.duplicated(['gid','pid']).any() and not f[['season','date','gid','pid']].isna().any().any()
cols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance']; raw=f[cols].to_numpy(); assert np.isfinite(raw).all()
for c in ['appear','y30','y20']: assert f[c].isin([0,1]).all()
assert ((f.y30<=f.appear)&(f.y20<=f.appear)).all()
train=f.season.isin(seasons[:2]).to_numpy(); app=f.appear.to_numpy(); assert train.sum() and (train&(app==1)).sum()
mu=raw[train].mean(axis=0); sd=raw[train].std(axis=0); keep=sd>1e-12
X=np.column_stack([np.ones(len(f)),(raw[:,keep]-mu[keep])/sd[keep]])
def fit(A,y,lam):
 def obj(b):
  z=A@b; g=A.T@(expit(z)-y)/len(y); g[1:]+=2*lam*b[1:]
  return np.mean(np.logaddexp(0,z)-y*z)+lam*(b[1:]@b[1:]),g
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000}); assert np.max(np.abs(obj(r.x)[1]))<1e-6
 return r.x
def aggregates(v,dates):
 _,ix=np.unique(dates,return_inverse=True); return np.bincount(ix,weights=v),np.bincount(ix)
def interval(v,dates,seed):
 s,n=aggregates(v,dates); rng=np.random.default_rng(seed); vals=[]
 for _ in range(40):
  ix=rng.integers(0,len(s),size=(250,len(s))); vals.extend(s[ix].sum(axis=1)/n[ix].sum(axis=1))
 return list(map(float,np.quantile(vals,[.025,.975])))
def signflip(v,dates,seed):
 s,_=aggregates(v,dates); rng=np.random.default_rng(seed); count=0
 for _ in range(80): count+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
 return (count+1)/20001
def adjust(ps,by):
 m=len(ps); idx=np.argsort(ps); out=np.ones(m); q=1.; h=sum(1/i for i in range(1,m+1)) if by else 1.
 for j in range(m-1,-1,-1):
  i=idx[j]; q=min(q,ps[i]*m*h/(j+1)); out[i]=q
 return out.tolist()
out={'prereg_commit':'221e03aca','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'training_rows':int(train.sum()),'training_appearances':int((train&(app==1)).sum()),'features':list(np.array(cols)[keep]),'comparisons':[]}; ps=[]
for target in ['y30','y20']:
 for lam in [.00001,.001]:
  i=len(ps); y=f[target].to_numpy(); ba=fit(X[train],app[train],lam); bd=fit(X[train],y[train],lam); bc=fit(X[train&(app==1)],y[train&(app==1)],lam)
  direct=np.clip(expit(X@bd),.001,.999); product=np.clip(expit(X@ba)*expit(X@bc),.001,.999)
  def ll(p): return -(y*np.log(p)+(1-y)*np.log1p(-p))
  delta=ll(direct)-ll(product); res={'target':target,'lambda':lam,'coefficients':{'appearance':ba.tolist(),'direct':bd.tolist(),'conditional':bc.tolist()},'periods':{}}
  periods=[(s,f.season.eq(s).to_numpy()) for s in seasons[2:]]+[('pooled',f.season.isin(seasons[2:]).to_numpy())]
  for j,(name,mask) in enumerate(periods):
   g=f[mask]; assert len(g)>0
   res['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),'observed':float(y[mask].mean()),'direct_mean':float(direct[mask].mean()),'product_mean':float(product[mask].mean()),'direct_ll':float(ll(direct)[mask].mean()),'product_ll':float(ll(product)[mask].mean()),'direct_brier':float(np.mean((y[mask]-direct[mask])**2)),'product_brier':float(np.mean((y[mask]-product[mask])**2)),'gain':float(delta[mask].mean()),'date_ci95':interval(delta[mask],g.date.to_numpy(),129100+10*i+j)}
  mask=periods[-1][1]; ps.append(signflip(delta[mask],f.date.to_numpy()[mask],129500+i)); res['p_two_sided']=ps[-1]; out['comparisons'].append(res)
ps += [1.]*5
out['multiplicity']={'p':ps,'bh':adjust(ps,False),'by':adjust(ps,True),'prior_scored_lower_bound':433529,'current_comparisons':4,'cumulative_lower_bound':433533,'count_only_bonferroni':[min(1,p*433533) for p in ps[:4]]}
for i,res in enumerate(out['comparisons']):
 d=res['periods']; adequate=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:]); lead=adequate and all(d[s]['gain']>0 for s in seasons[2:]) and d['pooled']['date_ci95'][0]>0 and out['multiplicity']['by'][i]<.1
 res['verdict']='LEAD' if lead else 'NULL' if adequate else 'UNTESTABLE'
out['points_penalty_robust']=all(r['verdict']=='LEAD' and r['periods']['pooled']['product_brier']<r['periods']['pooled']['direct_brier'] for r in out['comparisons'] if r['target']=='y20')
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n'); print(json.dumps(out,indent=2,allow_nan=False))
