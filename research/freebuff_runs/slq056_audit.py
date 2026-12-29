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

# load modules
sys.path.insert(0,str(HERE))
spec = importlib.util.spec_from_file_location('fbq505', str(HERE/'fbq505_ml_hierarchical_eb_variance_kurtosis_alt_tails.py'))
fbq = importlib.util.module_from_spec(spec); spec.loader.exec_module(fbq)
spec2 = importlib.util.spec_from_file_location('maker_fill_simulator', str(HERE/'maker_fill_simulator.py'))
ms = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(ms)

# helpers
def kalshi_fee(price, rate=0.07):
    p=np.clip(np.asarray(price,float),0,1)
    return np.ceil(rate*p*(1-p)*100.0 - 1e-12)/100.0

def roi_stats(profit, capital, clusters, B=B, seed=0):
    profit=np.asarray(profit,float); capital=np.asarray(capital,float)
    codes,uniq=pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    C=len(uniq)
    pt=float(profit.sum()/capital.sum()) if capital.sum()>0 else None
    if C<2:
        return dict(point=pt, ci=[None,None], p=None, n_clusters=C, n=len(profit))
    P=np.bincount(codes,weights=profit,minlength=C)
    Cap=np.bincount(codes,weights=capital,minlength=C)
    rr=np.random.default_rng(seed)
    dr=np.empty(B)
    for s in range(0,B,250):
        bs=min(250,B-s)
        idx=rr.integers(0,C,size=(bs,C))
        num=idx@P; den=idx@Cap
        with np.errstate(divide='ignore',invalid='ignore'):
            dr[s:s+bs]=np.where(den>0,num/den,np.nan)
    dr=dr[np.isfinite(dr)]
    if len(dr)<10: return dict(point=pt,ci=[None,None],p=None,n_clusters=C,n=len(profit))
    lo,hi=np.quantile(dr,[0.025,0.975])
    p=(1.0+float(np.sum(dr<=0.0)))/(len(dr)+1.0)
    return dict(point=pt, ci=[float(lo),float(hi)], p=float(p), n_clusters=C, n=len(profit))

def paired_roi_diff(df_a_mask, df_b_mask, df, profit_col, cap_col, cluster_col, B=B, seed=0):
    # diff = roi(A) - roi(B) on same df rows; masks boolean aligned to df
    # use cluster bootstrap on per-cluster profit/capital for both
    cl=df[cluster_col].astype(str).to_numpy()
    codes,uniq=pd.factorize(cl,sort=False); C=len(uniq)
    pa=df[profit_col].to_numpy(float)*df_a_mask.astype(float)
    ca=df[cap_col].to_numpy(float)*df_a_mask.astype(float)
    pb=df[profit_col].to_numpy(float)*df_b_mask.astype(float)
    cb=df[cap_col].to_numpy(float)*df_b_mask.astype(float)
    Pa, Ca = np.bincount(codes,weights=pa,minlength=C), np.bincount(codes,weights=ca,minlength=C)
    Pb, Cb = np.bincount(codes,weights=pb,minlength=C), np.bincount(codes,weights=cb,minlength=C)
    pt_a=float(pa.sum()/ca.sum()) if ca.sum()>0 else np.nan
    pt_b=float(pb.sum()/cb.sum()) if cb.sum()>0 else np.nan
    pt=float(pt_a-pt_b)
    if C<2: return dict(point=pt, point_a=pt_a, point_b=pt_b, ci=[None,None], p=None, n_clusters=C)
    rr=np.random.default_rng(seed); dr=np.empty(B)
    for s in range(0,B,250):
        bs=min(250,B-s); idx=rr.integers(0,C,size=(bs,C))
        na,da,nb,db = idx@Pa, idx@Ca, idx@Pb, idx@Cb
        with np.errstate(divide='ignore',invalid='ignore'):
            ra=np.where(da>0,na/da,np.nan); rb=np.where(db>0,nb/db,np.nan)
        dr[s:s+bs]=ra-rb
    dr=dr[np.isfinite(dr)]
    if len(dr)<10: return dict(point=pt,point_a=pt_a,point_b=pt_b,ci=[None,None],p=None,n_clusters=C)
    lo,hi=np.quantile(dr,[0.025,0.975])
    p=(1.0+float(np.sum(dr<=0.0)))/(len(dr)+1.0) # one-sided: A>B?
    return dict(point=pt,point_a=pt_a,point_b=pt_b,ci=[float(lo),float(hi)],p=float(p),n_clusters=C)

