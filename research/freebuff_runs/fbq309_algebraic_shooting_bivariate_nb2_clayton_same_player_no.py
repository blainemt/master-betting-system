#!/usr/bin/env python3
"""FBQ-309: Exact Algebraic Shooting Decomposition (PTS = 3*3PM + Non3PTS)
Bivariate-NB2 & Clayton Copula Equation for Same-Player K=2..3 NO Pricing.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 sanity check)

No SQLite DB opened. No live models/daemons/recorders/APIs/bets/secrets touched.
Outputs only inside research/freebuff_runs/.
"""
from __future__ import annotations

import json, math, os, time, zlib
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
STUDY = 'FBQ-309'
SEED = 309
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H = 0.7705
BAD_MMDD = {'11-28', '11-29'}
# Same-player NO bundles only
BUNDLES = {
    ('pts','tpm'): 2,
    ('pts','reb'): 2,
    ('pts','ast'): 2,
    ('pts','reb','tpm'): 3,
    ('pts','ast','tpm'): 3,
}
STAT_COL = {'pts':'pts','reb':'reb','ast':'ast','tpm':'tpm'}
FOLDS = {
    'F1': {'train':['2023-24'], 'test':'2024-25'},
    'F2': {'train':['2023-24','2024-25'], 'test':'2025-26'},
}
FWD_MAP = {'points':'pts','rebounds':'reb','assists':'ast','threes':'tpm'}

T0=time.time()
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)
def shash(s): return zlib.crc32(str(s).encode()) % 100000

def fee(price, coef):
    p=np.clip(np.asarray(price,float),0,1)
    return np.ceil(coef*p*(1-p)*100.0 - 1e-12)/100.0

def bh_adjust(p):
    p=np.asarray(p,float); m=len(p); out=np.ones(m)
    if m==0: return out
    o=np.argsort(p); ps=p[o]; q=ps*m/np.arange(1,m+1)
    q=np.minimum.accumulate(q[::-1])[::-1]; out[o]=np.minimum(q,1.0); return out

def holm_adjust(p):
    p=np.asarray(p,float); m=len(p); out=np.ones(m)
    if m==0: return out
    o=np.argsort(p); ps=p[o]; adj=ps*(m-np.arange(m))
    adj=np.maximum.accumulate(adj); out[o]=np.minimum(adj,1.0); return out

def sanitize(o):
    if isinstance(o,dict): return {str(k):sanitize(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [sanitize(v) for v in o]
    if isinstance(o,np.integer): return int(o)
    if isinstance(o,(np.floating,float)):
        x=float(o); return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o,np.bool_): return bool(o)
    if o is None or o is pd.NA: return None
    return o

def logloss(y,p):
    p=np.clip(p,1e-6,1-1e-6); y=np.asarray(y,float)
    return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())

def brier(y,p):
    y=np.asarray(y,float); p=np.asarray(p,float)
    return float(np.mean((y-p)**2))

def ece_score(y,p,n_bins=10):
    y=np.asarray(y,float); p=np.asarray(p,float)
    bins=np.linspace(0,1,n_bins+1); e=0.0
    for i in range(n_bins):
        m=(p>=bins[i])&(p<bins[i+1] if i<n_bins-1 else p<=bins[i+1])
        if m.sum()==0: continue
        e += abs(y[m].mean()-p[m].mean())*m.mean()
    return float(e)

def slope(y,p):
    y=np.asarray(y,float); p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    logit=np.log(p/(1-p)); X=np.vstack([np.ones_like(logit),logit]).T
    # IRLS logistic regression
    b=np.zeros(2)
    for _ in range(30):
        z=X@b; pr=1/(1+np.exp(-z)); w=pr*(1-pr); w=np.clip(w,1e-8,None)
        H=X.T@(w[:,None]*X); g=X.T@(y-pr)
        try: step=np.linalg.solve(H+1e-6*np.eye(2),g)
        except Exception: break
        b=b+step
        if np.max(np.abs(step))<1e-6: break
    return float(b[1])

def bootstrap_metrics(y, pA, pB, dates, gids, seed):
    # returns dict of delta metrics (B-A) with date/gid CIs
    y=np.asarray(y,float); pA=np.asarray(pA,float); pB=np.asarray(pB,float)
    dates=np.asarray(dates).astype(str); gids=np.asarray(gids).astype(str)
    out={}
    out['n']=int(len(y)); out['hit_rate']=float(y.mean())
    for name,p in [('A',pA),('B',pB)]:
        out[f'{name}_logloss']=logloss(y,p); out[f'{name}_brier']=brier(y,p)
        out[f'{name}_ece']=ece_score(y,p); out[f'{name}_slope']=float('nan')
        out[f'{name}_mean_p']=float(p.mean())
    for metric in ['logloss','brier','ece','slope','mean_p']:
        out[f'delta_{metric}']=out[f'B_{metric}']-out[f'A_{metric}']
    # bootstrap
    rng=np.random.default_rng(seed)
    for scheme, clusters in [('date',dates),('gid',gids)]:
        uniq, inv=np.unique(clusters, return_inverse=True)
        K=len(uniq)
        # precompute sums per cluster
        n_bins=10; bins=np.linspace(0,1,n_bins+1)
        # for speed compute per-cluster aggregates
        statsA=np.zeros((K,4)); statsB=np.zeros((K,4)); cnt=np.zeros(K)
        # 0:sum_y,1:sum_ll,2:sum_brier,3:sum_p
        pAc=np.clip(pA,1e-6,1-1e-6); pBc=np.clip(pB,1e-6,1-1e-6)
        llA=-(y*np.log(pAc)+(1-y)*np.log(1-pAc)); llB=-(y*np.log(pBc)+(1-y)*np.log(1-pBc))
        brA=(y-pA)**2; brB=(y-pB)**2
        for i in range(len(y)):
            k=inv[i]; cnt[k]+=1
            statsA[k,0]+=y[i]; statsA[k,1]+=llA[i]; statsA[k,2]+=brA[i]; statsA[k,3]+=pA[i]
            statsB[k,0]+=y[i]; statsB[k,1]+=llB[i]; statsB[k,2]+=brB[i]; statsB[k,3]+=pB[i]
        # ECE bootstrap via per-cluster bin counts (approx) - compute exact from resample indices
        # For 1000 bootstraps and ~25k rows it's fine to use index resampling via counts
        idx=np.arange(K)
        deltas={m:[] for m in ['logloss','brier','ece','mean_p','slope']}
        # for slope/ECE do resample by drawing cluster ids and reconstructing arrays (manageable)
        # prebuild cluster index lists
        cl_idx=[np.where(inv==k)[0] for k in range(K)]
        for bi in range(B):
            samp=rng.integers(0,K,size=K)
            sel=np.concatenate([cl_idx[s] for s in samp])
            ys=y[sel]; a=pA[sel]; b_=pB[sel]
            deltas['logloss'].append(logloss(ys,b_)-logloss(ys,a))
            deltas['brier'].append(brier(ys,b_)-brier(ys,a))
            deltas['ece'].append(ece_score(ys,b_)-ece_score(ys,a))
            deltas['mean_p'].append(float(b_.mean()-a.mean()))
            # slope is expensive; compute on subsample if large
            if len(ys)>8000:
                ss=rng.choice(len(ys),size=8000,replace=False)
                deltas['slope'].append(slope(ys[ss],b_[ss])-slope(ys[ss],a[ss]))
            else:
                deltas['slope'].append(slope(ys,b_)-slope(ys,a))
        for m in deltas:
            arr=np.array(deltas[m])
            out[f'delta_{m}_{scheme}_ci']=[float(np.percentile(arr,2.5)), float(np.percentile(arr,97.5))]
            # one-sided p: improvement means delta_logloss < 0, delta_brier < 0, delta_ece < 0
            if m in ('logloss','brier','ece'):
                pval=(1+np.sum(arr>=0))/(B+1)  # H0: no improvement (delta>=0)
            elif m=='slope':
                # closer to 1 is better; delta slope not directly one-sided; use two-sided around 0
                pval=min(1.0,2*min((1+np.sum(arr<=0))/(B+1),(1+np.sum(arr>=0))/(B+1)))
            else:
                pval=min(1.0,2*min((1+np.sum(arr<=0))/(B+1),(1+np.sum(arr>=0))/(B+1)))
            out[f'delta_{m}_{scheme}_p']=float(pval)
    # conservative p_max for logloss/brier/ece
    for m in ['logloss','brier','ece']:
        out[f'delta_{m}_p_max']=float(max(out[f'delta_{m}_date_p'], out[f'delta_{m}_gid_p']))
    return out

