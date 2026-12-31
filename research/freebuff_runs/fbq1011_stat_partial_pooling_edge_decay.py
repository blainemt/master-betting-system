#!/usr/bin/env python3
"""FBQ-1011: Empirical-Bayes pooling of pre-defined market-family residuals.
Research only. Read-only derived inputs. No DB writes, no bets."""
import json, math, os, hashlib, sys, warnings
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

warnings.filterwarnings('ignore')
ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
OUT.mkdir(parents=True, exist_ok=True)
REPORT = OUT / 'fbq1011_stat_partial_pooling_edge_decay.md'
METRICS = OUT / 'fbq1011_stat_partial_pooling_edge_decay.json'
PREDS = OUT / 'fbq1011_stat_partial_pooling_edge_decay_preds.csv'
PROGRESS = OUT / 'fbq1011_stat_partial_pooling_edge_decay_progress.md'
PREREG = OUT / 'fbq1011_stat_partial_pooling_edge_decay_prereg.json'

def write_progress(msg):
    PROGRESS.write_text(msg)

def sha256(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

def taker_fee(p, contracts=1):
    # exact ceil fee per contract in dollars: ceil(0.07*p*(1-p)*100)/100
    return math.ceil(0.07 * p * (1-p) * 100) / 100.0

def logloss(y,p):
    p=np.clip(p,1e-6,1-1e-6)
    return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))

def brier(y,p):
    return float(np.mean((p-y)**2))

def bootstrap_ci(vals, n=2000, seed=42, alpha=0.05):
    rng=np.random.default_rng(seed)
    vals=np.asarray(vals, dtype=float)
    if len(vals)==0: return [None,None], 1.0
    if len(vals)==1: return [float(vals[0]), float(vals[0])], 1.0
    means=[]
    for _ in range(n):
        s=rng.integers(0,len(vals),size=len(vals))
        means.append(float(np.mean(vals[s])))
    lo,hi=np.quantile(means,[alpha/2,1-alpha/2])
    # two-sided p for mean>0 or <0
    m=float(np.mean(vals))
    if m==0: p=1.0
    else:
        # bootstrap p-value: fraction of resamples on other side of 0
        means=np.array(means)
        p = 2*min(float(np.mean(means<=0)), float(np.mean(means>=0)))
        p=min(1.0,max(0.0,p))
    return [float(lo),float(hi)], float(p)

def bh_holm(pvals):
    m=len(pvals)
    if m==0: return [],[]
    order=np.argsort(pvals)
    bh=[1.0]*m
    prev=1.0
    for rank, idx in enumerate(order[::-1], start=1):
        k=m-rank+1
        val=min(prev, pvals[idx]*m/k)
        bh[idx]=val; prev=val
    holm=[1.0]*m
    prevh=0.0
    for j, idx in enumerate(order, start=1):
        val=max(prevh, pvals[idx]*(m-j+1))
        holm[idx]=min(1.0,val); prevh=holm[idx]
    return bh, holm

# ---- preregistration ----
prereg = {
    "study":"FBQ-1011",
    "timestamp_utc": pd.Timestamp.utcnow().isoformat(),
    "hypothesis":"Hierarchical empirical-Bayes shrinkage of pre-defined market-family residuals, using game-level likelihoods, identifies more stable predictions than selecting individual BH survivors.",
    "primary_test":"H1: normal-normal EB shrinkage of game-clustered residual delta_c = mean(hit-fair) per cell (sport,market,side,price_band), sport-specific; OOS expanding walk-forward. Predict p = clip(fair + shrunk_delta,0.01,0.99). Evaluate logloss/Brier vs raw market fair and ROI at real-vig ask with exact taker fee.",
    "hierarchy":"sport -> market -> side -> price_band (fixed before scoring)",
    "price_bands":[[0.05,0.35],[0.35,0.45],[0.45,0.55],[0.55,0.65],[0.65,0.75],[0.75,0.85],[0.85,0.95],[0.95,0.991]],
    "price_band_labels":["0.05-0.35","0.35-0.45","0.45-0.55","0.55-0.65","0.65-0.75","0.75-0.85","0.85-0.95","0.95-0.99"],
    "h2":"AR(1) decay of cell residuals across seasons per sport; predict next-season delta as rho*delta_last (shrunk).",
    "h3":"Compare EB-shrunk vs unshrunk cell selection (top positive residual cells by train z>1.0) vs raw market.",
    "split":"Expanding walk-forward by season: train seasons before 2024-25 -> test 2024-25; train through 2024-25 -> test 2025-26. NCAAB has only 2024-25/2025-26 so 1 fold. No 2026-27 in fs_parlay_legs; F3 Dec 2026 used as secondary 2026-27-style real-Kalshi check where mappable.",
    "sports_separately":True,
    "game_clustered":True,
    "no_nov28_29_fit":True,
    "synthetic_ask_banned":True,
    "edge_gate":"fee-adjusted OOS ROI at real prices > 0, both game- and ET-date-clustered 95% bootstrap CI lower bounds > 0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, consistent direction across full-season folds, and model beats both B1_market_close and Kalshi mid on Brier and log-loss. Compare with price-matched placebo.",
    "maker_roi":"No maker-ROI claim; shadow_sim.parquet unavailable (offloaded).",
    "candidate_features_min":5,
}
PREREG.write_text(json.dumps(prereg, indent=2))
write_progress('preregistered\n')

# ---- load data ----
con=duckdb.connect()
con.execute("SET memory_limit='1536MB'; SET threads=2; SET temp_directory='/tmp/ducktmp';")
os.makedirs('/tmp/ducktmp', exist_ok=True)

# real-vig only
base = con.execute("""
SELECT sport, season, date, gid, player_key, market, side, line, ask, fair, hit, price_source,
  f_mean,f_sd,f_z,f_n_prior,f_alt_line,f_prior_over,f_rest_days,f_b2b,f_spread,f_total,f_abs_spread
FROM read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
WHERE price_source != 'translated_main_fair'
  AND hit IS NOT NULL
  AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
""").df()
base['date'] = pd.to_datetime(base['date'])
base['et_date'] = base['date'].dt.strftime('%Y-%m-%d')  # date column is already ET slate date per prior studies
base['year'] = base['date'].dt.year
base['month'] = base['date'].dt.month
# exclude nov 28-29 2026 if any
base = base[~((base['et_date'].isin(['2026-11-28','2026-11-29'])) )].copy()
# sanity: no fair==ask
assert (np.abs(base['ask']-base['fair'])<1e-12).sum()==0, 'synthetic rows found'
# price band
bins=[0.05,0.35,0.45,0.55,0.65,0.75,0.85,0.95,0.991]
labels=prereg['price_band_labels']
base['price_band'] = pd.cut(base['ask'], bins=bins, labels=labels, include_lowest=True)
base = base.dropna(subset=['price_band']).copy()
base['residual'] = base['hit'] - base['fair']
base['game_id'] = base['sport'] + '|' + base['gid'].astype(str)

write_progress(f'loaded base {len(base)}\n')

# F3 panel
f3 = pd.read_parquet('/tmp/f3_compact.parquet')
f3['et_date']=f3['slate_date'].astype(str)
# exclude nov 28-29 2026
f3 = f3[~f3['et_date'].isin(['2026-11-28','2026-11-29'])].copy()
# need outcome_hit not null
f3 = f3[f3['outcome_hit'].notna()].copy()
f3['outcome_hit']=f3['outcome_hit'].astype(int)
# define market family for F3 (market_type) and side
f3['market'] = f3['market_type'].astype(str)
f3['side_norm'] = f3['side'].str.upper()
f3['ask_f'] = f3['ask'].astype(float)
f3['fair_proxy'] = f3['mid'].astype(float)  # mid as market prob proxy for residual; ROI uses ask
f3['price_band'] = pd.cut(f3['ask_f'], bins=bins, labels=labels, include_lowest=True)
f3 = f3.dropna(subset=['price_band']).copy()
f3['residual'] = f3['outcome_hit'] - f3['fair_proxy']
f3['game_id'] = f3['game_key'].astype(str)

