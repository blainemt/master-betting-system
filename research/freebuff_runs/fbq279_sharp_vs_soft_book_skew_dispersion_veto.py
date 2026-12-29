#!/usr/bin/env python3
"""FBQ-279: Sharp-vs-Soft Book Directional Skew & Thin-vs-Liquid Book-Count
Decomposition Inside FBQ-259 VETO30.

Research only. Read-only inputs:
  - data/odds_hist.db opened ONLY via URI file:...?mode=ro (prop_lines)
  - research/freebuff_runs/fs_nba_base.parquet (NBA alt-rung panel, as FBQ-259)
  - research/freebuff_runs/fs_parlay_scored_{nhl,nfl}.parquet + contracts/features
  - research/freebuff_runs/fs_parlay_forward_legs.parquet (Dec 2026 real-ask F3)
  - research/freebuff_runs/fbq259_dispersion_risk_veto_and_stake_haircut.json (baseline ref)

All outputs under research/freebuff_runs/ only. No raw prediction dumps retained.
"""
from __future__ import annotations

import json, sqlite3, sys, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

T0=time.time()
HERE=Path('/workspace/master-betting/research/freebuff_runs')
DB='/workspace/master-betting/data/odds_hist.db'
OUT_JSON=HERE/'fbq279_sharp_vs_soft_book_skew_dispersion_veto.json'
OUT_MD=HERE/'fbq279_sharp_vs_soft_book_skew_dispersion_veto.md'
MASTER=HERE/'MASTER_FINDINGS.md'
WORK=HERE/'fbq279_work'
WORK.mkdir(exist_ok=True)

SEED=20261223
B=1000
BAD_MD={'11-28','11-29'}
SPORTS=['NBA','NHL','NFL']
FOLDS=[{'name':'F1','train':['2023-24'],'test':'2024-25'},
       {'name':'F2','train':['2023-24','2024-25'],'test':'2025-26'}]
POOLS=[0.80,0.90]
SMAP={'basketball_nba':'NBA','icehockey_nhl':'NHL','americanfootball_nfl':'NFL'}
# Sharp books present in odds_hist (per prompt: Pinnacle/Circa/Bookmaker/BetOnline when present)
SHARP_BOOKS={'betonlineag'}  # verified: only betonlineag among requested sharp names exists
# Retail/soft = all other books present
RETAIL_BOOKS={'barstool','betmgm','betrivers','bovada','draftkings','fanatics','fanduel',
              'mybookieag','pointsbetus','unibet_us','williamhill_us','wynnbet'}
F_BASE=0.02

def log(m): print(f"[{time.time()-T0:7.1f}s] {m}", flush=True)

def fee_taker(p):
    p=np.clip(np.asarray(p,float),0,1)
    return np.ceil(np.round(0.07*p*(1-p)*100.0,6)-1e-9)/100.0
def fee_maker(p):
    p=np.clip(np.asarray(p,float),0,1)
    return np.ceil(np.round(0.0175*p*(1-p)*100.0,6)-1e-9)/100.0

def bh_q(p):
    p=np.asarray(p,float); n=len(p)
    if n==0: return p
    o=np.argsort(p); r=p[o]*n/np.arange(1,n+1); r=np.minimum.accumulate(r[::-1])[::-1]
    q=np.empty(n); q[o]=np.clip(r,0,1); return q
def holm_q(p):
    p=np.asarray(p,float); n=len(p)
    if n==0: return p
    o=np.argsort(p); a=np.maximum.accumulate((n-np.arange(n))*p[o])
    q=np.empty(n); q[o]=np.clip(a,0,1); return q

def one_sided_p(draws, direction='gt'):
    d=np.asarray(draws,float); d=d[np.isfinite(d)]
    if len(d)==0: return None
    return float((np.sum(d<=0.0)+1)/(len(d)+1)) if direction=='gt' else float((np.sum(d>=0.0)+1)/(len(d)+1))

def ci95(draws):
    d=np.asarray(draws,float); d=d[np.isfinite(d)]
    if len(d)==0: return [None,None]
    lo,hi=np.percentile(d,[2.5,97.5]); return [float(lo),float(hi)]

class ClusterBoot:
    def __init__(self, keys, B=B, seed=SEED):
        keys=np.asarray([str(k) for k in keys])
        self.uniq,self.inv=np.unique(keys,return_inverse=True)
        self.nc=len(self.uniq)
        rng=np.random.default_rng(seed)
        self.draws=rng.integers(0,self.nc,size=(B,self.nc),dtype=np.int32)
    def sums(self, values):
        agg=np.bincount(self.inv, weights=np.asarray(values,float), minlength=self.nc)
        return self.draws @ agg

# Venn-Abers (same as FBQ-259)
def pava_blocks(p,y):
    p=np.asarray(p,float); y=np.asarray(y,float)
    o=np.argsort(p,kind='mergesort'); p,y=p[o],y[o]
    ux,inv=np.unique(p,return_inverse=True)
    cnt=np.bincount(inv,minlength=len(ux)).astype(float)
    sm=np.bincount(inv,weights=y,minlength=len(ux))
    lo,hi,csum,ccnt=[],[],[],[]
    for i in range(len(ux)):
        sy,ct=sm[i],cnt[i]
        while csum and csum[-1]/ccnt[-1] > sy/ct + 1e-15:
            lo.pop(); hi.pop(); sy+=csum.pop(); ct+=ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo=np.asarray(lo,int); hi=np.asarray(hi,int); csum=np.asarray(csum,float); ccnt=np.asarray(ccnt,float)
    return {'ux':ux,'mins':ux[lo],'maxs':ux[hi],'csum':csum,'ccnt':ccnt,'means':csum/ccnt}

def venn_predict_one(blocks,xv,y_new):
    mins,maxs,csum,ccnt,means=blocks['mins'],blocks['maxs'],blocks['csum'],blocks['ccnt'],blocks['means']
    nb=len(means); b=int(np.searchsorted(maxs,xv,side='left'))
    if b<nb and xv>=mins[b]:
        sy=csum[b]+y_new; ct=ccnt[b]+1.0; left,right=b-1,b+1
    else:
        sy=float(y_new); ct=1.0; left,right=b-1,b
    while True:
        m=sy/ct
        if left>=0 and means[left]>m+1e-14: sy+=csum[left]; ct+=ccnt[left]; left-=1; continue
        if right<nb and m>means[right]-1e-14: sy+=csum[right]; ct+=ccnt[right]; right+=1; continue
        break
    return sy/ct

def venn_width(blocks,x):
    xr=np.round(np.asarray(x,float),4); ux=np.unique(xr)
    p0u=np.array([venn_predict_one(blocks,v,0.0) for v in ux])
    p1u=np.array([venn_predict_one(blocks,v,1.0) for v in ux])
    idx=np.searchsorted(ux,xr)
    return np.maximum(p0u[idx],p1u[idx])-np.minimum(p0u[idx],p1u[idx])

# ---- odds_hist features (read-only) ----
def load_dispersion():
    con=sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    q="""select sport,event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price
         from prop_lines
         where sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')"""
    raw=pd.read_sql(q,con)
    con.close()
    raw=raw[(raw['snapshot_ts'].notna())&(raw['commence_time'].notna())].copy()
    raw=raw[raw['snapshot_ts']<=raw['commence_time']].copy()  # strict pre-tip
    a=np.asarray(raw['over_price'],float); b=np.asarray(raw['under_price'],float)
    with np.errstate(divide='ignore',invalid='ignore'):
        po=np.where(a>0,100.0/(a+100.0),(-a)/((-a)+100.0))
        pu=np.where(b>0,100.0/(b+100.0),(-b)/((-b)+100.0))
    raw['pnv']=po/np.maximum(po+pu,1e-9)
    raw['or']=po+pu-1.0
    raw=raw[(raw['or']>-0.05)&(raw['or']<0.5)].copy()
    raw=raw.sort_values('snapshot_ts').drop_duplicates(
        ['sport','event_id','book','market','player','line'], keep='last')
    raw['is_sharp']=raw['book'].isin(SHARP_BOOKS)
    raw['is_retail']=raw['book'].isin(RETAIL_BOOKS)
    keys=['sport','event_id','market','player']
    # vectorized base stats
    g=raw.groupby(keys,sort=False).agg(
        p_cons=('pnv','mean'), std_p=('pnv',lambda x: float(np.std(x,ddof=1)) if len(x)>1 else np.nan),
        n_books=('book','nunique'), min_book_p=('pnv','min'), max_book_p=('pnv','max')).reset_index()
    # IQR via quantiles
    q75=raw.groupby(keys,sort=False)['pnv'].quantile(0.75); q25=raw.groupby(keys,sort=False)['pnv'].quantile(0.25)
    iqr=(q75-q25).rename('iqr_p').reset_index()
    g=g.merge(iqr,on=keys,how='left')
    # sharp/retail means
    sharp=raw[raw['is_sharp']].groupby(keys,sort=False).agg(p_sharp=('pnv','mean'),n_sharp_books=('book','nunique')).reset_index()
    retail=raw[raw['is_retail']].groupby(keys,sort=False).agg(p_retail=('pnv','mean'),n_retail_books=('book','nunique')).reset_index()
    g=g.merge(sharp,on=keys,how='left').merge(retail,on=keys,how='left')
    g['skew_p']=g['p_sharp']-g['p_retail']
    g.loc[~(np.isfinite(g['p_sharp'])&np.isfinite(g['p_retail'])),'skew_p']=np.nan
    g['range_p']=g['max_book_p']-g['min_book_p']
    g['min_minus_mean_p']=g['min_book_p']-g['p_cons']
    g['n_sharp_books']=g['n_sharp_books'].fillna(0).astype(int)
    g['n_retail_books']=g['n_retail_books'].fillna(0).astype(int)
    g['sport']=g['sport'].map(SMAP)
    return g, raw

