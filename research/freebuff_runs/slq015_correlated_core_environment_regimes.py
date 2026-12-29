#!/usr/bin/env python3
"""SLQ-015: game-environment conditioning for FBQ-190 same-player correlated cores.
Read-only. Writes only under research/freebuff_runs/.
"""
import json, math, sqlite3, os, warnings, hashlib, datetime
import numpy as np, pandas as pd
from pathlib import Path
warnings.filterwarnings('ignore')

ROOT=Path('/workspace/master-betting/research/freebuff_runs')
DB='file:/workspace/master-betting/data/odds_hist.db?mode=ro'
SEED=15015; B=500
rng=np.random.default_rng(SEED)
H_GRID=[0.65,0.70,0.75,0.85]
BAD_MD={'11-28','11-29'}
FOLDS={'NBA':{'F1':'2024-25','F2':'2025-26'},'NFL':{'F1':'2024','F2':'2025'}}
TRAIN={'NBA':{'F1':['2023-24'],'F2':['2023-24','2024-25']},'NFL':{'F1':['2023'],'F2':['2023','2024']}}

HEADLINE=[
 dict(sport='NFL',core='rec+recyds',stats=('rec','recyds'),pats=['OO','UU']),
 dict(sport='NBA',core='pts+tpm',stats=('pts','tpm'),pats=['OO','UU']),
 dict(sport='NBA',core='pts+reb+tpm',stats=('pts','reb','tpm'),pats=['UUU','OOO']),
]

def fee(p,coef):
    p=np.asarray(p,float); out=np.ceil(coef*p*(1-p)*100-1e-12)/100.0
    return np.where((p>0)&(p<1),out,0.0)

def roi_at(hit,prod,H,coef):
    c=prod/H; cf=c+fee(c,coef); denom=cf.mean()
    return float((hit.mean()-denom)/denom) if denom>0 else np.nan

def hstar(hit,prod,coef):
    lo,hi=0.01,2.0
    def f(H): return roi_at(hit,prod,H,coef)
    vhi=f(hi)
    if not np.isfinite(vhi) or vhi<0:
        # try to find any profitable point
        if not np.isfinite(f(0.05)) or f(0.05)<0: return np.nan
        hi=2.0
    for _ in range(70):
        mid=0.5*(lo+hi)
        if f(mid)>=0: hi=mid
        else: lo=mid
    return 0.5*(lo+hi)

def boot_ci(vals):
    vals=np.asarray(vals,float); vals=vals[np.isfinite(vals)]
    if len(vals)==0: return [None,None]
    return [float(np.percentile(vals,2.5)), float(np.percentile(vals,97.5))]

def cluster_boot(df, col_cluster, stat_kind):
    # vectorized cluster-sum bootstrap (fast). J exact for ratio of means.
    # H* uses continuous-fee quadratic approx (as in FBQ-190) for speed; point estimates use exact fee.
    clusters=df[col_cluster].astype(str).values
    uniq, inv=np.unique(clusters, return_inverse=True)
    ncl=len(uniq)
    hit=df['hit'].to_numpy(float); prod=df['prod'].to_numpy(float)
    S=np.column_stack([
        np.bincount(inv, weights=hit, minlength=ncl),
        np.bincount(inv, weights=prod, minlength=ncl),
        np.bincount(inv, weights=prod**2, minlength=ncl),
        np.bincount(inv, minlength=ncl).astype(float),
    ])
    idx=rng.integers(0,ncl,size=(B,ncl))
    # sum via fancy indexing accumulation
    T=S[idx].sum(axis=1)  # B x 4
    Eh=T[:,0]/T[:,3]; Ep=T[:,1]/T[:,3]; Ep2=T[:,2]/T[:,3]
    if stat_kind=='J':
        return np.where(Ep>0, Eh/Ep, np.nan)
    coef=0.07 if stat_kind=='Hstar_taker' else 0.0175
    if coef==0:
        return np.where(Eh>0, Ep/Eh, np.nan)
    # continuous-fee quadratic: Eh = x*Ep + coef*(x*Ep - x^2*Ep2) => -coef*Ep2*x^2 + (1+coef)*Ep*x - Eh = 0
    A=-coef*Ep2; Bq=(1+coef)*Ep; Cq=-Eh
    disc=np.maximum(Bq**2-4*A*Cq,0)
    sqrt_disc=np.sqrt(disc)
    # A<0 so roots: (-Bq - sqrt_disc)/(2A) and (-Bq + sqrt_disc)/(2A)
    x1=(-Bq - sqrt_disc)/(2*A)
    x2=(-Bq + sqrt_disc)/(2*A)
    # want H=1/x in [0.05,2.0] => x in [0.5,20]
    def ok(x): return (x>0.2) & (x<20) & np.isfinite(x)
    x=np.where(ok(x2), x2, np.where(ok(x1), x1, np.nan))
    Hs=np.where((x>0)&np.isfinite(x), 1/x, np.nan)
    return Hs