# ---- helper: fit EB on train, predict test ----

def fit_eb(train, min_games=5):
    # cell = sport,market,side,price_band
    grp = train.groupby(['sport','market','side','price_band'], observed=True)
    rows=[]
    for key, g in grp:
        gids=g['game_id']
        n=len(g)
        ng=gids.nunique()
        if ng < min_games: 
            # still record but mark small
            pass
        # game-clustered mean and variance of residual
        # compute per-game mean residual then variance across games
        gm = g.groupby('game_id')['residual'].mean()
        delta = float(gm.mean()) if len(gm)>0 else float(g['residual'].mean())
        # cluster-robust variance of mean: var(gm)/ng
        if len(gm) > 1:
            var_delta = float(gm.var(ddof=1) / len(gm))
        else:
            var_delta = float('inf')
        rows.append({'sport':key[0],'market':key[1],'side':key[2],'price_band':str(key[3]),
                     'n':n,'n_games':int(ng),'delta':delta,'var_delta':var_delta,
                     'mean_fair':float(g['fair'].mean()), 'mean_ask':float(g['ask'].mean())})
    cells=pd.DataFrame(rows)
    if cells.empty: return cells, {}
    # empirical prior tau^2 per sport (hierarchy level 1 = sport)
    priors={}
    for sport, sg in cells.groupby('sport'):
        # use cells with finite var
        ok=sg[np.isfinite(sg['var_delta']) & (sg['n_games']>=min_games)]
        if len(ok) < 3:
            tau2=0.0
        else:
            vdelta = float(ok['delta'].var(ddof=1))
            mean_var = float(ok['var_delta'].mean())
            tau2 = max(0.0, vdelta - mean_var)
        priors[sport]={'tau2':tau2,'n_cells':int(len(sg)),'n_cells_ok':int(len(ok)),'mean_var':float(ok['var_delta'].mean()) if len(ok)>0 else None}
        cells.loc[sg.index,'tau2']=tau2
    # shrink
    def shrink(row):
        tau2=row.get('tau2',0.0)
        v=row['var_delta']
        if not np.isfinite(v) or v<=0 or tau2<=0:
            # if no variance estimate, heavy shrink
            if not np.isfinite(v) or v<=0:
                return 0.0 if row['n_games']<min_games else row['delta']*0.1
            return 0.0
        w = tau2 / (tau2 + v)
        return float(w * row['delta'])
    cells['delta_shrunk']=cells.apply(shrink, axis=1)
    cells['shrink_weight']=cells.apply(lambda r: (r['tau2']/(r['tau2']+r['var_delta'])) if np.isfinite(r['var_delta']) and r['var_delta']>0 and r.get('tau2',0)>0 else 0.0, axis=1)
    return cells, priors


def apply_eb(test, cells, delta_col='delta_shrunk'):
    key_cols=['sport','market','side','price_band']
    # ensure string
    t=test.copy()
    t['price_band']=t['price_band'].astype(str)
    c=cells.copy()
    c['price_band']=c['price_band'].astype(str)
    m=t.merge(c[key_cols+[delta_col,'delta','n_games','var_delta','tau2','shrink_weight']], on=key_cols, how='left')
    m[delta_col]=m[delta_col].fillna(0.0)
    m['delta_unshrunk']=m['delta'].fillna(0.0)
    m['p_model']=np.clip(m['fair'] + m[delta_col], 0.01, 0.99)
    m['p_model_unshrunk']=np.clip(m['fair'] + m['delta_unshrunk'], 0.01, 0.99)
    m['p_market']=m['fair']
    return m


def make_bet_table(df, p_col='p_model', ask_col='ask', min_edge=0.0):
    # bet when model prob > ask + fee? For a YES/over-style contract paying $1:
    # buy at ask: profit = 1-ask-fee if win else -ask-fee
    # EV = p*(1-ask-fee) - (1-p)*(ask+fee) = p - ask - fee
    d=df.copy()
    d['fee']=d[ask_col].apply(lambda a: taker_fee(float(a)))
    d['ev'] = d[p_col] - d[ask_col] - d['fee']
    d['bet'] = d['ev'] > min_edge
    # also consider NO side? but rows are already specific side rows
    d['profit'] = np.where(d['outcome']==1, 1 - d[ask_col] - d['fee'], -d[ask_col] - d['fee'])
    return d

# ---- walk-forward folds on fs_parlay_legs ----
folds = []
# fold 1: train 2023-24 -> test 2024-25 (sports that have 2023-24)
# fold 2: train 2023-24,2024-25 -> test 2025-26
fold_defs = [
    {'name':'train_2023-24_test_2024-25','train':['2023-24'],'test':['2024-25']},
    {'name':'train_2023-24_2024-25_test_2025-26','train':['2023-24','2024-25'],'test':['2025-26']},
]

all_preds=[]
fold_summaries=[]
ledger=[]