# ---- panels (FBQ-259 construction) ----
def load_nba_panel():
    b=pd.read_parquet(HERE/'fs_nba_base.parquet')
    parts=[]
    for side,kmax in [('yes',6),('no',8)]:
        for k in range(1,kmax+1):
            pc=f'p_implied_{side}_{k}'
            if pc not in b.columns: continue
            t=b[['event_id','gid','player','market','season','date_et',
                 f'alt_line_{side}_{k}',f'prior_hit_{side}_{k}',pc,f'hit_{side}_{k}']].copy()
            t.columns=['event_id','gid','player','market','season','date','line','p','ask','hit']
            t['side']=side.upper(); t=t[t['p'].notna()&t['ask'].notna()&t['hit'].notna()]
            parts.append(t)
    d=pd.concat(parts,ignore_index=True); d['sport']='NBA'; d['source']='fs_nba_base_alt_rungs'
    return d

def load_parlay_panel(sport, scored_file, contracts_file):
    leg=pd.read_parquet(HERE/'fs_parlay_legs.parquet')
    leg=leg[leg['sport']==sport].copy()
    sc=pd.read_parquet(HERE/scored_file, columns=['leg_id','p_prior'])
    d=leg.merge(sc,on='leg_id',how='left')
    d=d[d['p_prior'].notna()&d['ask'].notna()&d['hit'].notna()].copy()
    d=d.rename(columns={'p_prior':'p'})
    d['player']=d['player_key'].astype(str).str.lower().str.strip()
    c=pd.read_parquet(HERE/contracts_file, columns=['gid','event_id','market','player'])
    c['player']=c['player'].astype(str).str.lower().str.strip()
    cm=c.groupby(['gid','market','player'],as_index=False)['event_id'].first()
    d=d.merge(cm,on=['gid','market','player'],how='left')
    d['source']='fs_parlay_scored'
    return d

def finish_panel(d, disp):
    d=d.copy(); d['date']=d['date'].astype(str).str[:10]
    d=d[~d['date'].str[5:10].isin(BAD_MD)].copy()
    d=d.sort_values('p',ascending=False).drop_duplicates(['sport','gid','player','market','line'],keep='first')
    dp=disp.copy(); dp['player_l']=dp['player'].astype(str).str.lower().str.strip()
    d['player_l']=d['player'].astype(str).str.lower().str.strip()
    d=d.merge(dp[['sport','event_id','market','player_l','std_p','iqr_p','range_p','n_books','p_cons',
                  'p_sharp','p_retail','skew_p','min_book_p','min_minus_mean_p','n_sharp_books','n_retail_books']],
              on=['sport','event_id','market','player_l'],how='left')
    for col in ['ask','p','hit']: d[col]=pd.to_numeric(d[col],errors='coerce')
    d['ask']=np.clip(d['ask'],1e-6,1-1e-6); d['p']=np.clip(d['p'],1e-6,1-1e-6)
    d['fee_t']=fee_taker(d['ask']); d['cost_t']=d['ask']+d['fee_t']
    d['net_t']=d['hit']-d['ask']-d['fee_t']
    d['fee_m']=fee_maker(d['ask']); d['cost_m']=d['ask']+d['fee_m']
    d['net_m']=d['hit']-d['ask']-d['fee_m']
    d['gid_s']=d['sport'].astype(str)+':'+d['gid'].astype(str)
    # liquidity bucket
    d['liq_bucket']=np.where(d['n_books']<=4,'thin',np.where(d['n_books']>=8,'liquid','mid'))
    return d

# ---- VA gate (same as FBQ-259) ----
def add_va_and_gate(panel,pool):
    out_test=[]; train_gated={}; meta=[]
    for sp in SPORTS:
        sp_rows=panel[(panel['sport']==sp)&(panel['p']>=pool)&panel['std_p'].notna()].copy()
        for fold in FOLDS:
            tr=sp_rows[sp_rows['season'].isin(fold['train'])].copy()
            te=sp_rows[sp_rows['season']==fold['test']].copy()
            if len(tr)<50 or len(te)==0:
                meta.append({'sport':sp,'pool':pool,'fold':fold['name'],'n_train':int(len(tr)),'n_test':int(len(te)),'fit':False})
                train_gated[(sp,fold['name'])]=pd.DataFrame(columns=list(tr.columns)+['va_width'])
                continue
            blocks=pava_blocks(tr['p'].to_numpy(float), tr['hit'].to_numpy(float))
            tr_w=venn_width(blocks,tr['p'].to_numpy(float))
            te_w=venn_width(blocks,te['p'].to_numpy(float))
            q80=float(np.nanquantile(tr_w,0.80))
            tr['va_width']=tr_w; te['va_width']=te_w
            tr_g=tr[tr_w<=q80].copy(); te_g=te[te_w<=q80].copy()
            te_g['pool']=pool; te_g['fold']=fold['name']
            train_gated[(sp,fold['name'])]=tr_g
            out_test.append(te_g)
            meta.append({'sport':sp,'pool':pool,'fold':fold['name'],'n_train':int(len(tr)),'n_test':int(len(te)),
                         'fit':True,'va_width_q80':q80,'n_train_gated':int(len(tr_g)),'n_test_gated':int(len(te_g)),
                         'mean_std_p':float(np.nanmean(te_g['std_p'])) if len(te_g) else None,
                         'mean_n_books':float(np.nanmean(te_g['n_books'])) if len(te_g) else None,
                         'pct_has_skew':float(np.nanmean(np.isfinite(te_g['skew_p']))) if len(te_g) else None})
    return (pd.concat(out_test,ignore_index=True) if out_test else pd.DataFrame()), train_gated, meta

# ---- metrics ----
def portfolio_metrics(df, stake):
    s=np.asarray(stake,float); active=s>0
    n_total=int(len(df)); n_active=int(active.sum())
    if n_active==0: return {'n_total':n_total,'n_active':0}
    net=s*df['net_t'].to_numpy(float); cost=s*df['cost_t'].to_numpy(float)
    roi=float(net.sum()/max(cost.sum(),1e-12))
    hit=df['hit'].to_numpy(float); p=df['p'].to_numpy(float)
    brier=float(np.sum(s*(p-hit)**2)/max(s.sum(),1e-12))
    dates=df['date'].astype(str).to_numpy()
    dfe=pd.DataFrame({'date':dates,'net':net,'cost':cost})
    daily=dfe.groupby('date',sort=True).agg(net=('net','sum'),cost=('cost','sum'))
    dret=daily['net'].to_numpy()/np.maximum(daily['cost'].to_numpy(),1e-12)
    sharpe=float(np.mean(dret)/np.std(dret,ddof=1)*np.sqrt(252.0)) if len(dret)>=2 and np.std(dret,ddof=1)>0 else 0.0
    cum=np.cumsum(daily['net'].to_numpy()); peak=np.maximum.accumulate(np.concatenate([[0.0],cum]))[1:]
    dd=float((np.max(peak-cum) if len(cum) else 0.0)/max(cost.sum(),1e-12))
    r=df['net_t'].to_numpy(float)/np.maximum(df['cost_t'].to_numpy(float),1e-12)
    lw=float(np.sum(np.log1p(F_BASE*s*r)))
    return {'n_total':n_total,'n_active':n_active,'n_dates':int(df['date'].nunique()),
            'mean_stake':float(np.mean(s)),'brier':brier,'roi_taker':roi,'sharpe':sharpe,
            'max_drawdown':dd,'logwealth':lw}