def summarize_arm(df, mask, Lcol, Fcol, label, cluster_cols=('gid','slate_date')):
    sub=df[mask].copy()
    if len(sub)==0:
        return dict(label=label,n=0)
    fill=sub[Fcol].astype(bool)
    L=sub[Lcol].astype(float)
    y=sub['hit'].astype(float)
    fee=kalshi_fee(L,0.0175)
    profit=fill.astype(float)*(y-(L+fee))
    cap=fill.astype(float)*(L+fee)
    out=dict(label=label,n_entries=int(len(sub)), n_fills=int(fill.sum()),
             fill_rate=float(fill.mean()), n_dates=int(sub['slate_date'].nunique()),
             n_fill_dates=int(sub.loc[fill,'slate_date'].nunique()) if fill.any() else 0,
             mean_ask=float(sub['ask'].mean()), mean_L=float(L.mean()),
             y_all=float(y.mean()), y_fill=float(y[fill].mean()) if fill.any() else None,
             adverse_vs_all=float(y[fill].mean()-y.mean()) if fill.any() else None,
             roi_fill=float(profit.sum()/cap.sum()) if cap.sum()>0 else None)
    for cc in cluster_cols:
        r=roi_stats(profit.to_numpy(),cap.to_numpy(),sub[cc],B=B,seed=int(rng.integers(1,10**9)))
        out[f'ci_{cc}']=r['ci']; out[f'p_{cc}']=r['p']; out[f'n_clusters_{cc}']=r['n_clusters']
    return out

log('script loaded')

# ---------------- Reproduce FBQ-505 NBA_PTS 05_90 entries ----------------
log('Building NBA_PTS historical panel & EB model (all-hist) ...')
panels = fbq.build_nba_props()
nba = panels['NBA_PTS']
log(f'NBA_PTS main rows={len(nba)} seasons={nba["season"].value_counts().to_dict()}')
model_all = fbq.fit_eb_model(nba)
log(f"model prior_sigma={model_all['shrink_stats']['prior_sigma']:.4f} nu={model_all['shrink_stats']['prior_nu']:.3f} cells={model_all['shrink_stats']['n_cells']}")

# F3 T-30 panel for NBA_PTS (for model_p_main mapping like fbq505)
log('Loading F3 quote panel (NBA_PTS) ...')
f3_cov={}
# reuse fbq505 loader but it loads all F3_SERIES; cheaper to do NBA only manually
con = __import__('duckdb').connect()
QUOTE_GLOB=str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
series=['KXNBAPTS']
ph=",".join("'"+s+"'" for s in series)
df = con.execute(f"""
    WITH b AS (
        SELECT ticker, series, sport, side, line, yes_bid, yes_ask, no_bid, no_ask, bid, ask,
               minutes_to_tip, game_key, game_id, player, team, kalshi_title,
               snapshot_ts_utc, game_start_utc,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
               row_number() OVER (PARTITION BY ticker, side
                                  ORDER BY abs(minutes_to_tip - 30), minutes_to_tip) rn
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        WHERE series IN ({ph}) AND pregame AND ask_valid AND minutes_to_tip > 0
          AND bid > 0 AND ask > 0 AND ask < 1
          AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
          AND game_start_utc IS NOT NULL
    )
    SELECT * FROM b WHERE rn = 1
""").df()
con.close()
res, n_res, res_dates = fbq.load_results_map()
df['sd']=df['sd'].astype(str)
df=df[~df['sd'].isin(list(fbq.NOV_EXCL))].copy()
df['result']=df['ticker'].map(res)
df=df[df['result'].notna()].copy()
df['y_side']=(df['result']==df['side']).astype(float)
df['domain']='NBA_PTS'
df['group_key']=[fbq.base_group_key(t,s) for t,s in zip(df['ticker'],df['series'])]
df['line']=pd.to_numeric(df['line'],errors='coerce')
for c in ['bid','ask','yes_bid','yes_ask','no_bid','no_ask','minutes_to_tip']:
    df[c]=pd.to_numeric(df[c],errors='coerce')