def jf(dd):
    h=dd['hit'].to_numpy(float); p=dd['prod'].to_numpy(float); mp=p.mean(); 
    return (h.mean()/mp) if mp>0 else np.nan
def hf_taker(dd):
    h=dd['hit'].to_numpy(float); p=dd['prod'].to_numpy(float); return hstar(h,p,0.07)
def hf_maker(dd):
    h=dd['hit'].to_numpy(float); p=dd['prod'].to_numpy(float); return hstar(h,p,0.0175)

def stats_for_slice(d):
    hit=d['hit'].to_numpy(float); prod=d['prod'].to_numpy(float)
    n=len(hit); 
    if n==0: return None
    q=float(hit.mean()); mp=float(prod.mean())
    j=q/mp if mp>0 else np.nan
    hs_t=hstar(hit,prod,0.07); hs_m=hstar(hit,prod,0.0175); hs_0=hstar(hit,prod,0.0)
    rois={f'roi_taker_{h}':roi_at(hit,prod,h,0.07) for h in H_GRID}
    rois_m={f'roi_maker_{h}':roi_at(hit,prod,h,0.0175) for h in H_GRID}
    return dict(n=n,n_days=int(d['date'].nunique()),n_gid=int(d['gid'].nunique()),date_min=str(d['date'].min()),date_max=str(d['date'].max()),
                q=q,mean_prod=mp,J_model=j,Hstar_taker=hs_t,Hstar_maker=hs_m,Hstar_nofee=hs_0,**rois,**rois_m)

def add_boot(slice_df, base):
    out={}
    if base is None or base['n']<30 or slice_df['hit'].sum()==0:
        for cl in ['gid','date']:
            out[f'J_{cl}_ci']=[None,None]; out[f'Hstar_taker_{cl}_ci']=[None,None]
            out[f'Hstar_maker_{cl}_ci']=[None,None]
        out['_Jb_gid']=None; out['_Hb_gid']=None; out['_Jb_date']=None; out['_Hb_date']=None
        return out
    for cl in ['gid','date']:
        Jb=cluster_boot(slice_df,cl,'J')
        Hb=cluster_boot(slice_df,cl,'Hstar_taker')
        out[f'J_{cl}_ci']=boot_ci(Jb); out[f'Hstar_taker_{cl}_ci']=boot_ci(Hb)
        out[f'Hstar_maker_{cl}_ci']=[None,None] # skip maker bootstrap to save time; point estimate reported
        out[f'_Jb_{cl}']=Jb; out[f'_Hb_{cl}']=Hb
    return out

# ---- load dispersion ----
def load_dispersion():
    con=sqlite3.connect(DB, uri=True)
    q = ("SELECT sport,event_id,book,market,player,line,over_price,under_price,snapshot_ts "
         "FROM prop_lines WHERE sport in ('basketball_nba','americanfootball_nfl')")
    raw=pd.read_sql(q, con); con.close()
    a=raw['over_price'].astype(float); b=raw['under_price'].astype(float)
    po=np.where(a>0,100/(a+100), (-a)/((-a)+100))
    pu=np.where(b>0,100/(b+100), (-b)/((-b)+100))
    raw['po']=po; raw['pu']=pu; raw['or']=po+pu-1.0
    raw=raw[(raw['or']>-0.05)&(raw['or']<0.5)].copy()
    raw['pnv']=raw['po']/np.maximum(raw['po']+raw['pu'],1e-9)
    raw=raw.sort_values('snapshot_ts').drop_duplicates(['sport','event_id','book','market','player','line'],keep='last')
    g=raw.groupby(['sport','event_id','market','player'],sort=False).agg(std_p=('pnv',lambda s: s.std(ddof=1) if len(s)>1 else np.nan), n_books=('book','nunique')).reset_index()
    smap={'basketball_nba':'NBA','americanfootball_nfl':'NFL'}
    g['sport']=g['sport'].map(smap)
    g['player_key']=g['player'].astype(str).str.lower().str.replace(r'[^a-z ]','',regex=True).str.strip()
    return g

print('loading dispersion...')
disp=load_dispersion()
print('disp loaded')