def absolute_boot(df, stake, seed=SEED):
    # absolute ROI / sharpe bootstrap for CI>0 gate
    s=np.asarray(stake,float); net=s*df['net_t'].to_numpy(float); cost=s*df['cost_t'].to_numpy(float)
    r=net/np.maximum(cost,1e-12)
    out={}
    for cname,key in [('date',df['date'].astype(str).to_numpy()),('gid',df['gid_s'].astype(str).to_numpy())]:
        b=ClusterBoot(key,B=B,seed=seed)
        bn=b.sums(net); bc=b.sums(cost)
        roi=bn/np.maximum(bc,1e-12)
        out[cname]={'roi':roi}
    # date sharpe
    dfe=pd.DataFrame({'date':df['date'].astype(str).to_numpy(),'net':net,'cost':cost})
    daily=dfe.groupby('date',sort=True).agg(net=('net','sum'),cost=('cost','sum'))
    nd=len(daily)
    if nd>=2:
        rng=np.random.default_rng(seed+17); idx=rng.integers(0,nd,size=(B,nd))
        dn=daily['net'].to_numpy(float); dc=daily['cost'].to_numpy(float)
        dr=dn[idx]/np.maximum(dc[idx],1e-12)
        sh=np.mean(dr,axis=1)/np.maximum(np.std(dr,axis=1,ddof=1),1e-12)*np.sqrt(252.0)
    else: sh=np.zeros(B)
    out['date_sharpe']=sh
    return out

def paired_boot(df, s_policy, s_base, seed=SEED):
    s1=np.asarray(s_policy,float); s0=np.asarray(s_base,float)
    net=df['net_t'].to_numpy(float); cost=df['cost_t'].to_numpy(float)
    r=net/np.maximum(cost,1e-12)
    lw_row=np.log1p(F_BASE*s1*r)-np.log1p(F_BASE*s0*r)
    out={}
    for cname,key in [('date',df['date'].astype(str).to_numpy()),('gid',df['gid_s'].astype(str).to_numpy())]:
        b=ClusterBoot(key,B=B,seed=seed)
        n1=b.sums(s1*net); c1=b.sums(s1*cost); n0=b.sums(s0*net); c0=b.sums(s0*cost)
        out[cname]={'d_roi': n1/np.maximum(c1,1e-12)-n0/np.maximum(c0,1e-12),
                    'd_lw': b.sums(lw_row)}
    dfe=pd.DataFrame({'date':df['date'].astype(str).to_numpy(),
                      'n1':s1*net,'c1':s1*cost,'n0':s0*net,'c0':s0*cost})
    daily=dfe.groupby('date',sort=True).sum()
    nd=len(daily)
    if nd>=2:
        rng=np.random.default_rng(seed+29); idx=rng.integers(0,nd,size=(B,nd))
        def sh(n,c):
            rr=n[idx]/np.maximum(c[idx],1e-12); return np.mean(rr,axis=1)/np.maximum(np.std(rr,axis=1,ddof=1),1e-12)*np.sqrt(252.0)
        out['d_sharpe']=sh(daily['n1'].to_numpy(float),daily['c1'].to_numpy(float))-sh(daily['n0'].to_numpy(float),daily['c0'].to_numpy(float))
    else: out['d_sharpe']=np.zeros(B)
    return out

def sanitize(obj):
    if isinstance(obj,dict): return {k:sanitize(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)): return [sanitize(v) for v in obj]
    if isinstance(obj,(np.floating,float)):
        v=float(obj); return None if not np.isfinite(v) else v
    if isinstance(obj,(np.integer,)): return int(obj)
    if isinstance(obj,(np.bool_,)): return bool(obj)
    if isinstance(obj,np.ndarray): return [sanitize(v) for v in obj.tolist()]
    return obj

def pick_skew_terciles(tr):
    # train-only tercile cutpoints on finite skew
    v=tr['skew_p'].to_numpy(float); v=v[np.isfinite(v)]
    if len(v)<50: return None
    q1,q2=np.quantile(v,[1/3,2/3])
    return {'q1':float(q1),'q2':float(q2)}

def skew_bucket(x, cuts):
    if not np.isfinite(x) or cuts is None: return 'no_skew'
    if x < cuts['q1']: return 'sharp_lt_retail'
    if x > cuts['q2']: return 'sharp_gt_retail'
    return 'aligned'

def liq_bucket(n):
    if not np.isfinite(n): return 'no_books'
    n=int(n)
    if n<=4: return 'thin<=4'
    if n>=8: return 'liquid>=8'
    return 'mid5-7'

def apply_policy(df, policy, params):
    n=len(df)
    s=np.ones(n,float)
    if policy=='BASELINE':
        return s
    std=df['std_p'].to_numpy(float)
    skew=df['skew_p'].to_numpy(float)
    nbooks=df['n_books'].to_numpy(float)
    if policy=='VETO30_STD':
        th=params['std_veto_th']
        s = (std <= th).astype(float)
    elif policy=='VETO30_SKEW_NEG':
        # veto where sharp is below retail (negative skew) in top magnitude? Or veto negative-skew tercile
        # directional skew-veto: veto legs where sharp < retail (adverse) using train tercile
        cuts=params.get('skew_cuts')
        sb=np.array([skew_bucket(x,cuts) for x in skew])
        s = (~(sb=='sharp_lt_retail')).astype(float)
    elif policy=='VETO30_STD_OR_NEGSKEW':
        th=params['std_veto_th']; cuts=params.get('skew_cuts')
        sb=np.array([skew_bucket(x,cuts) for x in skew])
        s = ((std<=th) & (sb!='sharp_lt_retail')).astype(float)
    elif policy=='BOOST_SHARP_GT_RETAIL':
        # keep baseline but boost/keep only sharp>retail? "skew-boosted sizing" - use 1.5x for sharp>retail, 1.0 aligned, 0.5 sharp<retail
        cuts=params.get('skew_cuts')
        sb=np.array([skew_bucket(x,cuts) for x in skew])
        s=np.where(sb=='sharp_gt_retail',1.5,np.where(sb=='aligned',1.0,np.where(sb=='sharp_lt_retail',0.5,1.0)))
    elif policy=='VETO30_STD_AND_BOOST_SKEW':
        th=params['std_veto_th']; cuts=params.get('skew_cuts')
        sb=np.array([skew_bucket(x,cuts) for x in skew])
        base=(std<=th).astype(float)
        mult=np.where(sb=='sharp_gt_retail',1.25,np.where(sb=='aligned',1.0,np.where(sb=='sharp_lt_retail',0.75,1.0)))
        s=base*mult
    elif policy=='VETO30_STD_LIQUID_ONLY':
        th=params['std_veto_th']
        s=((std<=th) & (nbooks>=8)).astype(float)
    elif policy=='VETO30_STD_THIN_ONLY':
        th=params['std_veto_th']
        s=((std<=th) & (nbooks<=4)).astype(float)
    elif policy=='SKEW_POS_ONLY':
        cuts=params.get('skew_cuts')
        sb=np.array([skew_bucket(x,cuts) for x in skew])
        s=(sb=='sharp_gt_retail').astype(float)
    elif policy=='STD_VETO30_OR_THIN':
        # veto if high std OR thin book count
        th=params['std_veto_th']
        s=((std<=th) & (nbooks>=5)).astype(float)
    else:
        raise ValueError(policy)
    return s

POLICIES=['BASELINE','VETO30_STD','VETO30_SKEW_NEG','VETO30_STD_OR_NEGSKEW','BOOST_SHARP_GT_RETAIL','VETO30_STD_AND_BOOST_SKEW','VETO30_STD_LIQUID_ONLY','SKEW_POS_ONLY','STD_VETO30_OR_THIN']

