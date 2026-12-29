#!/usr/bin/env python3
"""Precommitted synthetic experiment; reads no external data."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import norm, binomtest

D,G,R,B,N,BOOT=48,2,3,3,600,500
mid=np.array([.3,.5,.7]); gen=np.random.default_rng(128001); boot=np.random.default_rng(128002)
def statistic(x):
    n=x.shape[-3]
    s=x.sum(axis=-3)
    u=(s*s-(x*x).sum(axis=-3))/(n*(n-1))
    return u[...,1,:].mean(axis=-1)-u[...,0,:].mean(axis=-1)
def wilson(k,n):
    z=norm.ppf(.975); p=k/n; den=1+z*z/n
    center=(p+z*z/(2*n))/den
    h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [center-h,center+h]
results=[]
for name,shifts in [('null',(0.,0.)),('wide_shift',(0.,.04)),('narrow_shift',(.04,0.))]:
    truth=shifts[1]**2-shifts[0]**2
    estimates=[]; low=[]; high=[]
    for i in range(N):
        date=gen.standard_normal((D,1,1)); game=gen.standard_normal((D,G,1)); player=gen.standard_normal((D,G,9))
        latent=np.sqrt(.05)*date+np.sqrt(.10)*game+np.sqrt(.85)*player
        thresholds=norm.ppf(mid[None,:]+np.array(shifts)[:,None])
        ys=[]
        for group, sl in [(0,slice(0,3)),(1,slice(3,9))]:
            outcome=latent[:,:,sl,None]<thresholds[group]
            assert np.all(outcome[...,0]<=outcome[...,1]) and np.all(outcome[...,1]<=outcome[...,2])
            assert outcome.shape[2] == (3 if group==0 else 6)
            ys.append((outcome-mid).mean(axis=(1,2)))
        x=np.stack(ys,axis=1)
        estimate=float(statistic(x))
        inds=boot.integers(0,D,size=(BOOT,D))
        samples=statistic(x[inds])
        ci=np.quantile(samples,[.025,.975])
        estimates.append(estimate);low.append(float(ci[0]));high.append(float(ci[1]))
    e=np.array(estimates); lo=np.array(low); hi=np.array(high)
    valid=np.isfinite(lo)&np.isfinite(hi)&(lo<=hi)
    below=valid&(hi<truth); above=valid&(lo>truth); invalid=~valid
    misses=int((below|above|invalid).sum()); p=float(binomtest(misses,N,.05,alternative='two-sided').pvalue)
    results.append(dict(scenario=name,truth=truth,mean_estimate=float(e.mean()),bias=float(e.mean()-truth),estimate_mc_se=float(e.std(ddof=1)/np.sqrt(N)),noncoverage=misses,noncoverage_rate=misses/N,noncoverage_wilson=wilson(misses,N),miss_below=int(below.sum()),miss_above=int(above.sum()),invalid=int(invalid.sum()),mean_interval_width=float(np.mean(hi-lo)),reject_positive=int((lo>0).sum()),reject_negative=int((hi<0).sum()),p_value=p))
pvals=np.array([r['p_value'] for r in results]); order=np.argsort(pvals); harmonic=sum(1/i for i in range(1,4))
for kind,factor in [('bh',1),('by',harmonic)]:
    adj=np.empty(3); monotone=1.
    for rank in range(3,0,-1):
        idx=order[rank-1];monotone=min(monotone,float(pvals[idx]*3*factor/rank));adj[idx]=monotone
    for r,q in zip(results,adj):r[kind+'_q']=float(q)
out={'description':'Synthetic only: U-statistic squared calibration contrast; no real outcomes','datasets_per_scenario':N,'days_per_dataset':D,'games_per_dataset':D*G,'players_narrow':D*G*3,'players_wide':D*G*6,'outcomes_per_dataset':D*G*9*3,'bootstrap_draws':BOOT,'family_m':3,'results':results}
Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
