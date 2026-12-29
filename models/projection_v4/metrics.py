"""Push-conditional distributions and paired date-cluster inference."""
import numpy as np
import pandas as pd
from scipy.stats import nbinom,poisson,norm
from odds_hist.report import bh,comparison

SEED=20261021

def probability(mu,line,alpha=0.,kind='nb',residuals=None):
    mu=np.maximum(np.asarray(mu,float),1e-6);line=np.asarray(line,float)
    if kind=='empirical':
        r=np.sort(np.asarray(residuals,float)); scale=np.sqrt(np.maximum(mu,1))
        # Yard values are integer: exclude the integer push atom, including in EDF.
        over=1-np.searchsorted(r,(np.floor(line)+.5-mu)/scale,side='right')/len(r)
        under=np.searchsorted(r,(np.ceil(line)-.5-mu)/scale,side='left')/len(r)
    else:
        dist=poisson(mu) if kind=='poisson' or alpha<=1e-8 else nbinom(1/alpha,1/(1+alpha*mu))
        over=dist.sf(np.floor(line));under=dist.cdf(np.ceil(line)-1)
    return np.clip(over/np.maximum(over+under,1e-12),1e-6,1-1e-6)

def loss(y,p):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))

def cluster_ci(dates,values,counts=None,reps=5000,transform=None):
    """Resample whole dates; ratio estimator preserves row-weighted point metric."""
    f=pd.DataFrame({'date':np.asarray(dates),'v':np.asarray(values,float)})
    f['n']=1. if counts is None else np.asarray(counts,float)
    a=f.groupby('date')[['v','n']].sum().to_numpy()
    if len(a)<2:return None
    rng=np.random.default_rng(SEED);out=[]
    for start in range(0,reps,250):
        ix=rng.integers(len(a),size=(min(250,reps-start),len(a)));s=a[ix].sum(axis=1)
        out.extend((s[:,0]/np.maximum(s[:,1],1e-12)).tolist())
    if transform:out=transform(np.array(out))
    return np.quantile(out,[.025,.975]).tolist()

def decompose(actual,opportunity,projected_opportunity,rate):
    y,o,p,r=map(lambda x:np.asarray(x,float),(actual,opportunity,projected_opportunity,rate))
    good=o>0
    mse=float(np.mean((y-p*r)**2));oo=float(np.mean((y-o*r)**2))
    oracle_rate=np.divide(y,o,out=np.zeros_like(y),where=good)
    rr=float(np.mean((y-p*oracle_rate)**2))
    return dict(mse=mse,oracle_opportunity_mse=oo,oracle_rate_mse=rr,opportunity_drop=mse-oo,rate_drop=mse-rr,opportunity_share=(mse-oo)/mse if mse else None,oracle_rate_undefined_zero_opportunity=int((~good).sum()))

def score(d,candidate):
    if d.empty:return {'n':0,'p_value':1.,'lift':None,'ci95':None,'bets':0,'roi':None,'roi_ci95':None}
    p=d[candidate].to_numpy();y=d.y.to_numpy();m=d.market_p.to_numpy()
    out=comparison(d[['date','y','market_p',candidate]].to_dict('records'),candidate)
    diff=loss(y,m)-loss(y,p);bd=(y-m)**2-(y-p)**2
    out.update(logloss=float(loss(y,p).mean()),market_logloss=float(loss(y,m).mean()),brier=float(np.mean((y-p)**2)),market_brier=float(np.mean((y-m)**2)),row_weighted_lift=float(diff.mean()),bootstrap_ci95=cluster_ci(d.date,diff),brier_lift=float(bd.mean()),brier_ci95=cluster_ci(d.date,bd))
    b=d[d.modal & ((d[candidate]-d.market_p).abs()>=.03)]
    over=b[candidate]>b.market_p;win=(b.y.astype(bool)==over)
    profit=np.where(win,np.where(over,b.over_decimal,b.under_decimal)-1,-1)
    out.update(bets=len(b),roi=float(profit.mean()) if len(b) else None,roi_ci95=cluster_ci(b.date,profit) if len(b) else None)
    return out