df=df[df['line'].notna()].copy()
df['mid_side']=0.5*(df['bid']+df['ask'])
df['yes_mid']=0.5*(df['yes_bid']+df['yes_ask'])
ys=df[df['side']=='yes'].copy(); ys['dist']=(ys['yes_mid']-0.5).abs(); ys=ys.sort_values(['group_key','dist','ticker'])
main=ys.drop_duplicates('group_key',keep='first')[['group_key','line','yes_mid']].rename(columns={'line':'main_line','yes_mid':'p_main_yes'})
df=df.merge(main,on='group_key',how='left')
df['delta']=df['line']-df['main_line']
df['is_alt']=df['delta'].abs()>1e-6
df['p_market_side']=np.clip(df['mid_side'],0.001,0.999)
# features for NBA_PTS
nba_hist = pd.read_parquet(HERE/'fs_nba_base.parquet')
nba_hist = nba_hist[nba_hist['season'].isin(fbq.ALL_HIST)].copy()
nba_hist['stat']=nba_hist['market'].map({'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'})
nba_hist['pkey']=nba_hist['player'].map(fbq.name_key).map(str)
nba_hist['cv']=pd.to_numeric(nba_hist['cv'],errors='coerce')
nba_look = nba_hist.dropna(subset=['cv']).groupby(['stat','pkey'])['cv'].median().to_dict()
df['grp_raw']= [nba_look.get(('pts', str(fbq.name_key(p))), np.nan) for p in df['player'].fillna('')]
df['feat_raw']=np.nan
df['creat_raw']=np.nan
# predict
alt=df[df['is_alt']].copy()
log(f'F3 NBA_PTS T30 rows={len(df)} alt={len(alt)} dates={df["sd"].nunique()}')
# predict for both sides
tmp = pd.DataFrame({'main_line':alt['main_line'].to_numpy(float),'alt_line':alt['line'].to_numpy(float),
                    'p_main':alt['p_main_yes'].to_numpy(float),'grp_raw':alt['grp_raw'].to_numpy(object),
                    'feat_raw':alt['feat_raw'].to_numpy(float),'creat_raw':alt['creat_raw'].to_numpy(float)})
p_yes = fbq.predict_f3_rows(tmp, model_all, 'EB_FULL')
pb1_yes = fbq.predict_f3_rows(tmp, model_all, 'B1_CLOSE')
side_yes = (alt['side']=='yes').to_numpy()
alt=alt.copy()
alt['p_model_eb_full']=np.where(side_yes,p_yes,1.0-p_yes)
alt['p_model_b1_close']=np.where(side_yes,pb1_yes,1.0-pb1_yes)
alt['fee_taker']=kalshi_fee(alt['ask'].to_numpy(float),0.07)
alt['ev_post']=alt['p_model_eb_full']-alt['ask']-alt['fee_taker']
alt['ev_post_b1']=alt['p_model_b1_close']-alt['ask']-alt['fee_taker']
log(f'alt with model_p={alt["p_model_eb_full"].notna().sum()} ev>0={(alt["ev_post"]>0).sum()}')

# build maker frontier entries (horizon 60) like fbq505
log('Loading maker frontier panel (NBA_PTS horizon=60) ...')
pan = ms.load_quote_panel(QUOTE_GLOB, str(ROOT/'research/forward_tracker/results.jsonl'),
                          ['KXNBAPTS'], spread_max=0.05, bad_mmdd=('11-28','11-29'))