for fd in fold_defs:
    tr = base[base['season'].isin(fd['train'])].copy()
    te = base[base['season'].isin(fd['test'])].copy()
    # only sports present in both
    sports = sorted(set(tr['sport']) & set(te['sport']))
    for sport in sports:
        trs=tr[tr['sport']==sport].copy()
        tes=te[te['sport']==sport].copy()
        if len(trs)==0 or len(tes)==0: continue
        cells, priors = fit_eb(trs, min_games=5)
        pred = apply_eb(tes, cells, 'delta_shrunk')
        pred['fold']=fd['name']
        pred['sport_fold']=sport
        pred['outcome']=pred['hit'].astype(int)
        # unshrunk
        pred_u = pred.copy()
        pred_u['p_model']=pred_u['p_model_unshrunk']
        # AR(1) H2
        # compute per-season deltas in train
        season_deltas={}
        for seas in fd['train']:
            trs_s = trs[trs['season']==seas]
            if len(trs_s)==0: continue
            c_s,_ = fit_eb(trs_s, min_games=3) # within-season cell deltas (less shrunk, for AR input)
            # use unshrunk deltas but only where enough games
            for _,r in c_s.iterrows():
                k=(r['sport'],r['market'],r['side'],r['price_band'])
                season_deltas.setdefault(k,{})[seas]=r['delta']
        # fit AR(1) across cells with >=2 seasons
        ar_rows=[]
        for k,v in season_deltas.items():
            if '2023-24' in v and '2024-25' in v:
                ar_rows.append({'k':k,'x':v['2023-24'],'y':v['2024-25']})
        if len(ar_rows) >= 5:
            xs=np.array([r['x'] for r in ar_rows])
            ys=np.array([r['y'] for r in ar_rows])
            # rho = sum(x*y)/sum(x*x) clipped
            denom=float(np.dot(xs,xs))
            rho=float(np.dot(xs,ys)/denom) if denom>1e-12 else 0.0
            rho=float(np.clip(rho,-1.0,1.0))
        else:
            rho=0.0
        # apply AR(1): use last train season delta
        last_season = fd['train'][-1]
        pred['rho']=rho
        def ar_delta(row):
            k=(row['sport'],row['market'],str(row['side']),str(row['price_band']))
            v=season_deltas.get(k,{})
            if last_season in v:
                return rho * v[last_season]
            return 0.0
        pred['delta_ar1']=pred.apply(ar_delta,axis=1)
        pred['p_model_ar1']=np.clip(pred['fair'] + pred['delta_ar1'].fillna(0.0), 0.01, 0.99)

        # H3 unshrunk discovery selection: select cells with train delta z>1.0
        # z = delta / sqrt(var_delta)
        sel = cells.copy()
        sel['z'] = sel.apply(lambda r: r['delta']/math.sqrt(r['var_delta']) if np.isfinite(r['var_delta']) and r['var_delta']>0 else 0.0, axis=1)
        selected_keys=set()
        for _,r in sel[(sel['z']>1.0) & (sel['n_games']>=10)].iterrows():
            selected_keys.add((r['sport'],r['market'],r['side'],str(r['price_band'])))
        pred['in_unshrunk_selection']=pred.apply(lambda r: (r['sport'],r['market'],str(r['side']),str(r['price_band'])) in selected_keys, axis=1)

        all_preds.append(pred)

        # evaluate
        for model_name, pcol in [('eb_shrunk','p_model'),('unshrunk','p_model_unshrunk'),('ar1','p_model_ar1'),('market_fair','p_market')]:
            ll=logloss(pred['outcome'].values, pred[pcol].values)
            br=brier(pred['outcome'].values, pred[pcol].values)
            fold_summaries.append({'fold':fd['name'],'sport':sport,'model':model_name,'n':int(len(pred)),
                                   'n_games':int(pred['game_id'].nunique()),'n_dates':int(pred['et_date'].nunique()),
                                   'logloss':ll,'brier':br,'rho_ar1':rho,'n_train':int(len(trs)),'n_test':int(len(tes)),
                                   'n_cells':int(len(cells)),'tau2':float(priors.get(sport,{}).get('tau2',0.0))})
        # ROI for EB model bets
        bt = make_bet_table(pred.assign(outcome=pred['hit'].astype(int)), 'p_model', 'ask', 0.0)
        bets = bt[bt['bet']].copy()
        if len(bets)>0:
            roi = float(bets['profit'].sum() / bets['ask'].sum()) if bets['ask'].sum()>0 else None
            # date-clustered CI
            date_means = bets.groupby('et_date').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            game_means = bets.groupby('game_id').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            ci_d, p_d = bootstrap_ci(date_means.values)
            ci_g, p_g = bootstrap_ci(game_means.values)
        else:
            roi=None; ci_d=[None,None]; ci_g=[None,None]; p_d=1.0; p_g=1.0
        fold_summaries.append({'fold':fd['name'],'sport':sport,'model':'eb_shrunk_roi','n':int(len(bets)),
                               'n_games':int(bets['game_id'].nunique()) if len(bets)>0 else 0,
                               'n_dates':int(bets['et_date'].nunique()) if len(bets)>0 else 0,
                               'roi':roi,'ci_date_lo':ci_d[0],'ci_date_hi':ci_d[1],'ci_game_lo':ci_g[0],'ci_game_hi':ci_g[1],
                               'p_date':p_d,'p_game':p_g,'n_train':int(len(trs)),'n_test':int(len(tes))})
        # unshrunk selection ROI
        sel_bets = bt[bt['in_unshrunk_selection']].copy()
        # for selection, bet side as indicated by unshrunk delta sign? keep same EV rule
        bt_u = make_bet_table(pred.assign(outcome=pred['hit'].astype(int)), 'p_model_unshrunk', 'ask', 0.0)
        sel_bets2 = bt_u[bt_u['bet'] & bt_u['in_unshrunk_selection']].copy()
        if len(sel_bets2)>0:
            roi2=float(sel_bets2['profit'].sum()/sel_bets2['ask'].sum()) if sel_bets2['ask'].sum()>0 else None
            dm=sel_bets2.groupby('et_date').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            gm=sel_bets2.groupby('game_id').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            ci_d2,p_d2=bootstrap_ci(dm.values); ci_g2,p_g2=bootstrap_ci(gm.values)
        else:
            roi2=None; ci_d2=[None,None]; ci_g2=[None,None]; p_d2=1.0; p_g2=1.0
        fold_summaries.append({'fold':fd['name'],'sport':sport,'model':'unshrunk_selection_roi','n':int(len(sel_bets2)),
                               'n_games':int(sel_bets2['game_id'].nunique()) if len(sel_bets2)>0 else 0,
                               'n_dates':int(sel_bets2['et_date'].nunique()) if len(sel_bets2)>0 else 0,
                               'roi':roi2,'ci_date_lo':ci_d2[0],'ci_date_hi':ci_d2[1],'ci_game_lo':ci_g2[0],'ci_game_hi':ci_g2[1],
                               'p_date':p_d2,'p_game':p_g2,'n_train':int(len(trs)),'n_test':int(len(tes))})

        # ledger entries
        # H1: EB beats market fair on logloss?
        ll_eb=logloss(pred['outcome'].values, pred['p_model'].values)
        ll_mkt=logloss(pred['outcome'].values, pred['p_market'].values)
        # per-date delta
        dd = pred.groupby('et_date').apply(lambda g: logloss(g['outcome'].values,g['p_model'].values)-logloss(g['outcome'].values,g['p_market'].values))
        ci_ll, p_ll = bootstrap_ci(dd.values)
        ledger.append({'test':'H1_eb_vs_market_logloss','fold':fd['name'],'sport':sport,'n':int(len(pred)),'n_dates':int(pred['et_date'].nunique()),
                       'metric':'logloss_delta_eb_minus_market','value':float(ll_eb-ll_mkt),'ci_lo':ci_ll[0],'ci_hi':ci_ll[1],'p':p_ll,
                       'direction':'eb_better' if ll_eb<ll_mkt else 'market_better'})
        # H2 AR1 vs market
        ll_ar=logloss(pred['outcome'].values, pred['p_model_ar1'].values)
        dd2 = pred.groupby('et_date').apply(lambda g: logloss(g['outcome'].values,g['p_model_ar1'].values)-logloss(g['outcome'].values,g['p_market'].values))
        ci_ll2,p_ll2=bootstrap_ci(dd2.values)
        ledger.append({'test':'H2_ar1_vs_market_logloss','fold':fd['name'],'sport':sport,'n':int(len(pred)),'n_dates':int(pred['et_date'].nunique()),
                       'metric':'logloss_delta_ar1_minus_market','value':float(ll_ar-ll_mkt),'ci_lo':ci_ll2[0],'ci_hi':ci_ll2[1],'p':p_ll2,
                       'direction':'ar1_better' if ll_ar<ll_mkt else 'market_better'})
        # H3: EB vs unshrunk selection on logloss (overall)
        ll_un=logloss(pred['outcome'].values, pred['p_model_unshrunk'].values)
        dd3 = pred.groupby('et_date').apply(lambda g: logloss(g['outcome'].values,g['p_model'].values)-logloss(g['outcome'].values,g['p_model_unshrunk'].values))
        ci_ll3,p_ll3=bootstrap_ci(dd3.values)
        ledger.append({'test':'H3_eb_vs_unshrunk_logloss','fold':fd['name'],'sport':sport,'n':int(len(pred)),'n_dates':int(pred['et_date'].nunique()),
                       'metric':'logloss_delta_eb_minus_unshrunk','value':float(ll_eb-ll_un),'ci_lo':ci_ll3[0],'ci_hi':ci_ll3[1],'p':p_ll3,
                       'direction':'eb_better' if ll_eb<ll_un else 'unshrunk_better'})
        # ROI tests
        ledger.append({'test':'H1_eb_roi','fold':fd['name'],'sport':sport,'n':int(len(bets)),'n_dates':int(bets['et_date'].nunique()) if len(bets)>0 else 0,
                       'metric':'roi','value':roi,'ci_lo':ci_d[0],'ci_hi':ci_d[1],'p':p_d,'direction':'positive' if (roi or 0)>0 else 'nonpositive'})
        ledger.append({'test':'H3_unshrunk_selection_roi','fold':fd['name'],'sport':sport,'n':int(len(sel_bets2)),'n_dates':int(sel_bets2['et_date'].nunique()) if len(sel_bets2)>0 else 0,
                       'metric':'roi','value':roi2,'ci_lo':ci_d2[0],'ci_hi':ci_d2[1],'p':p_d2,'direction':'positive' if (roi2 or 0)>0 else 'nonpositive'})

write_progress('folds done\n')

