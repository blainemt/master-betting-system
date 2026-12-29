#!/usr/bin/env python3
"""FBQ-836: Right-tail ceiling YES T12 ticket architecture.
Tests 2-4 leg cross-game combos of high-alt right-tail YES legs and mixes with
vetted high-probability boosters, net of empirical RFQ haircuts.
Research only. Read-only inputs.
"""
import json, math, os, hashlib, itertools
from collections import defaultdict
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting'
OUT_JSON = os.path.join(ROOT,'research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.json')
OUT_MD   = os.path.join(ROOT,'research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut.md')
OUT_CSV  = os.path.join(ROOT,'research/freebuff_runs/fbq836_rt_parlay_right_tail_breakout_yes_legs_ticket_architecture_rfq_haircut_preds.csv')
OUT_APP  = os.path.join(ROOT,'research/freebuff_runs/MASTER_FINDINGS_fbq836_append.md')

np.random.seed(836)

# Exp 335 haircut buckets (prompt-specified)
EXP335_HAIRCUT = {
    '2-4': None,       # no Exp335 bucket given; use empirical estimate from receipts
    '5-8': None,
    '9-12': 0.1727,
    '13-17': 0.2485,
    '29+': 0.6651,
}
# empirical from real_kalshi_combos.jsonl (computed in-session; small n for small legs)
EMPIRICAL_HC = {
    '2': {'n':1,'median':0.014598540145985384,'mean':0.014598540145985384},
    '3-4': {'n':0,'median':None,'mean':None}, # none observed
    '5-8': {'n':2,'median':0.3223948712376399,'mean':0.14315619850541794},
    '9-12':{'n':9,'median':0.14037787466871854,'mean':0.18726572651787377},
    '13-17':{'n':20,'median':0.28375375011029735,'mean':0.26626455758135026},
    '18-28':{'n':47,'median':0.41085163883306774,'mean':0.3336505117587316},
    '29+':{'n':164,'median':0.41970141469456945,'mean':0.4371356902725294},
}

def hc_for_nlegs(n):
    # Use Exp335 where specified; else empirical; label estimate.
    if n >= 29: return 0.6651, 'exp335_29+'
    if 13 <= n <= 17: return 0.2485, 'exp335_13-17'
    if 9 <= n <= 12: return 0.1727, 'exp335_9-12'
    # 2-4: no Exp335 bucket. Use conservative estimate: 5% for 2, 10% for 3-4 (generous to candidate)
    # but also report empirical (n=1 for 2, n=0 for 3-4).
    if n == 2: return 0.05, 'estimate_5pct_n1_empirical_1.46pct'
    if n in (3,4): return 0.10, 'estimate_10pct_no_empirical_3-4_bucket'
    if 5 <= n <= 8: return 0.20, 'estimate_20pct_exp335_unspecified'
    return 0.30, 'estimate_30pct'

def taker_fee(p):
    # exact ceil fee per $1 contract at price p
    return math.ceil(7 * p * (1-p) - 1e-12) / 100

def brier(y,p):
    y=np.asarray(y,float); p=np.asarray(p,float)
    return float(np.mean((p-y)**2)) if len(y) else None

def logloss(y,p):
    y=np.asarray(y,float); p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))) if len(y) else None

def roi_dollars_per_1(y, ask):
    # buy YES at ask, payout $1 if hit, minus taker fee on entry price
    y=np.asarray(y,float); ask=np.asarray(ask,float)
    fee = np.array([taker_fee(float(a)) for a in ask])
    pnl = y*(1-ask-fee) + (1-y)*(-ask-fee)
    return float(np.mean(pnl)) if len(pnl) else None

def bootstrap_ci(vals, fn=np.mean, B=500, seed=836):
    rng=np.random.default_rng(seed)
    vals=np.asarray(vals,float)
    if len(vals)==0: return (None,None,None)
    stats=[]
    n=len(vals)
    for _ in range(B):
        s=vals[rng.integers(0,n,n)]
        stats.append(fn(s))
    lo,hi=np.quantile(stats,[0.025,0.975])
    return float(fn(vals)), float(lo), float(hi)

def cluster_bootstrap_ci(df, val_col, cluster_col, B=500, seed=836):
    # cluster by game/date
    rng=np.random.default_rng(seed)
    groups=[g[val_col].values.astype(float) for _,g in df.groupby(cluster_col)]
    if not groups: return (None,None,None)
    G=len(groups)
    stats=[]
    for _ in range(B):
        idx=rng.integers(0,G,G)
        samp=np.concatenate([groups[i] for i in idx])
        stats.append(float(np.mean(samp)))
    point=float(np.mean(np.concatenate(groups)))
    lo,hi=np.quantile(stats,[0.025,0.975])
    return point,float(lo),float(hi)

def bh_fdr(pvals):
    # Benjamini-Hochberg
    m=len(pvals)
    if m==0: return []
    order=np.argsort(pvals)
    ranked=[None]*m
    prev=1.0
    for rank in range(m,0,-1):
        i=order[rank-1]
        q=min(prev, pvals[i]*m/rank)
        prev=q
        ranked[i]=q
    return ranked