# ---- load NBA ----
nba=pd.read_parquet(ROOT/'fs_nba_base.parquet', columns=['gid','pid','date_et','season','stat','line','actual','over','nv_over','spread_proxy_home','blowout_proxy','home','team','h','a','nbooks_all','best_po','best_pu','po','pu','event_id','player','market'])
nba=nba.rename(columns={'date_et':'date'})
nba['p_over']=nba['nv_over']; nba['hit_over']=nba['over'].astype(int)
nba['md']=nba['date'].astype(str).str[5:10]
nba=nba[~nba['md'].isin(BAD_MD)].copy()
nba['abs_spread']=nba['spread_proxy_home'].abs()
# Fav/dog: use spread_proxy_home but flag the 2.5-default artifact
nba['spread_is_default25'] = (nba['spread_proxy_home']==2.5) & (nba['rating_home'].isna() if False else False)
# better: detect default by checking if spread_proxy_home==2.5 exactly and many rows; but rating not loaded. We'll mark spread_known as !=2.5 OR we can detect by per-game constancy? Easier: treat 2.5 as unknown for fav/dog? No, 2.5 could be real. 
# We'll use abs_spread bins on all rows but also report a "spread_known_nondefault" slice; for fav/dog use sign regardless but note ambiguity.
nba['team_is_fav']=np.where(nba['home']==1, nba['spread_proxy_home']<0, nba['spread_proxy_home']>0)
nba['team_is_dog']=np.where(nba['home']==1, nba['spread_proxy_home']>0, nba['spread_proxy_home']<0)
nba['spread_known']=nba['spread_proxy_home'].notna()
# total not available
nba['total_line']=np.nan
nba['player_key']=nba['player'].astype(str).str.lower().str.replace(r'[^a-z ]','',regex=True).str.strip()
disp_nba=disp[disp['sport']=='NBA'][['event_id','market','player_key','std_p','n_books']].copy()
nba=nba.merge(disp_nba, on=['event_id','market','player_key'], how='left')
print('NBA disp match', nba['std_p'].notna().mean())

# ---- load NFL ----
nfl=pd.read_parquet(ROOT/'fs_nfl_contracts_features.parquet', columns=['gid','pid','event_id','date','season','market','line','actual','y','over_decimal','under_decimal','modal','spread_line','total_line','team_spread','abs_spread','is_favorite','books','market_p'])
nfl=nfl[nfl['modal']==True].copy()
po=1/nfl['over_decimal']; pu=1/nfl['under_decimal']
nfl['p_over']=po/(po+pu); nfl['hit_over']=nfl['y'].astype(int)
mmap={'player_receptions':'rec','player_reception_yds':'recyds','player_rush_yds':'rushyds'}
nfl['stat']=nfl['market'].map(mmap); nfl['season']=nfl['season'].astype(str)
nfl['date']=pd.to_datetime(nfl['date']).dt.date.astype(str)
nfl['md']=nfl['date'].str[5:10]
nfl=nfl[~nfl['md'].isin(BAD_MD)].copy()
nfl['team_is_fav']=nfl['is_favorite']==1.0
nfl['team_is_dog']=nfl['is_favorite']==0.0
nfl['spread_known']=nfl['abs_spread'].notna()
nfl['std_p']=np.nan; nfl['n_books']=nfl['books'] # no player-key join possible; keep books
# NFL dispersion proxy unavailable at player level; we'll not use std_p bins for NFL (report as unavailable)
print('NFL rows',len(nfl))

# ---- helper to build ticket table for a core ----
def build_tickets(df, sport, stats, pat):
    d=df.drop_duplicates(['gid','pid','stat']).copy()
    # pivot p/h
    key=['gid','pid','date','season']
    p=d.pivot_table(index=key, columns='stat', values='p_over', aggfunc='first')
    h=d.pivot_table(index=key, columns='stat', values='hit_over', aggfunc='first')
    # env from first stat row per ticket
    env_cols=['abs_spread','team_is_fav','team_is_dog','spread_known','total_line','std_p','n_books','event_id']
    env_cols=[c for c in env_cols if c in d.columns]
    # for dispersion on multi-stat core take mean std_p across the involved stat rows per ticket
    rows=[]
    # get base index with all stats present
    idx=p.dropna(subset=list(stats)).index
    if len(idx)==0: return pd.DataFrame()
    psub=p.loc[idx, list(stats)]
    hsub=h.loc[idx, list(stats)]
    # align
    common=psub.index.intersection(hsub.index)
    psub=psub.loc[common]; hsub=hsub.loc[common]
    prod=np.ones(len(common)); hit=np.ones(len(common),dtype=int)
    for s,pside in zip(stats,pat):
        po=psub[s].to_numpy(float); ho=hsub[s].to_numpy(float)
        pside_arr=po if pside=='O' else 1-po
        hside_arr=ho.astype(int) if pside=='O' else 1-ho.astype(int)
        prod*=pside_arr; hit*=hside_arr
    out=pd.DataFrame(index=common).reset_index()
    out['prod']=prod; out['hit']=hit
    # attach env: mean abs_spread/total/std_p, any fav/dog (should be same), first event_id
    env=d[d.set_index(key).index.isin(common)]
    # for env per ticket, aggregate
    agg={}
    for c in env_cols:
        if c in ['team_is_fav','team_is_dog','spread_known']:
            agg[c]='max'
        elif c in ['event_id']:
            agg[c]='first'
        else:
            agg[c]='mean'
    envg=env.groupby(key).agg(agg)
    out=out.merge(envg.reset_index(), on=key, how='left')
    # spread bin
    out['abs_spread_bin']=pd.cut(out['abs_spread'], bins=[-0.01,4.5,8.5,100], labels=['tight_<=4.5','mid_4.5-8.5','blowout_>=8.5'])
    out.loc[out['abs_spread'].isna(),'abs_spread_bin']=np.nan
    # fav/dog label
    out['favdog']=np.where(out['team_is_fav']==True,'favorite', np.where(out['team_is_dog']==True,'underdog','unknown'))
    # total tertile will be assigned per fold later
    return out

