#!/usr/bin/env python3
import json, math, os, time, warnings, glob, re
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
BASE=Path('/workspace/master-betting'); RUN=BASE/'research/freebuff_runs'
WORK=RUN/'fbq_ac1230_1_work'; WORK.mkdir(exist_ok=True)
ENTRY=RUN/'fbq_fs_20261228_1733_0019_work/entry_panel.parquet'
CBB_GAMES=BASE/'data/cbb/games.parquet'
PBOX26=BASE/'data/cbb/player_box_2026.parquet'; PBOX27=BASE/'data/cbb/player_box_2027.parquet'
TBOX26=BASE/'data/cbb/team_box_2026.parquet'; TBOX27=BASE/'data/cbb/team_box_2027.parquet'
QTL_GLOB=str(BASE/'research/model_continuous/quote_time_log/log/snap_*.parquet')
SEED=20261230; rng=np.random.default_rng(SEED); B=2000; EPS=1e-9

def log(m): print(f'[fix {time.strftime("%H:%M:%S")}] {m}', flush=True)
def fee_per_dollar(p):
    p=np.clip(np.asarray(p,dtype=float),0.0,1.0)
    cents=np.round(0.07*(1.0/np.where(p>0,p,1))*p*(1.0-p)*100.0,6)
    return np.ceil(cents)/100.0
def factorize_clusters(cl):
    codes,_=pd.factorize(pd.Series(cl).astype(str)); return codes,int(pd.Series(codes).nunique())
def cluster_stats(x, cl, B=B):
    x=np.asarray(x,dtype=float); ok=np.isfinite(x); x=x[ok]; cl=pd.Series(cl).iloc[np.where(ok)[0]]
    n=len(x)
    if n==0: return dict(n=0,C=0,val=np.nan,ci_lo=np.nan,ci_hi=np.nan,t=np.nan,p=np.nan,se=np.nan)
    codes,C=factorize_clusters(cl); val=float(x.mean())
    if C<2: return dict(n=n,C=C,val=val,ci_lo=np.nan,ci_hi=np.nan,t=np.nan,p=np.nan,se=np.nan)
    s=np.bincount(codes,weights=x-val,minlength=C)
    var=(C/(C-1))*float(np.sum(s*s))/(n*n); se=float(np.sqrt(max(var,0.0)))
    tval=val/se if se>0 else np.nan
    pval=float(2*stats.t.sf(abs(tval),C-1)) if np.isfinite(tval) else np.nan
    sums=np.bincount(codes,weights=x,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    idx=rng.integers(0,C,size=(B,C)); bs=sums[idx].sum(axis=1)/cnts[idx].sum(axis=1)
    lo,hi=np.nanpercentile(bs,[2.5,97.5])
    return dict(n=n,C=C,val=val,ci_lo=float(lo),ci_hi=float(hi),t=float(tval),p=pval,se=se)
def bh_holm(pvals):
    p=np.asarray(pvals,float); m=int(np.isfinite(p).sum()); q=np.full_like(p,np.nan); h=np.full_like(p,np.nan)
    if m==0: return q,h
    order=np.argsort(np.where(np.isfinite(p),p,1.0))
    prev=1.0
    for rank in range(m,0,-1):
        idx=order[rank-1]
        if not np.isfinite(p[idx]): continue
        prev=min(prev,p[idx]*m/rank); q[idx]=prev
    prevh=0.0
    for rank,idx in enumerate(order[:m],start=1):
        if not np.isfinite(p[idx]): continue
        prevh=max(prevh,p[idx]*(m-rank+1)); h[idx]=min(1.0,prevh)
    return q,h

def eval_side(df, mask, side='YES', label=''):
    d=df.loc[mask].copy()
    if len(d)==0: return dict(label=label,side=side,n=0,games=0,dates=0,hit=np.nan,ask=np.nan,roi=np.nan,roi_ci_lo=np.nan,roi_ci_hi=np.nan,t_date=np.nan,p_date=np.nan,t_game=np.nan,p_game=np.nan)
    y=pd.to_numeric(d['y'],errors='coerce'); ask=pd.to_numeric(d['yes_ask' if side=='YES' else 'no_ask'],errors='coerce')
    ok=y.notna()&ask.notna()&(ask>0)&(ask<1); d=d.loc[ok]; y=y.loc[ok].astype(float); ask=ask.loc[ok].astype(float)
    if side=='NO': y=1.0-y
    fee=fee_per_dollar(ask.values); pnl=(y.values-ask.values)/ask.values - fee; denom=1.0+fee
    roi_val=float(pnl.sum()/denom.sum()) if denom.sum()>0 else np.nan
    per_bet=pnl/denom
    ds=cluster_stats(per_bet,d['sd'].astype(str).values); gs=cluster_stats(per_bet,d['game_key'].astype(str).values)
    return dict(label=label,side=side,n=int(len(d)),games=int(d['game_key'].nunique()),dates=int(d['sd'].nunique()),hit=float(y.mean()),ask=float(ask.mean()),roi=roi_val,roi_ci_lo=ds['ci_lo'],roi_ci_hi=ds['ci_hi'],t_date=ds['t'],p_date=ds['p'],t_game=gs['t'],p_game=gs['p'])

def norm_name(s):
    s=str(s)
    for ch in ["\u2018","\u2019","\u02bb","\u02bc"]: s=s.replace(ch,"'")
    s=s.lower().replace('&',' ').replace('-',' ')
    s=re.sub(r"[^a-z0-9 ]"," ",s); s=re.sub(r"\band\b","",s); s=re.sub(r"\bst\b","state",s)
    return re.sub(r"\s+"," ",s).strip()
ALIAS={"appalachian state":"app state","university at albany":"ualbany","seattle":"seattle u","southeastern louisiana":"se louisiana","iu indy":"iu indianapolis","grambling state":"grambling","nicholls state":"nicholls","southern university":"southern","central connecticut state":"central connecticut","tennessee martin":"ut martin","american":"american university","miami fl":"miami","new orleans":"lsu new orleans","usc upstate":"south carolina upstate","penn":"pennsylvania","louisiana monroe":"ul monroe","saint marys":"saint mary's"}
def kn(x): n=norm_name(x); return ALIAS.get(n,n)