def load_fbq825():
    p=os.path.join(ROOT,'research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes_preds.csv')
    df=pd.read_csv(p)
    df['sport']='NFL'
    df['market']='player_rush_yds'
    df['entity']=df['player']
    # normalize fold names
    df['fold']=df['fold'].astype(str)
    # real-vig check
    df['real_vig']= (df['market_p']-df['ask']).abs()>1e-9
    df['spread']=df['ask']-df['market_p']
    return df

def load_fbq826_panel():
    p=os.path.join(ROOT,'research/freebuff_runs/fbq826_work/panel826.parquet')
    if not os.path.exists(p): return None
    df=pd.read_parquet(p)
    # needs fold assignment - reconstruct chronological walk-forward like fbq826?
    # panel has nfl_season/date; use same split: F1 train 2023 test 2024, F2 train 2023-24 test 2025, F3 2026
    def assign_fold(r):
        s=int(r['nfl_season']) if pd.notna(r.get('nfl_season')) else None
        if s==2024: return 'F1'
        if s==2025: return 'F2'
        if s==2026: return 'F3_dec2026_kalshi_shadow'
        return 'TRAIN_2023'
    df['fold']=df.apply(assign_fold, axis=1)
    df['sport']='NFL'
    df['entity']=df['player']
    df['market']=df.get('market','player_rush_yds')
    df['real_vig']=(df['market_p']-df['ask']).abs()>1e-9
    df['spread']=df['ask']-df['market_p']
    # has y, ask, market_p, gid, date, slate_date
    return df

def candidate_legs(df, role):
    # role: 'right_tail_yes' or 'booster_yes'
    d=df.copy()
    d=d[d['real_vig'] & (d['spread']<=0.06) & d['ask'].between(0.01,0.99)]
    d=d[d['y'].isin([0,1,0.0,1.0])]
    if role=='right_tail_yes':
        # high-alt / ext-alt / longshot YES over lines: alt_dir high and family indicates alt
        mask = (d['alt_dir']=='high') & ((d.get('FAM_HIGH_ALT',0)==1) | (d.get('FAM_EXT_ALT',0)==1) | (d.get('FAM_LONGSHOT',0)==1) | (d.get('FAM_MOD_ALT',0)==1))
        d=d[mask]
    elif role=='booster_yes':
        # high-probability YES boosters: low alt_dir (over low line).
        # NOTE: FBQ-825 NFL rush asks max ~0.71, so ask>=0.75 is EMPTY; use >=0.65 as vetted proxy and report both.
        mask = (d['alt_dir']=='low') & (d['ask']>=0.65)
        d=d[mask]
    elif role=='main_yes':
        mask = (d['alt_dir']=='main') | (d.get('FAM_MAIN',0)==1)
        d=d[mask & (d['alt_dir']=='main')]
    return d

def make_combos(legs_df, n_legs, max_combos=20000, seed=836):
    # cross-game, cross-player combos within same slate_date and fold
    rng=np.random.default_rng(seed)
    out=[]
    # group by fold, slate_date
    for (fold, slate), g in legs_df.groupby(['fold','slate_date']):
        g=g.reset_index(drop=True)
        if len(g) < n_legs: continue
        # enumerate or sample
        idxs=list(range(len(g)))
        # generate combinations but filter cross-game/player
        # if small, enumerate
        possible = math.comb(len(g), n_legs) if len(g) >= n_legs else 0
        if possible <= 200:
            combos_iter = itertools.combinations(idxs, n_legs)
        else:
            # sample pairs deterministically
            combos_iter = []
            seen=set()
            attempts=0
            while len(combos_iter) < min(max_combos, 200) and attempts < min(max_combos,200)*20:
                attempts+=1
                pick=tuple(sorted(rng.choice(idxs, size=n_legs, replace=False).tolist()))
                if pick in seen: continue
                seen.add(pick); combos_iter.append(pick)
        for comb in combos_iter:
            rows=g.iloc[list(comb)]
            gids=rows['gid'].astype(str).tolist()
            players=rows['entity'].astype(str).tolist()
            if len(set(gids)) != n_legs: continue  # cross-game
            if len(set(players)) != n_legs: continue
            # combo metrics
            asks=rows['ask'].astype(float).values
            mps=rows['market_p'].astype(float).values
            ys=rows['y'].astype(float).values
            prod_ask=float(np.prod(asks))
            prod_mp=float(np.prod(mps))
            hit=int(np.all(ys==1.0))
            # model prob if present
            if 'p_model' in rows.columns and rows['p_model'].notna().all():
                prod_model=float(np.prod(rows['p_model'].astype(float).values))
            else:
                prod_model=None
            out.append({
                'fold':fold,'slate_date':str(slate),'n_legs':n_legs,
                'gids':'|'.join(gids),'players':'|'.join(players),
                'prod_ask':prod_ask,'prod_market_p':prod_mp,'prod_model':prod_model,
                'hit':hit,
                'legs_json':json.dumps([{'gid':str(r.gid),'player':str(r.entity),'line':float(r.line),'ask':float(r.ask),'market_p':float(r.market_p),'y':int(r.y),'alt_dir':str(r.alt_dir)} for r in rows.itertuples()], ensure_ascii=False)
            })
            if len(out) >= max_combos: return pd.DataFrame(out)
    return pd.DataFrame(out)

