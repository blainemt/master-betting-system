#!/usr/bin/env python3
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[var]='1'
from pathlib import Path
import hashlib,json,subprocess
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.optimize import minimize
D=Path(__file__).resolve().parent
pr='research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_131/PREREG.md'
assert subprocess.check_output(['git','show','6fa35052b:'+pr])==(D/'PREREG.md').read_bytes()
src=D.parent/'round_126/features.csv.gz'
f=pd.read_csv(src,dtype={'gid':str,'pid':str})
seasons=['2022-23','2023-24','2024-25','2025-26']
assert set(f.season.unique())<=set(seasons) and not f.duplicated(['gid','pid']).any()
assert not f[['season','date','gid','pid']].isna().any().any()
cols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance','concentration','shock']
raw=f[cols].to_numpy(dtype=float); assert np.isfinite(raw).all()
for c in ('appear','y30','y20'): assert f[c].isin([0,1]).all()
assert ((f.y30<=f.appear)&(f.y20<=f.appear)).all()
app=f.appear.to_numpy().astype(bool); tr=f.season.isin(seasons[:2]).to_numpy()&app
Z=np.column_stack([np.ones(len(f)),raw]);inter=raw[:,cols.index('shock')]*raw[:,cols.index('meanminutes')]
coef=np.linalg.lstsq(Z[tr],inter[tr],rcond=None)[0];residual=inter-Z@coef
combined=np.column_stack([raw,residual]); mu=combined[tr].mean(axis=0); sd=combined[tr].std(axis=0);keep=sd>1e-12
assert keep[-1]
X=np.column_stack([np.ones(len(f)),(combined[:,keep]-mu[keep])/sd[keep]])
B=X[:,:-1]; C=X

def fit(A,y):
 def obj(b):
  z=A@b;g=A.T@(expit(z)-y)/len(y);g[1:]+=.0002*b[1:]
  return np.mean(np.logaddexp(0,z)-y*z)+.0001*(b[1:]@b[1:]),g
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.max(np.abs(obj(r.x)[1]))<1e-6
 return r.x

def group(v,dates):
 _,ix=np.unique(dates,return_inverse=True)
 return np.bincount(ix,weights=v),np.bincount(ix)
def interval(v,dates,seed):
 s,n=group(v,dates);rng=np.random.default_rng(seed);vals=[]
 for _ in range(40):
  ix=rng.integers(0,len(s),size=(250,len(s)));vals.extend(s[ix].sum(axis=1)/n[ix].sum(axis=1))
 return list(map(float,np.quantile(vals,[.025,.975])))
def signflip(v,dates,seed):
 s,_=group(v,dates);rng=np.random.default_rng(seed);n=0
 for _ in range(80): n+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
 return (n+1)/20001
def adjust(ps,by):
 m=len(ps);ix=np.argsort(ps);out=np.ones(m);q=1.;h=sum(1/i for i in range(1,m+1)) if by else 1.
 for j in range(m-1,-1,-1):
  i=ix[j];q=min(q,ps[i]*m*h/(j+1));out[i]=q
 return out.tolist()
out={'prereg_commit':'6fa35052b','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'train_rows':int(tr.sum()),'training_games':int(f.loc[tr,'gid'].nunique()),'features':list(np.array(cols+['shock_times_role_residual'])[keep]),'residualization_coefficients':coef.tolist(),'training_means':mu.tolist(),'training_sd':sd.tolist(),'comparisons':[]};ps=[]
for i,target in enumerate(('y30','y20')):
 y=f[target].to_numpy();bb=fit(B[tr],y[tr]);bc=fit(C[tr],y[tr]);base=np.clip(expit(B@bb),.001,.999);chall=np.clip(expit(C@bc),.001,.999)
 def ll(p): return -(y*np.log(p)+(1-y)*np.log1p(-p))
 delta=ll(base)-ll(chall);r={'target':target,'baseline_coefficients':bb.tolist(),'challenger_coefficients':bc.tolist(),'periods':{}}
 for j,(name,mask) in enumerate([(s,f.season.eq(s).to_numpy()&app) for s in seasons[2:]]+[('pooled',f.season.isin(seasons[2:]).to_numpy()&app)]):
  g=f[mask];obs=float(y[mask].mean());bm=float(base[mask].mean());cm=float(chall[mask].mean())
  r['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),'observed':obs,'baseline_mean':bm,'challenger_mean':cm,'baseline_calibration_error':bm-obs,'challenger_calibration_error':cm-obs,'baseline_ll':float(ll(base)[mask].mean()),'challenger_ll':float(ll(chall)[mask].mean()),'baseline_brier':float(np.mean((y[mask]-base[mask])**2)),'challenger_brier':float(np.mean((y[mask]-chall[mask])**2)),'gain':float(delta[mask].mean()),'date_ci95':interval(delta[mask],g.date.to_numpy(),131100+10*i+j)}
 mask=f.season.isin(seasons[2:]).to_numpy()&app;ps.append(signflip(delta[mask],f.date.to_numpy()[mask],131500+i));r['p_two_sided']=ps[-1];out['comparisons'].append(r)
ps += [1.]*5
out['multiplicity']={'p':ps,'bh':adjust(ps,False),'by':adjust(ps,True),'prior_scored_lower_bound':433537,'current_comparisons':2,'cumulative_lower_bound':433539,'count_only_bonferroni':[min(1,p*433539) for p in ps[:2]]}
for i,r in enumerate(out['comparisons']):
 d=r['periods'];good=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:]);ci=d['pooled']['date_ci95'];q=out['multiplicity']['by'][i]
 pos=good and all(d[s]['gain']>0 for s in seasons[2:]) and ci[0]>0 and q<.1
 neg=good and all(d[s]['gain']<0 for s in seasons[2:]) and ci[1]<0 and q<.1
 r['verdict']='LEAD challenger' if pos else 'LEAD baseline' if neg else 'NULL' if good else 'UNTESTABLE'
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