def eval_cell(df, s_policy, s_base, seed):
    met=portfolio_metrics(df,s_policy)
    base=portfolio_metrics(df,s_base)
    absb=absolute_boot(df,s_policy,seed=seed)
    pair=paired_boot(df,s_policy,s_base,seed=seed+1000)
    out={**{f'm_{k}':v for k,v in met.items()}, **{f'base_{k}':v for k,v in base.items()}}
    # absolute CI (for EDGE gate)
    for cname in ['date','gid']:
        roi=absb[cname]['roi']
        out[f'roi_{cname}_mean']=float(np.nanmean(roi))
        out[f'roi_{cname}_ci95']=ci95(roi)
        out[f'roi_{cname}_p_gt0']=one_sided_p(roi,'gt')
    out['sharpe_date_mean']=float(np.nanmean(absb['date_sharpe']))
    out['sharpe_date_ci95']=ci95(absb['date_sharpe'])
    # paired deltas
    for cname in ['date','gid']:
        for k in ['d_roi','d_lw']:
            arr=pair[cname][k]
            out[f'{k}_{cname}_mean']=float(np.nanmean(arr))
            out[f'{k}_{cname}_ci95']=ci95(arr)
            out[f'{k}_{cname}_p_gt0']=one_sided_p(arr,'gt')
    arr=pair['d_sharpe']
    out['d_sharpe_date_mean']=float(np.nanmean(arr)); out['d_sharpe_date_ci95']=ci95(arr); out['d_sharpe_date_p_gt0']=one_sided_p(arr,'gt')
    return out