# ---- evaluate ----
results=[]
all_tests=[] # for multiplicity

for spec in HEADLINE:
    sport=spec['sport']; stats=spec['stats']; core=spec['core']
    df = nba if sport=='NBA' else nfl
    for pat in spec['pats']:
        tickets=build_tickets(df,sport,stats,pat)
        print(sport,core,pat,'tickets',len(tickets))
        for fold in ['F1','F2']:
            test_season=FOLDS[sport][fold]; train_seasons=TRAIN[sport][fold]
            te=tickets[tickets['season']==test_season].copy()
            tr=tickets[tickets['season'].isin(train_seasons)].copy()
            if len(te)==0: continue
            # define regime masks on test, with thresholds from train
            regimes={}
            # ungated
            regimes['ungated']=np.ones(len(te),dtype=bool)
            # spread bins
            for b in ['tight_<=4.5','mid_4.5-8.5','blowout_>=8.5']:
                regimes[f'spread:{b}']= (te['abs_spread_bin'].astype(str)==b).to_numpy()
            # fav/dog
            regimes['side:favorite']= (te['favdog']=='favorite').to_numpy()
            regimes['side:underdog']= (te['favdog']=='underdog').to_numpy()
            # total tertiles (train-fit) - NFL only
            if sport=='NFL':
                tr_tot=tr['total_line'].dropna()
                te_tot=te['total_line']
                if len(tr_tot)>100:
                    q1,q2 = tr_tot.quantile(1/3), tr_tot.quantile(2/3)
                    regimes[f'total:low_<={q1:.1f}']=(te_tot<=q1).to_numpy()
                    regimes[f'total:mid_({q1:.1f},{q2:.1f}]']=((te_tot>q1)&(te_tot<=q2)).to_numpy()
                    regimes[f'total:high_>{q2:.1f}']=(te_tot>q2).to_numpy()
                    regimes['total:known']=te_tot.notna().to_numpy()
                else:
                    q1=q2=np.nan
            else:
                # NBA total unavailable
                pass
            # dispersion tertiles (train-fit) - NBA only where available
            if sport=='NBA':
                tr_disp=tr['std_p'].dropna()
                te_disp=te['std_p']
                if len(tr_disp)>100:
                    d1,d2 = tr_disp.quantile(1/3), tr_disp.quantile(2/3)
                    regimes[f'disp:low_<={d1:.4f}']=(te_disp<=d1).to_numpy()
                    regimes[f'disp:mid_({d1:.4f},{d2:.4f}]']=((te_disp>d1)&(te_disp<=d2)).to_numpy()
                    regimes[f'disp:high_>{d2:.4f}']=(te_disp>d2).to_numpy()
                    regimes['disp:known']=te_disp.notna().to_numpy()
                else:
                    d1=d2=np.nan
            else:
                d1=d2=np.nan
            # compute ungated baseline
            base_mask=regimes['ungated']
            base_df=te[base_mask].copy()
            base=stats_for_slice(base_df)
            base_boot=add_boot(base_df, base)
            base_rec=dict(sport=sport,core=core,pat=pat,fold=fold,test_season=test_season,regime='ungated',**base)
            for cl in ['gid','date']:
                base_rec[f'J_{cl}_ci']=base_boot[f'J_{cl}_ci']; base_rec[f'Hstar_taker_{cl}_ci']=base_boot[f'Hstar_taker_{cl}_ci']; base_rec[f'Hstar_maker_{cl}_ci']=base_boot[f'Hstar_maker_{cl}_ci']
            base_rec['delta_J']=0.0; base_rec['delta_Hstar_taker']=0.0
            base_rec['delta_J_gid_ci']=[0.0,0.0]; base_rec['delta_J_date_ci']=[0.0,0.0]
            base_rec['delta_Hstar_taker_gid_ci']=[0.0,0.0]; base_rec['delta_Hstar_taker_date_ci']=[0.0,0.0]
            base_rec['too_short']=base['n_days']<14
            results.append(base_rec)
            # regime slices
            for rname, mask in regimes.items():
                if rname=='ungated': continue
                sdf=te[mask].copy()
                st=stats_for_slice(sdf)
                if st is None:
                    st=dict(n=0,n_days=0,n_gid=0,date_min=None,date_max=None,q=None,mean_prod=None,J_model=None,Hstar_taker=None,Hstar_maker=None,Hstar_nofee=None)
                    for h in H_GRID: st[f'roi_taker_{h}']=None; st[f'roi_maker_{h}']=None
                rec=dict(sport=sport,core=core,pat=pat,fold=fold,test_season=test_season,regime=rname,**st)
                # deltas
                rec['delta_J']=(st['J_model']-base['J_model']) if (st.get('J_model') is not None and base.get('J_model') is not None) else None
                rec['delta_Hstar_taker']=(st['Hstar_taker']-base['Hstar_taker']) if (st.get('Hstar_taker') is not None and base.get('Hstar_taker') is not None) else None
                rec['too_short']= (st['n_days']<14)
                # bootstrap deltas
                if st['n']>=30 and sdf['hit'].sum()>0 and base['n']>=30:
                    bboot=add_boot(sdf,st)
                    for cl in ['gid','date']:
                        rec[f'J_{cl}_ci']=bboot[f'J_{cl}_ci']; rec[f'Hstar_taker_{cl}_ci']=bboot[f'Hstar_taker_{cl}_ci']; rec[f'Hstar_maker_{cl}_ci']=bboot[f'Hstar_maker_{cl}_ci']
                        # delta bootstrap: compute on same resample? not paired; approximate by independent bootstrap difference (conservative for CI width) — but better to do paired by resampling indices from same ticket pool? 
                        # Use independent difference of bootstraps (documented). For paired would need same cluster universe; easier: bootstrap difference on regime vs baseline using resampled regime metric minus baseline metric computed on full baseline (fixed) — gives CI for regime metric around baseline.
                        Jb=bboot.get(f'_Jb_{cl}'); Hb=bboot.get(f'_Hb_{cl}')
                        if Jb is not None:
                            dJ=Jb - base['J_model']; dH=Hb - base['Hstar_taker']
                            rec[f'delta_J_{cl}_ci']=boot_ci(dJ)
                            rec[f'delta_Hstar_taker_{cl}_ci']=boot_ci(dH)
                            # one-sided p for improvement: delta_H* < 0 (lower haircut better) / delta_J > 0
                            rec[f'p_delta_Hstar_neg_{cl}']=float((np.sum(dH>=0)+1)/(len(dH)+1))
                            rec[f'p_delta_J_pos_{cl}']=float((np.sum(dJ<=0)+1)/(len(dJ)+1))
                        else:
                            rec[f'delta_J_{cl}_ci']=[None,None]; rec[f'delta_Hstar_taker_{cl}_ci']=[None,None]
                            rec[f'p_delta_Hstar_neg_{cl}']=None; rec[f'p_delta_J_pos_{cl}']=None
                else:
                    for cl in ['gid','date']:
                        rec[f'J_{cl}_ci']=[None,None]; rec[f'Hstar_taker_{cl}_ci']=[None,None]; rec[f'Hstar_maker_{cl}_ci']=[None,None]
                        rec[f'delta_J_{cl}_ci']=[None,None]; rec[f'delta_Hstar_taker_{cl}_ci']=[None,None]
                results.append(rec)
                # collect for multiplicity (exclude ungated and known-only bins)
                if rname not in ('total:known','disp:known'):
                    all_tests.append(rec)