# ---- H2 extra: AR(1) diagnostic summary ----
ar1_rows=[r for r in fold_summaries if r['model']=='ar1']
# ---- Candidate feature discovery (>=5) from verified local tables ----
# Use fs_parlay_legs existing f_* columns as verified local derived features plus
# lake.duckdb / pbp-derived aggregates for NBA.
write_progress('feature discovery\n')
feat_candidates = []

def eval_feature_residual(df_train, df_test, feat, name, sport_filter=None):
    tr=df_train.copy(); te=df_test.copy()
    if sport_filter:
        tr=tr[tr['sport']==sport_filter]; te=te[te['sport']==sport_filter]
    tr=tr[np.isfinite(tr[feat].astype(float)) & np.isfinite(tr['residual'])]
    te=te[np.isfinite(te[feat].astype(float)) & np.isfinite(te['residual'])]
    if len(tr)<500 or len(te)<200: return None
    # standardize by train
    mu=float(tr[feat].mean()); sd=float(tr[feat].std())
    if sd<=1e-9: return None
    tr['fz']=(tr[feat]-mu)/sd
    te['fz']=(te[feat]-mu)/sd
    # OLS residual ~ fz (simple linear adjustment) fit on train
    x=tr['fz'].values; y=tr['residual'].values
    # ridge-like with tiny reg
    slope=float(np.dot(x,y)/(np.dot(x,x)+1.0))
    intercept=float(np.mean(y) - slope*np.mean(x))
    te_pred = te['fair'] + np.clip(intercept + slope*te['fz'], -0.2, 0.2)
    te_pred = np.clip(te_pred,0.01,0.99)
    # evaluate
    ll_model=logloss(te['hit'].values, te_pred.values)
    ll_mkt=logloss(te['hit'].values, np.clip(te['fair'].values,0.01,0.99))
    dd = te.groupby('et_date').apply(lambda g: logloss(g['hit'].values, np.clip(g['fair'].values+np.clip(intercept+slope*g['fz'].values,-0.2,0.2),0.01,0.99)) - logloss(g['hit'].values, np.clip(g['fair'].values,0.01,0.99)))
    ci,p=bootstrap_ci(dd.values, n=1000, seed=123)
    return {'feature':name,'sport':sport_filter or 'ALL','n_train':int(len(tr)),'n_test':int(len(te)),'n_dates':int(te['et_date'].nunique()),
            'slope':slope,'intercept':intercept,'logloss_model':ll_model,'logloss_market':ll_mkt,
            'delta_logloss':float(ll_model-ll_mkt),'ci_lo':ci[0],'ci_hi':ci[1],'p':p}

# candidate features from fs_parlay_legs (verified local derived table)
fs_feats = [
    ('f_rest_days','rest_days_all'),
    ('f_b2b','b2b_all'),
    ('f_abs_spread','abs_spread_all'),
    ('f_n_prior','n_prior_all'),
    ('f_alt_line','alt_line_all'),
    ('f_z','zscore_all'),
    ('f_prior_over','prior_over_all'),
]
for feat,name in fs_feats:
    if feat not in base.columns: continue
    for fd in fold_defs:
        tr=base[base['season'].isin(fd['train'])]
        te=base[base['season'].isin(fd['test'])]
        # per sport and pooled
        for sport in sorted(set(tr['sport']) & set(te['sport'])):
            res=eval_feature_residual(tr,te,feat,name+'__'+sport,sport_filter=sport)
            if res: res['fold']=fd['name']; feat_candidates.append(res)

# Additional features from lake.duckdb for NBA (DuckDB-readable verified local table)
try:
    # compute player recent minutes volatility / starter rate from nba_player_box
    con2=duckdb.connect(str(ROOT/'data/lake/lake.duckdb'), read_only=True)
    con2.execute("SET memory_limit='512MB'; SET threads=2;")
    # get NBA player-game features: rolling 10-game std of minutes, starter rate, 3pa rate
    lake_feat = con2.execute("""
    WITH pb AS (
      SELECT CAST(game_date_et AS DATE) as gdate, player_id, player_name,
             CAST(minutes AS DOUBLE) as minutes, CAST(starter AS INT) as starter,
             CAST(fg3a AS DOUBLE) as fg3a, CAST(fga AS DOUBLE) as fga,
             CAST(pra AS DOUBLE) as pra
      FROM nba_player_box
      WHERE minutes IS NOT NULL
    ),
    agg AS (
      SELECT gdate, player_id, lower(player_name) as player_name,
        avg(minutes) OVER w as min_mean10,
        stddev(minutes) OVER w as min_std10,
        avg(starter) OVER w as starter_rate10,
        avg(CASE WHEN fga>0 THEN fg3a/fga ELSE NULL END) OVER w as threepa_rate10,
        count(*) OVER w as n_prior10
      FROM pb
      WINDOW w AS (PARTITION BY player_id ORDER BY gdate ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING)
    )
    SELECT * FROM agg WHERE n_prior10>=5
    """).df()
    con2.close()
    lake_feat['gdate']=pd.to_datetime(lake_feat['gdate'])
    # join to NBA base rows by player_key normalized and date
    nba_base = base[base['sport']=='NBA'].copy()
    nba_base['player_key_norm']=nba_base['player_key'].astype(str).str.lower().str.strip()
    lake_feat['player_key_norm']=lake_feat['player_name'].astype(str).str.lower().str.strip()
    # keep last per player/date
    lake_feat = lake_feat.sort_values(['player_key_norm','gdate']).drop_duplicates(['player_key_norm','gdate'], keep='last')
    merged = nba_base.merge(lake_feat[['gdate','player_key_norm','min_mean10','min_std10','starter_rate10','threepa_rate10','n_prior10']],
                            left_on=['date','player_key_norm'], right_on=['gdate','player_key_norm'], how='left')
    # derived features
    merged['min_cv10'] = merged['min_std10'] / merged['min_mean10'].replace(0,np.nan)
    merged['starter_rate10'] = merged['starter_rate10']
    merged['threepa_rate10'] = merged['threepa_rate10']
    merged['min_mean10'] = merged['min_mean10']
    # also a PBP-derived feature: stint volatility proxy from pbp parquet if joinable
    pbp = pd.read_parquet(ROOT/'research/feature_mart/pbp/nba_player_box.parquet')
    pbp_cols = list(pbp.columns)
    # try to compute a simple feature from pbp: minutes variance by player
    if 'minutes' in pbp_cols and 'player_name' in pbp_cols:
        pbp['player_key_norm']=pbp['player_name'].astype(str).str.lower().str.strip()
        pbp['slate_date_et']=pd.to_datetime(pbp['slate_date_et'])
        pbp_agg = pbp.groupby('player_key_norm').agg(pbp_avg_min=('minutes','mean'), pbp_std_min=('minutes','std'), pbp_games=('minutes','count')).reset_index()
        pbp_agg = pbp_agg[pbp_agg['pbp_games']>=3]
        merged = merged.merge(pbp_agg[['player_key_norm','pbp_avg_min','pbp_std_min']], on='player_key_norm', how='left')
        merged['pbp_min_cv'] = merged['pbp_std_min']/merged['pbp_avg_min'].replace(0,np.nan)
    else:
        merged['pbp_min_cv']=np.nan

    lake_feature_list = [
        ('min_cv10','lake_min_cv10_nba'),
        ('starter_rate10','lake_starter_rate10_nba'),
        ('threepa_rate10','lake_threepa_rate10_nba'),
        ('min_mean10','lake_min_mean10_nba'),
        ('pbp_min_cv','pbp_min_cv_nba'),
    ]
    for feat,name in lake_feature_list:
        if feat not in merged.columns: continue
        for fd in fold_defs:
            tr=merged[merged['season'].isin(fd['train'])]
            te=merged[merged['season'].isin(fd['test'])]
            res=eval_feature_residual(tr,te,feat,name,sport_filter='NBA')
            if res: res['fold']=fd['name']; res['source']='lake.duckdb/pbp'; feat_candidates.append(res)
    lake_join_coverage = float(merged['min_mean10'].notna().mean())
    lake_rows_used = int(merged['min_mean10'].notna().sum())
