import numpy as np, pandas as pd
from scipy.stats import norm, t as tdist
from scipy.optimize import minimize_scalar
SEED=20261203; B=2000
def gtn(mean,sd,X,ties=False):
    b=np.floor(X)+.5; p=norm.sf((b-mean)/sd)
    if ties:
        z=norm.cdf((.5-mean)/sd)-norm.cdf((-.5-mean)/sd); p=(p-z*(b<0))/(1-z)
    return np.clip(p,1e-6,1-1e-6)
def gtt(mean,sd,X,s,nu,ties=False):
    b=np.floor(X)+.5
    cdf=(lambda x: norm.cdf(x)) if nu>=500 else (lambda x: tdist.cdf(x,nu))
    p=1-cdf((b-mean)/(s*sd))
    if ties:
        z=cdf((.5-mean)/(s*sd))-cdf((-.5-mean)/(s*sd)); p=(p-z*(b<0))/(1-z)
    return np.clip(p,1e-6,1-1e-6)
def ll(y,p): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
def br(y,p): return (y-p)**2
def cboot(df,col,cl='game',w=None,B=B,seed=SEED):
    """cluster bootstrap of ratio sum(col)/count: returns mean, lo, hi, boot array"""
    g=df.groupby(cl)[col].agg(['sum','count']); s=g['sum'].to_numpy(); n=g['count'].to_numpy(float)
    rng=np.random.default_rng(seed); idx=rng.integers(0,len(g),(B,len(g)))
    bs=s[idx].sum(1)/n[idx].sum(1)
    return s.sum()/n.sum(), np.percentile(bs,2.5), np.percentile(bs,97.5), bs
def pval(bs):
    return (min((bs>=0).sum(),(bs<=0).sum())*2+1)/(len(bs)+1)
def holm(ps):
    k=len(ps); o=np.argsort(ps); adj=np.empty(k); run=0
    for r,i in enumerate(o): run=max(run,(k-r)*ps[i]); adj[i]=min(1,run)
    return adj
BANDS=[(.75,.85),(.85,.92),(.92,.96),(.96,1.0001)]
def bands(df,p,y='y'):
    out=[]
    for lo,hi in BANDS:
        m=(df[p]>=lo)&(df[p]<hi)
        if m.sum(): out.append(dict(band=f'{lo:.2f}-{min(hi,1):.2f}',n=int(m.sum()),games=int(df.loc[m,'game'].nunique()),mean_p=round(float(df.loc[m,p].mean()),4),hit=round(float(df.loc[m,y].mean()),4),gap_pp=round(100*float(df.loc[m,y].mean()-df.loc[m,p].mean()),2)))
    return out