def main():
    log('load dispersion from odds_hist (read-only)')
    disp, raw_books = load_dispersion()
    log(f'disp rows={len(disp)} sports={disp["sport"].value_counts().to_dict()}')
    log(f'has_skew={disp["skew_p"].notna().sum()} ({disp["skew_p"].notna().mean():.3f}) has_sharp={disp["p_sharp"].notna().sum()}')
    # book inventory
    book_inv = raw_books.groupby('sport')['book'].unique().apply(list).to_dict()
    book_counts = raw_books['book'].value_counts().to_dict()

    log('load panels')
    panels=[load_nba_panel(),
            load_parlay_panel('NHL','fs_parlay_scored_nhl.parquet','fs_nhl_contracts_features.parquet'),
            load_parlay_panel('NFL','fs_parlay_scored_nfl.parquet','fs_nfl_contracts_features.parquet')]
    raw=pd.concat([finish_panel(x,disp) for x in panels], ignore_index=True)
    log(f'panel rows={len(raw)} by sport={raw["sport"].value_counts().to_dict()}')
    # coverage
    cov={}
    for sp in SPORTS:
        s=raw[raw['sport']==sp]
        cov[sp]={'rows':int(len(s)),'std_cov':float(s['std_p'].notna().mean()),'skew_cov':float(s['skew_p'].notna().mean()),
                 'n_books_mean':float(s['n_books'].dropna().mean()) if s['n_books'].notna().any() else None}
    log('coverage: '+json.dumps(cov))

    # overlap checks
    overlap={}
    for sp in SPORTS:
        for fold in FOLDS:
            tr=raw[(raw['sport']==sp)&(raw['season'].isin(fold['train']))]
            te=raw[(raw['sport']==sp)&(raw['season']==fold['test'])]
            ov=len(set(tr['gid_s'])&set(te['gid_s'])); overlap[f'{sp}|{fold["name"]}']=int(ov)
            assert ov==0, f'gid overlap {sp} {fold}'

    # build gated test/train sets
    all_test=[]; train_gated_by_pool={}; va_meta=[]
    for pool in POOLS:
        te, trmap, meta = add_va_and_gate(raw,pool)
        va_meta.extend(meta); train_gated_by_pool[pool]=trmap
        if len(te): all_test.append(te)
    ev=pd.concat(all_test,ignore_index=True) if all_test else pd.DataFrame()
    log(f'gated test rows={len(ev)}')

    # regime splits definitions
    regime_defs = [
        ('ALL','all'),
        ('THIN<=4','thin<=4'),
        ('MID5-7','mid5-7'),
        ('LIQUID>=8','liquid>=8'),
        ('SKEW_NEG_sharp<retail','sharp_lt_retail'),
        ('SKEW_ALIGNED','aligned'),
        ('SKEW_POS_sharp>retail','sharp_gt_retail'),
        ('THIN+SKEW_NEG','thin_neg'),
        ('THIN+SKEW_POS','thin_pos'),
        ('LIQUID+SKEW_NEG','liquid_neg'),
        ('LIQUID+SKEW_POS','liquid_pos'),
        ('MID+SKEW_NEG','mid_neg'),
        ('MID+SKEW_POS','mid_pos'),
    ]

    records=[]; tests=[]
    # evaluate per sport/pool/fold/policy and also regime slices
    for pool in POOLS:
        for fold in FOLDS:
            fname=fold['name']
            # collect train/test per sport
            for tag in SPORTS+['POOLED']:
                if tag=='POOLED':
                    te=ev[(ev['pool']==pool)&(ev['fold']==fname)].copy()
                    tr=pd.concat([train_gated_by_pool[pool][(sp,fname)] for sp in SPORTS],ignore_index=True)
                else:
                    te=ev[(ev['pool']==pool)&(ev['fold']==fname)&(ev['sport']==tag)].copy()
                    tr=train_gated_by_pool[pool][(tag,fname)].copy()
                if len(te)==0 or len(tr)<30: continue
                # params from train only
                std_veto_th=float(np.nanquantile(tr['std_p'].to_numpy(float),0.70)) # top 30% veto
                skew_cuts=pick_skew_terciles(tr)
                params={'std_veto_th':std_veto_th,'skew_cuts':skew_cuts}
                base_s=np.ones(len(te),float)

                # precompute regime masks on test
                sb=np.array([skew_bucket(x,skew_cuts) for x in te['skew_p'].to_numpy(float)])
                lb=np.array([liq_bucket(x) for x in te['n_books'].to_numpy(float)])
                regime_mask={}
                for rname,_ in regime_defs:
                    if rname=='ALL': regime_mask[rname]=np.ones(len(te),dtype=bool)
                    elif rname=='THIN<=4': regime_mask[rname]=lb=='thin<=4'
                    elif rname=='MID5-7': regime_mask[rname]=lb=='mid5-7'
                    elif rname=='LIQUID>=8': regime_mask[rname]=lb=='liquid>=8'
                    elif rname=='SKEW_NEG_sharp<retail': regime_mask[rname]=sb=='sharp_lt_retail'
                    elif rname=='SKEW_ALIGNED': regime_mask[rname]=sb=='aligned'
                    elif rname=='SKEW_POS_sharp>retail': regime_mask[rname]=sb=='sharp_gt_retail'
                    elif rname=='THIN+SKEW_NEG': regime_mask[rname]=(lb=='thin<=4')&(sb=='sharp_lt_retail')
                    elif rname=='THIN+SKEW_POS': regime_mask[rname]=(lb=='thin<=4')&(sb=='sharp_gt_retail')
                    elif rname=='LIQUID+SKEW_NEG': regime_mask[rname]=(lb=='liquid>=8')&(sb=='sharp_lt_retail')
                    elif rname=='LIQUID+SKEW_POS': regime_mask[rname]=(lb=='liquid>=8')&(sb=='sharp_gt_retail')
                    elif rname=='MID+SKEW_NEG': regime_mask[rname]=(lb=='mid5-7')&(sb=='sharp_lt_retail')
                    elif rname=='MID+SKEW_POS': regime_mask[rname]=(lb=='mid5-7')&(sb=='sharp_gt_retail')
                for policy in POLICIES:
                    s_pol=apply_policy(te,policy,params)
                    for rname,_ in regime_defs:
                        mask=regime_mask[rname]
                        if mask.sum()<20: continue
                        sub=te.loc[mask].copy(); sp=s_pol[mask]; sbas=base_s[mask]
                        # evaluate
                        met=portfolio_metrics(sub,sp)
                        bas=portfolio_metrics(sub,sbas)
                        rec={'tag':tag,'pool':pool,'fold':fname,'policy':policy,'regime':rname,
                             'n':int(mask.sum()),'n_train':int(len(tr)),
                             'std_veto_th':std_veto_th,'skew_q1':(skew_cuts or {}).get('q1'),'skew_q2':(skew_cuts or {}).get('q2'),
                             **{f'm_{k}':v for k,v in met.items()},
                             **{f'base_{k}':v for k,v in bas.items()}}
                        # absolute bootstrap for ALL/policy cells and for regime slices
                        absb=absolute_boot(sub,sp,seed=SEED+hash((tag,pool,fname,policy,rname))%100000)
                        for cname in ['date','gid']:
                            roi=absb[cname]['roi']
                            rec[f'roi_{cname}_mean']=float(np.nanmean(roi))
                            rec[f'roi_{cname}_ci95']=ci95(roi)
                            rec[f'roi_{cname}_p_gt0']=one_sided_p(roi,'gt')
                        rec['sharpe_date_mean']=float(np.nanmean(absb['date_sharpe']))
                        rec['sharpe_date_ci95']=ci95(absb['date_sharpe'])
                        # paired delta vs BASELINE (only meaningful when policy != BASELINE)
                        if policy!='BASELINE':
                            pair=paired_boot(sub,sp,sbas,seed=SEED+50000+hash((tag,pool,fname,policy,rname))%100000)
                            for cname in ['date','gid']:
                                for k in ['d_roi','d_lw']:
                                    arr=pair[cname][k]
                                    rec[f'{k}_{cname}_mean']=float(np.nanmean(arr))
                                    rec[f'{k}_{cname}_ci95']=ci95(arr)
                                    rec[f'{k}_{cname}_p_gt0']=one_sided_p(arr,'gt')
                            arr=pair['d_sharpe']
                            rec['d_sharpe_date_mean']=float(np.nanmean(arr)); rec['d_sharpe_date_ci95']=ci95(arr); rec['d_sharpe_date_p_gt0']=one_sided_p(arr,'gt')
                        records.append(rec)
                log(f'done {tag} pool={pool} {fname} n_test={len(te)}')
    log(f'records={len(records)}')

    # multiplicity across all tested policy-vs-baseline regime cells (date cluster primary)
    test_rows=[]
    for r in records:
        if r['policy']=='BASELINE': continue
        # tests: absolute ROI>0 and delta ROI>0 and delta Sharpe>0
        for metric,pname in [('abs_roi_date', r.get('roi_date_p_gt0')),
                             ('abs_roi_gid', r.get('roi_gid_p_gt0')),
                             ('d_roi_date', r.get('d_roi_date_p_gt0')),
                             ('d_sharpe_date', r.get('d_sharpe_date_p_gt0'))]:
            if pname is None: continue
            test_rows.append({'key':(r['tag'],r['pool'],r['fold'],r['policy'],r['regime']), 'metric':metric, 'p':float(pname)})
    ps=np.array([t['p'] for t in test_rows],float) if test_rows else np.array([])
    bq=bh_q(ps) if len(ps) else np.array([]); hq=holm_q(ps) if len(ps) else np.array([])
    for i,t in enumerate(test_rows): t['bh_q']=float(bq[i]); t['holm_q']=float(hq[i])
    qmap={(t['key'],t['metric']):(t['bh_q'],t['holm_q']) for t in test_rows}
    for r in records:
        if r['policy']=='BASELINE': continue
        key=(r['tag'],r['pool'],r['fold'],r['policy'],r['regime'])
        for metric in ['abs_roi_date','abs_roi_gid','d_roi_date','d_sharpe_date']:
            qv=qmap.get((key,metric))
            r[f'bh_{metric}']=qv[0] if qv else None
            r[f'holm_{metric}']=qv[1] if qv else None

    # gate evaluation
    def get_rec(tag,pool,fold,policy,regime):
        for r in records:
            if (r['tag'],r['pool'],r['fold'],r['policy'],r['regime'])==(tag,pool,fold,policy,regime):
                return r
        return None
    def abs_edge_ok(r):
        if not r: return False
        ci=r.get('roi_date_ci95'); cig=r.get('roi_gid_ci95')
        return bool(ci and ci[0] is not None and ci[0]>0 and cig and cig[0] is not None and cig[0]>0 and (r.get('bh_abs_roi_date') is not None) and r['bh_abs_roi_date']<=0.05)
    def delta_ok(r, metric='d_roi_date'):
        if not r: return False
        ci=r.get(f'{metric}_ci95')
        q=r.get(f'bh_{metric}')
        return bool(ci and ci[0] is not None and ci[0]>0 and q is not None and q<=0.05)

    # F3 zero-refit real-ask check on Dec 2026 forward legs
    f3 = build_f3_check(disp, raw_books, train_gated_by_pool)
    log('F3 done')

    # determine EDGE / DEPLOYABLE FIX / NO EDGE
    # EDGE: directional sharp-vs-soft skew + book-count rule achieves strictly positive absolute post-fee ROI (95% date & game CI > 0, BH q<=0.05) in BOTH F1 and F2 AND non-negative on F3 real asks.
    # DEPLOYABLE FIX: beats FBQ-259 undirected VETO30 on both dROI and dSharpe in F1 and F2 (BH q<=0.05)
    edge_cells=[]; fix_cells=[]
    for pool in POOLS:
        for tag in SPORTS+['POOLED']:
            for policy in POLICIES:
                if policy=='BASELINE': continue
                for rname,_ in regime_defs:
                    r1=get_rec(tag,pool,'F1',policy,rname)
                    r2=get_rec(tag,pool,'F2',policy,rname)
                    if not r1 or not r2: continue
                    # EDGE
                    if abs_edge_ok(r1) and abs_edge_ok(r2):
                        f3_ok = f3_nonneg(f3, tag, pool, policy, rname)
                        if f3_ok:
                            edge_cells.append({'tag':tag,'pool':pool,'policy':policy,'regime':rname})
                    # DEPLOYABLE FIX vs VETO30_STD (undirected FBQ-259 baseline)
                    if policy!='VETO30_STD':
                        # compare to VETO30_STD same cell
                        v1=get_rec(tag,pool,'F1','VETO30_STD',rname)
                        v2=get_rec(tag,pool,'F2','VETO30_STD',rname)
                        # need policy to beat VETO30_STD on dROI and dSharpe in F1 and F2
                        # compute delta vs VETO30_STD directly
                        pass
    # compute deployable-fix by direct comparison vs VETO30_STD
    fix_cells = compute_fix_vs_veto30(ev, train_gated_by_pool, records)

    verdict='NO EDGE'
    if edge_cells: verdict='EDGE'
    elif fix_cells: verdict='DEPLOYABLE FIX'

    # but also enforce "directional skew + book-count rule" nature for EDGE
    # filter edge cells to those that use skew or book-count decomposition beyond plain VETO30_STD
    directional_edge=[c for c in edge_cells if c['policy']!='VETO30_STD' or c['regime']!='ALL']
    if not directional_edge and verdict=='EDGE': verdict='DEPLOYABLE FIX' if fix_cells else 'NO EDGE'

    # summary tables for report (key rows)
    key_rows=[]
    for pool in POOLS:
        for tag in ['POOLED','NBA','NHL','NFL']:
            for fold in ['F1','F2']:
                for policy in ['BASELINE','VETO30_STD','VETO30_SKEW_NEG','VETO30_STD_OR_NEGSKEW','BOOST_SHARP_GT_RETAIL','VETO30_STD_AND_BOOST_SKEW','STD_VETO30_OR_THIN','SKEW_POS_ONLY']:
                    for rname in ['ALL','THIN<=4','LIQUID>=8','SKEW_NEG_sharp<retail','SKEW_POS_sharp>retail','LIQUID+SKEW_NEG','LIQUID+SKEW_POS','THIN+SKEW_NEG','THIN+SKEW_POS']:
                        r=get_rec(tag,pool,fold,policy,rname)
                        if r: key_rows.append(r)

    out={
        'study':'FBQ-279',
        'title':'Sharp-vs-Soft Book Directional Skew & Thin-vs-Liquid Book-Count Decomposition Inside FBQ-259 VETO30',
        'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'hypothesis':'Directional sharp-vs-soft skew and book-count liquidity regimes isolate where VETO30 avoids toxic adverse selection vs where sharp-above-retail skew identifies positive-ROI bets.',
        'data':{
            'sources':['data/odds_hist.db (read-only URI file:?mode=ro, table prop_lines)','research/freebuff_runs/fs_nba_base.parquet','research/freebuff_runs/fs_parlay_scored_nhl.parquet','research/freebuff_runs/fs_parlay_scored_nfl.parquet','research/freebuff_runs/fs_nhl_contracts_features.parquet','research/freebuff_runs/fs_nfl_contracts_features.parquet','research/freebuff_runs/fs_parlay_forward_legs.parquet','research/freebuff_runs/fbq259_dispersion_risk_veto_and_stake_haircut.json'],
            'panel_rows':int(len(raw)),
            'panel_by_sport':raw['sport'].value_counts().to_dict(),
            'coverage':cov,
            'dispersion_rows':int(len(disp)),
            'dispersion_has_skew':int(disp['skew_p'].notna().sum()),
            'book_inventory_counts':book_counts,
            'sharp_books_present_used':sorted(list(SHARP_BOOKS & set(book_counts.keys()))),
            'sharp_books_requested_missing':['Pinnacle','Circa','Bookmaker'],
            'retail_books_used':sorted(list(RETAIL_BOOKS & set(book_counts.keys()))),
            'pre_tip_filter':'snapshot_ts <= commence_time (strict); latest snapshot per (sport,event_id,book,market,player,line)',
            'overround_filter':'overround in (-0.05,0.5)',
        },
        'setup':{
            'folds':FOLDS,'pools':POOLS,'bad_md':sorted(list(BAD_MD)),
            'gate':'Venn-Abers IVAP width fitted on train rows only; keep va_width <= train q80; finite std_p required (FBQ-259 reproduction)',
            'policies':POLICIES,
            'veto30_def':'VETO30_STD = abstain when std_p > train-fold 70th percentile (top 30%)',
            'skew_def':'skew_p = p_sharp_mean - p_retail_mean over no-vig implied probs per book at player main line (latest pre-tip snapshot per book-line)',
            'liq_buckets':{'thin':'n_books<=4','mid':'5<=n_books<=7','liquid':'n_books>=8'},
            'skew_buckets':'train-fold terciles of skew_p (sharp<retail / aligned / sharp>retail); no_skew when missing',
            'fees':{'taker':'ceil(0.07*p*(1-p)*100)/100','maker':'ceil(0.0175*p*(1-p)*100)/100'},
            'bootstrap':'paired date-clustered and gid-clustered percentile 95% CIs, B=1000; date-clustered Sharpe delta',
            'multiplicity':'Benjamini-Hochberg + Holm across all policy-vs-baseline regime tests (abs ROI date/gid, dROI date, dSharpe date)',
            'overlap_checks':overlap,
            'f3':'zero-refit Dec 2026 real-ask forward legs (fs_parlay_forward_legs.parquet) using F2 train thresholds/terciles; NBA/NHL only (no NFL forward rows); dispersion joined via event_id from contracts features',
        },
        'va_gate_meta':va_meta,
        'verdict':{
            'label':verdict,
            'edge_cells':edge_cells,
            'fix_cells':fix_cells,
            'n_tests':len(test_rows),
            'n_bh_le_005':int(np.sum(bq<=0.05)) if len(bq) else 0,
            'n_holm_le_005':int(np.sum(hq<=0.05)) if len(hq) else 0,
            'min_bh_q':float(np.min(bq)) if len(bq) else None,
        },
        'f3_real_ask':f3,
        'key_records':key_rows,
        'all_records_count':len(records),
        # keep full records but compact? may be large; store
        'records':records,
        'tests_summary':{'n':len(test_rows),'n_bh_005':int(np.sum(bq<=0.05)) if len(bq) else 0},
        'limitations':[
            'Only betonlineag matched requested sharp books; Pinnacle/Circa/Bookmaker absent in odds_hist. Sharp-vs-soft is betonlineag vs remaining retail books.',
            'Dispersion/skew computed at (event,market,player) across books using latest pre-tip snapshot per book-line (FBQ-259-compatible grouping); not re-quoted per alt line.',
            'Historical asks are market-implied proxies, not executable Kalshi asks (except F3 real-ask rows).',
            'NHL/NFL sample sizes small in gated folds; CIs wide.',
            'F3 forward legs lack NFL and have limited NHL; F3 is zero-refit secondary sanity check only.',
            'No raw prediction dumps retained.',
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(out), indent=2, default=str))
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024/1024:.2f} MB)')

    write_report(out)
    append_master(out)
    log('done')