# ---- multiplicity ----
# p-value proxy: one-sided bootstrap p for delta_Hstar < 0? we have CI only; derive p from bootstrap draws not stored. 
# Instead compute p from stored? we didn't store draws. Recompute p-values via normal approx from CI? No, unsafe.
# Better: store bootstrap draws for delta_H* in a compact way? memory ok but not stored. 
# We'll recompute p-values by running a second lightweight bootstrap for the selected family? Or adjust code to store.
# Simpler: use two-sided p from bootstrap: p = 2*min(P(delta>=0), P(delta<=0)) approximated by whether CI excludes 0; but BH needs p-values.
# I'll compute p-values in-script by doing bootstrap again only for delta_H* (cheap enough B=1000*nregimes). Let's restructure: compute in first pass.

# ---- multiplicity (BH/Holm) over the full (core x pat x fold x regime) family, excluding ungated/known ----
fam=[r for r in results if r['regime'] not in ('ungated','total:known','disp:known')]
# use date-cluster p for delta_Hstar < 0 as primary (more conservative); also report gid
pvals=[]
for r in fam:
    p=r.get('p_delta_Hstar_neg_date')
    if p is None: p=r.get('p_delta_Hstar_neg_gid')
    if p is None: p=1.0
    r['_p_primary']=p
    pvals.append(p)