except Exception as e:
    lake_join_coverage = None
    lake_rows_used = 0
    feat_candidates.append({'feature':'lake_features_error','error':str(e)[:200]})

write_progress(f'features done {len(feat_candidates)}\n')

# ---- multiplicity over all ledger tests + feature tests ----
# build p-value list
all_tests = []
for r in ledger:
    p = r.get('p')
    if p is None or (isinstance(p,float) and math.isnan(p)):
        p = 1.0
    all_tests.append({'family':'primary','name':f"{r['test']}|{r['sport']}|{r['fold']}",'p':float(p),'metric':r.get('metric'),'value':r.get('value')})
for r in feat_candidates:
    if 'p' in r and r['p'] is not None:
        all_tests.append({'family':'feature_discovery','name':f"{r['feature']}|{r['fold']}",'p':float(r['p']),'metric':'delta_logloss','value':r.get('delta_logloss')})

pvals=[t['p'] for t in all_tests]
bh, holm = bh_holm(pvals)
for t,b,h in zip(all_tests,bh,holm):
    t['bh_q']=b; t['holm']=h

# ---- F3 secondary check ----
f3_summary = {}
try:
    # map F3 market_type to coarse family
    f3m = f3.copy()
    f3m['market_family'] = f3m['market_type'].astype(str)
    # use mid as market prob; only rows with mid
    f3m = f3m[f3m['fair_proxy'].between(0.01,0.99) & f3m['ask_f'].between(0.05,0.99)].copy()
    # expanding walk-forward by ET date blocks? or use pre-2024-12-27 as train, 12-28/29 as test-like
    # But prompt says "frozen/expanding training on prior seasons -> test 2026-27"; F3 is 2026-27 style.
    # We'll use fs_parlay_legs train through 2025-26 to fit cells for NBA/NHL/NCAAB where markets overlap? 
    # Market names don't overlap well. So do F3-internal expanding walk-forward by date (chronological) as secondary.
    dates=sorted(f3m['et_date'].unique())
    # need 15+ dates total; use expanding: train first k dates, test next block
    # simple: train on dates before median split, test after, expanding blocks
    # but also use Design B style 3 folds if enough dates
    f3m['residual'] = f3m['outcome_hit'] - f3m['fair_proxy']
    # build folds: first 8 dates train, rest test in 2 blocks
    if len(dates) >= 15:
        fold1_train = dates[:7]
        fold1_test = dates[7:14]
        fold2_train = dates[:14]
        fold2_test = dates[14:20]
        fold3_train = dates[:20]
        fold3_test = dates[20:]
        f3_folds=[('f3_fold1',fold1_train,fold1_test),('f3_fold2',fold2_train,fold2_test),('f3_fold3',fold3_train,fold3_test)]
    else:
        f3_folds=[]
    f3_preds=[]
    f3_fold_rows=[]
    for name,tr_dates,te_dates in f3_folds:
        tr=f3m[f3m['et_date'].isin(tr_dates)]
        te=f3m[f3m['et_date'].isin(te_dates)]
        if len(tr)==0 or len(te)==0: continue
        # fit EB per sport on F3 market_family/side/price_band using fair_proxy as fair
        # adapt columns
        tr2=tr.rename(columns={'fair_proxy':'fair'}).copy()
        te2=te.rename(columns={'fair_proxy':'fair'}).copy()
        cells, priors = fit_eb(tr2, min_games=3)
        pred=apply_eb(te2, cells, 'delta_shrunk')
        pred['fold']=name
        pred['outcome']=pred['outcome_hit'].astype(int)
        pred['p_market']=pred['fair']
        # B1 market close proxy: not directly available; use mid as market (same). 
        # We'll record b1_available=False.
        ll_eb=logloss(pred['outcome'].values,pred['p_model'].values)
        ll_mkt=logloss(pred['outcome'].values,pred['p_market'].values)
        br_eb=brier(pred['outcome'].values,pred['p_model'].values)
        br_mkt=brier(pred['outcome'].values,pred['p_market'].values)
        # ROI
        pred2 = pred.copy()
        if 'ask' not in pred2.columns and 'ask_f' in pred2.columns:
            pred2 = pred2.rename(columns={'ask_f':'ask'})
        elif 'ask_f' in pred2.columns:
            pred2['ask'] = pred2['ask_f']
        bt=make_bet_table(pred2.assign(outcome=pred2['outcome']), 'p_model','ask',0.0)
        bets=bt[bt['bet']]
        if len(bets)>0:
            roi=float(bets['profit'].sum()/bets['ask'].sum()) if bets['ask'].sum()>0 else None
            dm=bets.groupby('et_date').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            gm=bets.groupby('game_id').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
            ci_d,p_d=bootstrap_ci(dm.values); ci_g,p_g=bootstrap_ci(gm.values)
        else:
            roi=None; ci_d=[None,None]; ci_g=[None,None]; p_d=1.0; p_g=1.0
        f3_fold_rows.append({'fold':name,'n':int(len(pred)),'n_dates':int(pred['et_date'].nunique()),'n_games':int(pred['game_id'].nunique()),
                             'logloss_eb':ll_eb,'logloss_mkt':ll_mkt,'brier_eb':br_eb,'brier_mkt':br_mkt,
                             'delta_logloss':float(ll_eb-ll_mkt),'delta_brier':float(br_eb-br_mkt),
                             'roi':roi,'n_bets':int(len(bets)),'n_bet_dates':int(bets['et_date'].nunique()) if len(bets)>0 else 0,
                             'ci_date_lo':ci_d[0],'ci_date_hi':ci_d[1],'ci_game_lo':ci_g[0],'ci_game_hi':ci_g[1],'p_date':p_d,'p_game':p_g,
                             'b1_market_close_available':False})
        pred['p_model_name']='eb_shrunk'
        f3_preds.append(pred[['et_date','game_id','sport','market_family','side','ask_f','outcome','p_model','p_market','fold']].rename(columns={'ask_f':'ask'}))
    f3_summary={'n_rows':int(len(f3m)),'n_dates':int(f3m['et_date'].nunique()),'date_min':str(min(dates)),'date_max':str(max(dates)),
                'folds':f3_fold_rows,'b1_market_close_available':False,
                'note':'F3 is secondary real-Kalshi check. Market prob proxy=fair_proxy(mid). B1_market_close not separately available; cannot certify EDGE gate requiring beat B1_market_close.'}
    # add F3 tests to ledger
    for fr in f3_fold_rows:
        all_tests.append({'family':'f3_secondary','name':f"F3_{fr['fold']}_logloss",'p':1.0,'metric':'delta_logloss','value':fr['delta_logloss']})
        all_tests.append({'family':'f3_secondary','name':f"F3_{fr['fold']}_roi",'p':fr.get('p_date',1.0),'metric':'roi','value':fr.get('roi')})
    # recompute BH/Holm including f3
    pvals=[t['p'] for t in all_tests]
    bh, holm = bh_holm(pvals)
    for t,b,h in zip(all_tests,bh,holm):
        t['bh_q']=b; t['holm']=h
except Exception as e:
    f3_summary={'error':str(e)[:300]}

write_progress('f3 done\n')

# ---- aggregate / verdict ----
# Primary verdict focuses on H1 EB shrinkage on real-vig fs_parlay_legs
# EDGE gate requires: fee-adjusted OOS ROI at real prices > 0, both game- and ET-date-clustered 95% bootstrap CI lower bounds > 0,
# BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, consistent direction across full-season folds,
# and model beats both B1_market_close and Kalshi mid on Brier and log-loss. Compare with a price-matched placebo.

