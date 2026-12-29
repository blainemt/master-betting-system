#!/usr/bin/env python3
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var] = '1'
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

D = Path(__file__).resolve().parent
p = 'research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_133/PREREG.md'
assert subprocess.check_output(['git','show','a4dc6b122:'+p]) == (D/'PREREG.md').read_bytes()
src = D.parent/'round_126/features.csv.gz'
f = pd.read_csv(src, dtype={'gid':str,'pid':str})
seasons = ['2022-23','2023-24','2024-25','2025-26']
assert set(f.season.unique()) <= set(seasons)
assert not f.duplicated(['gid','pid']).any()
assert not f[['season','date','gid','pid']].isna().any().any()
basecols = ['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance']
cols = basecols+['concentration','shock']
assert np.isfinite(f[cols].to_numpy(dtype=float)).all()
assert f.appear.isin([0,1]).all()
y=f.appear.to_numpy(dtype=int)
train=f.season.isin(seasons[:2]).to_numpy()

def design(names):
    a=f[names].to_numpy(dtype=float)
    mu=a[train].mean(axis=0); sd=a[train].std(axis=0); keep=sd>1e-12
    assert keep[-1]
    return np.column_stack([np.ones(len(f)),(a[:,keep]-mu[keep])/sd[keep]]), mu, sd, keep

def fit(X):
    a=X[train]; b=y[train]
    def obj(beta):
        z=a@beta
        grad=a.T@(expit(z)-b)/len(b); grad[1:]+=.0002*beta[1:]
        return np.mean(np.logaddexp(0,z)-b*z)+.0001*(beta[1:]@beta[1:]),grad
    r=minimize(obj,np.zeros(a.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
    assert np.max(np.abs(obj(r.x)[1]))<1e-6
    return r.x

def grouped(v,dates):
    _,ix=np.unique(dates,return_inverse=True)
    return np.bincount(ix,weights=v), np.bincount(ix)

def interval(v,dates,seed):
    s,n=grouped(v,dates); rng=np.random.default_rng(seed); vals=[]
    for _ in range(40):
        ix=rng.integers(0,len(s),size=(250,len(s)))
        vals.extend(s[ix].sum(axis=1)/n[ix].sum(axis=1))
    return list(map(float,np.quantile(vals,[.025,.975])))

def signflip(v,dates,seed):
    s,_=grouped(v,dates); rng=np.random.default_rng(seed); count=0
    for _ in range(80):
        count+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
    return (count+1)/20001

def adjust(ps,by):
    m=len(ps); ix=np.argsort(ps); out=np.ones(m); q=1.; h=sum(1/i for i in range(1,m+1)) if by else 1.
    for j in range(m-1,-1,-1):
        k=ix[j]; q=min(q,ps[k]*m*h/(j+1)); out[k]=q
    return out.tolist()

def ll(p):
    return -(y*np.log(p)+(1-y)*np.log1p(-p))

B,bmu,bsd,bkeep=design(basecols)
beta=fit(B); bp=np.clip(expit(B@beta),.001,.999)
out={'prereg_commit':'a4dc6b122','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
     'train_rows':int(train.sum()),'training_games':int(f.loc[train,'gid'].nunique()),
     'baseline_features':list(np.array(basecols)[bkeep]),'baseline_coefficients':beta.tolist(),
     'baseline_means':bmu.tolist(),'baseline_sd':bsd.tolist(),'comparisons':[]}
ps=[]
for i,col in enumerate(['concentration','shock']):
    C,mu,sd,keep=design(basecols+[col]); cb=fit(C); cp=np.clip(expit(C@cb),.001,.999)
    delta=ll(bp)-ll(cp)
    result={'feature':col,'features':list(np.array(basecols+[col])[keep]),'coefficients':cb.tolist(),
            'means':mu.tolist(),'sd':sd.tolist(),'periods':{}}
    periods=[(s,f.season.eq(s).to_numpy()) for s in seasons[2:]]+[('pooled',f.season.isin(seasons[2:]).to_numpy())]
    for j,(name,mask) in enumerate(periods):
        g=f.loc[mask]; obs=float(y[mask].mean())
        result['periods'][name]={'rows':len(g),'games':int(g.gid.nunique()),'dates':int(g.date.nunique()),
            'observed':obs,'baseline_mean':float(bp[mask].mean()),'challenger_mean':float(cp[mask].mean()),
            'baseline_calibration_error':float(bp[mask].mean()-obs),'challenger_calibration_error':float(cp[mask].mean()-obs),
            'baseline_ll':float(ll(bp)[mask].mean()),'challenger_ll':float(ll(cp)[mask].mean()),
            'baseline_brier':float(np.mean((y[mask]-bp[mask])**2)),
            'challenger_brier':float(np.mean((y[mask]-cp[mask])**2)),
            'gain':float(delta[mask].mean()),'date_ci95':interval(delta[mask],g.date.to_numpy(),133100+10*i+j)}
    mask=f.season.isin(seasons[2:]).to_numpy()
    ps.append(signflip(delta[mask],f.date.to_numpy()[mask],133500+i))
    result['p_two_sided']=ps[-1]; out['comparisons'].append(result)
ps += [1.]*5
out['multiplicity']={'p':ps,'bh':adjust(ps,False),'by':adjust(ps,True),'prior_scored_lower_bound':433539,
                     'current_scored':2,'cumulative_lower_bound':433541,
                     'count_only_bonferroni':[min(1,p*433541) for p in ps[:2]]}
for i,r in enumerate(out['comparisons']):
    d=r['periods']; good=all(d[s]['rows']>=1000 and d[s]['games']>=100 and d[s]['dates']>=30 for s in seasons[2:])
    ci=d['pooled']['date_ci95']; q=out['multiplicity']['by'][i]
    pos=good and all(d[s]['gain']>0 for s in seasons[2:]) and ci[0]>0 and q<.1
    neg=good and all(d[s]['gain']<0 for s in seasons[2:]) and ci[1]<0 and q<.1
    r['verdict']='LEAD challenger' if pos else 'LEAD baseline' if neg else 'NULL' if good else 'UNTESTABLE'
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