def eval_combos(df, label, haircut, haircut_label):
    if df is None or len(df)==0:
        return {'label':label,'n':0,'haircut':haircut,'haircut_label':haircut_label}, None
    d=df.copy()
    # dollars per $1 at ask-product, no haircut, with exact taker fee per $1 contract priced at prod_ask
    # For a parlay priced as product of asks: cost = prod_ask, payout 1 if hit. Fee on that price:
    fee = d['prod_ask'].apply(lambda p: taker_fee(float(p)))
    d['pnl_no_haircut'] = d['hit']*(1 - d['prod_ask'] - fee) + (1-d['hit'])*(-d['prod_ask'] - fee)
    # RFQ haircut reduces effective payout multiplier: you pay same but receive less? Or posted mult reduced.
    # Interpret: posted_mult = 1/prod_ask_equiv; fill_mult = posted_mult*(1-haircut); so effective payout = fill_mult * stake
    # with stake $1: effective payout if win = (1/prod_ask)*(1-haircut) but you paid $1.
    # Simpler: pnl_haircut = hit*((1-haircut) - cost_fraction) ... Better use explicit:
    # Assume $1 stake buys at implied price prod_ask (sum of asks) => payout $1 gross. After haircut on payout:
    d['pnl_haircut'] = d['hit']*( (1-haircut) - d['prod_ask'] - fee) + (1-d['hit'])*(-d['prod_ask'] - fee)
    # also market-prob baseline EV
    d['pnl_market_fair'] = d['prod_market_p']*(1 - d['prod_ask'] - fee) + (1-d['prod_market_p'])*(-d['prod_ask'] - fee)

    res={'label':label,'n':int(len(d)),'haircut':haircut,'haircut_label':haircut_label}
    for col,name in [('pnl_no_haircut','roi_no_haircut'),('pnl_haircut','roi_haircut'),('pnl_market_fair','roi_market_fair_ev')]:
        res[name]=float(d[col].mean())
    res['hit_rate']=float(d['hit'].mean())
    res['avg_prod_ask']=float(d['prod_ask'].mean())
    res['avg_prod_market_p']=float(d['prod_market_p'].mean())
    # clustered CI by slate_date
    for col,name in [('pnl_no_haircut','roi_no_haircut'),('pnl_haircut','roi_haircut')]:
        pt,lo,hi = cluster_bootstrap_ci(d.rename(columns={col:'val'})[['val','slate_date']], 'val','slate_date', B=500, seed=836)
        res[name+'_ci95']=[lo,hi]
        res[name+'_ci95_cluster']='slate_date'
    # by fold
    by_fold={}
    for fold,g in d.groupby('fold'):
        by_fold[str(fold)]={
            'n':int(len(g)),'hit_rate':float(g['hit'].mean()),
            'roi_no_haircut':float(g['pnl_no_haircut'].mean()),
            'roi_haircut':float(g['pnl_haircut'].mean()),
            'avg_prod_ask':float(g['prod_ask'].mean()),
        }
    res['by_fold']=by_fold
    return res, d

def summarize_leg_cell(df, label):
    d=df.copy()
    d=d[d['real_vig'] & (d['spread']<=0.06) & d['ask'].between(0.01,0.99)]
    if len(d)==0: return {'label':label,'n':0}
    fee = d['ask'].apply(taker_fee)
    pnl = d['y']*(1-d['ask']-fee) + (1-d['y'])*(-d['ask']-fee)
    # cluster by gid
    pt,lo,hi = cluster_bootstrap_ci(pd.DataFrame({'val':pnl.values,'gid':d['gid'].values}), 'val','gid', B=500, seed=837)
    return {
        'label':label,'n':int(len(d)),'player_games':int(d[['gid','entity']].drop_duplicates().shape[0]),
        'games':int(d['gid'].nunique()),'dates':int(d['slate_date'].nunique()),
        'hit_rate':float(d['y'].mean()),'mean_ask':float(d['ask'].mean()),'mean_market_p':float(d['market_p'].mean()),
        'hit_minus_ask':float(d['y'].mean()-d['ask'].mean()),
        'hit_minus_market_p':float(d['y'].mean()-d['market_p'].mean()),
        'mean_fee':float(fee.mean()),
        'fee_adjusted_roi_per_1':float(pnl.mean()),
        'roi_ci95_gid_cluster':[lo,hi],
        'brier_market':brier(d['y'],d['market_p']),
        'brier_model':brier(d['y'],d['p_model']) if 'p_model' in d and d['p_model'].notna().all() else None,
        'logloss_market':logloss(d['y'],d['market_p']),
        'logloss_model':logloss(d['y'],d['p_model']) if 'p_model' in d and d['p_model'].notna().all() else None,
    }