pan = ms.add_future_min_ask(pan)
ent = ms.add_resting_orders(pan, require_future=True)
ent = ent[ent['horizon']==60].copy()
ent['side_yes']=(ent['side']=='yes').astype(int)
ent['domain']='NBA_PTS'
ent['group_key']=[fbq.base_group_key(t,s) for t,s in zip(ent['ticker'],ent['series'])]
# merge meta from T30
tick = alt.sort_values(['ticker','side']).drop_duplicates('ticker',keep='first')
# need yes_mid/p_main from df (both sides)
tick2 = df.sort_values(['ticker','side']).drop_duplicates('ticker',keep='first')
tmeta = tick2[['ticker','line','main_line','p_main_yes','grp_raw','feat_raw','creat_raw']].drop_duplicates('ticker').rename(columns={'line':'ticker_line'})
ent = ent.merge(tmeta,on='ticker',how='left')
ent['line']=pd.to_numeric(ent['ticker_line'],errors='coerce')
ent=ent[ent['main_line'].notna() & ent['p_main_yes'].notna() & ent['line'].notna()].copy()
ent['delta']=pd.to_numeric(ent['line'],errors='coerce')-ent['main_line']
ent['is_alt']=ent['delta'].abs()>1e-6
ent_alt=ent[ent['is_alt']].copy()
# model p
tmp2 = pd.DataFrame({'main_line':ent_alt['main_line'].to_numpy(float),'alt_line':pd.to_numeric(ent_alt['line'],errors='coerce').to_numpy(float),
                    'p_main':ent_alt['p_main_yes'].to_numpy(float),'grp_raw':ent_alt['grp_raw'].to_numpy(object),
                    'feat_raw':ent_alt['feat_raw'].to_numpy(float),'creat_raw':ent_alt['creat_raw'].to_numpy(float)})
py_yes=fbq.predict_f3_rows(tmp2, model_all,'EB_FULL')
pb1_yes2=fbq.predict_f3_rows(tmp2, model_all,'B1_CLOSE')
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
log(f'ent_alt rows={len(ent_alt)} dates={ent_alt["slate_date"].nunique()} ev>0={(ent_alt["ev_post"]>0).sum()}')

# band 05_90
band_lo,band_hi=0.05,0.90
base=ent_alt[(ent_alt['ask']>=band_lo)&(ent_alt['ask']<=band_hi)].copy()
arm = base[base['ev_post']>0].copy()
log(f'base(05_90)={len(base)} arm(ev>0)={len(arm)} dates={arm["slate_date"].nunique()}')
# verify reproduction
for pol,Lcol,Fcol in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
    fills=arm[arm[Fcol].astype(bool)]
    fee=kalshi_fee(fills[Lcol].astype(float),0.0175)
    profit=(fills['hit'].astype(float)-(fills[Lcol].astype(float)+fee)).sum()
    cap=(fills[Lcol].astype(float)+fee).sum()
    roi=profit/cap if cap>0 else np.nan
    log(f'REPRO {pol}: n_entries={len(arm)} n_fill={len(fills)} fill_dates={fills["slate_date"].nunique()} roi={roi*100:.4f}% y_fill={fills["hit"].mean():.6f} y_all={arm["hit"].mean():.6f} as={fills["hit"].mean()-arm["hit"].mean():.6f}')

# Common columns
for col in ['L_bid','L_1c','fill_bid','fill_1c','future_min_ask']:
    base[col]=pd.to_numeric(base[col],errors='coerce')
    arm[col]=pd.to_numeric(arm[col],errors='coerce')
base['spread']=pd.to_numeric(base['spread'],errors='coerce')
arm['spread']=pd.to_numeric(arm['spread'],errors='coerce')
base['minutes_to_tip']=pd.to_numeric(base['minutes_to_tip'],errors='coerce')
arm['minutes_to_tip']=pd.to_numeric(arm['minutes_to_tip'],errors='coerce')
# time to fill proxy: we don't have per-snapshot timestamps in ent; but we can compute from panel? ent has snapshot_ts_utc of entry only.
# But we can approximate "snapshot gap to fill" as not directly available; we can report n_future and whether crossed.
# The prompt asks "snapshot gap to fill" - maybe compute from quote panel. Let's compute.
# Build per ticker/side future snapshot times
q = pan.copy()
q['ts']=pd.to_datetime(q['ts'])
q=q.sort_values(['ticker','side','ts'])
# for each entry, find first snapshot after entry where ask <= L_bid/L_1c
entry_key = arm[['ticker','side','ts','L_bid','L_1c']].copy()
entry_key['ts']=pd.to_datetime(entry_key['ts'])
# merge future quotes
q_small=q[['ticker','side','ts','ask','minutes_to_tip']].copy()
q_small=q_small.rename(columns={'ts':'q_ts','ask':'q_ask','minutes_to_tip':'q_mtt'})
merged=entry_key.merge(q_small,on=['ticker','side'],how='left')
merged=merged[merged['q_ts']>merged['ts']]
# fill times
def first_cross(g, Lcol):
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
log('computed fill timing')