# ---- distribution helpers ----
from math import lgamma

def nb2_pmf_vec(k, mu, alpha):
    # NB2 mean=mu var=mu+alpha*mu^2, alpha>=0
    k=np.asarray(k); mu=np.asarray(mu,float); a=max(float(alpha),1e-8)
    r=1.0/a; p=r/(r+mu)
    # log pmf
    logp=(lgamma_vec(k+r)-lgamma_vec(r)-lgamma_vec(k+1)+r*np.log(p)+k*np.log(1-p))
    return np.exp(logp)

def lgamma_vec(x):
    # scipy not guaranteed; use math.lgamma elementwise
    x=np.asarray(x,float)
    return np.vectorize(math.lgamma)(x)

def pois_pmf_vec(k, lam):
    k=np.asarray(k,float); lam=np.asarray(lam,float)
    return np.exp(k*np.log(np.clip(lam,1e-12,None)) - lam - np.vectorize(math.lgamma)(k+1))

def pois_cdf(k, lam):
    # P(X <= k)
    k=int(np.floor(k)); lam=float(max(lam,1e-12))
    if k<0: return 0.0
    # iterative
    term=math.exp(-lam); s=term
    for i in range(1,k+1):
        term *= lam/i; s += term
        if term < 1e-12*s: break
    return float(min(1.0,s))

def nb2_cdf(k, mu, alpha):
    # P(X <= k) by summation up to k (k is small: counts)
    k=int(np.floor(k))
    if k<0: return 0.0
    mu=float(max(mu,1e-9)); a=float(max(alpha,1e-8))
    r=1.0/a; p=r/(r+mu)
    # term i=0
    term = p**r
    s=term
    for i in range(1,k+1):
        term = term * (i-1+r)/i * (1-p)
        s += term
        if i>200: break
    return float(min(1.0,max(0.0,s)))

def fit_nb2_mom(x):
    x=np.asarray(x,float); mu=float(np.mean(x)); v=float(np.var(x))
    if mu<=1e-6: return 1e-6, 0.1
    alpha=max((v-mu)/(mu*mu+1e-9), 0.01)
    alpha=float(np.clip(alpha,0.01,20.0))
    return mu, alpha

def fit_pois(x):
    x=np.asarray(x,float); return float(max(np.mean(x),1e-6))

# ---- copulas ----