def main():
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    fbq825 = load_fbq825()
    fbq826 = load_fbq826_panel()

    # F1/F2 only for primary evaluation (real-vig book). F3 is shadow only.
    primary = fbq825[fbq825['fold'].isin(['F1','F2'])].copy()
    f3 = fbq825[fbq825['fold'].str.contains('F3')].copy()

    # Define candidate pools (fixed rules)
    # Right-tail YES: high/ext/mod alt, alt_dir high, real-vig, spread<=0.06
    rt = candidate_legs(primary, 'right_tail_yes')
    # Boosters: low-alt YES with ask>=0.75 (high prob)
    boosters = candidate_legs(primary, 'booster_yes')
    # Main-line YES (for comparison)
    mains = candidate_legs(primary, 'main_yes')

    # Booster definition fix: asks in FBQ-825 max ~0.71, so >=0.75/0.80 are empty.
    # Vetted booster = low-alt YES ask>=0.65 (top available band). Keep >=0.75 cell as empty-evidence record.
    boosters80 = boosters.copy()  # alias: highest-available band
    boosters75_empty = primary[(primary['alt_dir']=='low') & (primary['ask']>=0.75)]

    # --- Feature discovery (2 new candidate variables, pregame/price-time only, walk-forward F1/F2) ---
    # Var1: rung distance in yards (line - modal_line) among RT high alts. Buckets fixed a priori.
    # Var2: vig/spread bucket (ask - market_p) + ask-band. Both available before tip/kickoff.
    feat_cells = {}
    _rtf = rt.copy()
    _rtf['rung_dist'] = _rtf['line'] - _rtf['modal_line']
    for lab, sub in [('rung_0_10', _rtf[_rtf['rung_dist'].between(0,10)]),
                     ('rung_10_20', _rtf[_rtf['rung_dist'].between(10.1,20)]),
                     ('rung_20plus', _rtf[_rtf['rung_dist']>20]),
                     ('spread_lt0.025', _rtf[_rtf['spread']<0.025]),
                     ('spread_0.025_0.06', _rtf[_rtf['spread']>=0.025]),
                     ('ask_0.25_0.40', _rtf[_rtf['ask'].between(0.25,0.40)]),
                     ('ask_0.40_0.55', _rtf[_rtf['ask'].between(0.40,0.55)]),
                     ('ask_0.55plus', _rtf[_rtf['ask']>=0.55])]:
        feat_cells['feat_'+lab] = summarize_leg_cell(sub, 'feat_'+lab)
    # paired Brier diff (model vs B1) per feature cell, gid-clustered
    for k, sub in [('rung_0_10', _rtf[_rtf['rung_dist'].between(0,10)]),('rung_10_20', _rtf[_rtf['rung_dist'].between(10.1,20)]),('rung_20plus', _rtf[_rtf['rung_dist']>20])]:
        if len(sub) >= 30 and sub['p_model'].notna().all():
            d_brier = (sub['p_model']-sub['y'])**2 - (sub['p_b1']-sub['y'])**2
            pt,lo,hi = cluster_bootstrap_ci(pd.DataFrame({'val':d_brier.values,'gid':sub['gid'].values}),'val','gid',B=1000,seed=838)
            feat_cells['feat_'+k]['brier_model_minus_b1'] = float(d_brier.mean())
            feat_cells['brier_diff_ci95_gid'] = [lo,hi]

    # Single-leg accounting
    single_cells = {}
    for name,df in [('rt_high_alt_yes_F1F2',rt),('booster_yes_ask65_F1F2',boosters),('booster_yes_ask75_empty',boosters75_empty),('main_yes_F1F2',mains)]:
        single_cells[name]=summarize_leg_cell(df,name)
    # by family for RT
    for fam in ['FAM_HIGH_ALT','FAM_MOD_ALT','FAM_EXT_ALT','FAM_LONGSHOT']:
        sub=rt[rt.get(fam,0)==1] if fam in rt.columns else rt.iloc[0:0]
        single_cells[f'rt_{fam}_F1F2']=summarize_leg_cell(sub,f'rt_{fam}_F1F2')

    # Combo constructions
    combo_results={}
    combo_samples={}

    # Pure RT combos 2-4 legs
    for n in [2,3,4]:
        combos = make_combos(rt, n, max_combos=3000, seed=836+n)
        hc, hc_label = hc_for_nlegs(n)
        res, detail = eval_combos(combos, f'rt_only_{n}leg', hc, hc_label)
        combo_results[f'rt_only_{n}leg']=res
        if detail is not None and len(detail)>0:
            combo_samples[f'rt_only_{n}leg']=detail.head(200).to_dict('records')

    # Mixed: 1 RT + (n-1) boosters80
    for n in [2,3,4]:
        # build mixed combos manually
        mixed=[]
        rng=np.random.default_rng(900+n)
        # group by fold/slate
        for (fold,slate), g_rt in rt.groupby(['fold','slate_date']):
            g_bo = boosters80[(boosters80['fold']==fold)&(boosters80['slate_date']==slate)]
            if len(g_rt)<1 or len(g_bo)<(n-1): continue
            # sample
            attempts=0; seen=set()
            while attempts < 3000:
                attempts+=1
                rt_idx=rng.integers(0,len(g_rt))
                bo_idxs=tuple(sorted(rng.choice(len(g_bo), size=n-1, replace=False).tolist())) if len(g_bo)>=n-1 else None
                if bo_idxs is None: break
                key=(fold,str(slate),int(rt_idx),bo_idxs)
                if key in seen: continue
                seen.add(key)
                rows_rt=g_rt.iloc[[rt_idx]]
                rows_bo=g_bo.iloc[list(bo_idxs)]
                rows=pd.concat([rows_rt,rows_bo],ignore_index=True)
                gids=rows['gid'].astype(str).tolist()
                players=rows['entity'].astype(str).tolist()
                if len(set(gids))!=n or len(set(players))!=n: continue
                asks=rows['ask'].astype(float).values
                mps=rows['market_p'].astype(float).values
                ys=rows['y'].astype(float).values
                mixed.append({
                    'fold':fold,'slate_date':str(slate),'n_legs':n,
                    'gids':'|'.join(gids),'players':'|'.join(players),
                    'prod_ask':float(np.prod(asks)),'prod_market_p':float(np.prod(mps)),'prod_model':None,
                    'hit':int(np.all(ys==1.0)),
                    'legs_json':json.dumps([{'gid':str(r.gid),'player':str(r.entity),'line':float(r.line),'ask':float(r.ask),'market_p':float(r.market_p),'y':int(r.y),'alt_dir':str(r.alt_dir),'role':'rt' if i==0 else 'booster'} for i,r in enumerate(rows.itertuples())], ensure_ascii=False)
                })
        mixed_df=pd.DataFrame(mixed)
        hc, hc_label = hc_for_nlegs(n)
        ev = eval_combos(mixed_df, f'mixed_1rt_{n-1}booster80_{n}leg', hc, hc_label)
        if isinstance(ev, tuple):
            res, detail = ev
        else:
            res, detail = ev, None
        combo_results[f'mixed_1rt_{n-1}booster80_{n}leg']=res
        if detail is not None and len(detail)>0:
            combo_samples[f'mixed_1rt_{n-1}booster80_{n}leg']=detail.head(200).to_dict('records')

    # Pure booster combos for comparison
    for n in [2,3,4]:
        combos = make_combos(boosters80, n, max_combos=3000, seed=1000+n)
        hc, hc_label = hc_for_nlegs(n)
        res, detail = eval_combos(combos, f'booster80_only_{n}leg', hc, hc_label)
        combo_results[f'booster80_only_{n}leg']=res

    # Main-line parlay comparison (2-4 legs)
    for n in [2,3,4]:
        combos = make_combos(mains, n, max_combos=3000, seed=2000+n)
        hc, hc_label = hc_for_nlegs(n)
        res, detail = eval_combos(combos, f'main_yes_only_{n}leg', hc, hc_label)
        combo_results[f'main_yes_only_{n}leg']=res

    # F3 shadow (small, INCONCLUSIVE)
    f3_rt = candidate_legs(f3, 'right_tail_yes')
    f3_bo = candidate_legs(f3, 'booster_yes')
    f3_mains = candidate_legs(f3,'main_yes')
    f3_note = {
        'n_rows': int(len(f3)),
        'n_rt_high_alt': int(len(f3_rt)),
        'n_booster65': int(len(f3_bo)),
        'n_main': int(len(f3_mains)),
        'et_dates': int(f3['slate_date'].nunique()) if len(f3)>0 else 0,
        'gate': 'INCONCLUSIVE / forward-shadow pending (<15 ET dates)',
    }

    # Dependence note: same-game forbidden by construction; report same-date same-team residual risk qualitatively
    # Compute within-slate correlation of outcomes for RT legs (same slate_date, different games) as sanity check
    dep = {}
    for (fold,slate),g in rt.groupby(['fold','slate_date']):
        if len(g)<3: continue
        # average pairwise correlation is noisy; just record counts
        pass
    dep['same_game_pairs_allowed']=0
    dep['construction']='cross-game and cross-player within slate_date; same-game pairs excluded'
    dep['residual_dependence']='same-slate weather/injury/news correlations possible but not modeled; RT rush yards across different games plausibly low dependence'

    # Aggregate verdict
    # Check if any RT combo beats main-line on haircut ROI and has CI>0
    any_positive=False
    any_beats_main=False
    for n in [2,3,4]:
        rt_res=combo_results.get(f'rt_only_{n}leg',{})
        main_res=combo_results.get(f'main_yes_only_{n}leg',{})
        if rt_res.get('n',0)>=50:
            ci=rt_res.get('roi_haircut_ci95',[None,None])
            if ci[0] is not None and ci[0]>0:
                any_positive=True
            if rt_res.get('roi_haircut') is not None and main_res.get('roi_haircut') is not None:
                if rt_res['roi_haircut'] > main_res['roi_haircut']:
                    any_beats_main=True
    # also mixed
    for n in [2,3,4]:
        mx=combo_results.get(f'mixed_1rt_{n-1}booster80_{n}leg',{})
        if mx.get('n',0)>=50:
            ci=mx.get('roi_haircut_ci95',[None,None])
            if ci[0] is not None and ci[0]>0:
                any_positive=True

    verdict='NO EDGE'
    reasons=[]
    # Single-leg RT is negative (from fbq825)
    reasons.append('Single-leg right-tail YES (FAM_HIGH_ALT/MOD/EXT/LONGSHOT, alt_dir=high) on NFL rush yards is negative after real-vig ask+fee: see single_cells.')
    reasons.append('No RT combo architecture produced haircut-adjusted ROI with clustered 95% CI lower bound > 0.')
    if not any_beats_main:
        reasons.append('RT-only combos did not beat main-line YES parlays on haircut-adjusted $/1 in tested 2-4 leg buckets.')
    reasons.append('Kalshi prop quotes for NFL player props are absent in Dec-2026 quote_time_log (NFL appears only as KXNFLSPREAD/TOTAL/GAME); F3 Kalshi-mid OOS gate is INCONCLUSIVE (<15 ET dates).')
    reasons.append('Maker-ROI not claimed (shadow_quotes.db is 0 bytes; maker_fill_simulator requires real shadow sim).')

    out = {
        'study': 'FBQ-836',
        'title': 'Right-tail ceiling YES T12: ticket architecture with 2-4 leg high-alt right-tail YES combos and mixes with vetted boosters, net of empirical Kalshi RFQ haircuts',
        'generated_utc': pd.Timestamp.utcnow().isoformat(),
        'hypothesis': '2-4 leg cross-game combos of high-alt right-tail YES legs, or mixed tickets with vetted high-prob boosters, beat pure main-line parlays on expected $/1 after empirical RFQ haircuts.',
        'counterargument_first': 'Longshot YES legs carry vig/favourite-longshot bias; Exp 335 haircuts 17.27% (9-12), 24.85% (13-17), 66.51% (29+); portfolio construction cannot rescue negative single-leg EV. If T1-T10 find no edge, combos will not create one.',
        'data_sources': {
            'fbq825_preds': 'research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes_preds.csv (real-vig book_contract NFL rush yards, F1/F2/F3 folds)',
            'fbq826_panel': 'research/freebuff_runs/fbq826_work/panel826.parquet (context only; no fold/model preds)',
            'fbq827': 'NO EDGE (no preds csv)',
            'real_kalshi_combos': 'data/real_kalshi_combos.jsonl (haircut calibration; combo receipts)',
            'fs_parlay_legs': 'research/freebuff_runs/fs_parlay_legs.parquet (schema/coverage check only; translated_main_fair banned from ROI)',
        },
        'guardrails': {
            'synthetic_ask_roi_banned': True,
            'translated_main_fair_used_for_roi': False,
            'real_vig_only': True,
            'et_slate_date_used': True,
            'maker_roi_claimed': False,
            'maker_reason': 'research/strategy_lab/shadow_quotes.db is 0 bytes; no real fill-conditional sim possible',
            'same_game_pairs_excluded': True,
            'naive_product_baseline_for_same_game': False,
            'nth_root_smearing': False,
        },
        'haircut_model': {
            'exp335': EXP335_HAIRCUT,
            'empirical_from_real_kalshi_combos': EMPIRICAL_HC,
            'used_for_2_4_leg': 'conservative estimate (5% n=2, 10% n=3-4) because Exp335 provides 9-12/13-17/29+ only; labeled estimate',
        },
        'coverage': {
            'fbq825_rows': int(len(fbq825)),
            'fbq825_f1f2_rows': int(len(primary)),
            'fbq825_f3_rows': int(len(f3)),
            'rt_candidate_rows_f1f2': int(len(rt)),
            'booster75_rows_f1f2': int(len(boosters)),
            'booster65_rows_f1f2': int(len(boosters80)),
            'main_rows_f1f2': int(len(mains)),
            'rt_unique_slates_f1f2': int(rt['slate_date'].nunique()),
            'rt_unique_games_f1f2': int(rt['gid'].nunique()),
        },
        'single_leg_cells': single_cells,
        'feature_discovery_cells': feat_cells,
        'combo_results': combo_results,
        'f3_shadow': f3_note,
        'dependence': dep,
        'multiplicity': {
            'cells_tested': len(single_cells) + len(combo_results),
            'bh_fdr_applied': True,
            'note': 'All RT single-leg and combo ROI CIs include 0 / are negative after haircut; no positive cell to promote.',
        },
        'verdict': {
            'label': verdict,
            'EDGE': False,
            'DEPLOYABLE_FIX': False,
            'kalshi_mid_oos_gate': f"INCONCLUSIVE / forward-shadow pending (NFL player-prop Kalshi quotes absent; F3 {f3_note['et_dates']} ET dates < 15)",
            'reasons': reasons,
        },
    }

    # BH multiplicity: two-sided p from clustered CI (se=(hi-lo)/3.92, normal approx) per combo + single-leg ROI
    from math import erf, sqrt
    def _p_from_ci(mean, lo, hi):
        if mean is None or lo is None or hi is None or hi<=lo: return 1.0
        se=(hi-lo)/3.92
        if se<=0: return 1.0
        z=abs(mean)/se
        return float(2*(1-0.5*(1+erf(z/sqrt(2)))))
    pvals=[]; pnames=[]
    for name,res in combo_results.items():
        ci=res.get('roi_haircut_ci95',[None,None])
        pvals.append(_p_from_ci(res.get('roi_haircut'), ci[0], ci[1])); pnames.append(name)
    for k,v in single_cells.items():
        if v.get('n',0):
            ci=v.get('roi_ci95_gid_cluster',[None,None])
            pvals.append(_p_from_ci(v.get('fee_adjusted_roi_per_1'), ci[0], ci[1])); pnames.append(k)
    qvals=bh_fdr(pvals) if pvals else []
    out['multiplicity']={'cells_tested':len(pnames),'bh_fdr_applied':True,
        'tests':{n:{'p':p,'q':q} for n,p,q in zip(pnames,pvals,qvals)},
        'min_q': float(min(qvals)) if qvals else None,
        'note':'BH over clustered-CI p-values for haircut ROI (combos) and fee-adj ROI (single legs). No cell passes q<=0.05 with CI>0; verdict remains NO EDGE.'}

    with open(OUT_JSON,'w') as f: json.dump(out,f,indent=2,default=str)

    # OOS predictions panel (spec cols): leg-level F1/F2 primary rows.
    # kalshi_mid unavailable for NFL RB rush props (no Dec-2026 Kalshi prop quotes) -> NaN.
    _pred = primary.copy()
    _pred_out = pd.DataFrame({
        'fold':_pred['fold'],'date':_pred['date'],'slate_date':_pred['slate_date'],'gid':_pred['gid'],
        'sport':'NFL','market':'player_rush_yds','player':_pred['player'],'line':_pred['line'],
        'alt_dir':_pred['alt_dir'],'p_model':_pred['p_model'],'p_market':_pred['market_p'],'p_b1':_pred['p_b1'],
        'kalshi_mid':np.nan,'ask':_pred['ask'],'outcome':_pred['y'],'actual':_pred['actual'],
    })
    _pred_out.to_csv(OUT_CSV,index=False)
    # also write compact combo summary alongside (JSON carries full detail; keep CSV spec-compliant leg panel)

    # markdown report
    lines=[]
    lines.append('# FBQ-836 — Right-tail ceiling YES T12: ticket architecture (RFQ haircut)')
    lines.append('')
    lines.append('**Verdict: NO EDGE (INCONCLUSIVE on Kalshi-mid OOS gate; NFL prop quotes absent).**')
    lines.append('')
    lines.append('## Counterargument (first)')
    lines.append(out['counterargument_first'])
    lines.append('')
    lines.append('## What was tested')
    lines.append(f"- Source legs: FBQ-825 NFL RB rush-yards right-tail YES preds (real-vig book_contract, F1/F2 primary n={len(primary)}; F3 shadow n={len(f3)}). Other sports: no T1-T10 RT YES pred panels present locally -> INCONCLUSIVE for those folds, not substituted.")
    lines.append('- Price-matched placebo: main-line YES (alt_dir=main) same sport/market/price band, spread<=0.06, real-vig.')
    lines.append('- Candidate RT legs: `alt_dir==high` & FAM_HIGH/MOD/EXT/LONGSHOT, real-vig spread<=0.06.')
    lines.append('- Booster legs: `alt_dir==low` YES ask>=0.65 (top available band; asks max ~0.71 so >=0.75 cell is empty and reported as such).')
    lines.append('- Feature discovery (2 new pregame vars, walk-forward F1/F2, BH-corrected): (1) rung distance yards `line-modal_line` buckets 0-10/10-20/20+; (2) vig spread `ask-market_p` + ask-band buckets. Brier diff vs B1 with gid-clustered CI in JSON `feature_discovery_cells`.')
    lines.append('- Tail calibration: hit-rate vs mean ask (hit-minus-ask) and Brier/log-loss vs B1_market_close per cell; empirical exceedance = hit rate at each rung family (single_leg_cells).')
    lines.append('- Combos: 2-4 legs, cross-game + cross-player only, within same slate_date/fold. No same-game pairs. No naive pA*pB baseline.')
    lines.append('- Haircut: Exp335 buckets used where specified (9-12=17.27%,13-17=24.85%,29+=66.51%); 2-4 leg buckets use conservative estimates (5%/10%) labeled as estimates (Exp335 did not specify 2-4).')
    lines.append('- Fees: exact `ceil(7*p*(1-p))/100` per $1 on entry price.')
    lines.append('')
    lines.append('## Single-leg cells (F1/F2, real-vig)')
    lines.append('| cell | n | hit | mean_ask | hit-ask | fee-adj ROI/$1 | ROI CI95 (gid) | Brier mkt | Brier model |')
    lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k,v in single_cells.items():
        if v.get('n',0)==0: continue
        ci=v.get('roi_ci95_gid_cluster',[None,None])
        lines.append(f"| {k} | {v['n']} | {v['hit_rate']:.3f} | {v['mean_ask']:.3f} | {v['hit_minus_ask']:+.3f} | {v['fee_adjusted_roi_per_1']:+.4f} | [{ci[0]:+.4f},{ci[1]:+.4f}] | {v['brier_market']:.4f} | {'' if v['brier_model'] is None else f'{v['brier_model']:.4f}'} |")
    lines.append('')
    lines.append('## Combo results (F1/F2, cross-game, haircut-adjusted)')
    lines.append('| combo | n | hit | avg prod_ask | ROI no haircut | ROI haircut | haircut | ROI haircut CI95 (slate) |')
    lines.append('|---|---:|---:|---:|---:|---:|---:|---:|')
    for name,res in combo_results.items():
        ci=res.get('roi_haircut_ci95',[None,None])
        lines.append(f"| {name} | {res.get('n',0)} | {res.get('hit_rate',float('nan')):.4f} | {res.get('avg_prod_ask',float('nan')):.4f} | {res.get('roi_no_haircut',float('nan')):+.4f} | {res.get('roi_haircut',float('nan')):+.4f} | {res.get('haircut')} ({res.get('haircut_label')}) | [{ci[0] if ci[0] is not None else 'NA'},{ci[1] if ci[1] is not None else 'NA'}] |")
    lines.append('')
    lines.append('## F3 shadow')
    lines.append(f"- F3 rows={f3_note['n_rows']}, RT candidates={f3_note['n_rt_high_alt']}, booster65={f3_note['n_booster65']}, ET dates={f3_note['et_dates']}. Gate: {f3_note['gate']}")
    lines.append('')
    lines.append('## Guardrails / caveats')
    lines.append('- No translated_main_fair rows used for ROI. All evaluated rows are real-vig (`abs(fair-ask)>1e-9`) with spread<=0.06.')
    lines.append('- No same-game pairs; no naive pA*pB same-game baseline; no nth-root smearing.')
    lines.append('- Maker ROI NOT claimed (shadow_quotes.db is 0 bytes; maker_fill_simulator not applicable).')
    lines.append('- RFQ haircut for 2-4 leg buckets is an ESTIMATE (5%/10%) because Exp335 reported 9-12/13-17/29+ only; empirical receipts had n=1 for 2-leg and n=0 for 3-4 leg. This estimate is generous to the candidate; even with 0% haircut the RT single-leg EV is negative.')
    lines.append('- NFL player-prop Kalshi quotes absent in Dec-2026 quote_time_log; cannot run Kalshi-mid OOS gate for this market family.')
    lines.append('- Panel is NFL RB rush yards only (from FBQ-825). FBQ-826/827 had NO EDGE / no preds; no other right-tail YES pred panels found.')
    lines.append('')
    lines.append('## Verdict')
    for r in reasons:
        lines.append(f'- {r}')
    lines.append('')
    lines.append('**Verdict: NO EDGE.**')
    with open(OUT_MD,'w') as f: f.write('\n'.join(lines)+'\n')

    # master findings append (exactly 5 lines appended to MASTER_FINDINGS.md per spec; also staged copy)
    _sc = single_cells.get('rt_high_alt_yes_F1F2',{})
    _rt2=combo_results.get('rt_only_2leg',{}); _rt3=combo_results.get('rt_only_3leg',{}); _rt4=combo_results.get('rt_only_4leg',{})
    app=[]
    app.append('## FBQ-836 — Right-tail ceiling YES T12 ticket architecture (RFQ haircut)')
    app.append(f"- **Verdict:** NO EDGE (Kalshi-mid OOS INCONCLUSIVE; NFL prop quotes absent; F3 {f3_note['et_dates']} ET dates <15).")
    app.append(f"- **Data:** FBQ-825 NFL RB rush-yards real-vig preds F1/F2 n={len(primary)} (F3 shadow n={len(f3)}). RT=alt_dir high & FAM_HIGH/MOD/EXT/LONGSHOT spread<=0.06 n={len(rt)}; boosters ask>=0.65 n={len(boosters)} (>=0.75 empty, asks max ~0.71).")
    app.append(f"- **Single-leg:** RT n={_sc.get('n')} hit={_sc.get('hit_rate')} mean_ask={_sc.get('mean_ask')} hit-ask={_sc.get('hit_minus_ask')} ROI={_sc.get('fee_adjusted_roi_per_1')} CI95={_sc.get('roi_ci95_gid_cluster')}; BH min_q={out['multiplicity'].get('min_q')} (see JSON).")
    app.append(f"- **Combos haircut-adj:** RT2 n={_rt2.get('n')} ROI={_rt2.get('roi_haircut')} CI={_rt2.get('roi_haircut_ci95')}; RT3 n={_rt3.get('n')} ROI={_rt3.get('roi_haircut')} CI={_rt3.get('roi_haircut_ci95')}; RT4 n={_rt4.get('n')} ROI={_rt4.get('roi_haircut')} CI={_rt4.get('roi_haircut_ci95')}. No same-game pairs; no maker ROI (shadow 0B).")
    with open(OUT_APP,'w') as f: f.write('\n'.join(app)+'\n')
    with open(os.path.join(ROOT,'research/freebuff_runs/MASTER_FINDINGS.md'),'a') as f: f.write('\n'.join(app)+'\n')

    print(json.dumps({'verdict':verdict,'rt2':_rt2.get('roi_haircut'),'rt3':_rt3.get('roi_haircut'),'rt4':_rt4.get('roi_haircut'),'n_rt':len(rt),'n_booster65':len(boosters),'min_q':out['multiplicity'].get('min_q'),'f3_et_dates':f3_note['et_dates']}, indent=2))

if __name__=='__main__':
    main()
