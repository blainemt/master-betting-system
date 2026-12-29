#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import hashlib,json,subprocess
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.optimize import minimize
D=Path(__file__).resolve().parent
p='research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_128/PREREG.md'
assert subprocess.check_output(['git','show','cbdaf7edb:'+p])==(D/'PREREG.md').read_bytes()
src=D.parent/'round_126/features.csv.gz'
f=pd.read_csv(src,dtype={'gid':str,'pid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']
assert set(f.season.unique())<=set(seasons)
assert not f.duplicated(['gid','pid']).any()
assert not f[['season','date','gid','pid']].isna().any().any()
cols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance']
assert np.isfinite(f[cols].to_numpy()).all()
for c in ['appear','y30','y20']:
 assert f[c].isin([0,1]).all()
assert ((f.y30<=f.appear)&(f.y20<=f.appear)).all()
train=f.season.isin(seasons[:2]).to_numpy(); app=f.appear.to_numpy();assert train.sum() and (train & (app==1)).sum()
raw=f[cols].to_numpy();mu=raw[train].mean(axis=0);sd=raw[train].std(axis=0);keep=sd>1e-12
X=np.column_stack([np.ones(len(f)),(raw[:,keep]-mu[keep])/sd[keep]])
def fit(A,y):
 def obj(b):
  z=A@b;g=A.T@(expit(z)-y)/len(y);g[1:]+=.0002*b[1:]
  return np.mean(np.logaddexp(0,z)-y*z)+.0001*(b[1:]@b[1:]),g
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.max(np.abs(obj(r.x)[1]))<1e-6
 return r.x
ba=fit(X[train],app[train]);pa=expit(X@ba)
def interval(v,dates,seed,flip=False):
 _,ix=np.unique(dates,return_inverse=True);s=np.bincount(ix,weights=v);n=np.bincount(ix);rng=np.random.default_rng(seed);vals=[]
 for _ in range(40):
  sample=rng.integers(0,len(s),size=(250,len(s)));vals.extend(s[sample].sum(axis=1)/n[sample].sum(axis=1))
 p=None
 if flip:
  raise AssertionError('use explicit separate sign-flip seed')
 return [float(x) for x in np.quantile(vals,[.025,.975])]
def signflip(v,dates,seed):
 _,ix=np.unique(dates,return_inverse=True);s=np.bincount(ix,weights=v);rng=np.random.default_rng(seed);k=0
 for _ in range(80):k+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
 return (k+1)/20001

def adjust(ps,by):
 m=len(ps);ix=np.argsort(ps);out=np.ones(m);q=1.;h=sum(1/i for i in range(1,m+1)) if by else 1.
 for j in range(m-1,-1,-1):
  i=ix[j];q=min(q,ps[i]*m*h/(j+1));out[i]=q
 return out.tolist()
out={'prereg_commit':'cbdaf7edb','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'training_rows':int(train.sum()),'training_appearances':int((train & (app==1)).sum()),'features':list(np.array(cols)[keep]),'appearance_coefficients':ba.tolist(),'endpoints':{}}
ps=[]
for i,target in enumerate(['y30','y20']):
 y=f[target].to_numpy();b=fit(X[train],y[train]);c=fit(X[train & (app==1)],y[train & (app==1)])
 direct=np.clip(expit(X@b),.001,.999);product=np.clip(pa*expit(X@c),.001,.999)
 def ll(z):return -(y*np.log(z)+(1-y)*np.log1p(-z))
 delta=ll(direct)-ll(product);res={'direct_coefficients':b.tolist(),'conditional_coefficients':c.tolist(),'periods':{}}
 for j,(name,mask) in enumerate([(s,f.season.eq(s).to_numpy()) for s in seasons[2:]]+[('pooled',f.season.isin(seasons[2:]).to_numpy())]):
  g=f[mask];assert len(g)>0
  res['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),'appear_rate':float(app[mask].mean()),'observed':float(y[mask].mean()),'direct_mean':float(direct[mask].mean()),'product_mean':float(product[mask].mean()),'direct_ll':float(ll(direct)[mask].mean()),'product_ll':float(ll(product)[mask].mean()),'direct_brier':float(np.mean((y[mask]-direct[mask])**2)),'product_brier':float(np.mean((y[mask]-product[mask])**2)),'gain':float(delta[mask].mean()),'date_ci95':interval(delta[mask],g.date.to_numpy(),128100+10*i+j)}
 pool=f.season.isin(seasons[2:]).to_numpy();pval=signflip(delta[pool],f.date.to_numpy()[pool],128500+i);res['p_two_sided']=pval;ps.append(pval);out['endpoints'][target]=res
ps += [1.]*5
out['multiplicity']={'p':ps,'bh':adjust(ps,False),'by':adjust(ps,True),'prior_scored_lower_bound':433527,'current_comparisons':2,'cumulative_lower_bound':433529,'count_only_bonferroni':[min(1,p*433529) for p in ps[:2]]}
for i,target in enumerate(['y30','y20']):
 d=out['endpoints'][target]['periods'];adequate=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:]);lead=adequate and all(d[s]['gain']>0 for s in seasons[2:]) and d['pooled']['date_ci95'][0]>0 and out['multiplicity']['by'][i]<.1
 out['endpoints'][target]['verdict']='LEAD' if lead else 'NULL' if adequate else 'UNTESTABLE'
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