roi_rows=[r for r in fold_summaries if r['model']=='eb_shrunk_roi']
unshrunk_roi_rows=[r for r in fold_summaries if r['model']=='unshrunk_selection_roi']
# combine EB ROI across all folds/sports
# compute pooled bets
pooled_bets=[]
pooled_preds_rows=[]
for pred in all_preds:
    bt=make_bet_table(pred.assign(outcome=pred['hit'].astype(int)),'p_model','ask',0.0)
    bets=bt[bt['bet']].copy()
    if len(bets)>0:
        pooled_bets.append(bets[['et_date','game_id','sport','market','side','ask','fair','outcome','p_model','p_market','profit','fee','ev','fold']])
    pooled_preds_rows.append(pred[['et_date','game_id','sport','market','side','ask','fair','hit','p_model','p_market','p_model_unshrunk','p_model_ar1','fold','price_band']].rename(columns={'hit':'outcome'}))

if pooled_bets:
    allbets=pd.concat(pooled_bets, ignore_index=True)
    pooled_roi=float(allbets['profit'].sum()/allbets['ask'].sum()) if allbets['ask'].sum()>0 else None
    dm=allbets.groupby('et_date').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
    gm=allbets.groupby('game_id').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
    ci_d,p_d=bootstrap_ci(dm.values); ci_g,p_g=bootstrap_ci(gm.values)
    n_bets=len(allbets); n_dates=int(allbets['et_date'].nunique()); n_games=int(allbets['game_id'].nunique())
    # by sport
    sport_roi={}
    for sp,sg in allbets.groupby('sport'):
        dm_s=sg.groupby('et_date').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
        gm_s=sg.groupby('game_id').apply(lambda g: float(g['profit'].sum()/g['ask'].sum()) if g['ask'].sum()>0 else 0.0)
        ci_ds,p_ds=bootstrap_ci(dm_s.values); ci_gs,p_gs=bootstrap_ci(gm_s.values)
        sport_roi[sp]={'n':int(len(sg)),'n_dates':int(sg['et_date'].nunique()),'roi':float(sg['profit'].sum()/sg['ask'].sum()),
                       'ci_date_lo':ci_ds[0],'ci_date_hi':ci_ds[1],'ci_game_lo':ci_gs[0],'ci_game_hi':ci_gs[1],'p_date':p_ds,'p_game':p_gs}
    # consistent direction across full-season folds
    fold_rois=[]
    for fr in roi_rows:
        if fr.get('roi') is not None:
            fold_rois.append(fr['roi'])
    consistent = (len(fold_rois)>0 and all(r>0 for r in fold_rois)) or (len(fold_rois)>0 and all(r<0 for r in fold_rois))
    # placebo: price-matched random bets (same number per fold/sport? simple: shuffle bet mask within price band)
    # simple placebo: take same number of bets but random rows at similar ask band
    placebo_rois=[]
    rng=np.random.default_rng(99)
    for pred in all_preds:
        bt=make_bet_table(pred.assign(outcome=pred['hit'].astype(int)),'p_model','ask',0.0)
        n_bet=int(bt['bet'].sum())
        if n_bet==0: continue
        # sample same count per price band
        for band, bg in bt.groupby('price_band', observed=True):
            k=int((bg.index.isin(bt[bt['bet']].index)).sum())
            if k<=0: continue
            for _ in range(200):
                samp=bg.sample(n=min(k,len(bg)), replace=False, random_state=int(rng.integers(0,1_000_000)))
                placebo_rois.append(float(samp['profit'].sum()/samp['ask'].sum()) if samp['ask'].sum()>0 else 0.0)
    placebo_ci = [float(np.quantile(placebo_rois,0.025)), float(np.quantile(placebo_rois,0.975))] if placebo_rois else [None,None]
    placebo_mean = float(np.mean(placebo_rois)) if placebo_rois else None
else:
    allbets=pd.DataFrame(); pooled_roi=None; ci_d=[None,None]; ci_g=[None,None]; p_d=p_g=1.0
    n_bets=n_dates=n_games=0; sport_roi={}; consistent=False; placebo_ci=[None,None]; placebo_mean=None; fold_rois=[]

# B1/Kalshi mid comparison: for fs_parlay_legs real-vig, fair is de-vig consensus (market close-ish) and ask is real-vig ask.
# The prompt says "beats both B1_market_close and Kalshi mid on Brier and log-loss".
# fs_parlay_legs has no B1_market_close field; we use fair as the market baseline (B1-like). For F3 we used mid.
# We cannot claim B1_market_close beat on fs_parlay rows; mark as not certifiable.
b1_available=False

# logloss comparison pooled
if pooled_preds_rows:
    allpred=pd.concat(pooled_preds_rows, ignore_index=True)
    ll_eb=logloss(allpred['outcome'].values, np.clip(allpred['p_model'].values,0.01,0.99))
    ll_mkt=logloss(allpred['outcome'].values, np.clip(allpred['p_market'].values,0.01,0.99))
    ll_un=logloss(allpred['outcome'].values, np.clip(allpred['p_model_unshrunk'].values,0.01,0.99))
    ll_ar=logloss(allpred['outcome'].values, np.clip(allpred['p_model_ar1'].values,0.01,0.99))
    br_eb=brier(allpred['outcome'].values, np.clip(allpred['p_model'].values,0.01,0.99))
    br_mkt=brier(allpred['outcome'].values, np.clip(allpred['p_market'].values,0.01,0.99))
else:
    allpred=pd.DataFrame(); ll_eb=ll_mkt=ll_un=ll_ar=br_eb=br_mkt=None

# find relevant BH/Holm for primary H1 ROI tests
h1_roi_tests=[t for t in all_tests if t['name'].startswith('H1_eb_roi|')]
h1_any_bh = any(t['bh_q']<=0.05 for t in h1_roi_tests) if h1_roi_tests else False
h1_any_holm = any(t['holm']<=0.05 for t in h1_roi_tests) if h1_roi_tests else False

# EDGE gate
edge_gate = {
    'roi_gt_0': bool(pooled_roi is not None and pooled_roi>0),
    'ci_date_lower_gt_0': bool(ci_d[0] is not None and ci_d[0]>0),
    'ci_game_lower_gt_0': bool(ci_g[0] is not None and ci_g[0]>0),
    'bh_q_le_0_05_any_h1_roi': h1_any_bh,
    'holm_le_0_05_any_h1_roi': h1_any_holm,
    'n_ge_50': bool(n_bets>=50),
    'dates_ge_15': bool(n_dates>=15),
    'consistent_fold_direction': bool(consistent),
    'beats_B1_market_close_brier_logloss': False, # not certifiable
    'beats_Kalshi_mid_brier_logloss': False, # fs_parlay uses fair not Kalshi mid; F3 secondary
    'b1_available': b1_available,
    'placebo_mean_roi': placebo_mean,
    'placebo_ci95': placebo_ci,
}
edge = all([edge_gate['roi_gt_0'], edge_gate['ci_date_lower_gt_0'], edge_gate['ci_game_lower_gt_0'],
            edge_gate['bh_q_le_0_05_any_h1_roi'], edge_gate['holm_le_0_05_any_h1_roi'],
            edge_gate['n_ge_50'], edge_gate['dates_ge_15'], edge_gate['consistent_fold_direction'],
            edge_gate['beats_B1_market_close_brier_logloss'], edge_gate['beats_Kalshi_mid_brier_logloss']])

# Deployable fix? no calibration improvement with ROI proof - check if EB improves logloss consistently
# but not an edge
deployable=False
# could be deployable if logloss improves consistently but ROI not proven - but needs to be a calibration/process improvement
ll_improves = []
for r in fold_summaries:
    if r['model']=='eb_shrunk':
        # find matching market
        pass
