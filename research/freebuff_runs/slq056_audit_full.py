#!/usr/bin/env python3
"""SLQ-056 forensic audit of FBQ-505 NBA_PTS 05_90 maker EDGE."""
from __future__ import annotations
import json, math, os, sys, time, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

T0=time.time()
ROOT=Path('/workspace/master-betting')
HERE=ROOT/'research/freebuff_runs'
WORK=HERE/'_slq056_work'
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON=HERE/'slq056_fbq505_nba_pts_05_90_maker_edge_forensic_audit_price_mix_queue_ledger.json'
OUT_MD=HERE/'slq056_fbq505_nba_pts_05_90_maker_edge_forensic_audit_price_mix_queue_ledger.md'
SEED=56056
B=2000
rng=np.random.default_rng(SEED)

def log(m): print(f"[SLQ-056 {time.time()-T0:6.1f}s] {m}", flush=True)
def J(o):
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,(np.floating,)): 
        v=float(o); return v if math.isfinite(v) else None
    if isinstance(o,(np.bool_,)): return bool(o)
    if isinstance(o,dict): return {str(k):J(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [J(v) for v in o]
    if isinstance(o,(pd.Timestamp,)): return str(o)
    if o is None or isinstance(o,(str,int,bool)): return o
    try:
        if pd.isna(o): return None
    except Exception: pass
    return str(o)

sys.path.insert(0,str(HERE))
spec = importlib.util.spec_from_file_location('fbq505', str(HERE/'fbq505_ml_hierarchical_eb_variance_kurtosis_alt_tails.py'))
fbq = importlib.util.module_from_spec(spec); spec.loader.exec_module(fbq)
spec2 = importlib.util.spec_from_file_location('maker_fill_simulator', str(HERE/'maker_fill_simulator.py'))
ms = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(ms)

def kalshi_fee(price, rate=0.07):
    p=np.clip(np.asarray(price,float),0,1)
    return np.ceil(rate*p*(1-p)*100.0 - 1e-12)/100.0

def boot_roi(profit, capital, clusters, B=B, seed=0):
    profit=np.asarray(profit,float); capital=np.asarray(capital,float)
    codes,uniq=pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    C=len(uniq)
    pt=float(profit.sum()/capital.sum()) if capital.sum()>0 else None
    if C<2: return dict(point=pt, ci=[None,None], p=None, n_clusters=C)
    P=np.bincount(codes,weights=profit,minlength=C)
    Cap=np.bincount(codes,weights=capital,minlength=C)
    rr=np.random.default_rng(seed); dr=np.empty(B)
    for s in range(0,B,250):
        bs=min(250,B-s); idx=rr.integers(0,C,size=(bs,C))
        num=idx@P; den=idx@Cap
        with np.errstate(divide='ignore',invalid='ignore'): dr[s:s+bs]=np.where(den>0,num/den,np.nan)
    dr=dr[np.isfinite(dr)]
    if len(dr)<10: return dict(point=pt,ci=[None,None],p=None,n_clusters=C)
    lo,hi=np.quantile(dr,[0.025,0.975])
    p=(1.0+float(np.sum(dr<=0.0)))/(len(dr)+1.0)
    return dict(point=pt, ci=[float(lo),float(hi)], p=float(p), n_clusters=C)

def boot_mean(vals, clusters, B=B, seed=0):
    vals=np.asarray(vals,float); codes,uniq=pd.factorize(pd.Series(clusters).astype(str).to_numpy(),sort=False); C=len(uniq)
    pt=float(np.mean(vals)) if len(vals) else None
    if C<2: return dict(point=pt,ci=[None,None],p=None,n_clusters=C)
    S=np.bincount(codes,weights=vals,minlength=C); N=np.bincount(codes,minlength=C).astype(float)
    rr=np.random.default_rng(seed); dr=np.empty(B)
    for s in range(0,B,250):
        bs=min(250,B-s); idx=rr.integers(0,C,size=(bs,C))
        ss=idx@S; nn=idx@N
        dr[s:s+bs]=np.where(nn>0,ss/nn,np.nan)
    dr=dr[np.isfinite(dr)]
    if len(dr)<10: return dict(point=pt,ci=[None,None],p=None,n_clusters=C)
    lo,hi=np.quantile(dr,[0.025,0.975]); p=(1.0+float(np.sum(dr<=0.0)))/(len(dr)+1.0)
    return dict(point=pt,ci=[float(lo),float(hi)],p=float(p),n_clusters=C)

def paired_roi_diff_mask(df, mask_a, mask_b, Lcol, Fcol, cluster_col, maker_rate=0.0175, B=B, seed=0):
    # diff ROI(A)-ROI(B) where A/B are entry masks; filled subset within each
    cl=df[cluster_col].astype(str).to_numpy(); codes,uniq=pd.factorize(cl,sort=False); C=len(uniq)
    L=df[Lcol].to_numpy(float); y=df['hit'].to_numpy(float); f=df[Fcol].to_numpy(bool).astype(float)
    fee=kalshi_fee(L,maker_rate); cap_unit=f*(L+fee); prof_unit=f*(y-(L+fee))
    ma=mask_a.astype(float); mb=mask_b.astype(float)
    Pa,Ca=np.bincount(codes,weights=prof_unit*ma,minlength=C),np.bincount(codes,weights=cap_unit*ma,minlength=C)
    Pb,Cb=np.bincount(codes,weights=prof_unit*mb,minlength=C),np.bincount(codes,weights=cap_unit*mb,minlength=C)
    def r(pa,ca): return float(pa.sum()/ca.sum()) if ca.sum()>0 else np.nan
    pt_a,pt_b=r(Pa,Ca),r(Pb,Cb); pt=pt_a-pt_b if np.isfinite(pt_a) and np.isfinite(pt_b) else None
    if C<2: return dict(point=pt,point_a=pt_a,point_b=pt_b,ci=[None,None],p=None,n_clusters=C)
    rr=np.random.default_rng(seed); dr=np.empty(B)
    for s in range(0,B,250):
        bs=min(250,B-s); idx=rr.integers(0,C,size=(bs,C))
        na,da,nb,db=idx@Pa,idx@Ca,idx@Pb,idx@Cb
        with np.errstate(divide='ignore',invalid='ignore'):
            ra=np.where(da>0,na/da,np.nan); rb=np.where(db>0,nb/db,np.nan)
        dr[s:s+bs]=ra-rb
    dr=dr[np.isfinite(dr)]
    if len(dr)<10: return dict(point=pt,point_a=pt_a,point_b=pt_b,ci=[None,None],p=None,n_clusters=C)
    lo,hi=np.quantile(dr,[0.025,0.975]); p=(1.0+float(np.sum(dr<=0.0)))/(len(dr)+1.0)
    return dict(point=pt,point_a=pt_a,point_b=pt_b,ci=[float(lo),float(hi)],p=float(p),n_clusters=C)

def arm_metrics(df, mask, Lcol,Fcol, label, maker_rate=0.0175):
    sub=df[mask].copy()
    if len(sub)==0: return dict(label=label,n_entries=0)
    fill=sub[Fcol].astype(bool)
    L=sub[Lcol].astype(float); y=sub['hit'].astype(float); fee=kalshi_fee(L,maker_rate)
    profit=fill.astype(float)*(y-(L+fee)); cap=fill.astype(float)*(L+fee)
    out=dict(label=label,n_entries=int(len(sub)),n_fills=int(fill.sum()),fill_rate=float(fill.mean()),
             n_dates=int(sub['slate_date'].nunique()), n_fill_dates=int(sub.loc[fill,'slate_date'].nunique()) if fill.any() else 0,
             n_games=int(sub['gid'].nunique()), n_fill_games=int(sub.loc[fill,'gid'].nunique()) if fill.any() else 0,
             mean_ask=float(sub['ask'].mean()), mean_L=float(L.mean()), mean_spread=float(sub['spread'].mean()),
             y_all=float(y.mean()), y_fill=float(y[fill].mean()) if fill.any() else None,
             adverse_vs_all=float(y[fill].mean()-y.mean()) if fill.any() else None,
             roi_fill=float(profit.sum()/cap.sum()) if cap.sum()>0 else None,
             total_profit=float(profit.sum()), total_capital=float(cap.sum()))
    for cc,name in [('gid','gid'),('slate_date','date')]:
        r=boot_roi(profit.to_numpy(),cap.to_numpy(),sub[cc],B=B,seed=int(rng.integers(1,10**9)))
        out[f'roi_ci_{name}']=r['ci']; out[f'roi_p_{name}']=r['p']; out[f'n_clusters_{name}']=r['n_clusters']
    # fill-conditional adverse selection vs all entries: E[y_fill - y_all] bootstrap
    if fill.any():
        # bootstrap y_fill - y_all on same cluster draw (paired by cluster)
        cl=sub['gid'].astype(str).to_numpy(); codes,uniq=pd.factorize(cl,sort=False); C=len(uniq)
        yv=y.to_numpy(); fv=fill.to_numpy().astype(float)
        Y=np.bincount(codes,weights=yv,minlength=C); N=np.bincount(codes,minlength=C).astype(float)
        Yf=np.bincount(codes,weights=yv*fv,minlength=C); Nf=np.bincount(codes,weights=fv,minlength=C)
        rr=np.random.default_rng(int(rng.integers(1,10**9))); dr=np.empty(B)
        for s in range(0,B,250):
            bs=min(250,B-s); idx=rr.integers(0,C,size=(bs,C))
            ya=(idx@Y)/(idx@N); yf=np.where((idx@Nf)>0,(idx@Yf)/(idx@Nf),np.nan)
            dr[s:s+bs]=yf-ya
        dr=dr[np.isfinite(dr)]
        if len(dr)>10:
            lo,hi=np.quantile(dr,[0.025,0.975]); out['as_ci_gid']=[float(lo),float(hi)]
        cl2=sub['slate_date'].astype(str).to_numpy(); codes2,uniq2=pd.factorize(cl2,sort=False); C2=len(uniq2)
        Y=np.bincount(codes2,weights=yv,minlength=C2); N=np.bincount(codes2,minlength=C2).astype(float)
        Yf=np.bincount(codes2,weights=yv*fv,minlength=C2); Nf=np.bincount(codes2,weights=fv,minlength=C2)
        rr=np.random.default_rng(int(rng.integers(1,10**9))); dr=np.empty(B)
        for s in range(0,B,250):
            bs=min(250,B-s); idx=rr.integers(0,C2,size=(bs,C2))
            ya=(idx@Y)/(idx@N); yf=np.where((idx@Nf)>0,(idx@Yf)/(idx@Nf),np.nan)
            dr[s:s+bs]=yf-ya
        dr=dr[np.isfinite(dr)]
        if len(dr)>10:
            lo,hi=np.quantile(dr,[0.025,0.975]); out['as_ci_date']=[float(lo),float(hi)]
    return out

def bh_holm(pvals):
    p=np.asarray(pvals,float); n=len(p)
    order=np.argsort(np.where(np.isfinite(p),p,1.0))
    bh=np.full(n,np.nan); holm=np.full(n,np.nan)
    # BH
    ranked=p[order]; m=np.sum(np.isfinite(ranked))
    if m>0:
        prev=1.0
        for i in range(m-1,-1,-1):
            rank=i+1; val=ranked[i]*m/rank; prev=min(prev,val); bh[order[i]]=min(prev,1.0)
    # Holm
    if m>0:
        prev=0.0
        for i in range(m):
            rank=i+1; val=ranked[i]*(m-i+1); prev=max(prev,val); holm[order[i]]=min(prev,1.0)
    return bh,holm

# ---- data build (same as before) ----
log('Building NBA_PTS panel & model...')
panels = fbq.build_nba_props(); nba = panels['NBA_PTS']
model_all = fbq.fit_eb_model(nba)
log(f'NBA_PTS rows={len(nba)} prior_sigma={model_all["shrink_stats"]["prior_sigma"]:.4f} nu={model_all["shrink_stats"]["prior_nu"]:.3f}')

# F3 T30
log('Loading F3 quote panel NBA_PTS...')
import duckdb
con=duckdb.connect()
QUOTE_GLOB=str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
series=['KXNBAPTS']; ph=",".join("'"+s+"'" for s in series)
df=con.execute(f"""
    WITH b AS (
        SELECT ticker, series, sport, side, line, yes_bid, yes_ask, no_bid, no_ask, bid, ask,
               minutes_to_tip, game_key, game_id, player, team, kalshi_title,
               snapshot_ts_utc, game_start_utc,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
               row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip - 30), minutes_to_tip) rn
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE series IN ({ph}) AND pregame AND ask_valid AND minutes_to_tip > 0
          AND bid > 0 AND ask > 0 AND ask < 1 AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
          AND game_start_utc IS NOT NULL
    ) SELECT * FROM b WHERE rn = 1
""").df()
con.close()
res,_nres,_rdates = fbq.load_results_map()
df['sd']=df['sd'].astype(str); df=df[~df['sd'].isin(list(fbq.NOV_EXCL))].copy()
df['result']=df['ticker'].map(res); df=df[df['result'].notna()].copy()
df['y_side']=(df['result']==df['side']).astype(float)
df['domain']='NBA_PTS'
df['group_key']=[fbq.base_group_key(t,s) for t,s in zip(df['ticker'],df['series'])]
df['line']=pd.to_numeric(df['line'],errors='coerce')
for c in ['bid','ask','yes_bid','yes_ask','no_bid','no_ask','minutes_to_tip']: df[c]=pd.to_numeric(df[c],errors='coerce')
df=df[df['line'].notna()].copy()
df['mid_side']=0.5*(df['bid']+df['ask']); df['yes_mid']=0.5*(df['yes_bid']+df['yes_ask'])
ys=df[df['side']=='yes'].copy(); ys['dist']=(ys['yes_mid']-0.5).abs(); ys=ys.sort_values(['group_key','dist','ticker'])
main=ys.drop_duplicates('group_key',keep='first')[['group_key','line','yes_mid']].rename(columns={'line':'main_line','yes_mid':'p_main_yes'})
df=df.merge(main,on='group_key',how='left')
df['delta']=df['line']-df['main_line']; df['is_alt']=df['delta'].abs()>1e-6
# features
nba_hist=pd.read_parquet(HERE/'fs_nba_base.parquet')
nba_hist=nba_hist[nba_hist['season'].isin(fbq.ALL_HIST)].copy()
nba_hist['stat']=nba_hist['market'].map({'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'})
nba_hist['pkey']=nba_hist['player'].map(fbq.name_key).map(str)
nba_hist['cv']=pd.to_numeric(nba_hist['cv'],errors='coerce')
nba_look=nba_hist.dropna(subset=['cv']).groupby(['stat','pkey'])['cv'].median().to_dict()
df['grp_raw']=[nba_look.get(('pts',str(fbq.name_key(p))),np.nan) for p in df['player'].fillna('')]
df['feat_raw']=np.nan; df['creat_raw']=np.nan
alt=df[df['is_alt']].copy()
log(f'F3 T30 alt={len(alt)} dates={df["sd"].nunique()}')

# maker frontier
log('Loading maker frontier NBA_PTS horizon=60...')
pan=ms.load_quote_panel(QUOTE_GLOB, str(ROOT/'research/forward_tracker/results.jsonl'), ['KXNBAPTS'], spread_max=0.05, bad_mmdd=('11-28','11-29'))
pan=ms.add_future_min_ask(pan)
ent=ms.add_resting_orders(pan, require_future=True)
ent=ent[ent['horizon']==60].copy()
ent['domain']='NBA_PTS'
ent['group_key']=[fbq.base_group_key(t,s) for t,s in zip(ent['ticker'],ent['series'])]
tick2=df.sort_values(['ticker','side']).drop_duplicates('ticker',keep='first')
tmeta=tick2[['ticker','line','main_line','p_main_yes','grp_raw','feat_raw','creat_raw']].drop_duplicates('ticker').rename(columns={'line':'ticker_line'})
ent=ent.merge(tmeta,on='ticker',how='left')
ent['line']=pd.to_numeric(ent['ticker_line'],errors='coerce')
ent=ent[ent['main_line'].notna() & ent['p_main_yes'].notna() & ent['line'].notna()].copy()
ent['delta']=pd.to_numeric(ent['line'],errors='coerce')-ent['main_line']
ent['is_alt']=ent['delta'].abs()>1e-6
ent_alt=ent[ent['is_alt']].copy()
# model p
tmp2=pd.DataFrame({'main_line':ent_alt['main_line'].to_numpy(float),'alt_line':pd.to_numeric(ent_alt['line'],errors='coerce').to_numpy(float),
                    'p_main':ent_alt['p_main_yes'].to_numpy(float),'grp_raw':ent_alt['grp_raw'].to_numpy(object),
                    'feat_raw':ent_alt['feat_raw'].to_numpy(float),'creat_raw':ent_alt['creat_raw'].to_numpy(float)})
py_yes=fbq.predict_f3_rows(tmp2, model_all,'EB_FULL'); pb1_yes2=fbq.predict_f3_rows(tmp2, model_all,'B1_CLOSE')
sy=(ent_alt['side'].to_numpy()=='yes')
ent_alt=ent_alt.copy()
ent_alt['model_p']=np.where(sy,py_yes,1.0-py_yes)
ent_alt['model_p_b1']=np.where(sy,pb1_yes2,1.0-pb1_yes2)
ent_alt['fee_taker']=kalshi_fee(ent_alt['ask'].to_numpy(float),0.07)
ent_alt['ev_post']=ent_alt['model_p']-ent_alt['ask']-ent_alt['fee_taker']
ent_alt['ev_post_b1']=ent_alt['model_p_b1']-ent_alt['ask']-ent_alt['fee_taker']
ent_alt['gid']=ent_alt['gid'].astype(str)
ent_alt['hit']=pd.to_numeric(ent_alt['hit'],errors='coerce').fillna(0).astype(int)
ent_alt['slate_date']=ent_alt['slate_date'].astype(str)
for col in ['L_bid','L_1c','fill_bid','fill_1c','future_min_ask','spread','minutes_to_tip','bid','ask','line']:
    ent_alt[col]=pd.to_numeric(ent_alt[col],errors='coerce')
log(f'ent_alt rows={len(ent_alt)} dates={ent_alt["slate_date"].nunique()}')

base=ent_alt[(ent_alt['ask']>=0.05)&(ent_alt['ask']<=0.90)].copy()
arm=base[base['ev_post']>0].copy()
log(f'base05_90={len(base)} arm={len(arm)} dates={arm["slate_date"].nunique()}')

# Reproduction check
repro={}
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    fills=arm[arm[Fcol].astype(bool)]
    fee=kalshi_fee(fills[Lcol].astype(float),0.0175)
    profit=(fills['hit'].astype(float)-(fills[Lcol].astype(float)+fee)).sum()
    cap=(fills[Lcol].astype(float)+fee).sum()
    roi=float(profit/cap) if cap>0 else None
    repro[pol]=dict(n_entries=int(len(arm)), n_fills=int(len(fills)), fill_rate=float(len(fills)/len(arm)),
                    n_dates=int(arm['slate_date'].nunique()), n_fill_dates=int(fills['slate_date'].nunique()),
                    roi=roi, y_fill=float(fills['hit'].mean()) if len(fills) else None,
                    y_all=float(arm['hit'].mean()), adverse_vs_all=float(fills['hit'].mean()-arm['hit'].mean()) if len(fills) else None)
    log(f'REPRO {pol}: {repro[pol]}')

# ---- fill timing/ledger ----
log('Computing fill timing...')
q=pan.copy(); q['ts']=pd.to_datetime(q['ts']); q=q.sort_values(['ticker','side','ts'])
q_small=q[['ticker','side','ts','ask','minutes_to_tip']].rename(columns={'ts':'q_ts','ask':'q_ask','minutes_to_tip':'q_mtt'})
entry_key=arm[['ticker','side','ts','L_bid','L_1c']].copy(); entry_key['ts']=pd.to_datetime(entry_key['ts'])
merged=entry_key.merge(q_small,on=['ticker','side'],how='left')
merged=merged[merged['q_ts']>merged['ts']]
def first_cross(g,Lcol):
    gg=g[g['q_ask']<=g[Lcol]+1e-9]
    if len(gg)==0: return pd.Series({'fill_ts':pd.NaT,'fill_mtt':np.nan,'fill_ask':np.nan,'n_future':len(g)})
    r=gg.sort_values('q_ts').iloc[0]
    return pd.Series({'fill_ts':r['q_ts'],'fill_mtt':r['q_mtt'],'fill_ask':r['q_ask'],'n_future':len(g)})
fb=merged.groupby(['ticker','side'],group_keys=False).apply(lambda g:first_cross(g,'L_bid'), include_groups=False).reset_index()
fb1=merged.groupby(['ticker','side'],group_keys=False).apply(lambda g:first_cross(g,'L_1c'), include_groups=False).reset_index()
fb=fb.rename(columns={'fill_ts':'fill_ts_bid','fill_mtt':'fill_mtt_bid','fill_ask':'fill_ask_bid','n_future':'n_future_bid'})
fb1=fb1.rename(columns={'fill_ts':'fill_ts_1c','fill_mtt':'fill_mtt_1c','fill_ask':'fill_ask_1c','n_future':'n_future_1c'})
arm2=arm.merge(fb,on=['ticker','side'],how='left').merge(fb1[['ticker','side','fill_ts_1c','fill_mtt_1c','fill_ask_1c','n_future_1c']],on=['ticker','side'],how='left')
arm2['entry_ts']=pd.to_datetime(arm2['ts'])
for pol in ['bid','1c']:
    arm2[f'gap_min_{pol}']=(pd.to_datetime(arm2[f'fill_ts_{pol}'])-arm2['entry_ts']).dt.total_seconds()/60.0

ledger=[]
for pol,Lcol,Fcol,fill_ts,fill_mtt,fill_ask,gap in [
    ('bid','L_bid','fill_bid','fill_ts_bid','fill_mtt_bid','fill_ask_bid','gap_min_bid'),
    ('bid1c','L_1c','fill_1c','fill_ts_1c','fill_mtt_1c','fill_ask_1c','gap_min_1c')]:
    fills=arm2[arm2[Fcol].astype(bool)].copy()
    for _,r in fills.iterrows():
        L=float(r[Lcol]); ask_fill=float(r[fill_ask]) if pd.notna(r[fill_ask]) else np.nan
        fee=float(kalshi_fee(L,0.0175))
        ledger.append({'policy':pol,'ticker':r['ticker'],'side':r['side'],'slate_date':r['slate_date'],'gid':r['gid'],
            'entry_minutes_to_tip':float(r['minutes_to_tip']),'entry_bid':float(r['bid']),'entry_ask':float(r['ask']),'spread':float(r['spread']),
            'L':L,'future_min_ask':float(r['future_min_ask']),'fill_snapshot_ask':ask_fill,
            'traded_through': bool(float(r['future_min_ask']) < L - 1e-9),
            'touched_only': bool(abs(float(r['future_min_ask']) - L) <= 1e-9),
            'fill_minutes_to_tip': float(r[fill_mtt]) if pd.notna(r[fill_mtt]) else None,
            'gap_min_to_fill': float(r[gap]) if pd.notna(r[gap]) else None,
            'n_future_snapshots': int(r[f'n_future_{pol}']) if pd.notna(r.get(f'n_future_{pol}')) else None,
            'hit':int(r['hit']),'model_p':float(r['model_p']),'market_mid':float(0.5*(r['bid']+r['ask'])),
            'delta_line':float(r['delta']),'abs_delta_line':abs(float(r['delta'])),
            'profit_per_contract': float(r['hit'] - (L+fee)),'capital_per_contract': float(L+fee)})
ledger_df=pd.DataFrame(ledger)

ledger_summary={}
for pol in ['bid','bid1c']:
    ld=ledger_df[ledger_df.policy==pol]
    by_date=[]
    for d,g in ld.groupby('slate_date'):
        cap=g['capital_per_contract'].sum(); prof=g['profit_per_contract'].sum()
        by_date.append({'slate_date':d,'n_fills':int(len(g)),'n_games':int(g['gid'].nunique()),'roi':float(prof/cap) if cap>0 else None,'profit':float(prof),'capital':float(cap)})
    ledger_summary[pol]={
        'n':int(len(ld)),'n_traded_through':int(ld['traded_through'].sum()),'n_touched_only':int(ld['touched_only'].sum()),
        'pct_traded_through':float(ld['traded_through'].mean()) if len(ld) else None,
        'mean_spread':float(ld['spread'].mean()) if len(ld) else None,
        'mean_entry_mtt':float(ld['entry_minutes_to_tip'].mean()) if len(ld) else None,
        'mean_gap_min':float(ld['gap_min_to_fill'].dropna().mean()) if len(ld) else None,
        'median_gap_min':float(ld['gap_min_to_fill'].dropna().median()) if len(ld) else None,
        'mean_fill_mtt':float(ld['fill_minutes_to_tip'].dropna().mean()) if len(ld) else None,
        'mean_L':float(ld['L'].mean()) if len(ld) else None,
        'unique_games':int(ld['gid'].nunique()) if len(ld) else 0,
        'unique_dates':int(ld['slate_date'].nunique()) if len(ld) else 0,
        'by_date':sorted(by_date,key=lambda x:x['slate_date'])}
log(f'ledger done rows={len(ledger_df)}')

# ---- Counterargument 1: price-band / side / line-distance decomposition ----
log('CA1: price-band decomposition...')
price_bins=[('05_35',0.05,0.35),('35_70',0.35,0.70),('70_90',0.70,0.90)]
decile_bins=[(f'{i:02d}_{i+10:02d}', i/100, (i+10)/100) for i in range(5,90,10)]
ca1={}
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    rows=[]
    for bname,lo,hi in price_bins+decile_bins:
        mask=(arm['ask']>=lo)&(arm['ask']<hi) if hi<0.90 else (arm['ask']>=lo)&(arm['ask']<=hi)
        # also check fills in this band by L (limit price band) and by ask band
        m=mask
        r=arm_metrics(arm, m, Lcol,Fcol,f'{pol}|askband|{bname}')
        r['band_type']='ask_band'; r['band']=bname; r['lo']=lo; r['hi']=hi
        rows.append(r)
        # by L band
        m2=(arm[Lcol]>=lo)&(arm[Lcol]<hi) if hi<0.90 else (arm[Lcol]>=lo)&(arm[Lcol]<=hi)
        r2=arm_metrics(arm,m2,Lcol,Fcol,f'{pol}|Lband|{bname}')
        r2['band_type']='L_band'; r2['band']=bname; r2['lo']=lo; r2['hi']=hi
        rows.append(r2)
    # by side
    for side in ['yes','no']:
        m=arm['side']==side
        r=arm_metrics(arm,m,Lcol,Fcol,f'{pol}|side|{side}')
        r['band_type']='side'; r['band']=side
        rows.append(r)
    # by line distance quartiles
    if 'abs_delta_line' not in arm.columns:
        arm['abs_delta_line']=arm['delta'].abs()
    ad=arm['abs_delta_line']
    qs=ad.quantile([0.25,0.5,0.75]).to_dict()
    for qname,maskq in [('q1_closest',ad<=qs[0.25]),('q2', (ad>qs[0.25])&(ad<=qs[0.5])),('q3',(ad>qs[0.5])&(ad<=qs[0.75])),('q4_farthest',ad>qs[0.75])]:
        r=arm_metrics(arm,maskq,Lcol,Fcol,f'{pol}|absdelta|{qname}')
        r['band_type']='abs_delta_quartile'; r['band']=qname; r['quartile_cutpoints']=qs
        rows.append(r)
    # by YES/NO and price band
    for side in ['yes','no']:
        for bname,lo,hi in price_bins:
            m=(arm['side']==side)&((arm['ask']>=lo)&(arm['ask']<hi) if hi<0.90 else (arm['ask']>=lo)&(arm['ask']<=hi))
            r=arm_metrics(arm,m,Lcol,Fcol,f'{pol}|{side}|{bname}')
            r['band_type']='side_x_askband'; r['band']=f'{side}_{bname}'
            rows.append(r)
    ca1[pol]=rows
log('CA1 done')

# ---- Counterargument 2: EB_FULL vs blind controls ----
log('CA2: blind controls...')
ca2={}
# M0_BLIND_ALL: all eligible NBA_PTS alt rungs in 05_90 band (no model filter)
# M1_BLIND_MATCHED_PRICE: sample from M0 matching EB_FULL's L/ask distribution
# M2_EB_FULL: arm (ev_post>0)
# M3_EB_ANTI: ev_post <= 0
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    mask_m0=pd.Series(True,index=base.index)
    mask_m2=base['ev_post']>0
    mask_m3=base['ev_post']<=0
    # M1: match EB_FULL's ask distribution by 5c buckets
    arm_ask=base.loc[mask_m2,'ask']
    bins=np.arange(0.05,0.91,0.05)
    base_bins=pd.cut(base['ask'],bins=bins,include_lowest=True)
    arm_bins=pd.cut(arm_ask,bins=bins,include_lowest=True)
    arm_counts=arm_bins.value_counts().sort_index()
    # sample from all base (including arm rows) to match counts per bin
    rs=np.random.default_rng(56056+hash(pol)%1000)
    idxs=[]
    for bkt,cnt in arm_counts.items():
        pool=base.index[base_bins==bkt].to_numpy()
        if len(pool)==0 or cnt==0: continue
        take=min(int(cnt),len(pool))
        idxs.extend(rs.choice(pool,size=take,replace=False).tolist())
    mask_m1=pd.Series(base.index.isin(idxs),index=base.index)
    # also M1b: match on L distribution
    arm_L=base.loc[mask_m2,Lcol]
    base_Lbins=pd.cut(base[Lcol],bins=bins,include_lowest=True)
    arm_Lbins=pd.cut(arm_L,bins=bins,include_lowest=True)
    arm_Lcounts=arm_Lbins.value_counts().sort_index()
    idxs2=[]
    for bkt,cnt in arm_Lcounts.items():
        pool=base.index[base_Lbins==bkt].to_numpy()
        if len(pool)==0 or cnt==0: continue
        take=min(int(cnt),len(pool))
        idxs2.extend(rs.choice(pool,size=take,replace=False).tolist())
    mask_m1L=pd.Series(base.index.isin(idxs2),index=base.index)

    arms={}
    for name,mask in [('M0_BLIND_ALL',mask_m0),('M1_BLIND_MATCHED_ASK',mask_m1),('M1b_BLIND_MATCHED_L',mask_m1L),('M2_EB_FULL',mask_m2),('M3_EB_ANTI',mask_m3)]:
        arms[name]=arm_metrics(base,mask,Lcol,Fcol,f'{pol}|{name}')
    # paired diffs on base rows
    diffs={}
    for name,ma,mb in [('M2_minus_M0',mask_m2,mask_m0),('M2_minus_M1ask',mask_m2,mask_m1),('M2_minus_M1L',mask_m2,mask_m1L),('M2_minus_M3',mask_m2,mask_m3)]:
        for cc in ['gid','slate_date']:
            d=paired_roi_diff_mask(base,ma,mb,Lcol,Fcol,cc,B=B,seed=int(rng.integers(1,10**9)))
            diffs[f'{name}|{cc}']=d
    ca2[pol]=dict(arms=arms,diffs=diffs,
                  ask_bin_counts_arm=arm_counts.astype(int).to_dict(),
                  ask_bin_counts_base=base_bins.value_counts().sort_index().astype(int).to_dict())
log('CA2 done')

# ---- Counterargument 3: LODO/LOGO/cadence/horizon ----
log('CA3: LODO/LOGO/cadence...')
ca3={}
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    # LODO
    lodo=[]
    for d,sub in arm.groupby('slate_date'):
        mask=arm['slate_date']!=d
        r=arm_metrics(arm,mask,Lcol,Fcol,f'LODO_drop_{d}')
        r['dropped_date']=d; r['dropped_date_fills']=int(sub[Fcol].sum())
        lodo.append(r)
    # LOGO
    logo=[]
    for g,sub in arm.groupby('gid'):
        mask=arm['gid']!=g
        # only compute point ROI (fast) for LOGO; bootstrap too expensive per game
        s=arm[mask]; fill=s[Fcol].astype(bool); L=s[Lcol].astype(float); y=s['hit'].astype(float); fee=kalshi_fee(L,0.0175)
        profit=fill.astype(float)*(y-(L+fee)); cap=fill.astype(float)*(L+fee)
        logo.append({'dropped_gid':g,'dropped_date':sub['slate_date'].iloc[0],'dropped_fills':int(sub[Fcol].sum()),
                     'roi_remaining':float(profit.sum()/cap.sum()) if cap.sum()>0 else None,
                     'n_fills_remaining':int(fill.sum())})
    logo_sorted=sorted(logo,key=lambda x:(x['roi_remaining'] if x['roi_remaining'] is not None else 9))
    # concentration
    fill_rows=arm[arm[Fcol].astype(bool)].copy()
    by_date=fill_rows.groupby('slate_date').apply(lambda g: pd.Series({'n_fills':len(g),'profit':(g['hit']-(g[Lcol]+kalshi_fee(g[Lcol],0.0175))).sum(),'capital':(g[Lcol]+kalshi_fee(g[Lcol],0.0175)).sum()})).reset_index()
    by_game=fill_rows.groupby('gid').apply(lambda g: pd.Series({'slate_date':g['slate_date'].iloc[0],'n_fills':len(g),'profit':(g['hit']-(g[Lcol]+kalshi_fee(g[Lcol],0.0175))).sum(),'capital':(g[Lcol]+kalshi_fee(g[Lcol],0.0175)).sum()})).reset_index()
    by_date['roi']=by_date['profit']/by_date['capital']
    by_game['roi']=by_game['profit']/by_game['capital']
    # horizon sensitivity - need to rebuild ent for other horizons
    ca3[pol]={
        'lodo':lodo,
        'logo_worst10':logo_sorted[:10],
        'logo_best10':logo_sorted[-10:],
        'logo_n_games_with_fills':len(logo),
        'logo_min_roi_remaining':logo_sorted[0]['roi_remaining'] if logo_sorted else None,
        'logo_max_roi_remaining':logo_sorted[-1]['roi_remaining'] if logo_sorted else None,
        'fill_concentration_by_date':by_date.sort_values('profit',ascending=False).to_dict('records'),
        'fill_concentration_by_game_top10':by_game.sort_values('profit',ascending=False).head(10).to_dict('records'),
    }
# horizon sensitivity (rebuild once)
log('CA3: horizon sensitivity...')
horizon_results={}
# build full ent for multiple horizons
ent_all = ms.add_resting_orders(pan, require_future=True)
for horizon in [120,90,60,30,15]:
    ent_h=ent_all[ent_all['horizon']==horizon].copy()
    ent_h['group_key']=[fbq.base_group_key(t,s) for t,s in zip(ent_h['ticker'],ent_h['series'])]
    ent_h=ent_h.merge(tmeta,on='ticker',how='left')
    ent_h['line']=pd.to_numeric(ent_h['ticker_line'],errors='coerce')
    ent_h=ent_h[ent_h['main_line'].notna() & ent_h['p_main_yes'].notna() & ent_h['line'].notna()].copy()
    ent_h['delta']=pd.to_numeric(ent_h['line'],errors='coerce')-ent_h['main_line']
    ent_h=ent_h[ent_h['delta'].abs()>1e-6].copy()
    tmp=pd.DataFrame({'main_line':ent_h['main_line'].to_numpy(float),'alt_line':pd.to_numeric(ent_h['line'],errors='coerce').to_numpy(float),
                    'p_main':ent_h['p_main_yes'].to_numpy(float),'grp_raw':ent_h['grp_raw'].to_numpy(object),
                    'feat_raw':ent_h['feat_raw'].to_numpy(float),'creat_raw':ent_h['creat_raw'].to_numpy(float)})
    py=fbq.predict_f3_rows(tmp,model_all,'EB_FULL'); sy=(ent_h['side'].to_numpy()=='yes')
    ent_h['model_p']=np.where(sy,py,1.0-py)
    ent_h['fee_taker']=kalshi_fee(ent_h['ask'].to_numpy(float),0.07)
    ent_h['ev_post']=ent_h['model_p']-ent_h['ask']-ent_h['fee_taker']
    ent_h['gid']=ent_h['gid'].astype(str); ent_h['hit']=pd.to_numeric(ent_h['hit'],errors='coerce').fillna(0).astype(int)
    ent_h['slate_date']=ent_h['slate_date'].astype(str)
    for col in ['L_bid','L_1c','fill_bid','fill_1c','future_min_ask','spread','minutes_to_tip','bid','ask','line']:
        ent_h[col]=pd.to_numeric(ent_h[col],errors='coerce')
    base_h=ent_h[(ent_h['ask']>=0.05)&(ent_h['ask']<=0.90)].copy()
    arm_h=base_h[base_h['ev_post']>0].copy()
    for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
        horizon_results[f'T{horizon}_{pol}']=arm_metrics(arm_h,pd.Series(True,index=arm_h.index),Lcol,Fcol,f'T{horizon}_{pol}')
log('CA3 horizon done')

# cadence / snapshot-gap sensitivity: stratify fills by gap
cadence={}
for pol,Lcol,Fcol,gap in [('bid','L_bid','fill_bid','gap_min_bid'),('bid1c','L_1c','fill_1c','gap_min_1c')]:
    fills=arm2[arm2[Fcol].astype(bool)].copy()
    # by gap buckets
    buckets=[('0_30min',0,30),('30_90min',30,90),('90_180min',90,180),('180plus',180,99999)]
    rows=[]
    for bname,lo,hi in buckets:
        m=(fills[gap]>=lo)&(fills[gap]<hi)
        sub=fills[m]
        if len(sub)==0: 
            rows.append({'bucket':bname,'n_fills':0}); continue
        fee=kalshi_fee(sub[Lcol].astype(float),0.0175)
        profit=(sub['hit'].astype(float)-(sub[Lcol].astype(float)+fee)); cap=(sub[Lcol].astype(float)+fee)
        rows.append({'bucket':bname,'n_fills':int(len(sub)),'n_dates':int(sub['slate_date'].nunique()),
                     'roi':float(profit.sum()/cap.sum()) if cap.sum()>0 else None,'hit':float(sub['hit'].mean()),
                     'mean_L':float(sub[Lcol].mean())})
    cadence[pol]=rows

# ---- Counterargument 4: queue-priority haircuts + discrete $1 ledger ----
log('CA4: queue/ledger...')
ca4={}
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    fills_mask=arm[Fcol].astype(bool)
    L=arm[Lcol].astype(float); y=arm['hit'].astype(float); fee_m=kalshi_fee(L,0.0175)
    fee_t=kalshi_fee(L,0.07)
    traded_through = arm['future_min_ask'] < L - 1e-9
    touched_only = (~traded_through) & fills_mask
    # Q0 strict touch (baseline)
    q0_mask=fills_mask
    # Q1 trade-through only
    q1_mask=fills_mask & traded_through
    # Q2 adverse queue 50: 100% trade-through, 50% touch (deterministic by hash for reproducibility? or expected value)
    # Use expected-value: profit = TT_profit + 0.5*touch_profit
    # But for bootstrap we need row-level. We'll do a deterministic selection: keep touch fills where hash(ticker)%2==0
    touch_idx=arm.index[touched_only]
    rngq=np.random.default_rng(56056)
    keep_touch=set(rngq.choice(touch_idx.to_numpy(), size=int(np.ceil(len(touch_idx)*0.5)), replace=False).tolist()) if len(touch_idx) else set()
    q2_mask = traded_through & fills_mask | pd.Series(arm.index.isin(keep_touch), index=arm.index)
    # Q3 unfilled fallback: unfilled entries cross at taker ask? no - "abstain vs cross-to-taker" - model: when not filled, do nothing (so only filled counted) same as Q0 for maker; but also a variant where we take taker on unfilled if ev>0
    # Better interpret: Q3 = for entries that did NOT fill at maker, cross spread at taker (pay ask+fee) if EV>0 at entry ask.
    # That means portfolio includes maker fills plus taker fills on unfilled.
    # maker component
    maker_profit=q0_mask.astype(float)*(y-(L+fee_m))
    maker_cap=q0_mask.astype(float)*(L+fee_m)
    # taker fallback on unfilled
    unfilled = ~fills_mask
    taker_profit = unfilled.astype(float)*(y-(arm['ask']+arm['fee_taker']))
    taker_cap = unfilled.astype(float)*(arm['ask']+arm['fee_taker'])
    q3_profit = maker_profit + taker_profit
    q3_cap = maker_cap + taker_cap

    scenarios={}
    def add_scen(name, mask):
        prof=mask.astype(float)*(y-(L+fee_m)); cap=mask.astype(float)*(L+fee_m)
        scenarios[name]={
            'n_fills':int(mask.sum()), 'fill_rate':float(mask.mean()),
            'roi':float(prof.sum()/cap.sum()) if cap.sum()>0 else None,
            'total_profit':float(prof.sum()), 'total_capital':float(cap.sum()),
            'roi_ci_gid':boot_roi(prof.to_numpy(),cap.to_numpy(),arm['gid'],B=B,seed=int(rng.integers(1,10**9)))['ci'],
            'roi_ci_date':boot_roi(prof.to_numpy(),cap.to_numpy(),arm['slate_date'],B=B,seed=int(rng.integers(1,10**9)))['ci'],
        }
    add_scen('Q0_STRICT_TOUCH', q0_mask)
    add_scen('Q1_TRADETHROUGH_ONLY', q1_mask)
    add_scen('Q2_ADVERSE_QUEUE_50', q2_mask)
    # Q3
    scenarios['Q3_UNFILLED_TAKER_FALLBACK']={
        'n_fills_maker':int(q0_mask.sum()),'n_taker_fallback':int(unfilled.sum()),
        'roi_combined':float(q3_profit.sum()/q3_cap.sum()) if q3_cap.sum()>0 else None,
        'roi_maker_only':float(maker_profit.sum()/maker_cap.sum()) if maker_cap.sum()>0 else None,
        'roi_taker_fallback_only':float(taker_profit.sum()/taker_cap.sum()) if taker_cap.sum()>0 else None,
        'total_profit':float(q3_profit.sum()), 'total_capital':float(q3_cap.sum()),
        'roi_ci_gid':boot_roi(q3_profit.to_numpy(),q3_cap.to_numpy(),arm['gid'],B=B,seed=int(rng.integers(1,10**9)))['ci'],
        'roi_ci_date':boot_roi(q3_profit.to_numpy(),q3_cap.to_numpy(),arm['slate_date'],B=B,seed=int(rng.integers(1,10**9)))['ci'],
    }
    # also Q3b: abstain on unfilled (same as Q0) - explicit
    scenarios['Q3b_ABSTAIN_UNFILLED']=scenarios['Q0_STRICT_TOUCH']

    # discrete $1 compounding on fill stream (chronological by entry_ts then ticker)
    fills = arm2[arm2[Fcol].astype(bool)].copy()
    fills['entry_ts']=pd.to_datetime(fills['entry_ts'])
    fills=fills.sort_values(['entry_ts','ticker','side']).reset_index(drop=True)
    fills['L']=fills[Lcol].astype(float)
    fills['fee']=kalshi_fee(fills['L'],0.0175)
    fills['cost']=fills['L']+fills['fee']
    fills['pnl_per_contract']=fills['hit'].astype(float)-fills['cost']
    # ev proxy for kelly: use model_p - cost
    fills['edge']=fills['model_p'].astype(float)-fills['cost']
    # kelly fraction f* = edge / (1-cost) for binary contract paying 1
    denom=(1.0-fills['cost']).clip(lower=0.01)
    fills['kelly_full']= (fills['edge']/denom).clip(lower=0.0)
    ledger_sims={}
    for B0 in [10,25,50,100,250]:
        for fk_name,fk in [('flat1',None),('flat2',None),('kelly10',0.10),('kelly25',0.25),('kelly50',0.50)]:
            bankroll=B0; busted=False; path=[B0]; n_bets=0; n_contracts=0
            for _,r in fills.iterrows():
                cost=float(r['cost']); pnl1=float(r['pnl_per_contract'])
                if fk_name.startswith('flat'):
                    n=int(fk_name.replace('flat',''))
                else:
                    f=fk*float(r['kelly_full'])
                    n=int(math.floor(bankroll*f/cost)) if cost>0 else 0
                n=max(0,n)
                if n==0: 
                    path.append(bankroll); continue
                # cap by bankroll
                if n*cost>bankroll:
                    n=int(math.floor(bankroll/cost))
                if n<=0:
                    path.append(bankroll); continue
                n_bets+=1; n_contracts+=n
                bankroll = bankroll + n*pnl1
                path.append(bankroll)
                if bankroll<=0: busted=True; bankroll=0.0; break
            ledger_sims[f'B{B0}_{fk_name}']=dict(B0=B0,policy=fk_name,final=float(bankroll),busted=busted,
                                                 n_bets=n_bets,n_contracts=n_contracts,
                                                 max_dd=float(min(np.array(path)-np.maximum.accumulate(np.array(path)))) if path else 0.0,
                                                 min_bankroll=float(min(path)))
    ca4[pol]=dict(scenarios=scenarios, ledger_sims=ledger_sims,
                  n_traded_through=int(traded_through.sum() & fills_mask.sum()),
                  n_touched_only=int(touched_only.sum()),
                  n_fills_total=int(fills_mask.sum()))
log('CA4 done')

# ---- Shadow sim cross-check ----
log('Shadow sim cross-check...')
shadow={}
try:
    sh=pd.read_parquet(str(HERE/'fbq404_work/shadow_sim.parquet'))
    sh=sh[sh['series']=='KXNBAPTS'].copy()
    shadow['rows']=int(len(sh)); shadow['dates']=sorted(sh['slate_date'].astype(str).unique().tolist()); shadow['n_dates']=int(sh['slate_date'].nunique())
    # shadow has min_side_ask_pretip, fill_at_L, L, bid, ask etc. No snapshot_ts_utc.
    sh['future_min_ask']=pd.to_numeric(sh['min_side_ask_pretip'],errors='coerce')
    sh['bid']=pd.to_numeric(sh['bid'],errors='coerce'); sh['ask']=pd.to_numeric(sh['ask'],errors='coerce')
    sh['L_bid']=ms.passive_limit(sh['bid'].to_numpy(),sh['ask'].to_numpy(),'bid')
    sh['L_1c']=ms.passive_limit(sh['bid'].to_numpy(),sh['ask'].to_numpy(),'bid1c')
    fma=sh['future_min_ask'].to_numpy(float)
    sh['fill_bid']=(fma<=sh['L_bid'].to_numpy(float)+1e-9)
    sh['fill_1c']=(fma<=sh['L_1c'].to_numpy(float)+1e-9)
    sh['spread']=pd.to_numeric(sh.get('spread',sh['ask']-sh['bid']),errors='coerce')
    shadow['columns']=list(sh.columns)[:40]
    # model EV proxy not directly possible without main_line/player; use shadow's own model_p as reference only
    # but we can at least report blind-all fill stats on shadow for the same band.
    sh['hit']=pd.to_numeric(sh['hit'],errors='coerce').fillna(0).astype(int)
    sh['gid']=sh['gid'].astype(str); sh['slate_date']=sh['slate_date'].astype(str)
    base_s=sh[(sh['ask']>=0.05)&(sh['ask']<=0.90)].copy()
    shadow['base_n']=int(len(base_s)); shadow['arm_n']=None; shadow['arm_dates']=int(base_s['slate_date'].nunique())
    shadow['note']='TOO SHORT (<15 dates) diagnostic only; no EB model_p/main_line in shadow cache so EB_FULL-vs-blind not reproducible here; reporting blind-all and observed fill stats only.'
    for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
        shadow[pol+'_all_base']=arm_metrics(base_s,pd.Series(True,index=base_s.index),Lcol,Fcol,f'shadow_base_{pol}')
        # also by ask band
        rows=[]
        for bname,lo,hi in [('05_35',0.05,0.35),('35_70',0.35,0.70),('70_90',0.70,0.90)]:
            m=(base_s['ask']>=lo)&(base_s['ask']<hi) if hi<0.90 else (base_s['ask']>=lo)&(base_s['ask']<=hi)
            rows.append(arm_metrics(base_s,m,Lcol,Fcol,f'shadow_{pol}_{bname}'))
        shadow[pol+'_bands']=rows
    # fill-conditional adverse selection overall
    for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
        fills=base_s[base_s[Fcol]]
        shadow[f'{pol}_y_all']=float(base_s['hit'].mean()) if len(base_s) else None
        shadow[f'{pol}_y_fill']=float(fills['hit'].mean()) if len(fills) else None
        shadow[f'{pol}_as']=float(fills['hit'].mean()-base_s['hit'].mean()) if len(fills) else None
except Exception as e:
    shadow={'error':str(e),'note':'shadow_sim unavailable'}
log(f'shadow done: {shadow.get("n_dates")} dates')

# ---- Multiplicity ----
log('Multiplicity...')
# collect all formal p-values from CA1/CA2/CA3/CA4 where we have CIs
formal_tests=[]
# CA1: main price bands (ask band) for both policies - pre-registered style strata
for pol in ['bid','bid1c']:
    for row in ca1[pol]:
        if row.get('band_type')=='ask_band' and row.get('band') in ['05_35','35_70','70_90']:
            formal_tests.append({'id':f"CA1|{pol}|{row['band']}",'family':'CA1_price_band','point':row.get('roi_fill'),
                                 'p_gid':row.get('roi_p_gid'),'p_date':row.get('roi_p_date'),
                                 'ci_gid':row.get('roi_ci_gid'),'ci_date':row.get('roi_ci_date'),
                                 'n_fills':row.get('n_fills'),'n_fill_dates':row.get('n_fill_dates')})
        if row.get('band_type')=='side_x_askband':
            formal_tests.append({'id':f"CA1|{pol}|{row['band']}",'family':'CA1_side_x_band','point':row.get('roi_fill'),
                                 'p_gid':row.get('roi_p_gid'),'p_date':row.get('roi_p_date'),
                                 'ci_gid':row.get('roi_ci_gid'),'ci_date':row.get('roi_ci_date'),
                                 'n_fills':row.get('n_fills'),'n_fill_dates':row.get('n_fill_dates')})
# CA2: paired diffs
for pol in ['bid','bid1c']:
    for k,v in ca2[pol]['diffs'].items():
        formal_tests.append({'id':f'CA2|{pol}|{k}','family':'CA2_paired_diff','point':v.get('point'),
                             'p':v.get('p'),'ci':v.get('ci'),'point_a':v.get('point_a'),'point_b':v.get('point_b'),
                             'n_clusters':v.get('n_clusters')})
# CA3: horizon sensitivity
for k,v in horizon_results.items():
    formal_tests.append({'id':f'CA3_horizon|{k}','family':'CA3_horizon','point':v.get('roi_fill'),
                         'p_gid':v.get('roi_p_gid'),'p_date':v.get('roi_p_date'),
                         'ci_gid':v.get('roi_ci_gid'),'ci_date':v.get('roi_ci_date'),
                         'n_fills':v.get('n_fills'),'n_fill_dates':v.get('n_fill_dates')})
# CA4: queue scenarios
for pol in ['bid','bid1c']:
    for name,sc in ca4[pol]['scenarios'].items():
        if name=='Q3b_ABSTAIN_UNFILLED': continue
        p=None; # derive from CI? we have CIs not p; compute conservative p from ci
        ci_g=sc.get('roi_ci_gid'); ci_d=sc.get('roi_ci_date')
        # store as ci-based
        formal_tests.append({'id':f'CA4|{pol}|{name}','family':'CA4_queue','point':sc.get('roi',sc.get('roi_combined')),
                             'ci_gid':ci_g,'ci_date':ci_d,'n_fills':sc.get('n_fills',sc.get('n_fills_maker'))})

# compute p_cons where possible
for t in formal_tests:
    ps=[t.get('p_gid'),t.get('p_date'),t.get('p')]
    ps=[x for x in ps if x is not None and np.isfinite(x)]
    t['p_cons']=max(ps) if ps else None
# BH/Holm on tests with p_cons
pvals=[t['p_cons'] for t in formal_tests]
bh,holm=bh_holm(pvals)
for t,b,h in zip(formal_tests,bh,holm):
    t['q_bh']=float(b) if np.isfinite(b) else None
    t['p_holm']=float(h) if np.isfinite(h) else None
    # pass = both CIs > 0 when present AND q_bh<=0.05 when present
    ci_ok=True
    for k in ['ci_gid','ci_date','ci']:
        ci=t.get(k)
        if ci and ci[0] is not None:
            if ci[0]<=0: ci_ok=False
    t['ci_all_gt0']=ci_ok
    t['pass_bh']=bool(ci_ok and t.get('q_bh') is not None and t['q_bh']<=0.05)
    t['pass_holm']=bool(ci_ok and t.get('p_holm') is not None and t['p_holm']<=0.05)

n_bh=sum(1 for t in formal_tests if t.get('pass_bh'))
n_holm=sum(1 for t in formal_tests if t.get('pass_holm'))
log(f'formal tests={len(formal_tests)} BH pass={n_bh} Holm pass={n_holm}')

# ---- XRES-033 noise floor ----
# Compare EB_FULL vs blind-all (M0) as control; delta = ROI(M2)-ROI(M0). Delta_control? use M0 baseline noise (bootstrap SE proxy)
xres={}
for pol in ['bid','bid1c']:
    m2=ca2[pol]['arms']['M2_EB_FULL']
    m0=ca2[pol]['arms']['M0_BLIND_ALL']
    # Delta_control = half-width of M0 CI as noise proxy (conservative)
    ci0=m0.get('roi_ci_date') or m0.get('roi_ci_gid')
    if ci0 and ci0[0] is not None:
        delta_control=(ci0[1]-ci0[0])/2
    else:
        delta_control=None
    diff = (m2.get('roi_fill') or 0) - (m0.get('roi_fill') or 0)
    xres[pol]=dict(roi_m2=m2.get('roi_fill'), roi_m0=m0.get('roi_fill'), diff=diff,
                   delta_control_noise=delta_control,
                   passes_noise_floor=bool(delta_control is not None and diff > 2*delta_control),
                   note='XRES-033: EV_variant-EV_control > 2*Delta_control; uses M0 date-CI half-width as Delta_control proxy')
log('XRES done')

# ---- Verdict ----
# strict criteria
bid=ca2['bid']['arms']['M2_EB_FULL']; bid1c=ca2['bid1c']['arms']['M2_EB_FULL']
m0_bid=ca2['bid']['arms']['M0_BLIND_ALL']; m0_bid1c=ca2['bid1c']['arms']['M0_BLIND_ALL']
# price mix: does any narrow band show positive CI?
def any_narrow_positive(pol):
    for row in ca1[pol]:
        if row.get('band_type')=='ask_band' and row.get('band') in ['05_35','35_70','70_90']:
            ci=row.get('roi_ci_date') or row.get('roi_ci_gid')
            if ci and ci[0] is not None and ci[0]>0 and (row.get('n_fills') or 0)>=10:
                return True,row
    return False,None
narrow_bid,nb_row=any_narrow_positive('bid')
narrow_bid1c,nb1_row=any_narrow_positive('bid1c')

# blind beats EB?
blind_beats_bid = (m0_bid.get('roi_fill') or -999) >= (bid.get('roi_fill') or -999)
blind_beats_bid1c = (m0_bid1c.get('roi_fill') or -999) >= (bid1c.get('roi_fill') or -999)

# queue fragility
q1_bid_roi=ca4['bid']['scenarios']['Q1_TRADETHROUGH_ONLY']['roi']
q2_bid_roi=ca4['bid']['scenarios']['Q2_ADVERSE_QUEUE_50']['roi']
q1_bid1c_roi=ca4['bid1c']['scenarios']['Q1_TRADETHROUGH_ONLY']['roi']
q2_bid1c_roi=ca4['bid1c']['scenarios']['Q2_ADVERSE_QUEUE_50']['roi']

# LODO fragility
lodo_bids=[r['roi_fill'] for r in ca3['bid']['lodo'] if r.get('roi_fill') is not None]
lodo_bid1c=[r['roi_fill'] for r in ca3['bid1c']['lodo'] if r.get('roi_fill') is not None]

verdict_flags={
    'repro_matches_fbq505': abs((repro['bid']['roi'] or 0)-0.10059857115273214)<0.0006 and abs((repro['bid1c']['roi'] or 0)-0.06693763495490919)<0.0006,
    'n_fills_bid':repro['bid']['n_fills'],'n_fills_bid1c':repro['bid1c']['n_fills'],
    'blind_all_beats_or_matches_eb_bid':blind_beats_bid,
    'blind_all_beats_or_matches_eb_bid1c':blind_beats_bid1c,
    'any_narrow_band_ci_gt0_bid':narrow_bid,
    'any_narrow_band_ci_gt0_bid1c':narrow_bid1c,
    'q1_tradethrough_only_roi_bid':q1_bid_roi,
    'q2_adverse_queue50_roi_bid':q2_bid_roi,
    'q1_tradethrough_only_roi_bid1c':q1_bid1c_roi,
    'q2_adverse_queue50_roi_bid1c':q2_bid1c_roi,
    'lodo_min_roi_bid':min(lodo_bids) if lodo_bids else None,
    'lodo_max_roi_bid':max(lodo_bids) if lodo_bids else None,
    'lodo_min_roi_bid1c':min(lodo_bid1c) if lodo_bid1c else None,
    'logo_worst_removal_roi_bid':ca3['bid']['logo_min_roi_remaining'],
    'xres033_pass_bid':xres['bid']['passes_noise_floor'],
    'xres033_pass_bid1c':xres['bid1c']['passes_noise_floor'],
}

# decision
hard_fail = (blind_beats_bid and blind_beats_bid1c) or (not narrow_bid and not narrow_bid1c) or (q1_bid_roi is not None and q1_bid_roi < 0 and q1_bid1c_roi is not None and q1_bid1c_roi < 0)
promote = (not hard_fail) and narrow_bid and (not blind_beats_bid) and (q1_bid_roi is not None and q1_bid_roi>0) and xres['bid']['passes_noise_floor']
recommendation = 'PROMOTE' if promote else 'REJECT'
confidence = 'low' if not promote else 'moderate'
reason = []
if blind_beats_bid: reason.append('M0 blind-all >= EB_FULL on bid (model adds no selection value)')
if blind_beats_bid1c: reason.append('M0 blind-all >= EB_FULL on bid1c')
if not narrow_bid and not narrow_bid1c: reason.append('no narrow price band has date/gid CI>0 with >=10 fills (wide-band mix)')
if q1_bid_roi is not None and q1_bid_roi < 0: reason.append('trade-through-only bid ROI negative (touch fills carry edge)')
if q2_bid_roi is not None and q2_bid_roi < 0: reason.append('50% touch haircut flips bid ROI negative')
if not xres['bid']['passes_noise_floor']: reason.append('XRES-033 noise floor fails for bid')
reason.append('FBQ-505 F3 Brier worse than market mid in all domains (no model lift)')
reason.append('shadow_sim diagnostic only (10 dates) insufficient for promotion')

verdict_flags['recommendation']=recommendation
verdict_flags['confidence']=confidence
verdict_flags['reasons']=reason

# ---- assemble JSON ----
out={
    'study':'SLQ-056',
    'generated_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
    'seed':SEED,'bootstrap_B':B,
    'subject':'FBQ-505 NBA_PTS 05_90 maker EDGE forensic audit',
    'reproduction':repro,
    'coverage':{
        'quote_time_log_glob':QUOTE_GLOB,
        'results_jsonl':str(ROOT/'research/forward_tracker/results.jsonl'),
        'f3_t30_alt_rows':int(len(alt)),'f3_t30_dates':int(df['sd'].nunique()),
        'maker_frontier_horizon_min':60,'maker_frontier_alt_rows':int(len(ent_alt)),'maker_frontier_dates':int(ent_alt['slate_date'].nunique()),
        'base_05_90_entries':int(len(base)),'arm_ev_gt0_entries':int(len(arm)),
        'nov_28_29_excluded':True,'et_slate_dates':True,
        'train_seasons':['2023-24','2024-25','2025-26'],'test_period':'Dec 2026 F3 forward (ET slate dates)',
        'date_min':str(ent_alt['slate_date'].min()),'date_max':str(ent_alt['slate_date'].max()),
        'n_days':int(ent_alt['slate_date'].nunique()),
    },
    'ledger_summary':ledger_summary,
    'fill_ledger':ledger_df.to_dict('records'),
    'ca1_price_mix':ca1,
    'ca2_blind_controls':ca2,
    'ca3_lodo_logo_cadence':{**ca3,'horizon_sensitivity':horizon_results,'cadence_gap_buckets':cadence},
    'ca4_queue_ledger':ca4,
    'shadow_sim_crosscheck':shadow,
    'multiplicity':{'n_tests':len(formal_tests),'n_bh_pass':n_bh,'n_holm_pass':n_holm,'tests':formal_tests},
    'xres033_noise_floor':xres,
    'verdict':verdict_flags,
}
# sanitize
def san(o):
    if isinstance(o,dict): return {str(k):san(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [san(v) for v in o]
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,(np.floating,float)):
        v=float(o); return v if math.isfinite(v) else None
    if isinstance(o,(np.bool_,)): return bool(o)
    if isinstance(o,(np.ndarray,)): return san(o.tolist())
    if o is None or isinstance(o,(str,int,bool)): return o
    try:
        if pd.isna(o): return None
    except Exception: pass
    return str(o)
out=san(out)
OUT_JSON.write_text(json.dumps(out,indent=2))
log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)')

# ---- Markdown report ----
def fmt(x,nd=2,pct=False):
    if x is None: return 'NA'
    try: v=float(x)
    except: return 'NA'
    if not math.isfinite(v): return 'NA'
    return f'{v*100:+.{nd}f}%' if pct else f'{v:.{nd}f}'
def ci(c,pct=True):
    if not c or c[0] is None: return 'NA'
    return f"[{fmt(c[0],pct=pct)}, {fmt(c[1],pct=pct)}]"

lines=[]
a=lines.append
a('# SLQ-056 — Forensic Audit: FBQ-505 NBA_PTS 05_90 Maker EDGE')
a('')
a(f"Generated: {out['generated_at']} | seed={SEED} B={B}")
a('')
a('## Strongest counterargument tested first')
a('')
a('**Counterargument (primary):** The +10.06% (bid) / +6.69% (bid1c) maker ROI is a wide-band price-mix / queue-survivorship mirage, not a deployable EB_FULL execution edge. FBQ-505 pooled 05-90c into one bucket; high-probability 70-90c favorites can fill more often and win more often, making `y_fill-y_all` positive even with zero model skill. EB_FULL has worse F3 Brier than market mid in every domain, so a blind passive resting bid on the same NBA_PTS alt universe should match or beat it. With only 69/111 fills over 15/16 dates and 30-min snapshot cadence, a handful of trade-through/touch outcomes or queue losses can erase the edge.')
a('')
a('## Verdict')
a('')
a(f"**Recommendation: {recommendation} (confidence: {confidence})**")
a('')
for r in reason: a(f'- {r}')
a('')
a('## Reproduction (must match FBQ-505 within 0.05pp)')
a('')
a('| Policy | n_entries | n_fills | fill_dates | ROI | y_fill | y_all | AS(y_fill-y_all) |')
a('|---|---:|---:|---:|---:|---:|---:|---:|')
for pol in ['bid','bid1c']:
    r=repro[pol]
    a(f"| {pol} | {r['n_entries']} | {r['n_fills']} | {r['n_fill_dates']} | {fmt(r['roi'],2,True)} | {fmt(r['y_fill'],4)} | {fmt(r['y_all'],4)} | {fmt(r['adverse_vs_all'],4,True)} |")
a('')
a(f"FBQ-505 reference: bid ROI +10.06%, 69 fills, 15 fill dates, AS +21.45pp; bid1c ROI +6.69%, 111 fills, 16 fill dates, AS +14.52pp. Repro match={verdict_flags['repro_matches_fbq505']}.")
a('')
a('## Coverage / gates')
a('')
c=out['coverage']
a(f"- ET slate dates only (game_start_utc -> America/New_York). Nov 28-29 excluded: {c['nov_28_29_excluded']}")
a(f"- Maker frontier: {c['maker_frontier_alt_rows']} alt rows, {c['n_days']} ET dates ({c['date_min']}..{c['date_max']}), horizon=60min (T-45..T-75 nearest snapshot per FBQ-505).")
a(f"- F3 T30 alt rows: {c['f3_t30_alt_rows']} over {c['f3_t30_dates']} dates.")
a(f"- Historical model: train seasons {c['train_seasons']} (all-history fit for F3 model), real-vig only; translated_main_fair used = 0.")
a(f"- Shadow sim: {shadow.get('n_dates','NA')} dates (TOO SHORT <15) — diagnostic only, not an EDGE gate.")
a('')
a('## 1) Fill-level forensic ledger')
a('')
for pol in ['bid','bid1c']:
    s=ledger_summary[pol]
    a(f"### {pol}")
    a(f"- fills={s['n']} traded_through={s['n_traded_through']} ({fmt(s['pct_traded_through'],2,True)}) touched_only={s['n_touched_only']}")
    a(f"- mean spread={fmt(s['mean_spread'],4)} mean entry mtt={fmt(s['mean_entry_mtt'],1)}m mean gap-to-fill={fmt(s['mean_gap_min'],1)}m median gap={fmt(s['median_gap_min'],1)}m mean fill mtt={fmt(s['mean_fill_mtt'],1)}m")
    a(f"- unique games={s['unique_games']} unique dates={s['unique_dates']}")
    a('')
    a('| date | fills | games | ROI | profit | capital |')
    a('|---|---:|---:|---:|---:|---:|')
    for d in s['by_date']:
        a(f"| {d['slate_date']} | {d['n_fills']} | {d['n_games']} | {fmt(d['roi'],2,True)} | {fmt(d['profit'],3)} | {fmt(d['capital'],3)} |")
    a('')
a('## 2) CA1 — Price-band / YES-NO / line-distance decomposition')
a('')
a('EB_FULL-selected entries only. Ask-band strata are the decision-relevant view (what price the bot would post/rest near).')
a('')
for pol in ['bid','bid1c']:
    a(f'### {pol}')
    a('| stratum | n_entries | n_fills | fill_dates | y_all | y_fill | AS | ROI_fill | ROI CI gid | ROI CI date |')
    a('|---|---:|---:|---:|---:|---:|---:|---:|---|---|')
    for row in ca1[pol]:
        if row.get('band_type') in ('ask_band','side','side_x_askband') and row.get('band') in ('05_35','35_70','70_90','yes','no','yes_05_35','yes_35_70','yes_70_90','no_05_35','no_35_70','no_70_90'):
            a(f"| {row['label']} | {row.get('n_entries',0)} | {row.get('n_fills',0)} | {row.get('n_fill_dates',0)} | {fmt(row.get('y_all'),4)} | {fmt(row.get('y_fill'),4)} | {fmt(row.get('adverse_vs_all'),4,True)} | {fmt(row.get('roi_fill'),2,True)} | {ci(row.get('roi_ci_gid'))} | {ci(row.get('roi_ci_date'))} |")
    a('')
a('**Reading:** if positive ROI concentrates in 70-90c favorites while 05-35/35-70 are weak/negative, the pooled 05_90 edge is price-mix composition, not model alpha.')
a('')
a('## 3) CA2 — EB_FULL vs blind / unconditional / anti-selection controls')
a('')
for pol in ['bid','bid1c']:
    a(f'### {pol}')
    a('| arm | n_entries | n_fills | fill_rate | y_all | y_fill | AS | ROI_fill | CI gid | CI date |')
    a('|---|---:|---:|---:|---:|---:|---:|---:|---|---|')
    for name,armm in ca2[pol]['arms'].items():
        a(f"| {name} | {armm.get('n_entries',0)} | {armm.get('n_fills',0)} | {fmt(armm.get('fill_rate'),2,True)} | {fmt(armm.get('y_all'),4)} | {fmt(armm.get('y_fill'),4)} | {fmt(armm.get('adverse_vs_all'),4,True)} | {fmt(armm.get('roi_fill'),2,True)} | {ci(armm.get('roi_ci_gid'))} | {ci(armm.get('roi_ci_date'))} |")
    a('')
    a('Paired ROI diffs (cluster bootstrap):')
    a('| diff | point | CI | p_one_sided(A<=B) | n_clusters |')
    a('|---|---:|---|---:|---:|')
    for k,v in ca2[pol]['diffs'].items():
        a(f"| {k} | {fmt(v.get('point'),2,True)} | {ci(v.get('ci'))} | {fmt(v.get('p'),4)} | {v.get('n_clusters','')} |")
    a('')
a('## 4) CA3 — LODO/LOGO/cadence/horizon sensitivity')
a('')
for pol in ['bid','bid1c']:
    a(f'### {pol}')
    c3=ca3[pol]
    a(f"- LOGO games with fills={c3['logo_n_games_with_fills']} ROI range when dropping one game: [{fmt(c3['logo_min_roi_remaining'],2,True)}, {fmt(c3['logo_max_roi_remaining'],2,True)}]")
    a(f"- LODO min/max ROI: [{fmt(min(r['roi_fill'] for r in c3['lodo']),2,True)}, {fmt(max(r['roi_fill'] for r in c3['lodo']),2,True)}]")
    a('')
    a('| dropped date | dropped fills | remaining ROI | remaining fills | CI date |')
    a('|---|---:|---:|---:|---|')
    for r in sorted(c3['lodo'], key=lambda x:(x.get('roi_fill') or 9)):
        a(f"| {r['dropped_date']} | {r['dropped_date_fills']} | {fmt(r.get('roi_fill'),2,True)} | {r.get('n_fills')} | {ci(r.get('roi_ci_date'))} |")
    a('')
    a('Top fill-profit concentration by date:')
    a('| date | fills | games | ROI | profit | capital |')
    a('|---|---:|---:|---:|---:|---:|')
    for d in c3['fill_concentration_by_date'][:8]:
        a(f"| {d['slate_date']} | {int(d['n_fills'])} | {''} | {fmt(d['roi'],2,True)} | {fmt(d['profit'],3)} | {fmt(d['capital'],3)} |")
    a('')
a('### Horizon sensitivity')
a('')
a('| horizon/policy | n_entries | n_fills | fill_dates | ROI_fill | CI gid | CI date |')
a('|---|---:|---:|---:|---:|---|---|')
for k in sorted(horizon_results.keys()):
    v=horizon_results[k]
    a(f"| {k} | {v.get('n_entries',0)} | {v.get('n_fills',0)} | {v.get('n_fill_dates',0)} | {fmt(v.get('roi_fill'),2,True)} | {ci(v.get('roi_ci_gid'))} | {ci(v.get('roi_ci_date'))} |")
a('')
a('### Fill gap-to-fill (cadence proxy)')
a('')
for pol,rows in cadence.items():
    a(f'**{pol}**')
    a('| gap bucket | n_fills | n_dates | ROI | hit | mean_L |')
    a('|---|---:|---:|---:|---:|---:|')
    for r in rows:
        a(f"| {r['bucket']} | {r.get('n_fills',0)} | {r.get('n_dates','')} | {fmt(r.get('roi'),2,True)} | {fmt(r.get('hit'),4)} | {fmt(r.get('mean_L'),4)} |")
    a('')
a('## 5) CA4 — Queue-priority haircuts & discrete $1 ledger')
a('')
for pol in ['bid','bid1c']:
    c4=ca4[pol]
    a(f'### {pol} (traded_through={c4["n_traded_through"]}, touched_only={c4["n_touched_only"]}, fills={c4["n_fills_total"]})')
    a('| scenario | n_fills | ROI | CI gid | CI date | total_profit | total_capital |')
    a('|---|---:|---:|---|---|---:|---:|')
    for name,sc in c4['scenarios'].items():
        if name=='Q3b_ABSTAIN_UNFILLED': continue
        roi=sc.get('roi',sc.get('roi_combined'))
        nf=sc.get('n_fills',sc.get('n_fills_maker'))
        a(f"| {name} | {nf} | {fmt(roi,2,True)} | {ci(sc.get('roi_ci_gid'))} | {ci(sc.get('roi_ci_date'))} | {fmt(sc.get('total_profit'),3)} | {fmt(sc.get('total_capital'),3)} |")
    a('')
    a('Discrete $1 compounding (chronological fills):')
    a('| config | final bankroll | busted | n_bets | n_contracts | min_bankroll | max_dd |')
    a('|---|---:|---:|---:|---:|---:|---:|')
    for k,v in c4['ledger_sims'].items():
        a(f"| {k} | {fmt(v['final'],2)} | {v['busted']} | {v['n_bets']} | {v['n_contracts']} | {fmt(v['min_bankroll'],2)} | {fmt(v['max_dd'],2)} |")
    a('')
a('## 6) Shadow sim cross-check (diagnostic only, <15 dates)')
a('')
if 'error' in shadow:
    a(f"- shadow_sim error: {shadow['error']}")
else:
    a(f"- shadow_sim KXNBAPTS rows={shadow.get('rows')} dates={shadow.get('n_dates')} ({shadow.get('note')})")
    a(f"- base_05_90 entries={shadow.get('base_n')} arm_ev>0={shadow.get('arm_n')} arm_dates={shadow.get('arm_dates')}")
    for pol in ['bid','bid1c']:
        r=shadow.get(pol,{})
        a(f"- {pol} EB_FULL: fills={r.get('n_fills')} fill_dates={r.get('n_fill_dates')} ROI={fmt(r.get('roi_fill'),2,True)} CI_date={ci(r.get('roi_ci_date'))}")
        r2=shadow.get(pol+'_all_base',{})
        a(f"- {pol} BLIND_ALL base: fills={r2.get('n_fills')} fill_dates={r2.get('n_fill_dates')} ROI={fmt(r2.get('roi_fill'),2,True)} CI_date={ci(r2.get('roi_ci_date'))}")
a('')
a('## 7) Multiplicity / XRES-033')
a('')
a(f"- Formal tests: {len(formal_tests)}; BH pass (ci>0 & q_bh<=0.05): {n_bh}; Holm pass: {n_holm}.")
for pol in ['bid','bid1c']:
    x=xres[pol]
    a(f"- XRES-033 {pol}: ROI(M2_EB_FULL)={fmt(x['roi_m2'],2,True)} ROI(M0_BLIND_ALL)={fmt(x['roi_m0'],2,True)} diff={fmt(x['diff'],2,True)} delta_control_noise={fmt(x['delta_control_noise'],2,True)} pass={x['passes_noise_floor']}")
a('')
a('## 8) Recommendation (deployable spec gate)')
a('')
a(f"**{recommendation}** (confidence {confidence}).")
a('')
a('Rationale:')
for r in reason: a(f'- {r}')
a('')
a('Deployable spec gate: do NOT promote NBA_PTS 05_90 maker to Bet Placer / live routing. If revisited, require (a) narrow-band positive date-CI after BH/Holm across the full grid, (b) EB_FULL > blind-all by >=2x noise floor out of sample, (c) trade-through-only ROI positive, (d) 30+ fill dates with shadow/production-cadence confirmation, (e) no Brier-worse-than-market model as the selection gate.')
a('')
a('## Limitations')
a('')
a('- This is a forensic audit of FBQ-505 artifacts; no new model training except reproducing FBQ-505 EB model on same historical panel.')
a('- Maker fill simulation uses quote_time_log min-ask touch within 30-min snapshots (FBQ-505/FBQ-400 convention), not real order-book queue position.')
a('- Shadow sim is 10 ET dates only (TOO SHORT) per CoS-064; used as diagnostic cross-check only.')
a('- No live orders/bets placed; no DB writes; no secrets accessed.')
a('- Small fill counts (69/111) => bootstrap CIs are wide and game/date concentration matters.')
a('')
OUT_MD.write_text('\n'.join(lines))
log(f'wrote {OUT_MD} ({OUT_MD.stat().st_size} bytes)')
log('DONE')