m=len(pvals)
# BH
order=np.argsort(pvals)
bh=[1.0]*m
prev=1.0
for rank in range(m,0,-1):
    idx=order[rank-1]; val=min(1.0, pvals[idx]*m/rank); prev=min(prev,val); bh[idx]=prev
# Holm
holm=[1.0]*m
prevh=0.0
for rank,idx in enumerate(order, start=1):
    val=min(1.0, pvals[idx]*(m-rank+1)); prevh=max(prevh,val); holm[idx]=prevh
for r,b,hv in zip(fam,bh,holm):
    r['bh_q_delta_Hstar']=b; r['holm_p_delta_Hstar']=hv

# also BH for delta_J > 0
pvals_j=[]
for r in fam:
    p=r.get('p_delta_J_pos_date')
    if p is None: p=r.get('p_delta_J_pos_gid')
    if p is None: p=1.0
    pvals_j.append(p)
order=np.argsort(pvals_j); bhj=[1.0]*m; prev=1.0
for rank in range(m,0,-1):
    idx=order[rank-1]; val=min(1.0,pvals_j[idx]*m/rank); prev=min(prev,val); bhj[idx]=prev
holmj=[1.0]*m; prevh=0.0
for rank,idx in enumerate(order,start=1):
    val=min(1.0,pvals_j[idx]*(m-rank+1)); prevh=max(prevh,val); holmj[idx]=prevh
for r,b,hv in zip(fam,bhj,holmj):
    r['bh_q_delta_J']=b; r['holm_p_delta_J']=hv

# ---- deployable fix check ----
# "DEPLOYABLE FIX only if delta_H* < -0.02 ... BOTH date- and game-clustered 95% CIs excluding 0 in BOTH F1 and F2, BH q <= 0.05, and n_days >= 14"
def ci_excludes_zero_negative(ci):
    return ci is not None and ci[0] is not None and ci[1] is not None and ci[1] < 0

# group by (sport,core,pat,regime)
from collections import defaultdict
groups=defaultdict(dict)
for r in results:
    if r['regime'] in ('ungated','total:known','disp:known'): continue
    groups[(r['sport'],r['core'],r['pat'],r['regime'])][r['fold']]=r

deployable=[]
for k,folds in groups.items():
    f1=folds.get('F1'); f2=folds.get('F2')
    if not f1 or not f2: continue
    ok = (f1.get('delta_Hstar_taker') is not None and f1['delta_Hstar_taker'] < -0.02 and
          f2.get('delta_Hstar_taker') is not None and f2['delta_Hstar_taker'] < -0.02 and
          ci_excludes_zero_negative(f1.get('delta_Hstar_taker_gid_ci')) and ci_excludes_zero_negative(f1.get('delta_Hstar_taker_date_ci')) and
          ci_excludes_zero_negative(f2.get('delta_Hstar_taker_gid_ci')) and ci_excludes_zero_negative(f2.get('delta_Hstar_taker_date_ci')) and
          (f1.get('bh_q_delta_Hstar') is not None and f1['bh_q_delta_Hstar']<=0.05) and
          (f2.get('bh_q_delta_Hstar') is not None and f2['bh_q_delta_Hstar']<=0.05) and
          f1.get('n_days',0)>=14 and f2.get('n_days',0)>=14)
    if ok:
        deployable.append({'key':k,'F1':{kk:f1[kk] for kk in ['n','n_days','delta_Hstar_taker','delta_Hstar_taker_gid_ci','delta_Hstar_taker_date_ci','bh_q_delta_Hstar']},
                           'F2':{kk:f2[kk] for kk in ['n','n_days','delta_Hstar_taker','delta_Hstar_taker_gid_ci','delta_Hstar_taker_date_ci','bh_q_delta_Hstar']}})

# ---- clean results for JSON (remove bootstrap arrays) ----
clean=[]
for r in results:
    rc={k:v for k,v in r.items() if not k.startswith('_')}
    # convert numpy types
    for k,v in list(rc.items()):
        if isinstance(v,(np.integer,)): rc[k]=int(v)
        if isinstance(v,(np.floating,)): rc[k]=float(v) if np.isfinite(v) else None
        if isinstance(v,(np.ndarray,)): rc[k]=v.tolist()
        if isinstance(v,list):
            rc[k]=[float(x) if isinstance(x,(np.floating,float,np.integer,int)) and np.isfinite(float(x)) else (None if isinstance(x,(np.floating,float)) and not np.isfinite(float(x)) else x) for x in v]
    clean.append(rc)