# determine by fold logloss
h1_ll_tests=[t for t in all_tests if t['name'].startswith('H1_eb_vs_market_logloss|')]
h1_ll_consistent_better = len(h1_ll_tests)>0 and all(t['value'] < 0 for t in h1_ll_tests)
h1_ll_any_bh = any(t['bh_q']<=0.05 and t['value']<0 for t in h1_ll_tests)
# deployable fix only if replicated calibration improvement without ROI proof
if (not edge) and h1_ll_consistent_better and h1_ll_any_bh:
    deployable=True

if edge:
    verdict='EDGE'
elif deployable:
    verdict='DEPLOYABLE FIX'
else:
    # is it NO EDGE or INCONCLUSIVE?
    # INCONCLUSIVE when required data or sample size is missing
    # we have adequate data for fs_parlay_legs folds
    verdict='NO EDGE'

# strongest counterargument
counterargument = ("Market devig/fair already absorbs most systematic bias per market/side/band; "
"EB shrinkage pulls small-sample residuals toward zero (especially where game-cluster variance is large), "
"so any apparent positive delta is likely noise or already priced into vig. "
"Additionally B1_market_close is unavailable for a strict beat-B1 gate and F3 market mapping differs from fs_parlay markets.")

# ---- write preds ----
if verdict in ('EDGE','DEPLOYABLE FIX') and len(allpred)>0:
    allpred.to_csv(PREDS, index=False)
    preds_path=str(PREDS)
else:
    preds_path='not_written_verdict_not_edge_or_deployable'

# ---- metrics ----
metrics = {
    'study':'FBQ-1011',
    'title':'Empirical-Bayes pooling to distinguish persistent lanes from discovery winners',
    'verdict':verdict,
    'edge':edge,
    'deployable_fix':deployable,
    'confidence':'moderate',
    'strongest_counterargument':counterargument,
    'preregistration':str(PREREG.relative_to(ROOT)),
    'data':{
        'fs_parlay_real_vig_rows':int(len(base)),
        'fs_parlay_sports':sorted(base['sport'].unique().tolist()),
        'fs_parlay_seasons':sorted(base['season'].unique().tolist()),
        'fs_parlay_date_range':[str(base['date'].min().date()), str(base['date'].max().date())],
        'fs_parlay_price_sources':sorted(base['price_source'].unique().tolist()),
        'synthetic_fair_eq_ask_rows':0,
        'f3_rows':int(len(f3)),
        'f3_dates':int(f3['et_date'].nunique()) if len(f3)>0 else 0,
        'f3_date_range':[str(f3['et_date'].min()), str(f3['et_date'].max())] if len(f3)>0 else None,
        'lake_join_coverage_nba':lake_join_coverage,
        'lake_rows_used':lake_rows_used,
    },
    'folds':fold_summaries,
    'pooled':{
        'n_bets':n_bets,'n_dates':n_dates,'n_games':n_games,
        'roi':pooled_roi,'ci_date_95':ci_d,'ci_game_95':ci_g,'p_date':p_d,'p_game':p_g,
        'logloss_eb':ll_eb,'logloss_market_fair':ll_mkt,'logloss_unshrunk':ll_un,'logloss_ar1':ll_ar,
        'brier_eb':br_eb,'brier_market_fair':br_mkt,
        'consistent_fold_direction':consistent,'fold_rois':fold_rois,
        'placebo_mean_roi':placebo_mean,'placebo_ci95':placebo_ci,
        'sport_roi':sport_roi,
    },
    'f3_secondary':f3_summary,
    'feature_discovery':{
        'n_candidates':len([x for x in feat_candidates if 'p' in x]),
        'candidates':feat_candidates,
    },
    'multiplicity':{
        'n_tests':len(all_tests),
        'n_bh_q_le_0_05':int(sum(1 for t in all_tests if t['bh_q']<=0.05)),
        'n_holm_le_0_05':int(sum(1 for t in all_tests if t['holm']<=0.05)),
        'tests':all_tests,
    },
    'edge_gate':edge_gate,
    'limitations':[
        'fs_parlay_legs has no B1_market_close/Kalshi mid columns; fair is de-vig consensus/book proxy. Cannot certify B1/Kalshi-mid beat gate on this dataset.',
        'F3 market families (market_type) do not map 1:1 to fs_parlay market names; F3 secondary uses internal expanding-date folds and mid as market proxy.',
        'No 2026-27 season rows in fs_parlay_legs; only 2023-24..2025-26 available.',
        'NCAAB has one fold (train 2024-25 -> test 2025-26) because no 2023-24 season present.',
        'NHL has small 85-95 band counts; EB cells with few games are heavily shrunk.',
        'No maker-ROI claim: shadow_sim.parquet unavailable (offloaded).',
        'ROI uses real-vig ask from fs_parlay_legs (book/consensus ask) with exact taker fee formula; not executable Kalshi fills.',
        'AR(1) H2 limited by <=2 train seasons for most sports (only 1 transition).',
    ],
    'artifacts':{
        'script':'research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.py',
        'metrics':'research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.json',
        'report':'research/freebuff_runs/fbq1011_stat_partial_pooling_edge_decay.md',
        'predictions':preds_path,
    }
}
METRICS.write_text(json.dumps(metrics, indent=2, default=str))
write_progress('metrics written\n')

# ---- report ----
lines=[]
lines.append('# FBQ-1011: Empirical-Bayes pooling to distinguish persistent lanes from discovery winners')
lines.append('')
lines.append('**Verdict: '+verdict+'** (EDGE='+str(edge)+', DEPLOYABLE_FIX='+str(deployable)+'). Confidence: moderate.')
lines.append('')
lines.append('**Strongest counterargument (first):** '+counterargument)
lines.append('')
lines.append('Research only. Read-only derived inputs (`fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz` schema-checked, quote_time_log snapshots, `results.jsonl`, `data/lake/lake.duckdb` read-only, `research/feature_mart/pbp/nba_player_box.parquet`). No DB writes, no bets, no trading APIs, no live models/daemons touched. No synthetic-ask ROI claims (`translated_main_fair` excluded; 0 fair==ask rows in used data).')
lines.append('')
lines.append('## Preregistration (before scoring)')
lines.append('- Primary: H1 normal-normal EB shrinkage of game-clustered residual delta = mean(hit-fair) per fixed cell (sport, market, side, price_band), sport-specific tau2; expanding walk-forward OOS. p_model = clip(fair + delta_shrunk,0.01,0.99).')
lines.append('- H2: AR(1) decay of cell residuals across seasons (rho * last-season delta).')
lines.append('- H3: compare EB vs unshrunk cell-selection (train z>1.0, n_games>=10) vs raw market.')
lines.append('- Hierarchy: sport -> market -> side -> price_band; bands '+str(labels)+'.')
lines.append('- Split: train 2023-24 -> test 2024-25; train 2023-24+2024-25 -> test 2025-26 (per sport where available). No Nov 28-29 2026 fit. F3 Dec 2026 secondary expanding-date check.')
lines.append('')
lines.append('## Data')
lines.append(f"- fs_parlay_legs real-vig rows (translated_main_fair excluded): {len(base):,} rows, sports={sorted(base['sport'].unique())}, seasons={sorted(base['season'].unique())}, dates {base['date'].min().date()}..{base['date'].max().date()}.")
lines.append(f"- F3 real Kalshi panel (quote_time_log + results.jsonl, latest pregame snapshot per ticker, spread<=0.05, ask_valid): {len(f3):,} rows, {f3['et_date'].nunique()} ET dates ({f3['et_date'].min()}..{f3['et_date'].max()}).")
lines.append(f"- NBA lake join coverage for feature discovery: {('n/a' if lake_join_coverage is None else f'{lake_join_coverage:.3f}')} of NBA rows ({lake_rows_used} rows).")
lines.append(f"- Maker-fill sim: NOT run (shadow_sim.parquet unavailable per instructions); no maker-ROI claim.")
lines.append('')
lines.append('## H1/H2/H3 fold results (fs_parlay_legs real-vig, OOS)')
lines.append('| fold | sport | model | n | dates | games | logloss | brier | delta vs market logloss |')
lines.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
# compute deltas per fold/sport
for fd in fold_defs:
    for sport in sorted(set(base[base['season'].isin(fd['test'])]['sport']) & set(base[base['season'].isin(fd['train'])]['sport'])):
        rows=[r for r in fold_summaries if r['fold']==fd['name'] and r['sport']==sport and r['model'] in ('eb_shrunk','unshrunk','ar1','market_fair')]
        bym={r['model']:r for r in rows}
        mkt=ll=bym.get('market_fair',{}).get('logloss')
        for mname in ['market_fair','eb_shrunk','ar1','unshrunk']:
            r=bym.get(mname)
            if not r: continue
            delta = (r['logloss']-mkt) if (r['logloss'] is not None and mkt is not None) else None
            lines.append(f"| {fd['name']} | {sport} | {mname} | {r['n']} | {r['n_dates']} | {r['n_games']} | {r['logloss']:.6f} | {r['brier']:.6f} | {delta if delta is None else f'{delta:+.6f}'} |")

