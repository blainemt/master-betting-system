import math, numpy as np, pandas as pd
def fee(p, rate=0.07, C=100):
    """exact Kalshi per-order fee for C contracts at price p, rounded up to cent, returned per contract"""
    p=np.asarray(p,float)
    return np.ceil(rate*C*p*(1-p)*100-1e-9)/100/C
def roi_rows(price, hit, rate=0.07, C=100, weight=None):
    price=np.asarray(price,float); hit=np.asarray(hit,float)
    f=fee(price,rate,C)
    return (hit-price-f)/(price+f)   # $1 flat stake ROI incl fee
def cluster_ci(vals, clusters, B=2000, seed=0, weights=None):
    vals=np.asarray(vals,float); cl=pd.factorize(np.asarray(clusters))[0]
    w=np.ones_like(vals) if weights is None else np.asarray(weights,float)
    k=cl.max()+1
    s=np.bincount(cl,vals*w,minlength=k); n=np.bincount(cl,w,minlength=k)
    rng=np.random.default_rng(seed); idx=rng.integers(0,k,(B,k))
    bs=s[idx].sum(1)/np.maximum(n[idx].sum(1),1e-9)
    m=(vals*w).sum()/w.sum()
    return m, np.percentile(bs,2.5), np.percentile(bs,97.5), (bs<=0).mean()
def bh(pvals, q=0.05):
    p=np.asarray(pvals); n=len(p); o=np.argsort(p); r=np.empty(n); r[o]=np.arange(1,n+1)
    adj=np.minimum.accumulate((p[o]*n/np.arange(1,n+1))[::-1])[::-1]; out=np.empty(n); out[o]=np.minimum(adj,1); return out