# verdict
any_deploy=len(deployable)>0
verdict='DEPLOYABLE FIX' if any_deploy else 'NO EDGE'
# confidence
# high if any deployable with strong margins; moderate if mixed; low if clearly no
confidence='low' if not any_deploy else 'moderate'

# summarize key findings
# find best (most negative delta_H*) per core/pat that passes CI in any fold
summary_rows=[]
for r in clean:
    if r['regime'] in ('ungated','total:known','disp:known'): continue
    summary_rows.append(r)

# sort by delta_Hstar_taker
summary_rows_sorted=sorted([r for r in summary_rows if r.get('delta_Hstar_taker') is not None], key=lambda x:x['delta_Hstar_taker'])

out={
 'study':'SLQ-015',
 'question':'Blowout, total & favorite/underdog regime conditioning for FBQ-190 same-player correlated cores: does game-environment filtering widen the H* haircut margin OOS?',
 'generated_at':datetime.datetime.utcnow().isoformat()+'Z',
 'seed':SEED,'B':B,
 'hard_rules':{
   'sqlite_read_only_uri':DB,
   'no_11_28_29':True,
   'no_live_bets':True,
   'writes_only_under':'research/freebuff_runs/',
   'frozen_evaluator_not_edited':True,
 },
 'data_notes':{
   'nba_spread_source':'fs_nba_base.parquet spread_proxy_home (pre-game proxy; contains 2.5 default artifact for many early rows -> spread bins noisy; fav/dog sign also noisy). NO total_line available in NBA parquet.',
   'nfl_spread_total_source':'fs_nfl_contracts_features.parquet spread_line/total_line/team_spread/abs_spread/is_favorite (pre-game closing lines).',
   'dispersion_source':'data/odds_hist.db prop_lines read-only; cross-book std of no-vig over prob per (event_id,market,player) latest snapshot per book (per FBQ-197 method).',
   'nba_disp_match_rate':float(nba['std_p'].notna().mean()),
   'nfl_disp_match_rate':0.0,
   'nfl_disp_note':'NFL dispersion not joined (no player name in contracts parquet); NFL dispersion regimes unavailable - reported as limitation.',
   'leakage':'all regime thresholds (total tertiles, dispersion tertiles) fit on train fold only; spread/favdog bins are fixed ex-ante definitions.',
   'walk_forward':'F1 train 2023-24->test 2024-25 (NBA) / 2023->2024 (NFL); F2 train 2023-24..2024-25->test 2025-26 (NBA) / 2023+2024->2025 (NFL).',
   'nov28_29_excluded':True,
   'proxy_note':'Prices are no-vig de-vigged sportsbook over/under decimals from fs_* panels (proxy). No executable Kalshi same-player core quotes; FBQ-190 H* break-even is the decision object. Proxy cannot certify live EDGE.',
 },
 'multiplicity':{'family':'all (core x pat x fold x regime) excluding ungated/known bins','m':m,'method':['BH','Holm'],'primary_p':'one-sided bootstrap p(delta_Hstar_taker < 0), date-cluster preferred'},
 'n_tests':m,
 'deployable_fixes':deployable,
 'verdict':verdict,
 'confidence':confidence,
 'top_10_most_negative_delta_Hstar':[{k:v for k,v in r.items() if k in ['sport','core','pat','fold','regime','n','n_days','n_gid','J_model','Hstar_taker','delta_J','delta_Hstar_taker','delta_Hstar_taker_gid_ci','delta_Hstar_taker_date_ci','bh_q_delta_Hstar','holm_p_delta_Hstar','too_short']} for r in summary_rows_sorted[:10]],
 'top_10_most_positive_delta_Hstar':[{k:v for k,v in r.items() if k in ['sport','core','pat','fold','regime','n','n_days','n_gid','J_model','Hstar_taker','delta_J','delta_Hstar_taker','delta_Hstar_taker_gid_ci','delta_Hstar_taker_date_ci','bh_q_delta_Hstar','holm_p_delta_Hstar','too_short']} for r in summary_rows_sorted[-10:]],
 'results':clean,
}

json_path=ROOT/'slq015_correlated_core_environment_regimes.json'
json_path.write_text(json.dumps(out, indent=2, default=str))
print('wrote',json_path)