def f3_nonneg(f3, tag, pool, policy, regime):
    # look up F3 row; require non-negative ROI (point estimate) and not materially negative? 
    # Gate states "non-negative on F3 real asks" - use point estimate >= -small epsilon
    rows=f3.get('rows',[])
    for r in rows:
        if (r.get('tag')==tag and r.get('pool')==pool and r.get('policy')==policy and r.get('regime')==regime):
            v=r.get('m_roi_taker')
            return v is not None and v >= -1e-6
    # if regime not present, be conservative
    # try ALL regime
    for r in rows:
        if (r.get('tag')==tag and r.get('pool')==pool and r.get('policy')==policy and r.get('regime')=='ALL'):
            v=r.get('m_roi_taker')
            return v is not None and v >= -1e-6
    return False

def build_f3_check(disp, raw_books, train_gated_by_pool):
    # zero-refit: use F2 train thresholds (train 2023-24..2024-25) applied to Dec 2026 forward legs
    # Need to join forward legs to odds_hist dispersion via event_id. Forward legs don't have event_id.
    # We can join via contracts features? forward legs have gid,player_key,market - use contracts mapping from NHL/NBA contracts files.
    try:
        fwd=pd.read_parquet(HERE/'fs_parlay_forward_legs.parquet')
    except Exception as e:
        return {'error':str(e),'rows':[]}
    # only NBA/NHL have forward rows
    fwd=fwd[fwd['sport'].isin(['NBA','NHL'])].copy()
    # map to event_id via contracts
    maps=[]
    for sport, cf in [('NBA','fs_nba_base.parquet'),('NHL','fs_nhl_contracts_features.parquet')]:
        if sport=='NBA':
            b=pd.read_parquet(HERE/cf, columns=['event_id','gid','player','market'])
            b['sport']='NBA'; b['player_l']=b['player'].astype(str).str.lower().str.strip()
            maps.append(b[['sport','gid','market','player_l','event_id']].drop_duplicates())
        else:
            c=pd.read_parquet(HERE/cf, columns=['gid','event_id','market','player'])
            c['sport']='NHL'; c['player_l']=c['player'].astype(str).str.lower().str.strip()
            maps.append(c[['sport','gid','market','player_l','event_id']].drop_duplicates())
    em=pd.concat(maps,ignore_index=True)
    fwd['player_l']=fwd['player_key'].astype(str).str.lower().str.strip()
    d=fwd.merge(em,on=['sport','gid','market','player_l'],how='left')
    # join dispersion
    dp=disp.copy(); dp['player_l']=dp['player'].astype(str).str.lower().str.strip()
    d=d.merge(dp[['sport','event_id','market','player_l','std_p','iqr_p','range_p','n_books','p_cons',
                  'p_sharp','p_retail','skew_p','min_book_p','min_minus_mean_p','n_sharp_books','n_retail_books']],
              on=['sport','event_id','market','player_l'],how='left')
    d['date']=d['date'].astype(str).str[:10]
    d=d[~d['date'].str[5:10].isin(BAD_MD)].copy()
    d['ask']=pd.to_numeric(d['ask'],errors='coerce').clip(1e-6,1-1e-6)
    # use f_p_model as p proxy? or ask as proxy; forward has f_p_model and ask
    d['p']=pd.to_numeric(d.get('f_p_model',d['ask']),errors='coerce')
    d['p']=d['p'].fillna(d['ask']).clip(1e-6,1-1e-6)
    d['hit']=pd.to_numeric(d['hit'],errors='coerce')
    d=d[d['std_p'].notna() & d['hit'].notna()].copy()
    d['fee_t']=fee_taker(d['ask']); d['cost_t']=d['ask']+d['fee_t']; d['net_t']=d['hit']-d['ask']-d['fee_t']
    d['gid_s']=d['sport'].astype(str)+':'+d['gid'].astype(str)
    rows=[]
    for pool in POOLS:
        for tag in SPORTS+['POOLED']:
            # use F2 train params (train 2023-24..2024-25)
            if tag=='POOLED':
                tr=pd.concat([train_gated_by_pool[pool][(sp,'F2')] for sp in SPORTS],ignore_index=True)
                te=d[d['p']>=pool].copy()
            else:
                tr=train_gated_by_pool[pool].get((tag,'F2'),pd.DataFrame())
                te=d[(d['sport']==tag)&(d['p']>=pool)].copy()
            if len(tr)<30 or len(te)==0: continue
            # VA gate from F2 train
            blocks=pava_blocks(tr['p'].to_numpy(float),tr['hit'].to_numpy(float))
            tr_w=venn_width(blocks,tr['p'].to_numpy(float))
            q80=float(np.nanquantile(tr_w,0.80))
            te_w=venn_width(blocks,te['p'].to_numpy(float))
            te=te[te_w<=q80].copy()
            if len(te)<10: continue
            std_veto_th=float(np.nanquantile(tr['std_p'].to_numpy(float),0.70))
            skew_cuts=pick_skew_terciles(tr)
            params={'std_veto_th':std_veto_th,'skew_cuts':skew_cuts}
            sb=np.array([skew_bucket(x,skew_cuts) for x in te['skew_p'].to_numpy(float)])
            lb=np.array([liq_bucket(x) for x in te['n_books'].to_numpy(float)])
            regime_mask={'ALL':np.ones(len(te),dtype=bool),
                         'THIN<=4':lb=='thin<=4','LIQUID>=8':lb=='liquid>=8','MID5-7':lb=='mid5-7',
                         'SKEW_NEG_sharp<retail':sb=='sharp_lt_retail','SKEW_POS_sharp>retail':sb=='sharp_gt_retail',
                         'SKEW_ALIGNED':sb=='aligned'}
            base_s=np.ones(len(te),float)
            for policy in POLICIES:
                sp=apply_policy(te,policy,params)
                for rname,mask in regime_mask.items():
                    if mask.sum()<10: continue
                    sub=te.loc[mask].copy(); ssub=sp[mask]; bsub=base_s[mask]
                    met=portfolio_metrics(sub,ssub)
                    rows.append({'tag':tag,'pool':pool,'policy':policy,'regime':rname,
                                 'n':int(mask.sum()),'n_active':met.get('n_active'),
                                 'm_roi_taker':met.get('roi_taker'),'m_sharpe':met.get('sharpe'),
                                 'm_brier':met.get('brier'),'m_logwealth':met.get('logwealth'),
                                 'base_roi_taker':portfolio_metrics(sub,bsub).get('roi_taker')})
    return {'note':'Zero-refit secondary: F2 train thresholds/VA applied to Dec 2026 real-ask forward legs. No NFL forward rows. Uses f_p_model as p for VA gate/pool; ask is real Kalshi ask.',
            'n_rows_total':int(len(d)),'n_rows_by_sport':d['sport'].value_counts().to_dict() if len(d) else {},
            'rows':rows}

