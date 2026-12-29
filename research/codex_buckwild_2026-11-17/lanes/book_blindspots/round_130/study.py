#!/usr/bin/env python3
import os
for x in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']: os.environ[x]='1'
from pathlib import Path
import hashlib,json,subprocess
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.optimize import minimize
D=Path(__file__).resolve().parent
pr='research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_130/PREREG.md'
assert subprocess.check_output(['git','show','984e7d0be:'+pr])==(D/'PREREG.md').read_bytes()
src=D.parent/'round_126/features.csv.gz'
f=pd.read_csv(src,dtype={'gid':str,'pid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']
assert set(f.season.unique())<=set(seasons) and not f.duplicated(['gid','pid']).any()
assert not f[['season','date','gid','pid']].isna().any().any()
cols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance']
raw=f[cols].to_numpy(); assert np.isfinite(raw).all()
for c in ['appear','y30','y20']: assert f[c].isin([0,1]).all()
assert ((f.y30<=f.appear)&(f.y20<=f.appear)).all()
train=f.season.isin(seasons[:2]).to_numpy(); app=f.appear.to_numpy().astype(bool)
assert train.sum() and (train&app).sum()
mu=raw[train].mean(axis=0);sd=raw[train].std(axis=0);keep=sd>1e-12
X=np.column_stack([np.ones(len(f)),(raw[:,keep]-mu[keep])/sd[keep]])
def fit(A,y):
 def obj(b):
  z=A@b;g=A.T@(expit(z)-y)/len(y);g[1:]+=.0002*b[1:]
  return np.mean(np.logaddexp(0,z)-y*z)+.0001*(b[1:]@b[1:]),g
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.max(np.abs(obj(r.x)[1]))<1e-6
 return r.x
def aggregate(v,dates):
 _,ix=np.unique(dates,return_inverse=True)
 return np.bincount(ix,weights=v),np.bincount(ix)
def interval(v,dates,seed):
 s,n=aggregate(v,dates);rng=np.random.default_rng(seed);vals=[]
 for _ in range(40):
  ix=rng.integers(0,len(s),size=(250,len(s)));vals.extend(s[ix].sum(axis=1)/n[ix].sum(axis=1))
 return list(map(float,np.quantile(vals,[.025,.975])))
def signflip(v,dates,seed):
 s,_=aggregate(v,dates);rng=np.random.default_rng(seed);n=0
 for _ in range(80):n+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
 return (n+1)/20001
def adjust(ps,by):
 m=len(ps);ix=np.argsort(ps);out=np.ones(m);q=1.;h=sum(1/i for i in range(1,m+1)) if by else 1.
 for j in range(m-1,-1,-1):
  i=ix[j];q=min(q,ps[i]*m*h/(j+1));out[i]=q
 return out.tolist()
ba=fit(X[train],app[train].astype(int)); pa=expit(X@ba)
out={'prereg_commit':'984e7d0be','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'training_rows':int(train.sum()),'training_appearances':int((train&app).sum()),'features':list(np.array(cols)[keep]),'appearance_coefficients':ba.tolist(),'coefficients':{},'comparisons':[]};ps=[]
for target in ['y30','y20']:
 y=f[target].to_numpy();bd=fit(X[train],y[train]);bc=fit(X[train&app],y[train&app]);pc=expit(X@bc)
 out['coefficients'][target]={'direct':bd.tolist(),'conditional':bc.tolist()}
 direct=np.clip(expit(X@bd),.001,.999);product=np.clip(pa*pc,.001,.999);conditional=np.clip(pc,.001,.999)
 def ll(p):return -(y*np.log(p)+(1-y)*np.log1p(-p))
 for label,base in [('direct',direct),('product',product)]:
  i=len(ps);delta=ll(base)-ll(conditional);res={'target':target,'baseline':label,'periods':{}}
  for j,(name,mask) in enumerate([(s,(f.season.eq(s).to_numpy()&app)) for s in seasons[2:]]+[('pooled',f.season.isin(seasons[2:]).to_numpy()&app)]):
   g=f[mask];assert len(g)>0
   obs=float(y[mask].mean()); bm=float(base[mask].mean());cm=float(conditional[mask].mean())
   res['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),'observed':obs,'baseline_mean':bm,'conditional_mean':cm,'baseline_calibration_error':bm-obs,'conditional_calibration_error':cm-obs,'baseline_ll':float(ll(base)[mask].mean()),'conditional_ll':float(ll(conditional)[mask].mean()),'baseline_brier':float(np.mean((y[mask]-base[mask])**2)),'conditional_brier':float(np.mean((y[mask]-conditional[mask])**2)),'gain':float(delta[mask].mean()),'date_ci95':interval(delta[mask],g.date.to_numpy(),130100+10*i+j)}
  mask=f.season.isin(seasons[2:]).to_numpy()&app
  ps.append(signflip(delta[mask],f.date.to_numpy()[mask],130500+i));res['p_two_sided']=ps[-1];out['comparisons'].append(res)
ps += [1.]*5
out['multiplicity']={'p':ps,'bh':adjust(ps,False),'by':adjust(ps,True),'prior_scored_lower_bound':433533,'current_comparisons':4,'cumulative_lower_bound':433537,'count_only_bonferroni':[min(1,p*433537) for p in ps[:4]]}
for i,res in enumerate(out['comparisons']):
 d=res['periods'];adequate=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:]);c=d['pooled']['date_ci95'];q=out['multiplicity']['by'][i]
 pos=adequate and all(d[s]['gain']>0 for s in seasons[2:]) and c[0]>0 and q<.1
 neg=adequate and all(d[s]['gain']<0 for s in seasons[2:]) and c[1]<0 and q<.1
 res['verdict']='LEAD conditional' if pos else 'LEAD unconditional' if neg else 'NULL' if adequate else 'UNTESTABLE'
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