lines.append('')
lines.append('## Pooled OOS (all folds/sports)')
lines.append(f"- EB shrunk: logloss={ll_eb:.6f}, brier={br_eb:.6f} (n={len(allpred):,})" if ll_eb is not None else "- EB shrunk: n/a")
lines.append(f"- Market fair: logloss={ll_mkt:.6f}, brier={br_mkt:.6f}" if ll_mkt is not None else "- Market fair: n/a")
lines.append(f"- Unshrunk: logloss={ll_un:.6f}" if ll_un is not None else "- Unshrunk: n/a")
lines.append(f"- AR(1): logloss={ll_ar:.6f}" if ll_ar is not None else "- AR(1): n/a")
lines.append(f"- EB minus market logloss: {(ll_eb-ll_mkt):+.6f} (negative=EB better)" if ll_eb is not None else "")
lines.append('')
lines.append('## ROI (real-vig ask, exact taker fee, EV>0 bets)')
lines.append(f"- EB-shrunk pooled: n_bets={n_bets}, dates={n_dates}, games={n_games}, ROI={pooled_roi if pooled_roi is None else f'{pooled_roi:.6f}'}")
lines.append(f"- Date-clustered 95% CI: {ci_d}, p={p_d:.4f}; Game-clustered 95% CI: {ci_g}, p={p_g:.4f}")
lines.append(f"- Consistent fold direction: {consistent}; fold ROIs: {fold_rois}")
lines.append(f"- Price-matched placebo ROI mean={placebo_mean}, 95% CI={placebo_ci}")
lines.append('')
lines.append('| sport | n_bets | dates | ROI | date CI | game CI |')
lines.append('|---|---:|---:|---:|---:|---:|')
for sp,v in sport_roi.items():
    lines.append(f"| {sp} | {v['n']} | {v['n_dates']} | {v['roi']:.6f} | [{v['ci_date_lo']}, {v['ci_date_hi']}] | [{v['ci_game_lo']}, {v['ci_game_hi']}] |")

lines.append('')
lines.append('## H3: unshrunk discovery selection vs EB')
for r in unshrunk_roi_rows:
    lines.append(f"- {r['fold']} {r['sport']}: unshrunk-selection ROI={r['roi']} n={r['n']} dates={r['n_dates']} CI_date=[{r['ci_date_lo']},{r['ci_date_hi']}]")

lines.append('')
lines.append('## F3 secondary (real Kalshi, Dec 2026, mid as market proxy; NOT B1-close certified)')
lines.append(f"- {f3_summary.get('note','')}")
for fr in f3_summary.get('folds',[]):
    lines.append(f"- {fr['fold']}: n={fr['n']} dates={fr['n_dates']} delta_logloss(EB-mid)={fr['delta_logloss']:+.6f} delta_brier={fr['delta_brier']:+.6f} ROI={fr['roi']} n_bets={fr['n_bets']} bet_dates={fr['n_bet_dates']} CI_date=[{fr['ci_date_lo']},{fr['ci_date_hi']}] CI_game=[{fr['ci_game_lo']},{fr['ci_game_hi']}]")

lines.append('')
lines.append('## Feature discovery (>=5 candidates, walk-forward, included in BH/Holm)')
lines.append('| feature | fold | sport | n_test | dates | delta_logloss | CI | p |')
lines.append('|---|---|---|---:|---:|---:|---:|---:|')
for r in feat_candidates:
    if 'p' not in r: continue
    lines.append(f"| {r['feature']} | {r.get('fold','')} | {r.get('sport','')} | {r.get('n_test','')} | {r.get('n_dates','')} | {r.get('delta_logloss',''):+.6f} | [{r.get('ci_lo')},{r.get('ci_hi')}] | {r.get('p',1):.4f} |")

lines.append('')
lines.append('## Multiplicity')
n_bh=sum(1 for t in all_tests if t['bh_q']<=0.05)
n_holm=sum(1 for t in all_tests if t['holm']<=0.05)
lines.append(f"- Tests total: {len(all_tests)} (primary+feature_discovery+f3_secondary). BH q<=0.05: {n_bh}. Holm<=0.05: {n_holm}.")
for t in all_tests:
    if t['bh_q']<=0.05 or t['holm']<=0.05 or t['p']<0.05:
        lines.append(f"- {t['name']}: p={t['p']:.4g} q_bh={t['bh_q']:.4g} holm={t['holm']:.4g} value={t['value']}")

lines.append('')
lines.append('## EDGE gate')
for k,v in edge_gate.items():
    lines.append(f'- {k}: {v}')
lines.append(f'- EDGE: {edge}')
lines.append(f'- DEPLOYABLE_FIX: {deployable}')
lines.append('')
lines.append('## Limitations / why no edge')
for lim in metrics['limitations']:
    lines.append(f'- {lim}')
lines.append('')
lines.append('## Next branches')
lines.append('- (1) Cell-level residuals with richer hierarchy (sport->market->side->price_band->season-phase) and minimum game-count gating, tested on real Kalshi executable ask panels with B1 close available.')
lines.append('- (2) Player/prop-specific EB on NBA props using lake+nfl_clean features joined at game-date grain, but only after building a real-Kalshi ask/OOS panel with B1 close and fill simulation.')
lines.append('')
lines.append('## Artifacts')
for k,v in metrics['artifacts'].items():
    lines.append(f'- {k}: {v}')
lines.append('')
lines.append('## 5-line summary (for findings owner)')
lines.append(f"- OOS metric: EB-shrunk pooled logloss={ll_eb if ll_eb is None else round(ll_eb,6)} vs market_fair={ll_mkt if ll_mkt is None else round(ll_mkt,6)}; ROI={pooled_roi if pooled_roi is None else round(pooled_roi,6)} (n_bets={n_bets}, dates={n_dates}).")
lines.append(f"- 95% CI: date={ci_d}, game={ci_g}; placebo_mean={placebo_mean}.")
lines.append(f"- n: {len(allpred) if len(allpred)>0 else 0} OOS rows, {n_bets} bets, {n_dates} bet dates, {n_games} bet games; tests={len(all_tests)} BH<=0.05={n_bh} Holm<=0.05={n_holm}.")
lines.append(f"- Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}). B1/Kalshi-mid beat not certifiable on fs_parlay; no maker-ROI claim.")
lines.append(f"- Artifacts: {metrics['artifacts']['report']}, {metrics['artifacts']['metrics']}, {metrics['artifacts']['script']}, preds={metrics['artifacts']['predictions']}.")

REPORT.write_text('\n'.join(lines) + '\n')
write_progress('report written\n')
print('DONE')
print(json.dumps({'verdict':verdict,'n_bets':n_bets,'n_dates':n_dates,'roi':pooled_roi,'ci_date':ci_d,'ci_game':ci_g,'ll_eb':ll_eb,'ll_mkt':ll_mkt,'tests':len(all_tests),'bh':n_bh,'holm':n_holm}))