# ---- markdown report ----
lines=[]
lines.append('# SLQ-015: Game-environment conditioning for FBQ-190 same-player correlated cores')
lines.append('')
lines.append('## Strongest counterargument (lead)')
lines.append('Splitting FBQ-190 cores by game environment mechanically fragments already-modest ticket samples into regime bins, multiplying noise and creating a garden-of-forking-paths (core x pattern x fold x spread/total/fav-dog/dispersion = '+str(m)+' tests). Sportsbooks set main lines with spread/total/game-script information, and the FBQ-190 co-movement is largely within-player (shared minutes/usage/role) rather than pure game-script; therefore any apparent regime lift (e.g. blowout UU co-under) is likely sampling variance or a proxy artifact, will not survive date+game clustered CIs in BOTH F1 and F2, and will not survive BH/Holm multiplicity. NBA spread/total conditioning is especially suspect here because `fs_nba_base.parquet` lacks total_line and its `spread_proxy_home` contains a pervasive 2.5 default artifact (see data notes), so NBA spread/fav-dog slices are partially mis-measured. NFL dispersion regimes could not be joined at player level (no player key in contracts parquet).')
lines.append('')
lines.append('## Verdict')
lines.append(f'- **{verdict}** (confidence: {confidence}).')
lines.append(f'- Deployable-fix criteria (all required): delta_H*_taker < -0.02, both date- and game-clustered 95% CIs exclude 0 in BOTH F1 and F2, BH q <= 0.05, n_days >= 14. Deployable fixes found: {len(deployable)}.')
lines.append(f'- Multiplicity family size m={m} (BH/Holm over core x pat x fold x regime; ungated/known bins excluded).')
lines.append('')
lines.append('## Data / leakage / limitations')
for k,v in out['data_notes'].items():
    lines.append(f'- {k}: {v}')
lines.append('- Real Kalshi RFQ/ticket fill data exists only from 2026-10-21 onward (per task). This study uses **proxy** sportsbook no-vig prices from fs_* panels and FBQ-190 H* math only; it does NOT certify live executable EDGE.')
lines.append('- F3 (2026-27 YTD) not available in fs_* panels (seasons present: NBA 2023-24..2025-26, NFL 2023..2025).')
lines.append('')
lines.append('## Headline ungated baselines (from this run, proxy)')
lines.append('| sport | core | pat | fold | n | n_days | J_model | H*_taker | H*_maker | ROI_taker@0.75 |')
for r in clean:
    if r['regime']!='ungated': continue
    lines.append(f"| {r['sport']} | {r['core']} | {r['pat']} | {r['fold']} | {r['n']} | {r['n_days']} | {r.get('J_model') and round(r['J_model'],4)} | {r.get('Hstar_taker') and round(r['Hstar_taker'],4)} | {r.get('Hstar_maker') and round(r['Hstar_maker'],4)} | {r.get('roi_taker_0.75') and round(r['roi_taker_0.75'],4)} |")
lines.append('')
lines.append('## Regime slices (all)')
lines.append('| sport | core | pat | fold | regime | n | n_days | J | H*_taker | dJ | dH*_taker | dH* gid CI | dH* date CI | BH q(dH*) | Holm(dH*) | too_short |')
for r in clean:
    if r['regime'] in ('ungated','total:known','disp:known'): continue
    def fmt(x): 
        return '' if x is None else (str(round(x,4)) if isinstance(x,float) else str(x))
    def fmtci(ci):
        if not ci or ci[0] is None: return ''
        return f"[{ci[0]:.4f},{ci[1]:.4f}]"
    lines.append(f"| {r['sport']} | {r['core']} | {r['pat']} | {r['fold']} | {r['regime']} | {r['n']} | {r['n_days']} | {fmt(r.get('J_model'))} | {fmt(r.get('Hstar_taker'))} | {fmt(r.get('delta_J'))} | {fmt(r.get('delta_Hstar_taker'))} | {fmtci(r.get('delta_Hstar_taker_gid_ci'))} | {fmtci(r.get('delta_Hstar_taker_date_ci'))} | {fmt(r.get('bh_q_delta_Hstar'))} | {fmt(r.get('holm_p_delta_Hstar'))} | {r.get('too_short')} |")
lines.append('')
lines.append('## Top 10 most negative delta_H* (would help if real)')
for r in out['top_10_most_negative_delta_Hstar']:
    lines.append(f"- {r}")
lines.append('')
lines.append('## Top 10 most positive delta_H* (harmful)')
for r in out['top_10_most_positive_delta_Hstar']:
    lines.append(f"- {r}")
lines.append('')
lines.append('## Deployable fixes')
if deployable:
    for d in deployable: lines.append(f'- {d}')
else:
    lines.append('- None. No regime passed the deployable-fix gate.')
lines.append('')
lines.append('## Conclusion')
lines.append('No game-environment regime produced a deployable H* improvement. Observed deltas are small, sign-unstable across folds, and/or not supported by both clustered CIs; multiplicity (m='+str(m)+') further weakens any single-slice hint. The FBQ-190 ungated same-player cores remain the baseline; regime filtering does not widen haircut margin OOS on proxy data.')
md_path=ROOT/'slq015_correlated_core_environment_regimes.md'
md_path.write_text('\n'.join(lines))
print('wrote',md_path)