def compute_fix_vs_veto30(ev, train_gated_by_pool, records):
    # direct paired comparison: policy vs VETO30_STD on same rows/regime
    # We need to compute this from ev; for simplicity compute for key regimes/tags
    fix=[]
    for pool in POOLS:
        for tag in ['POOLED','NBA']:
            for policy in ['VETO30_STD_OR_NEGSKEW','BOOST_SHARP_GT_RETAIL','VETO30_STD_AND_BOOST_SKEW','STD_VETO30_OR_THIN','VETO30_SKEW_NEG']:
                for rname in ['ALL','LIQUID>=8','THIN<=4']:
                    ok_folds=0; details=[]
                    for fold in FOLDS:
                        fname=fold['name']
                        if tag=='POOLED':
                            te=ev[(ev['pool']==pool)&(ev['fold']==fname)].copy()
                            tr=pd.concat([train_gated_by_pool[pool][(sp,fname)] for sp in SPORTS],ignore_index=True)
                        else:
                            te=ev[(ev['pool']==pool)&(ev['fold']==fname)&(ev['sport']==tag)].copy()
                            tr=train_gated_by_pool[pool][(tag,fname)].copy()
                        if len(te)<30 or len(tr)<30: continue
                        std_veto_th=float(np.nanquantile(tr['std_p'].to_numpy(float),0.70))
                        skew_cuts=pick_skew_terciles(tr); params={'std_veto_th':std_veto_th,'skew_cuts':skew_cuts}
                        sb=np.array([skew_bucket(x,skew_cuts) for x in te['skew_p'].to_numpy(float)])
                        lb=np.array([liq_bucket(x) for x in te['n_books'].to_numpy(float)])
                        if rname=='ALL': mask=np.ones(len(te),dtype=bool)
                        elif rname=='LIQUID>=8': mask=lb=='liquid>=8'
                        elif rname=='THIN<=4': mask=lb=='thin<=4'
                        else: mask=np.ones(len(te),dtype=bool)
                        if mask.sum()<30: continue
                        sub=te.loc[mask].copy()
                        s_pol=apply_policy(sub,policy,params)
                        s_v30=apply_policy(sub,'VETO30_STD',params)
                        pair=paired_boot(sub,s_pol,s_v30,seed=SEED+7777)
                        d_roi=pair['date']['d_roi']; d_sh=pair['d_sharpe']
                        # need BH q<=0.05 for both dROI and dSharpe in both folds
                        details.append({'fold':fname,'n':int(mask.sum()),
                                        'd_roi_mean':float(np.nanmean(d_roi)),'d_roi_ci95':ci95(d_roi),'d_roi_p':one_sided_p(d_roi),
                                        'd_sh_mean':float(np.nanmean(d_sh)),'d_sh_ci95':ci95(d_sh),'d_sh_p':one_sided_p(d_sh)})
                    if len(details)==2:
                        # BH across these 4 tests (2 folds * 2 metrics) locally
                        ps=[details[0]['d_roi_p'],details[0]['d_sh_p'],details[1]['d_roi_p'],details[1]['d_sh_p']]
                        qs=bh_q(np.array(ps))
                        for i,k in enumerate(['d_roi_q','d_sh_q','d_roi_q2','d_sh_q2']):
                            pass
                        d0,d1=details[0],details[1]
                        d0['d_roi_bh']=float(qs[0]); d0['d_sh_bh']=float(qs[1]); d1['d_roi_bh']=float(qs[2]); d1['d_sh_bh']=float(qs[3])
                        def ok(dk):
                            return (dk['d_roi_ci95'][0] is not None and dk['d_roi_ci95'][0]>0 and dk['d_roi_bh']<=0.05 and
                                    dk['d_sh_ci95'][0] is not None and dk['d_sh_ci95'][0]>0 and dk['d_sh_bh']<=0.05)
                        if ok(d0) and ok(d1):
                            fix.append({'tag':tag,'pool':pool,'policy':policy,'regime':rname,'vs':'VETO30_STD','details':details})
    return fix