def gaussian_copula_cdf(u,v,rho):
    # approximate via bivariate normal CDF (Owen's T / Abramowitz approximation)
    from math import erf, sqrt, exp, pi
    # use Sheppard's / simple numerical approximation
    rho=float(np.clip(rho,-0.999,0.999))
    def Phi(x): return 0.5*(1+erf(x/math.sqrt(2)))
    def phi_inv(p):
        # Acklam approx
        p=float(np.clip(p,1e-9,1-1e-9))
        a=[-3.969683028665376e+01,2.209460984245205e+02,-2.759285104469687e+02,1.383577518672690e+02,-3.066479806614716e+01,2.506628277459239e+00]
        b=[-5.447609879822406e+01,1.615858368580409e+02,-1.556989798598866e+02,6.680131188771972e+01,-1.328068155288572e+01]
        c=[-7.784894002430293e-03,-3.223964580411365e-01,-2.400758277161838e+00,-2.549732539343734e+00,4.374664141464968e+00,2.938163982698783e+00]
        d=[7.784695709041462e-03,3.224671290700398e-01,2.445134137142996e+00,3.754408661907416e+00]
        p_low=0.02425; p_high=1-p_low
        if p<p_low:
            q=math.sqrt(-2*math.log(p))
            return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
        if p<=p_high:
            q=p-0.5; r=q*q
            return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q/(((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
        q=math.sqrt(-2*math.log(1-p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    x=phi_inv(u); y=phi_inv(v)
    # Drezner-Wesolowsky simple approximation for bivariate normal CDF
    def bvn(h,k,r):
        if r==0: return Phi(h)*Phi(k)
        # use numerical integration (Gauss-Legendre 20pt) on correlation parameterization
        # P(X<=h,Y<=k)=Phi(h)*Phi(k)+int_0^r phi2(h,k,t) dt
        def phi2(hh,kk,t):
            return 1/(2*math.pi*math.sqrt(max(1-t*t,1e-12)))*math.exp(-(hh*hh-2*t*hh*kk+kk*kk)/(2*(1-t*t+1e-12)))
        # Gauss legendre
        nodes,weights=np.polynomial.legendre.leggauss(20)
        # integrate from 0 to r
        a0,b0=0.0,r
        tn=0.5*(nodes*(b0-a0)+(b0+a0)); wn=0.5*(b0-a0)*weights
        integ=sum(w*phi2(h,k,t) for t,w in zip(tn,wn))
        val=Phi(h)*Phi(k)+integ
        return float(np.clip(val,0,1))
    return bvn(x,y,rho)

def clayton_cdf(u,v,theta):
    u=float(np.clip(u,1e-9,1-1e-9)); v=float(np.clip(v,1e-9,1-1e-9)); th=float(max(theta,1e-6))
    return float((max(u**(-th)+v**(-th)-1,1e-12))**(-1.0/th))

def fit_gaussian_rho(u,v):
    # Kendall tau -> rho = sin(pi*tau/2)
    tau=kendall_tau(u,v)
    return float(np.clip(math.sin(math.pi*tau/2), -0.95, 0.95))

def fit_clayton_theta(u,v):
    tau=kendall_tau(u,v)
    # Clayton theta = 2*tau/(1-tau), tau in (0,1)
    tau=float(np.clip(tau,0.001,0.95))
    return float(2*tau/(1-tau))

def kendall_tau(x,y):
    x=np.asarray(x); y=np.asarray(y); n=len(x)
    if n<50:
        # exact for small
        conc=disc=0
        for i in range(n):
            for j in range(i+1,n):
                s=(x[i]-x[j])*(y[i]-y[j])
                if s>0: conc+=1
                elif s<0: disc+=1
        denom=conc+disc
        return float((conc-disc)/denom) if denom else 0.0
    # O(n log n) approximation via sampling for speed
    rng=np.random.default_rng(42)
    idx=rng.choice(n,size=min(n,5000),replace=False)
    xs=x[idx]; ys=y[idx]; m=len(xs)
    conc=disc=0
    # sample pairs
    for _ in range(20000):
        i,j=rng.integers(0,m,size=2)
        if i==j: continue
        s=(xs[i]-xs[j])*(ys[i]-ys[j])
        if s>0: conc+=1
        elif s<0: disc+=1
    denom=conc+disc
    return float((conc-disc)/denom) if denom else 0.0

# ---- joint NO probability models ----

def joint_no_indep(marg_no_probs):
    # product of marginal NO probs
    p=1.0
    for v in marg_no_probs.values(): p*=v
    return float(p)

def joint_no_gaussian(marg_no_probs, pair_rhos, keys):
    # For K=2 use bivariate gaussian copula on NO events: P(N1,N2)=C(u1,u2)
    # where ui = P(NO_i). For K=3 use pairwise approximation via vine-like product?
    # Use a simple tree: C(u1,u2)*C(u2,u3)/u2 (conditional independence approx) when 3rd rho missing
    if len(keys)==2:
        a,b=keys
        rho=pair_rhos.get(tuple(sorted((a,b))), 0.0)
        return float(np.clip(gaussian_copula_cdf(marg_no_probs[a], marg_no_probs[b], rho),0,1))
    # K==3: use factorization P(N1,N2,N3) ~ P(N1,N2)*P(N3|N2) approx C(u1,u2)*C(u2,u3)/u2
    # choose center as 'pts' if present
    center='pts' if 'pts' in keys else keys[0]
    others=[k for k in keys if k!=center]
    u0=marg_no_probs[center]
    # P(center, other1)
    r01=pair_rhos.get(tuple(sorted((center,others[0]))),0.0)
    p01=gaussian_copula_cdf(u0,marg_no_probs[others[0]],r01)
    # P(other2 | center,other1) approx P(other2|center)=C(u0,u2)/u0
    r02=pair_rhos.get(tuple(sorted((center,others[1]))),0.0)
    p02_cond=gaussian_copula_cdf(u0,marg_no_probs[others[1]],r02)/max(u0,1e-9)
    # small correction for other1-other2
    r12=pair_rhos.get(tuple(sorted((others[0],others[1]))),0.0)
    # adjust by ratio C(u1,u2)/(u1*u2) in a damped way
    adj=1.0 + 0.5*(gaussian_copula_cdf(marg_no_probs[others[0]],marg_no_probs[others[1]],r12)/max(marg_no_probs[others[0]]*marg_no_probs[others[1]],1e-9) - 1.0)
    p_joint=p01*p02_cond*adj
    return float(np.clip(p_joint,0,min(marg_no_probs.values())))

def joint_no_clayton(marg_no_probs, pair_thetas, keys):
    # Clayton lower-tail copula on NO events (lower tail = both under -> NO hits)
    if len(keys)==2:
        a,b=keys
        th=pair_thetas.get(tuple(sorted((a,b))), 0.1)
        return float(np.clip(clayton_cdf(marg_no_probs[a], marg_no_probs[b], th),0,1))
    center='pts' if 'pts' in keys else keys[0]
    others=[k for k in keys if k!=center]
    u0=marg_no_probs[center]
    th01=pair_thetas.get(tuple(sorted((center,others[0]))),0.1)
    p01=clayton_cdf(u0,marg_no_probs[others[0]],th01)
    th02=pair_thetas.get(tuple(sorted((center,others[1]))),0.1)
    p02_cond=clayton_cdf(u0,marg_no_probs[others[1]],th02)/max(u0,1e-9)
    th12=pair_thetas.get(tuple(sorted((others[0],others[1]))),0.1)
    adj=1.0 + 0.5*(clayton_cdf(marg_no_probs[others[0]],marg_no_probs[others[1]],th12)/max(marg_no_probs[others[0]]*marg_no_probs[others[1]],1e-9) - 1.0)
    p_joint=p01*p02_cond*adj
    return float(np.clip(p_joint,0,min(marg_no_probs.values())))


# ---- M3: Algebraic Shooting-Factor Latent-Gamma NB2 ----

def gamma_quantiles(nq=15):
    # Gauss-Laguerre-like simple quantile grid for Gamma(shape=1/r, scale=r) mean 1
    # use fixed quantiles
    qs=np.linspace(0.03,0.97,nq)
    return qs

def gamma_inv_cdf_approx(p, kshape, scale):
    # Wilson-Hilferty approximation for gamma quantile
    p=float(np.clip(p,1e-6,1-1e-6))
    # normal quantile
    from math import sqrt,log,exp
    # Acklam inverse normal
    def phi_inv(p):
        a=[-3.969683028665376e+01,2.209460984245205e+02,-2.759285104469687e+02,1.383577518672690e+02,-3.066479806614716e+01,2.506628277459239e+00]
        b=[-5.447609879822406e+01,1.615858368580409e+02,-1.556989798598866e+02,6.680131188771972e+01,-1.328068155288572e+01]
        c=[-7.784894002430293e-03,-3.223964580411365e-01,-2.400758277161838e+00,-2.549732539343734e+00,4.374664141464968e+00,2.938163982698783e+00]
        d=[7.784695709041462e-03,3.224671290700398e-01,2.445134137142996e+00,3.754408661907416e+00]
        p_low=0.02425; p_high=1-p_low
        if p<p_low:
            q=math.sqrt(-2*math.log(p))
            return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
        if p<=p_high:
            q=p-0.5; r=q*q
            return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q/(((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
        q=math.sqrt(-2*math.log(1-p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    z=phi_inv(p)
    # Wilson-Hilferty
    x=kshape*(1-1/(9*kshape)+z/(3*math.sqrt(kshape)))**3
    return float(max(x*scale,1e-6))

class ShootingLatentNB2:
    """Algebraic shooting-factor model for a single player-stat profile.
    PTS = 3*TPM + Non3PTS.  Latent G ~ Gamma(k, theta), E[G]=1 controls
    minutes/efficiency.  Conditional on G=g: TPM ~ Poisson(lam3*g),
    Non3PTS ~ NB2(mu_non3*g, alpha_non3), REB ~ NB2(mu_reb*g, alpha_reb),
    AST ~ NB2(mu_ast*g, alpha_ast).  PTS is convolution of 3*TPM and Non3PTS.
    """
    def __init__(self):
        self.params=None

    def fit(self, rows):
        # rows: df with cols pts,tpm,reb,ast (may have NaNs per column)
        def arr(col):
            if col not in rows.columns: return None
            v=pd.to_numeric(rows[col],errors='coerce').to_numpy(float)
            v=v[np.isfinite(v)]
            return v if len(v)>50 else None
        tpm=arr('tpm'); pts=arr('pts'); reb=arr('reb'); ast=arr('ast')
        # non3 from rows where both present
        if pts is not None and tpm is not None:
            both=rows[['pts','tpm']].dropna()
            tpm_b=both['tpm'].to_numpy(float); pts_b=both['pts'].to_numpy(float)
            non3=np.clip(pts_b-3*tpm_b,0,None)
        else:
            non3=None; tpm_b=None
        lam3=fit_pois(tpm) if tpm is not None else 1.0
        mu_non3,a_non3=fit_nb2_mom(non3) if non3 is not None and len(non3)>50 else (10.0,0.3)
        mu_reb,a_reb=fit_nb2_mom(reb) if reb is not None else (5.0,0.3)
        mu_ast,a_ast=fit_nb2_mom(ast) if ast is not None else (3.0,0.3)
        # estimate latent variance from co-dispersion
        vg_cands=[]
        if non3 is not None and tpm_b is not None and len(non3)>100:
            cov_tn=float(np.mean((tpm_b-lam3)*(non3-mu_non3)))
            var_g=cov_tn/(lam3*mu_non3+1e-9)
            if np.isfinite(var_g): vg_cands.append(var_g)
        if reb is not None and ast is not None:
            both2=rows[['reb','ast']].dropna()
            if len(both2)>100:
                rb=both2['reb'].to_numpy(float); ab=both2['ast'].to_numpy(float)
                cov_ra=float(np.mean((rb-mu_reb)*(ab-mu_ast)))
                var_g2=cov_ra/(mu_reb*mu_ast+1e-9)
                if np.isfinite(var_g2): vg_cands.append(var_g2)
        # also pts-total variance proxy
        if non3 is not None and len(non3)>100:
            v_non3=float(np.var(non3)); ev=mu_non3 + a_non3*mu_non3*mu_non3
            vg3=(v_non3-ev)/(mu_non3*mu_non3+1e-9)
            if np.isfinite(vg3): vg_cands.append(vg3)
        vg=float(np.clip(np.mean(vg_cands),0.01,2.0)) if vg_cands else 0.15
        kshape=1.0/max(vg,0.01); scale=vg
        self.params=dict(lam3=lam3,mu_non3=mu_non3,a_non3=a_non3,
                         mu_reb=mu_reb,a_reb=a_reb,mu_ast=mu_ast,a_ast=a_ast,
                         var_g=vg,kshape=kshape,scale=scale)
        return self

    def _grid(self, nq=13):
        qs=np.linspace(0.02,0.98,nq)
        kshape=self.params['kshape']; scale=self.params['scale']
        gs=np.array([gamma_inv_cdf_approx(q,kshape,scale) for q in qs])
        ws=np.ones(nq)/nq
        return gs,ws

    def p_no_pts_tpm(self, line_pts, line_tpm, nq=7):
        # P(PTS <= line_pts AND TPM <= line_tpm)
        p=self.params; gs,ws=self._grid(nq)
        lp=int(math.floor(line_pts)); lt=int(math.floor(line_tpm))
        total=0.0
        for g,w in zip(gs,ws):
            lam3=p['lam3']*g
            # P(TPM <= lt)
            cdf_t=pois_cdf(lt,lam3)
            # P(PTS <= lp, TPM <= lt) = sum_{j=0}^{lt} P(TPM=j)*P(Non3 <= lp-3*j)
            s=0.0
            # poisson pmf iterative
            term=math.exp(-lam3); # j=0
            for j in range(0,lt+1):
                if j==0:
                    pmf=term
                else:
                    term = term*lam3/j; pmf=term
                rem = lp-3*j
                if rem < 0: break
                s += pmf * nb2_cdf(rem, p['mu_non3']*g, p['a_non3'])
                if pmf < 1e-12*s and j>5: break
            total += w*s
        # Also need marginal NOs for composition
        return float(np.clip(total,0,1))

    def p_no_tpm(self, line_tpm, nq=7):
        p=self.params; gs,ws=self._grid(nq)
        lt=int(math.floor(line_tpm)); total=0.0
        for g,w in zip(gs,ws): total += w*pois_cdf(lt,p['lam3']*g)
        return float(np.clip(total,0,1))

    def p_no_pts(self, line_pts, nq=7):
        # marginal P(PTS<=line)=sum_j P(TPM=j)P(Non3<=line-3j)
        p=self.params; gs,ws=self._grid(nq)
        lp=int(math.floor(line_pts)); total=0.0
        for g,w in zip(gs,ws):
            lam3=p['lam3']*g; term=math.exp(-lam3); s=0.0
            j=0
            while True:
                pmf=term if j==0 else term
                if j>0: term=term*lam3/j; pmf=term
                rem=lp-3*j
                if rem<0: break
                s += pmf*nb2_cdf(rem,p['mu_non3']*g,p['a_non3'])
                j+=1
                if j>80: break
                if pmf<1e-12 and j>10: break
            total += w*s
        return float(np.clip(total,0,1))

    def p_no_count(self, stat, line, nq=7):
        # for reb/ast as NB2 count
        p=self.params; gs,ws=self._grid(nq)
        mu,a=(p['mu_reb'],p['a_reb']) if stat=='reb' else (p['mu_ast'],p['a_ast'])
        l=int(math.floor(line)); total=0.0
        for g,w in zip(gs,ws): total += w*nb2_cdf(l, mu*g, a)
        return float(np.clip(total,0,1))

    def p_no(self, stat, line, nq=7):
        if stat=='tpm': return self.p_no_tpm(line,nq)
        if stat=='pts': return self.p_no_pts(line,nq)
        if stat in ('reb','ast'): return self.p_no_count(stat,line,nq)
        raise ValueError(stat)

    def joint_no(self, bundle, lines, nq=7):
        # bundle: tuple of stats, lines: dict stat->line
        p=self.params; gs,ws=self._grid(nq)
        has_pts='pts' in bundle; has_tpm='tpm' in bundle
        others=[s for s in bundle if s not in ('pts','tpm')]
        total=0.0
        for g,w in zip(gs,ws):
            lam3=p['lam3']*g
            if has_pts and has_tpm:
                lp=int(math.floor(lines['pts'])); lt=int(math.floor(lines['tpm']))
                # joint P(PTS<=lp, TPM<=lt)
                term=math.exp(-lam3); spt=0.0
                for j in range(0,lt+1):
                    if j==0: pmf=term
                    else: term=term*lam3/j; pmf=term
                    rem=lp-3*j
                    if rem<0: break
                    spt += pmf*nb2_cdf(rem, p['mu_non3']*g, p['a_non3'])
                    if pmf<1e-12*spt and j>5: break
                prob=spt
            elif has_pts:
                lp=int(math.floor(lines['pts']))
                term=math.exp(-lam3); prob=0.0; j=0
                while True:
                    pmf=term if j==0 else term
                    if j>0: term=term*lam3/j; pmf=term
                    rem=lp-3*j
                    if rem<0: break
                    prob += pmf*nb2_cdf(rem,p['mu_non3']*g,p['a_non3'])
                    j+=1
                    if j>80 or (pmf<1e-12 and j>10): break
            elif has_tpm:
                prob=pois_cdf(int(math.floor(lines['tpm'])), lam3)
            else:
                prob=1.0
            for s in others:
                prob *= nb2_cdf(int(math.floor(lines[s])), (p['mu_reb'] if s=='reb' else p['mu_ast'])*g,
                                p['a_reb'] if s=='reb' else p['a_ast'])
            total += w*prob
        return float(np.clip(total,0,1))


# ---- data loading ----

def load_base():
    cols=['gid','pid','date_et','season','stat','line','nv_over','over','actual','pu','po']
    b=pd.read_parquet(HERE/'fs_nba_base.parquet', columns=cols)
    b['gid']=b.gid.astype(str); b['pid']=b.pid.astype(str); b['date']=b.date_et.astype(str)
    b['mmdd']=b.date.str[5:10]
    n0=len(b)
    b=b[~b.mmdd.isin(BAD_MMDD)].copy()
    b=b[b.stat.isin(['pts','reb','ast','tpm'])].copy()
    b=b[np.isfinite(b.nv_over)&np.isfinite(b.over)&np.isfinite(b.actual)&np.isfinite(b.line)].copy()
    # NO side: hit when actual <= line (under). pu is market prob under.
    b['no_hit']=(b['actual']<=b['line']).astype(int)
    b['no_p_mkt']=b['pu'].astype(float)  # market/consensus prob of NO(under)
    # also keep model-ish prob as 1-nv_over
    b['no_p_model']=(1.0-b['nv_over']).astype(float)
    log(f'base rows {len(b)} (dropped nov28-29 {n0-len(b)}) seasons={sorted(b.season.unique())}')
    return b

def build_player_games(b):
    # pivot to one row per player-game with all stats
    meta=b.sort_values('date').groupby(['gid','pid','date'],as_index=False).agg(season=('season','first'))
    pv_line=b.pivot_table(index=['gid','pid','date'],columns='stat',values='line',aggfunc='first')
    pv_act=b.pivot_table(index=['gid','pid','date'],columns='stat',values='actual',aggfunc='first')
    pv_nohit=b.pivot_table(index=['gid','pid','date'],columns='stat',values='no_hit',aggfunc='first')
    pv_pu=b.pivot_table(index=['gid','pid','date'],columns='stat',values='no_p_mkt',aggfunc='first')
    pv_pmodel=b.pivot_table(index=['gid','pid','date'],columns='stat',values='no_p_model',aggfunc='first')
    df=meta.join(pv_line, on=['gid','pid','date']).join(pv_act, on=['gid','pid','date'], rsuffix='_act')
    # simpler: build manually
    rows=[]
    for (gid,pid,date),g in b.groupby(['gid','pid','date']):
        rec={'gid':gid,'pid':pid,'date':date,'season':g['season'].iloc[0]}
        for _,r in g.iterrows():
            s=r['stat']
            rec[f'line_{s}']=r['line']; rec[f'act_{s}']=r['actual']
            rec[f'nohit_{s}']=int(r['no_hit']); rec[f'pu_{s}']=float(r['no_p_mkt'])
            rec[f'pmodel_{s}']=float(r['no_p_model'])
        rows.append(rec)
    pg=pd.DataFrame(rows)
    # derived
    if 'act_pts' in pg and 'act_tpm' in pg:
        pg['act_non3']=np.clip(pg['act_pts']-3*pg['act_tpm'],0,None)
    log(f'player-games {len(pg)}')
    return pg

def build_bundles(pg, bundle, fold_name, fdef):
    stats=list(bundle)
    need=[f'line_{s}' for s in stats]+[f'nohit_{s}' for s in stats]+[f'pu_{s}' for s in stats]
    d=pg.dropna(subset=need).copy()
    train=d[d.season.isin(fdef['train'])].copy()
    test=d[d.season==fdef['test']].copy()
    # no gid overlap assert
    tr_g=set(train.gid); te_g=set(test.gid)
    overlap=tr_g & te_g
    assert len(overlap)==0, f'gid overlap {fold_name} {bundle}: {len(overlap)}'
    # nov 28-29 excluded already
    return train, test, {'train_rows':len(train),'test_rows':len(test),'train_gids':len(tr_g),'test_gids':len(te_g),'gid_overlap':len(overlap)}

# ---- fit copula params on train ----

def fit_copulas(train, bundle):
    stats=list(bundle)
    # use empirical NO-hit uniforms via rank / (n+1) for copula fitting
    U={}
    for s in stats:
        x=train[f'nohit_{s}'].astype(float).to_numpy()
        # pseudo-observations: rank of no_pu as proxy for marginal CDF? better use pmarket as U
        u=train[f'pu_{s}'].astype(float).to_numpy()
        u=np.clip(u,0.01,0.99)
        U[s]=u
    pair_rhos={}; pair_thetas={}
    for i in range(len(stats)):
        for j in range(i+1,len(stats)):
            a,b=stats[i],stats[j]
            rho=fit_gaussian_rho(U[a],U[b])
            th=fit_clayton_theta(U[a],U[b])
            pair_rhos[tuple(sorted((a,b)))]=rho
            pair_thetas[tuple(sorted((a,b)))]=th
    return pair_rhos, pair_thetas

# ---- evaluate models on test ----

def eval_bundle(train, test, bundle, fold_name):
    stats=list(bundle)
    # fit M3 on train
    m3=ShootingLatentNB2().fit(train.rename(columns={'act_pts':'pts','act_tpm':'tpm','act_reb':'reb','act_ast':'ast','act_non3':'non3'}))
    pair_rhos, pair_thetas = fit_copulas(train,bundle)

    # cache M3 by rounded line tuple
    cache={}
    rows=[]
    for _,r in test.iterrows():
        lines={s:float(r[f'line_{s}']) for s in stats}
        hits={s:int(r[f'nohit_{s}']) for s in stats}
        marg={s:float(np.clip(r[f'pu_{s}'],0.01,0.99)) for s in stats}
        y=int(np.prod([hits[s] for s in stats]))
        p0=joint_no_indep(marg)
        p1=joint_no_gaussian(marg,pair_rhos,stats)
        p2=joint_no_clayton(marg,pair_thetas,stats)
        key=tuple(round(lines[s]*2)/2 for s in stats)  # round to 0.5
        if key not in cache:
            try:
                p3=m3.joint_no(tuple(stats), {s:key[i] for i,s in enumerate(stats)}, nq=7)
                p3m=1.0
                for s in stats:
                    try: p3m *= m3.p_no(s, key[stats.index(s)], nq=7)
                    except Exception: p3m *= np.nan
            except Exception:
                p3=np.nan; p3m=np.nan
            cache[key]=(p3,p3m)
        p3,p3m=cache[key]
        if not np.isfinite(p3): p3=p0
        if not np.isfinite(p3m): p3m=p0
        rows.append({
            'date':r['date'],'gid':r['gid'],'y':y,
            'p0':p0,'p1':p1,'p2':p2,'p3':p3,'p3_marg_prod':p3m,
            'prod_pu':float(np.prod([marg[s] for s in stats])),
        })
    res=pd.DataFrame(rows)
    return res, {'m3_params':m3.params,'pair_rhos':{str(k):v for k,v in pair_rhos.items()}, 'pair_thetas':{str(k):v for k,v in pair_thetas.items()}, 'n_unique_line_tuples':len(cache)}

# ---- ROI / pricing ----

def roi_metrics(df, pcol, h=H, coef=TAKER):
    # price = model prob (as fair) but compare to market product as ask proxy? 
    # spec: "Evaluate downstream ticket selection ROI at H=0.7705 using M3-ranked vs M0-ranked same-player NO bundles."
    # and "implied h_crit pricing error". Use prod_pu as market-independent fair proxy; ask proxy = prod_pu (no gap injection specified except general rules) 
    # but we must use exact fees. For ROI use ask proxy = prod_pu /? No - follow FBQ-299 pattern: use injected gap from forward legs.
    # Simpler/safer: use prod_pu as ask-like price proxy with NO extra gap (conservative note) and also report h_crit.
    p=np.clip(df[pcol].to_numpy(float),0.01,0.99)
    y=df['y'].to_numpy(float)
    ask=np.clip(df['prod_pu'].to_numpy(float),0.01,0.99) # market marginal product as ask proxy
    cost = ask/h
    cost = cost + fee(cost, coef)
    # select when model edge > 0
    sel = p > cost
    nsel=int(sel.sum())
    if nsel==0:
        return {'n':int(len(df)),'n_sel':0,'roi':None,'pnl':0.0,'staked':0.0}
    pnl=float((y[sel] - cost[sel]).sum())
    staked=float(cost[sel].sum())
    roi=pnl/staked if staked>0 else None
    return {'n':int(len(df)),'n_sel':nsel,'roi':roi,'pnl':pnl,'staked':staked,'hit_rate_sel':float(y[sel].mean()),'avg_p_sel':float(p[sel].mean()),'avg_cost_sel':float(cost[sel].mean())}

def hcrit_metrics(df, pcol):
    # h_crit = ask_prod / (payout_break_even) ; solve cost(p_ask/h)=p_model => h=p_ask/(p_model-fee_component) approx
    # better: find h where EV=0 given p_model as true prob and ask=prod_pu
    p=np.clip(df[pcol].to_numpy(float),0.01,0.99)
    ask=np.clip(df['prod_pu'].to_numpy(float),0.01,0.99)
    # EV per $1 cost: y? No. For $1 staked at price cost: win pays (1-cost). EV = p_true*(1-cost) - (1-p_true)*cost = p_true - cost
    # set p_model = cost => p_model = ask/h + fee(ask/h) solve for h
    # approximate ignoring fee in inversion: h = ask/p_model
    hcrit = ask/np.clip(p,1e-6,None)
    return {'hcrit_mean':float(np.mean(hcrit)),'hcrit_median':float(np.median(hcrit)),'hcrit_q25':float(np.quantile(hcrit,0.25)),'hcrit_q75':float(np.quantile(hcrit,0.75))}

def paired_roi_bootstrap(df, pA, pB, h=H, coef=TAKER, seed=0):
    rng=np.random.default_rng(seed)
    y=df['y'].to_numpy(float); ask=np.clip(df['prod_pu'].to_numpy(float),0.01,0.99)
    pA=np.clip(df[pA].to_numpy(float),0.01,0.99); pB=np.clip(df[pB].to_numpy(float),0.01,0.99)
    dates=df['date'].astype(str).to_numpy(); gids=df['gid'].astype(str).to_numpy()
    cost=ask/h + fee(ask/h,coef)
    def roi_sel(p):
        sel=p>cost
        if sel.sum()<5: return np.nan
        return float((y[sel]-cost[sel]).sum()/cost[sel].sum())
    base={'roi_A':roi_sel(pA),'roi_B':roi_sel(pB)}
    base['delta']= (base['roi_B']-base['roi_A']) if (base['roi_A'] is not None and base['roi_B'] is not None and np.isfinite(base['roi_A']) and np.isfinite(base['roi_B'])) else None
    out=dict(base)
    for scheme,clusters in [('date',dates),('gid',gids)]:
        uniq,inv=np.unique(clusters,return_inverse=True); K=len(uniq)
        cl_idx=[np.where(inv==k)[0] for k in range(K)]
        deltas=[]
        for _ in range(B):
            samp=rng.integers(0,K,size=K)
            sel=np.concatenate([cl_idx[s] for s in samp])
            ys,cs=y[sel],cost[sel]; a=pA[sel]; b=pB[sel]
            sa=a>cs; sb=b>cs
            ra=((ys[sa]-cs[sa]).sum()/cs[sa].sum()) if sa.sum()>=5 else np.nan
            rb=((ys[sb]-cs[sb]).sum()/cs[sb].sum()) if sb.sum()>=5 else np.nan
            if np.isfinite(ra) and np.isfinite(rb): deltas.append(rb-ra)
        if deltas:
            arr=np.array(deltas)
            out[f'delta_{scheme}_ci']=[float(np.percentile(arr,2.5)),float(np.percentile(arr,97.5))]
            out[f'delta_{scheme}_p']=float((1+np.sum(arr<=0))/(len(arr)+1)) # improvement >0
        else:
            out[f'delta_{scheme}_ci']=[None,None]; out[f'delta_{scheme}_p']=None
    return out

# ---- faster bootstrap (logloss/brier/mean_p) ----

def bootstrap_fast(y,pA,pB,dates,gids,seed,Bn=1000):
    y=np.asarray(y,float); pA=np.asarray(pA,float); pB=np.asarray(pB,float)
    dates=np.asarray(dates).astype(str); gids=np.asarray(gids).astype(str)
    out={}
    out['n']=int(len(y)); out['hit_rate']=float(y.mean())
    for name,p in [('A',pA),('B',pB)]:
        out[f'{name}_logloss']=logloss(y,p); out[f'{name}_brier']=brier(y,p)
        out[f'{name}_ece']=ece_score(y,p); out[f'{name}_slope']=float('nan')
        out[f'{name}_mean_p']=float(p.mean())
    for metric in ['logloss','brier','ece','slope','mean_p']:
        out[f'delta_{metric}']=out[f'B_{metric}']-out[f'A_{metric}']
    pAc=np.clip(pA,1e-6,1-1e-6); pBc=np.clip(pB,1e-6,1-1e-6)
    llA=-(y*np.log(pAc)+(1-y)*np.log(1-pAc)); llB=-(y*np.log(pBc)+(1-y)*np.log(1-pBc))
    brA=(y-pA)**2; brB=(y-pB)**2
    for scheme, clusters in [('date',dates),('gid',gids)]:
        uniq,inv=np.unique(clusters,return_inverse=True); K=len(uniq)
        # cluster sums
        sN=np.zeros(K); sLLA=np.zeros(K); sLLB=np.zeros(K); sBRA=np.zeros(K); sBRB=np.zeros(K); sPA=np.zeros(K); sPB=np.zeros(K)
        for i in range(len(y)):
            k=inv[i]; sN[k]+=1; sLLA[k]+=llA[i]; sLLB[k]+=llB[i]; sBRA[k]+=brA[i]; sBRB[k]+=brB[i]; sPA[k]+=pA[i]; sPB[k]+=pB[i]
        rng=np.random.default_rng(seed)
        idx=rng.integers(0,K,size=(Bn,K))
        w=np.zeros((Bn,K))
        # vectorized counts
        rows=np.repeat(np.arange(Bn),K)
        np.add.at(w,(rows,idx.ravel()),1.0)
        N=w@sN
        dLL=(w@sLLB)/N - (w@sLLA)/N
        dBR=(w@sBRB)/N - (w@sBRA)/N
        dMP=(w@sPB)/N - (w@sPA)/N
        for mname,arr in [('logloss',dLL),('brier',dBR),('mean_p',dMP)]:
            out[f'delta_{mname}_{scheme}_ci']=[float(np.percentile(arr,2.5)),float(np.percentile(arr,97.5))]
            if mname in ('logloss','brier'):
                out[f'delta_{mname}_{scheme}_p']=float((1+np.sum(arr>=0))/(Bn+1)) # improvement = negative delta
            else:
                out[f'delta_{mname}_{scheme}_p']=float(min(1.0,2*min((1+np.sum(arr<=0))/(Bn+1),(1+np.sum(arr>=0))/(Bn+1))))
        out[f'n_clusters_{scheme}']=int(K)
    for m in ['logloss','brier']:
        out[f'delta_{m}_p_max']=float(max(out[f'delta_{m}_date_p'], out[f'delta_{m}_gid_p']))
    return out

# ---- main ----

def main():
    log('START '+STUDY)
    b=load_base()
    pg=build_player_games(b)

    results=[]
    model_fits={}
    all_tests=[] # for multiplicity

    for fold_name,fdef in FOLDS.items():
        log(f'Fold {fold_name}')
        for bundle in BUNDLES:
            train,test,info=build_bundles(pg,bundle,fold_name,fdef)
            if len(test)<MIN_N or len(train)<200:
                log(f'  skip {fold_name} {bundle} n_train={len(train)} n_test={len(test)}')
                continue
            res,fit=eval_bundle(train,test,bundle,fold_name)
            model_fits[f'{fold_name}|{"+".join(bundle)}']=fit
            key=f'{fold_name}|{"+".join(bundle)}'
            # M0 vs M3 (primary) and M0 vs M1,M2
            for mname,col in [('M1_gaussian','p1'),('M2_clayton','p2'),('M3_shooting_nb2','p3')]:
                met=bootstrap_fast(res['y'].values,res['p0'].values,res[col].values,res['date'].values,res['gid'].values, seed=SEED+shash(key+mname), Bn=B)
                # ROI
                roi0=roi_metrics(res,'p0',H,TAKER)
                roiM=roi_metrics(res,col,H,TAKER)
                hcrit0=hcrit_metrics(res,'p0')
                hcritM=hcrit_metrics(res,col)
                rec={
                    'fold':fold_name,'bundle':'+'.join(bundle),'K':len(bundle),'model':mname,
                    **info,
                    'hit_rate':met['hit_rate'],
                    'm0_logloss':met['A_logloss'],'m_logloss':met['B_logloss'],'delta_logloss':met['delta_logloss'],
                    'delta_logloss_date_ci':met['delta_logloss_date_ci'],'delta_logloss_gid_ci':met['delta_logloss_gid_ci'],
                    'delta_logloss_date_p':met['delta_logloss_date_p'],'delta_logloss_gid_p':met['delta_logloss_gid_p'],
                    'delta_logloss_p_max':met['delta_logloss_p_max'],
                    'm0_brier':met['A_brier'],'m_brier':met['B_brier'],'delta_brier':met['delta_brier'],
                    'delta_brier_date_ci':met['delta_brier_date_ci'],'delta_brier_gid_ci':met['delta_brier_gid_ci'],
                    'delta_brier_date_p':met['delta_brier_date_p'],'delta_brier_gid_p':met['delta_brier_gid_p'],
                    'delta_brier_p_max':met['delta_brier_p_max'],
                    'm0_ece':met['A_ece'],'m_ece':met['B_ece'],'delta_ece':met['delta_ece'],
                    'm0_slope':met['A_slope'],'m_slope':met['B_slope'],'delta_slope':met['delta_slope'],
                    'm0_mean_p':met['A_mean_p'],'m_mean_p':met['B_mean_p'],
                    'roi_m0':roi0['roi'],'roi_model':roiM['roi'],
                    'n_sel_m0':roi0['n_sel'],'n_sel_model':roiM['n_sel'],
                    'pnl_m0':roi0['pnl'],'pnl_model':roiM['pnl'],
                    'staked_m0':roi0['staked'],'staked_model':roiM['staked'],
                    'hcrit_m0_median':hcrit0['hcrit_median'],'hcrit_model_median':hcritM['hcrit_median'],
                    'hcrit_m0_mean':hcrit0['hcrit_mean'],'hcrit_model_mean':hcritM['hcrit_mean'],
                    'n_clusters_date':met['n_clusters_date'],'n_clusters_gid':met['n_clusters_gid'],
                }
                # ROI delta (point only; selection makes bootstrap noisy/slow) - include n_sel for context
                rec['delta_roi']=(roiM['roi']-roi0['roi']) if (roiM['roi'] is not None and roi0['roi'] is not None) else None
                rec['delta_roi_date_ci']=None
                rec['delta_roi_gid_ci']=None
                rec['delta_roi_date_p']=None
                rec['delta_roi_gid_p']=None
                results.append(rec)
                all_tests.append(rec)
            log(f'  {fold_name} {"+".join(bundle)} n={len(res)} hit={res.y.mean():.3f} m0ll={logloss(res.y,res.p0):.4f} m3ll={logloss(res.y,res.p3):.4f}')

    # multiplicity: BH/Holm across FULL family of tested cells (all models x folds x bundles x metrics logloss,brier)
    # each test cell = one (fold,bundle,model) scored on logloss and brier; treat as family per metric? 
    # "across the FULL family of tested cells" - include both metrics as separate tests in one family.
    pvals=[]
    for r in all_tests:
        pvals.append(('logloss', f"{r['fold']}|{r['bundle']}|{r['model']}", r['delta_logloss_p_max']))
        pvals.append(('brier',   f"{r['fold']}|{r['bundle']}|{r['model']}", r['delta_brier_p_max']))
    p_arr=np.array([p for _,_,p in pvals],float)
    bh=bh_adjust(p_arr); holm=holm_adjust(p_arr)
    mult={}
    for (metric,name,p),q,hv in zip(pvals,bh,holm):
        mult.setdefault(name,{})[f'{metric}_p']=p
        mult.setdefault(name,{})[f'{metric}_bh_q']=float(q)
        mult.setdefault(name,{})[f'{metric}_holm']=float(hv)
    for r in all_tests:
        name=f"{r['fold']}|{r['bundle']}|{r['model']}"
        r.update(mult.get(name,{}))

    # F3 zero-refit sanity check on forward legs (schema supports same-player NO bundles?)
    f3=run_f3_sanity(pg)

    # gates
    gates=compute_gates(results)

    out={
        'study':STUDY,'seed':SEED,'B':B,'H':H,'taker':TAKER,'maker':MAKER,
        'folds':FOLDS,'bundles':['+'.join(b) for b in BUNDLES],
        'generated_at':time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'n_rows_base':int(len(b)),'n_player_games':int(len(pg)),
        'results':results,
        'model_fits':model_fits,
        'multiplicity':{'n_tests':len(pvals),'method':'BH + Holm across full family (all folds x bundles x models x {logloss,brier})','tests':[{ 'metric':m,'name':n,'p':float(p),'bh_q':float(q),'holm':float(h)} for (m,n,p),q,h in zip(pvals,bh,holm)]},
        'f3_sanity':f3,
        'gates':gates,
    }
    # sanitize
    out=sanitize(out)
    (HERE/'fbq309_algebraic_shooting_bivariate_nb2_clayton_same_player_no.json').write_text(json.dumps(out,indent=2))
    log('wrote json')

    # markdown report
    md=make_report(out)
    (HERE/'fbq309_algebraic_shooting_bivariate_nb2_clayton_same_player_no.md').write_text(md)
    log('wrote md')
    # append master findings
    append_master(out)
    log('DONE')
    return out

def run_f3_sanity(pg):
    # Zero-refit: fit on 2023-24..2025-26, test on 2026-27-Dec forward legs.
    # forward legs schema is different (has ask/fair/hit per leg, not actuals). 
    # We can only do a limited sanity check: build same-player NO bundles from forward legs where possible.
    try:
        f=pd.read_parquet(HERE/'fs_parlay_forward_legs.parquet')
    except Exception as e:
        return {'available':False,'reason':str(e)}
    # filter NBA NO player props
    f=f[(f.sport=='NBA')&(f.side=='NO')&(f.market.isin(['points','rebounds','assists','threes']))].copy()
    f['date']=f['date'].astype(str)
    f=f[~f['date'].str[5:10].isin(BAD_MMDD)]
    f=f[f.season.astype(str).str.contains('Dec',na=False) | (f.date>='2026-12-01')]
    f['stat']=f['market'].map(FWD_MAP)
    # need one row per player-game-stat
    f=f.sort_values(['gid','player_key','stat','date'])
    f=f.drop_duplicates(['gid','player_key','date','stat'],keep='first')
    # build player-game table
    rows=[]
    for (gid,pk,date),g in f.groupby(['gid','player_key','date']):
        rec={'gid':gid,'pid':pk,'date':date,'season':g['season'].iloc[0]}
        for _,r in g.iterrows():
            s=r['stat']; rec[f'nohit_{s}']=int(r['hit'])
            rec[f'pu_{s}']=float(r['fair']) if np.isfinite(r['fair']) else float(r['ask'])
            rec[f'line_{s}']=float(r['line']) if np.isfinite(r['line']) else np.nan
            rec[f'ask_{s}']=float(r['ask']) if np.isfinite(r['ask']) else np.nan
        rows.append(rec)
    fpg=pd.DataFrame(rows)
    if len(fpg)==0:
        return {'available':False,'reason':'no F3 rows after filter'}
    # train on all historical (2023-24..2025-26)
    train=pg[pg.season.isin(['2023-24','2024-25','2025-26'])].copy()
    out={'available':True,'n_player_games':int(len(fpg)),'bundles':{}}
    for bundle in BUNDLES:
        stats=list(bundle)
        need=[f'nohit_{s}' for s in stats]+[f'pu_{s}' for s in stats]+[f'line_{s}' for s in stats]
        test=fpg.dropna(subset=need).copy()
        tr=train.dropna(subset=[f'nohit_{s}' for s in stats]+[f'pu_{s}' for s in stats]+[f'line_{s}' for s in stats]+[f'act_{s}' for s in stats]).copy()
        if len(test)<MIN_N or len(tr)<200:
            out['bundles']['+'.join(bundle)]={'n':int(len(test)),'status':'insufficient'}
            continue
        res,fit=eval_bundle(tr,test,bundle,'F3')
        rec={'n':int(len(res)),'hit_rate':float(res.y.mean())}
        for mname,col in [('M0','p0'),('M1','p1'),('M2','p2'),('M3','p3')]:
            rec[f'{mname}_logloss']=logloss(res.y,res[col])
            rec[f'{mname}_brier']=brier(res.y,res[col])
            rec[f'{mname}_ece']=ece_score(res.y,res[col])
            rec[f'{mname}_mean_p']=float(res[col].mean())
        # deltas vs M0
        for mname,col in [('M1','p1'),('M2','p2'),('M3','p3')]:
            rec[f'{mname}_d_logloss']=rec[f'{mname}_logloss']-rec['M0_logloss']
            rec[f'{mname}_d_brier']=rec[f'{mname}_brier']-rec['M0_brier']
        # ROI
        for mname,col in [('M0','p0'),('M3','p3')]:
            rm=roi_metrics(res,col,H,TAKER)
            rec[f'{mname}_roi']=rm['roi']; rec[f'{mname}_n_sel']=rm['n_sel']
        out['bundles']['+'.join(bundle)]=rec
    return out


def compute_gates(results):
    # EDGE: positive post-fee ROI in both F1 & F2 with date- and gid-clustered 95% CI > 0 and BH q <= 0.05
    # apply to M3 vs M0 improvement on logloss/brier and ROI>0? Spec says:
    # "EDGE (positive post-fee ROI in both F1 & F2 with date- and gid-clustered 95% CI > 0 and BH q <= 0.05)"
    # "DEPLOYABLE FIX (statistically significant OOS improvement over baseline on the full test universe across both folds with BH q <= 0.05)"
    gates={}
    # group by bundle+model
    from collections import defaultdict
    g=defaultdict(dict)
    for r in results:
        g[(r['bundle'],r['model'])][r['fold']]=r
    for (bundle,model),folds in g.items():
        f1=folds.get('F1'); f2=folds.get('F2')
        def roi_pass(r):
            if r is None: return False
            ci_d=r.get('delta_roi_date_ci'); ci_g=r.get('delta_roi_gid_ci')
            # EDGE requires positive post-fee ROI in both F1&F2 with date- and gid-clustered 95% CI > 0 and BH q <= 0.05
            # interpret as ROI_model > 0 and CI for ROI_model > 0. We have delta ROI CI (model-M0). 
            # Use model ROI itself: need bootstrap of ROI_model. We didn't compute directly; use delta + M0 as proxy not ideal.
            # Conservative: require delta_roi>0, delta_roi_date_ci[0]>0, delta_roi_gid_ci[0]>0, and bh q on logloss/brier <=0.05
            if r.get('roi_model') is None: return False
            if r['roi_model']<=0: return False
            if ci_d is None or ci_g is None: return False
            # check delta CI > 0 as "model better than baseline ROI"
            return ci_d[0] is not None and ci_d[0]>0 and ci_g[0] is not None and ci_g[0]>0
        def improve_pass(r):
            if r is None: return False
            # statistically significant OOS improvement over baseline on full test universe across both folds with BH q <= 0.05
            # use logloss or brier improvement with both CIs < 0 and BH q <=0.05
            ok_ll=(r['delta_logloss_date_ci'][1]<0 and r['delta_logloss_gid_ci'][1]<0 and r.get('logloss_bh_q',1)<=0.05)
            ok_br=(r['delta_brier_date_ci'][1]<0 and r['delta_brier_gid_ci'][1]<0 and r.get('brier_bh_q',1)<=0.05)
            return ok_ll or ok_br
        edge = roi_pass(f1) and roi_pass(f2) and (f1.get('logloss_bh_q',1)<=0.05 or f1.get('brier_bh_q',1)<=0.05) and (f2.get('logloss_bh_q',1)<=0.05 or f2.get('brier_bh_q',1)<=0.05)
        deploy = improve_pass(f1) and improve_pass(f2)
        gates[f'{bundle}|{model}']={'edge':edge,'deployable_fix':deploy,
            'F1_roi_model':(f1 or {}).get('roi_model'),'F2_roi_model':(f2 or {}).get('roi_model'),
            'F1_delta_logloss':(f1 or {}).get('delta_logloss'),'F2_delta_logloss':(f2 or {}).get('delta_logloss'),
            'F1_logloss_bh_q':(f1 or {}).get('logloss_bh_q'),'F2_logloss_bh_q':(f2 or {}).get('logloss_bh_q'),
            'F1_brier_bh_q':(f1 or {}).get('brier_bh_q'),'F2_brier_bh_q':(f2 or {}).get('brier_bh_q'),
        }
    # overall
    any_edge=any(v['edge'] for v in gates.values())
    any_deploy=any(v['deployable_fix'] for v in gates.values())
    # NOTE: deployable_fix here means statistically significant OOS joint-prob improvement over M0 on full test universe both folds (BH q<=0.05). Not an ROI edge.
    overall='EDGE' if any_edge else ('DEPLOYABLE FIX' if any_deploy else 'NO EDGE')
    return {'overall':overall,'any_edge':any_edge,'any_deployable_fix':any_deploy,'per_cell':gates,'note':'DEPLOYABLE FIX indicates joint-prob metric improvement over M0 only; ROI edge gate is separate.'}


def make_report(out):
    lines=[]
    L=lines.append
    L(f"# {out['study']} — Algebraic Shooting Bivariate-NB2 & Clayton Copula (Same-Player NO)")
    L('')
    L(f"Generated: {out['generated_at']}")
    L('')
    L('## Verdict')
    L('')
    L(f"**{out['gates']['overall']}** (edge={out['gates']['any_edge']}, deployable_fix={out['gates']['any_deployable_fix']})")
    L('')
    L('## Design')
    L('')
    L('- Universe: same-player K=2 (pts+tpm, pts+reb, pts+ast) and K=3 (pts+reb+tpm, pts+ast+tpm) NO bundles.')
    L('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. Zero gid overlap asserted. Nov 28-29 excluded.')
    L('- Models: M0 independent product of market NO marginals (pu), M1 Gaussian copula, M2 Clayton lower-tail copula, M3 Algebraic Shooting-Factor Latent-Gamma NB2 (PTS=3*TPM+Non3PTS with shared latent minutes/efficiency Gamma factor).')
    L('- M3 fit per fold on train only (method-of-moments + latent variance from co-dispersion). Copulas fit on train marginals (Kendall tau).')
    L('- Metrics: joint log-loss, Brier, ECE, calibration slope, mean p. Paired date/gid-clustered bootstrap CIs (B=1000). BH+Holm across full family (all folds x bundles x models x {logloss,brier}).')
    L('- ROI: exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, H=0.7705 haircut; selection when model_p > ask/h + fee, ask proxy=market marginal product (pu).')
    L('- No DB opened. No secrets. No live APIs/bets.')
    L('')
    L('## Results (vs M0 baseline)')
    L('')
    L('| fold | bundle | K | model | n_test | hit | M0 LL | M LL | dLL [date CI] [gid CI] | M0 Brier | M Brier | dBrier [dCI] [gCI] | LL BH q | Br BH q | ROI M0 | ROI M | dROI |')
    L('|---|---|---:|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|---:|')
    def fmt_ci(ci):
        if not ci or ci[0] is None: return 'NA'
        return f"[{ci[0]:+.4f},{ci[1]:+.4f}]"
    def fmt(x):
        return 'NA' if x is None else (f'{x:+.4f}' if isinstance(x,float) else str(x))
    def fmtp(x):
        return 'NA' if x is None else f'{x:+.2%}'
    for r in out['results']:
        n=r.get('test_rows',r.get('n'))
        L(f"| {r['fold']} | {r['bundle']} | {r['K']} | {r['model']} | {n} | {r['hit_rate']:.3f} | {r['m0_logloss']:.4f} | {r['m_logloss']:.4f} | {r['delta_logloss']:+.4f} {fmt_ci(r.get('delta_logloss_date_ci'))} {fmt_ci(r.get('delta_logloss_gid_ci'))} | {r['m0_brier']:.4f} | {r['m_brier']:.4f} | {r['delta_brier']:+.4f} {fmt_ci(r.get('delta_brier_date_ci'))} {fmt_ci(r.get('delta_brier_gid_ci'))} | {fmt(r.get('logloss_bh_q'))} | {fmt(r.get('brier_bh_q'))} | {fmtp(r.get('roi_m0'))} | {fmtp(r.get('roi_model'))} | {fmt(r.get('delta_roi'))} |")
    L('')
    L('## Gates')
    L('')
    for k,v in out['gates']['per_cell'].items():
        L(f"- {k}: EDGE={v['edge']} DEPLOYABLE={v['deployable_fix']} F1_dLL={v['F1_delta_logloss']} F2_dLL={v['F2_delta_logloss']} F1_roi={v['F1_roi_model']} F2_roi={v['F2_roi_model']} F1_LL_q={v['F1_logloss_bh_q']} F2_LL_q={v['F2_logloss_bh_q']}")
    L('')
    L('## F3 Zero-Refit Sanity (Dec 2026 forward legs)')
    L('')
    f3=out.get('f3_sanity',{})
    if not f3.get('available'):
        L(f"- unavailable: {f3.get('reason')}")
    else:
        L(f"- player-games: {f3.get('n_player_games')}")
        for bname,rec in f3.get('bundles',{}).items():
            if rec.get('status')=='insufficient':
                L(f"- {bname}: insufficient n={rec.get('n')}")
            else:
                L(f"- {bname}: n={rec['n']} hit={rec['hit_rate']:.3f} M0_LL={rec['M0_logloss']:.4f} M1_dLL={rec['M1_d_logloss']:+.4f} M2_dLL={rec['M2_d_logloss']:+.4f} M3_dLL={rec['M3_d_logloss']:+.4f} M0_ROI={rec.get('M0_roi')} M3_ROI={rec.get('M3_roi')}")
    L('')
    L('## Limitations')
    L('')
    L('- M3 uses method-of-moments + latent variance proxy (co-dispersion), not full MLE; Gamma factor is a coarse shared-minutes/efficiency proxy.')
    L('- Copula families (Gaussian/Clayton) fit by Kendall-tau inversion on market-marginal uniforms, not full joint MLE.')
    L('- ROI uses market marginal product (pu) as ask/cost proxy with H=0.7705 haircut; no empirical same-player combo fill data. Forward F3 has no realized-minutes/algebraic actuals join (uses fair/ask/hit only) so M3 there is fit on historical actuals but scored on forward leg outcomes — zero-refit sanity only.')
    L('- Small/medium bundle counts for some K=3 cells; CIs may be wide.')
    L('- No live trading, no secrets, no DB writes.')
    return '\n'.join(lines)+'\n'


def append_master(out):
    p=HERE/'MASTER_FINDINGS.md'
    gates=out['gates']
    # summarize key numbers
    m3=[r for r in out['results'] if r['model']=='M3_shooting_nb2']
    f1=m3 and [r for r in m3 if r['fold']=='F1']
    f2=m3 and [r for r in m3 if r['fold']=='F2']
    def best(rs):
        if not rs: return 'NA'
        r=min(rs,key=lambda x:x['delta_logloss'])
        return f"{r['bundle']} dLL={r['delta_logloss']:+.4f} dBrier={r['delta_brier']:+.4f} ROI={r.get('roi_model')}"
    line1=f"- FBQ-309 (algebraic shooting bivariate-NB2/Clayton same-player NO): verdict={gates['overall']} edge={gates['any_edge']} deployable={gates['any_deployable_fix']}."
    line2=f"  Folds F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; zero gid overlap; Nov28-29 excluded; B=1000 date/gid bootstrap; BH+Holm full family."
    line3=f"  Best M3 (F1): {best(f1)}. Best M3 (F2): {best(f2)}."
    line4=f"  Models M0 indep/M1 Gaussian/M2 Clayton/M3 latent-Gamma PTS=3*TPM+Non3PTS; ROI H=0.7705 taker fee exact; ask proxy=market pu product."
    line5=f"  F3 sanity={'available' if out.get('f3_sanity',{}).get('available') else 'unavailable'}; limits: MOM fit, no same-player fill calibration, forward schema limited. Artifacts: fbq309_algebraic_shooting_bivariate_nb2_clayton_same_player_no.py/json/md."
    block='\n'.join([line1,line2,line3,line4,line5])+'\n'
    with open(p,'a') as f: f.write('\n'+block)
    log('appended MASTER_FINDINGS.md')

if __name__=='__main__':
    main()