# ---------------- 1. Fill-level ledger ----------------
ledger=[]
for pol,Lcol,Fcol,fill_ts,fill_mtt,fill_ask,gap in [
    ('bid','L_bid','fill_bid','fill_ts_bid','fill_mtt_bid','fill_ask_bid','gap_min_bid'),
    ('bid1c','L_1c','fill_1c','fill_ts_1c','fill_mtt_1c','fill_ask_1c','gap_min_1c')]:
    fills=arm2[arm2[Fcol].astype(bool)].copy()
    for _,r in fills.iterrows():
        L=float(r[Lcol]); ask_fill=float(r[fill_ask]) if pd.notna(r[fill_ask]) else np.nan
        fee=float(kalshi_fee(L,0.0175))
        ledger.append({
            'policy':pol,'ticker':r['ticker'],'side':r['side'],'slate_date':r['slate_date'],
            'gid':r['gid'],'game_key':r.get('game_key'),
            'entry_minutes_to_tip':float(r['minutes_to_tip']),
            'entry_bid':float(r['bid']),'entry_ask':float(r['ask']),'spread':float(r['spread']),
            'L':L,'future_min_ask':float(r['future_min_ask']),
            'fill_snapshot_ask':ask_fill,
            'traded_through': bool(float(r['future_min_ask']) < L - 1e-9),
            'touched_only': bool(abs(float(r['future_min_ask']) - L) <= 1e-9),
            'fill_minutes_to_tip': float(r[fill_mtt]) if pd.notna(r[fill_mtt]) else None,
            'gap_min_to_fill': float(r[gap]) if pd.notna(r[gap]) else None,
            'n_future_snapshots': int(r[f'n_future_{pol}']) if pd.notna(r.get(f'n_future_{pol}')) else None,
            'hit':int(r['hit']),'model_p':float(r['model_p']),'market_mid':float(0.5*(r['bid']+r['ask'])),
            'delta_line':float(r['delta']),'abs_delta_line':abs(float(r['delta'])),
            'profit_per_contract': float(r['hit'] - (L+fee)),
            'capital_per_contract': float(L+fee),
        })
ledger_df=pd.DataFrame(ledger)
log(f'ledger rows={len(ledger_df)} (bid={len(ledger_df[ledger_df.policy=="bid"])}, bid1c={len(ledger_df[ledger_df.policy=="bid1c"])})')

# ledger summary
ledger_summary={}
for pol in ['bid','bid1c']:
    ld=ledger_df[ledger_df.policy==pol]
    ledger_summary[pol]={
        'n':int(len(ld)),
        'n_traded_through':int(ld['traded_through'].sum()),
        'n_touched_only':int(ld['touched_only'].sum()),
        'pct_traded_through':float(ld['traded_through'].mean()) if len(ld) else None,
        'mean_spread':float(ld['spread'].mean()) if len(ld) else None,
        'mean_entry_mtt':float(ld['entry_minutes_to_tip'].mean()) if len(ld) else None,
        'mean_gap_min':float(ld['gap_min_to_fill'].mean()) if len(ld) else None,
        'median_gap_min':float(ld['gap_min_to_fill'].median()) if len(ld) else None,
        'mean_fill_mtt':float(ld['fill_minutes_to_tip'].mean()) if len(ld) else None,
        'mean_L':float(ld['L'].mean()) if len(ld) else None,
        'mean_future_min_ask':float(ld['future_min_ask'].mean()) if len(ld) else None,
        'unique_games':int(ld['gid'].nunique()) if len(ld) else 0,
        'unique_dates':int(ld['slate_date'].nunique()) if len(ld) else 0,
        'by_date':ld.groupby('slate_date').agg(n=('ticker','size'),roi=('profit_per_contract',lambda x: x.sum()/ld.loc[x.index,'capital_per_contract'].sum())).reset_index().to_dict('records') if len(ld) else [],
    }
log('ledger summary done')