def write_report(out):
    L=[]; A=L.append
    A('# FBQ-279 — Sharp-vs-Soft Book Directional Skew & Thin-vs-Liquid Book-Count Decomposition Inside FBQ-259 VETO30')
    A('')
    A('## Hypothesis')
    A(out['hypothesis'])
    A('')
    A('## Data / Method')
    A('- Sources (read-only): `data/odds_hist.db` via `file:/workspace/master-betting/data/odds_hist.db?mode=ro` (`prop_lines`), `fs_nba_base.parquet`, `fs_parlay_scored_nhl/nfl.parquet`, `fs_nhl/nfl_contracts_features.parquet`, `fs_parlay_forward_legs.parquet` (F3), FBQ-259 JSON reference.')
    A('- Folds (fixed, zero gid overlap asserted): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. F3 = Dec 2026 real-ask forward legs, zero-refit (F2 train thresholds).')
    A('- VA gate (FBQ-259 reproduction): Venn-Abers IVAP width fitted on train rows only; keep `va_width <= train q80`; pools p>=0.80/0.90; finite `std_p` required.')
    A('- Cross-book features (pre-tip `snapshot_ts <= commence_time`, latest per book-line, overround -0.05..0.5, no-vig implied prob): `std_p`, `iqr_p`, `n_books`, `p_cons`, `p_sharp` (mean over sharp books), `p_retail` (mean over retail books), `skew_p = p_sharp-p_retail`, `min_book_p - p_cons`.')
    A(f"- Sharp books present/used: {out['data']['sharp_books_present_used']}; requested missing: {out['data']['sharp_books_requested_missing']}. Retail books used: {len(out['data']['retail_books_used'])} books.")
    A('- Policies: BASELINE; VETO30_STD (top 30% std_p, train quantile); VETO30_SKEW_NEG (veto sharp<retail tercile); VETO30_STD_OR_NEGSKEW; BOOST_SHARP_GT_RETAIL (1.5/1.0/0.5 by skew tercile); VETO30_STD_AND_BOOST_SKEW; VETO30_STD_LIQUID_ONLY; SKEW_POS_ONLY; STD_VETO30_OR_THIN.')
    A('- Regimes: ALL, thin<=4, mid5-7, liquid>=8, skew terciles, and 2x3 intersections.')
    A('- Stats: paired date- and gid-clustered 95% bootstrap CIs (B=1000), one-sided p for >0; BH + Holm across all policy-vs-baseline regime tests. Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`.')
    A('')
    A('## Coverage / Sanity')
    A(f"- Panel rows: {out['data']['panel_rows']} by sport {out['data']['panel_by_sport']}")
    A(f"- Dispersion rows: {out['data']['dispersion_rows']}; has skew: {out['data']['dispersion_has_skew']}")
    A(f"- Gid overlap checks (must be 0): {out['setup']['overlap_checks']}")
    A('')
    A('| sport | rows | std_cov | skew_cov | mean_n_books |')
    A('|---|---:|---:|---:|---:|')
    for sp,v in out['data']['coverage'].items():
        A(f"| {sp} | {v['rows']} | {v['std_cov']:.3f} | {v['skew_cov']:.3f} | { (v['n_books_mean'] or 0):.2f} |")
    A('')
    A('## Key Results (POOL 0.90, ALL regime)')
    A('| tag | fold | policy | regime | n | ROI% taker | ROI date CI% | Sharpe | dROI vs base date CI% | dSharpe date CI | BH(absROI date) | BH(dROI date) | BH(dSharpe date) |')
    A('|---|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|')
    def fmt_ci(ci,scale=100):
        if not ci or ci[0] is None: return 'NA'
        return f"[{ci[0]*scale:+.3f},{ci[1]*scale:+.3f}]"
    def fmt_q(q):
        return 'NA' if q is None else f"{q:.4f}"
    for r in out['key_records']:
        if r['pool']!=0.90 or r['regime']!='ALL': continue
        if r['tag'] not in ('POOLED','NBA','NHL','NFL'): continue
        if r['policy'] not in ('BASELINE','VETO30_STD','VETO30_STD_OR_NEGSKEW','BOOST_SHARP_GT_RETAIL','VETO30_STD_AND_BOOST_SKEW','STD_VETO30_OR_THIN'): continue
        A(f"| {r['tag']} | {r['fold']} | {r['policy']} | {r['regime']} | {r.get('m_n_active',r.get('n'))} | { (r.get('m_roi_taker') or 0)*100:+.3f} | {fmt_ci(r.get('roi_date_ci95'))} | { (r.get('m_sharpe') or 0):+.3f} | {fmt_ci(r.get('d_roi_date_ci95'))} | {fmt_ci(r.get('d_sharpe_date_ci95'),1)} | {fmt_q(r.get('bh_abs_roi_date'))} | {fmt_q(r.get('bh_d_roi_date'))} | {fmt_q(r.get('bh_d_sharpe_date'))} |")
    A('')
    A('## Key Results (POOL 0.90, Regime slices)')
    A('| tag | fold | policy | regime | n | ROI% taker | ROI date CI% | Sharpe | dROI vs base date CI% | dSharpe date CI | BH(absROI date) |')
    A('|---|---|---|---|---:|---:|---|---:|---|---|---:|')
    for r in out['key_records']:
        if r['pool']!=0.90 or r['regime']=='ALL': continue
        if r['tag'] not in ('POOLED','NBA'): continue
        if r['policy'] not in ('BASELINE','VETO30_STD','VETO30_STD_OR_NEGSKEW','STD_VETO30_OR_THIN','SKEW_POS_ONLY'): continue
        A(f"| {r['tag']} | {r['fold']} | {r['policy']} | {r['regime']} | {r.get('m_n_active',r.get('n'))} | { (r.get('m_roi_taker') or 0)*100:+.3f} | {fmt_ci(r.get('roi_date_ci95'))} | { (r.get('m_sharpe') or 0):+.3f} | {fmt_ci(r.get('d_roi_date_ci95'))} | {fmt_ci(r.get('d_sharpe_date_ci95'),1)} | {fmt_q(r.get('bh_abs_roi_date'))} |")
    A('')
    A('## F3 Zero-Refit Real-Ask (Dec 2026) — secondary')
    f3=out['f3_real_ask']
    A(f"- note: {f3.get('note')}")
    A(f"- rows after join/gate inputs: {f3.get('n_rows_total')} by sport {f3.get('n_rows_by_sport')}")
    A('')
    A('| tag | pool | policy | regime | n | n_active | ROI% taker | base ROI% | Sharpe |')
    A('|---|---:|---|---|---:|---:|---:|---:|---:|')
    for r in f3.get('rows',[]):
        if r.get('tag') not in ('POOLED','NBA','NHL'): continue
        if r.get('regime') not in ('ALL','LIQUID>=8','THIN<=4','SKEW_POS_sharp>retail'): continue
        if r.get('policy') not in ('BASELINE','VETO30_STD','VETO30_STD_OR_NEGSKEW','STD_VETO30_OR_THIN','SKEW_POS_ONLY'): continue
        A(f"| {r['tag']} | {r['pool']} | {r['policy']} | {r['regime']} | {r.get('n')} | {r.get('n_active')} | {((r.get('m_roi_taker') or 0)*100):+.3f} | {((r.get('base_roi_taker') or 0)*100):+.3f} | {((r.get('m_sharpe') or 0)):+.3f} |")
    A('')
    A('## Verdict')
    v=out['verdict']
    A(f"- **{v['label']}**")
    A(f"- EDGE cells (abs ROI CI>0 both folds, BH q<=0.05, F3 non-negative): {v['edge_cells']}")
    A(f"- DEPLOYABLE FIX cells (beats VETO30_STD on dROI+dSharpe both folds, BH q<=0.05): {v['fix_cells']}")
    A(f"- tests: {v['n_tests']}, BH<=0.05: {v['n_bh_le_005']}, Holm<=0.05: {v['n_holm_le_005']}, min BH q: {v['min_bh_q']}")
    A('')
    A('## Limitations')
    for x in out['limitations']: A(f'- {x}')
    OUT_MD.write_text('\n'.join(L) + '\n')
    log(f'wrote {OUT_MD}')

def append_master(out):
    v=out['verdict']
    # 5-line verified summary
    lines=[]
    lines.append(f"FBQ-279 Sharp-vs-Soft Skew+BookCount VETO30 ({out['timestamp'][:10]}): verdict={v['label']}; tests={v['n_tests']} BH<=0.05={v['n_bh_le_005']} minBH={v['min_bh_q']}; sharp=betonlineag only (Pinnacle/Circa/Bookmaker absent).")
    # pick key NBA 0.90 ALL rows
    def get(tag,pool,fold,policy,regime):
        for r in out['key_records']:
            if (r['tag'],r['pool'],r['fold'],r['policy'],r['regime'])==(tag,pool,fold,policy,regime): return r
        return None
    for fold in ['F1','F2']:
        b=get('NBA',0.90,fold,'BASELINE','ALL'); v30=get('NBA',0.90,fold,'VETO30_STD','ALL'); comb=get('NBA',0.90,fold,'VETO30_STD_OR_NEGSKEW','ALL')
        if b and v30:
            lines.append(f"  NBA p>=0.90 {fold} ALL: BASE ROI={b['m_roi_taker']*100:+.3f}% n={b.get('m_n_active')} | VETO30_STD ROI={v30['m_roi_taker']*100:+.3f}% dROI={((v30['m_roi_taker']-b['m_roi_taker'])*100):+.3f}% dSh={v30.get('d_sharpe_date_mean')} | VETO30_STD_OR_NEGSKEW ROI={(comb['m_roi_taker']*100 if comb else float('nan')):+.3f}%")
    # F3
    f3=out['f3_real_ask']
    f3pool = [r for r in f3.get('rows',[]) if r['tag']=='POOLED' and r['pool']==0.90 and r['regime']=='ALL' and r['policy'] in ('BASELINE','VETO30_STD','VETO30_STD_OR_NEGSKEW')]
    f3s='; '.join([f"{r['policy']} ROI={ (r.get('m_roi_taker') or 0)*100:+.2f}% n={r.get('n_active')}" for r in f3pool])
    lines.append(f"  F3 Dec2026 real-ask zero-refit POOLED p>=0.90 ALL: {f3s if f3s else 'no rows'}")
    lines.append(f"  EDGE cells={v['edge_cells'][:3]} FIX cells={v['fix_cells'][:3]} (directional skew uses betonlineag-vs-retail; pre-tip only; F3 secondary).")
    # append
    with MASTER.open('a') as f:
        f.write('\n'+'\n'.join(lines)+'\n')
    log('appended MASTER_FINDINGS')

if __name__=='__main__':
    main()
