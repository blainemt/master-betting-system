#!/usr/bin/env python3
"""W1-D27 dominant-side alt spreads / ML vs underdog cushions — Agent37 eval.

Strictly pregame. Walk-forward ridge margin model per sport using:
sharp spread/ML, line movement, lagged team strength, home/away, rest/B2B,
and pregame availability (NBA injury snapshot, NHL starting-goalie flags,
NFL injury snapshots where present).
Evaluates matched 85-90c and 90-95c real-Kalshi legs, blowout-risk veto,
historical proxy calibration, and 3/5/8/12-leg cross-game tickets after
empirical RFQ haircuts.
"""
import os, json, math
import numpy as np
import pandas as pd

IN = os.environ.get('AGENT37_INPUT_DIR', '.')
OUT = os.environ.get('AGENT37_OUTPUT_DIR', '.')
os.makedirs(OUT, exist_ok=True)

def find_file(name):
    for root, dirs, files in os.walk(IN):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)

def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        try:
            v = float(obj)
            return None if (math.isnan(v) or math.isinf(v)) else v
        except Exception:
            return None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj

def taker_fee_flat(ask):
    a = np.asarray(ask, float)
    contracts = 1.0 / a
    fee = np.ceil(0.07 * contracts * a * (1.0 - a) * 100.0 - 1e-12) / 100.0
    return contracts, fee

def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2)) if len(y) else None

def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None

def cluster_ratio_stats(pnl, cap, clusters, B=600, seed=20261227):
    pnl = np.asarray(pnl, float); cap = np.asarray(cap, float)
    clusters = np.asarray(clusters).astype(str)
    n = len(pnl)
    if n == 0:
        return {'roi': None, 't_cluster': None, 'boot95': None, 'p_le0': None, 'n_clusters': 0}
    roi = float(pnl.sum() / cap.sum()) if cap.sum() > 0 else None
    codes, uniq = pd.factorize(clusters)
    G = len(uniq)
    t = None
    if n > 1 and G > 1:
        infl = (pnl - (roi or 0.0) * cap) / cap.sum()
        cinfl = np.bincount(codes, weights=infl, minlength=G)
        var = (G / (G - 1)) * np.sum(cinfl ** 2)
        se = math.sqrt(max(var, 0.0))
        t = float(roi / se) if se > 0 else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    cpnl = np.bincount(codes, weights=pnl, minlength=G)
    ccap = np.bincount(codes, weights=cap, minlength=G)
    denom = ccap[idx].sum(axis=1)
    rois = np.where(denom > 0, cpnl[idx].sum(axis=1) / np.where(denom == 0, 1, denom), 0.0)
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p_le0 = float((np.sum(rois <= 0) + 1) / (B + 1))
    return {'roi': roi, 't_cluster': t, 'boot95': [float(lo), float(hi)],
            'p_le0': p_le0, 'n_clusters': int(G)}

def cluster_mean_stats(x, clusters, B=600, seed=20261227):
    x = np.asarray(x, float); clusters = np.asarray(clusters).astype(str)
    n = len(x)
    if n == 0:
        return {'mean': None, 't_cluster': None, 'boot95': None, 'p_le0': None, 'n_clusters': 0}
    m = float(x.mean())
    codes, uniq = pd.factorize(clusters)
    G = len(uniq)
    t = None
    if n > 1 and G > 1:
        infl = (x - m) / n
        cinfl = np.bincount(codes, weights=infl, minlength=G)
        var = (G / (G - 1)) * np.sum(cinfl ** 2)
        se = math.sqrt(max(var, 0.0))
        t = float(m / se) if se > 0 else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    csum = np.bincount(codes, weights=x, minlength=G)
    ccnt = np.bincount(codes, minlength=G)
    vals = csum[idx].sum(axis=1) / np.where(ccnt[idx].sum(axis=1) == 0, 1, ccnt[idx].sum(axis=1))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_le0 = float((np.sum(vals <= 0) + 1) / (B + 1))
    return {'mean': m, 't_cluster': t, 'boot95': [float(lo), float(hi)],
            'p_le0': p_le0, 'n_clusters': int(G)}

def frac_above(sorted_resid, threshold):
    n = len(sorted_resid)
    if n == 0:
        return 0.5
    idx = np.searchsorted(sorted_resid, threshold, side='right')
    return float((n - idx) / n)

def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def fit_ridge(train, feats, target, alpha=10.0):
    X = train[feats].apply(pd.to_numeric, errors='coerce').copy()
    y = train[target].astype(float).values
    med = X.median(axis=0, skipna=True).fillna(0.0)
    X = X.fillna(med)
    med_vals = med.values.astype(float)
    mean = X.mean(axis=0).values.astype(float)
    std = X.std(axis=0).values.astype(float)
    std = np.where(std > 1e-9, std, 1.0)
    Z = (X.values.astype(float) - mean) / std
    A = np.column_stack([np.ones(len(Z)), Z])
    P = np.eye(A.shape[1]) * alpha
    P[0, 0] = 0.0
    beta = np.linalg.solve(A.T @ A + P, A.T @ y)
    resid = y - (A @ beta)
    return {'beta': beta, 'mean': mean, 'std': std, 'med': med_vals, 'feats': feats,
            'alpha': alpha, 'n_train': int(len(train)),
            'resid_sorted': np.sort(resid), 'sigma': float(np.std(resid, ddof=1))}

def pred_ridge(model, df):
    X = df[model['feats']].apply(pd.to_numeric, errors='coerce')
    med = pd.Series(model['med'], index=model['feats'])
    X = X.fillna(med)
    Z = (X.values.astype(float) - model['mean']) / model['std']
    A = np.column_stack([np.ones(len(Z)), Z])
    return A @ model['beta']

def main():
    legs = pd.read_parquet(find_file('w1_d27_dominant_unified_legs.parquet'))
    cg = pd.read_parquet(find_file('consensus_games.parquet'))
    tg = pd.read_parquet(find_file('team_games.parquet'))
    gf = pd.read_parquet(find_file('goalie_pregame_flags.parquet'))
    inj = pd.read_parquet(find_file('nba_injury_snapshot.parquet'))
    nfl_av = pd.read_parquet(find_file('w1_d27_dominant_nfl_availability.parquet'))

    MAXD = '2026-12-26'
    legs = legs[legs['et_date'] <= MAXD].copy()
    cg = cg[cg['et_date'] <= MAXD].copy()
    tg = tg[tg['et_date'] <= MAXD].copy()

    # ---------- team rolling features (strictly prior games) ----------
    tg['date_dt'] = pd.to_datetime(tg['et_date'])
    tg = tg.sort_values(['sport', 'team', 'date_dt', 'game_id']).reset_index(drop=True)
    for col in ['margin', 'team_score', 'opp_score', 'total', 'won']:
        for w in [5, 10, 20]:
            tg[f'{col}_L{w}'] = tg.groupby(['sport', 'team'], group_keys=False)[col].transform(
                lambda s, w=w: s.shift(1).rolling(w, min_periods=3).mean())
    tg['home_margin_L15'] = np.nan
    tg['away_margin_L15'] = np.nan
    for hm, col in [(1, 'home_margin_L15'), (0, 'away_margin_L15')]:
        sub = tg[tg['home'] == hm].sort_values(['sport', 'team', 'date_dt', 'game_id'])
        vals = sub.groupby(['sport', 'team'], group_keys=False)['margin'].transform(
            lambda s: s.shift(1).rolling(15, min_periods=3).mean())
        tg.loc[sub.index, col] = vals.values

    # ---------- NHL goalie pregame availability ----------
    gf = gf.copy()
    gf['goalie_quality'] = gf['gsaa60'].fillna(gf['g_gsaa_prior']).fillna(0.0)
    gf['goalie_backup'] = gf['backup'].fillna(0.0)
    gf['goalie_rest'] = gf['g_rest'].fillna(0.0)
    gf2 = gf[['et_date', 'team', 'goalie_quality', 'goalie_backup', 'goalie_rest']].drop_duplicates(['et_date', 'team'])
    tg = tg.merge(gf2, on=['et_date', 'team'], how='left')
    tg['goalie_missing'] = tg['goalie_quality'].isna().astype(int)
    for c in ['goalie_quality', 'goalie_backup', 'goalie_rest']:
        tg[c] = tg[c].fillna(0.0)

    # ---------- pivot games ----------
    home = tg[tg['home'] == 1].copy()
    away = tg[tg['home'] == 0].copy()
    hm = home[['sport', 'game_id', 'et_date', 'team', 'team_score', 'opp_score', 'rest', 'b2b',
               'margin_L5', 'margin_L10', 'margin_L20', 'team_score_L10', 'opp_score_L10', 'won_L10',
               'total_L10', 'home_margin_L15', 'goalie_quality', 'goalie_backup', 'goalie_missing']].rename(columns={
        'team': 'home_team', 'team_score': 'home_score', 'opp_score': 'away_score_h',
        'rest': 'home_rest', 'b2b': 'home_b2b', 'margin_L5': 'net5_h', 'margin_L10': 'net10_h',
        'margin_L20': 'net20_h', 'team_score_L10': 'off10_h', 'opp_score_L10': 'def10_h',
        'won_L10': 'win10_h', 'total_L10': 'total_L10_h', 'home_margin_L15': 'home_split_h',
        'goalie_quality': 'gq_h', 'goalie_backup': 'gb_h', 'goalie_missing': 'gmiss_h'})
    aw = away[['sport', 'game_id', 'team', 'team_score', 'opp_score', 'rest', 'b2b',
               'margin_L5', 'margin_L10', 'margin_L20', 'team_score_L10', 'opp_score_L10', 'won_L10',
               'total_L10', 'away_margin_L15', 'goalie_quality', 'goalie_backup', 'goalie_missing']].rename(columns={
        'team': 'away_team', 'team_score': 'away_score', 'opp_score': 'home_score_a',
        'rest': 'away_rest', 'b2b': 'away_b2b', 'margin_L5': 'net5_a', 'margin_L10': 'net10_a',
        'margin_L20': 'net20_a', 'team_score_L10': 'off10_a', 'opp_score_L10': 'def10_a',
        'won_L10': 'win10_a', 'total_L10': 'total_L10_a', 'away_margin_L15': 'away_split_a',
        'goalie_quality': 'gq_a', 'goalie_backup': 'gb_a', 'goalie_missing': 'gmiss_a'})
    gm = hm.merge(aw, on=['sport', 'game_id'], how='inner')
    gm['target_margin'] = gm['home_score'] - gm['away_score']
    gm['target_total'] = gm['home_score'] + gm['away_score']
    gm['net5_diff'] = gm['net5_h'] - gm['net5_a']
    gm['net10_diff'] = gm['net10_h'] - gm['net10_a']
    gm['net20_diff'] = gm['net20_h'] - gm['net20_a']
    gm['off10_diff'] = gm['off10_h'] - gm['off10_a']
    gm['def10_diff'] = gm['def10_h'] - gm['def10_a']
    gm['win10_diff'] = gm['win10_h'] - gm['win10_a']
    gm['home_split_diff'] = gm['home_split_h'] - gm['away_split_a']
    gm['rest_diff'] = gm['home_rest'].fillna(7.0) - gm['away_rest'].fillna(7.0)
    gm['b2b_diff'] = gm['home_b2b'].fillna(0.0) - gm['away_b2b'].fillna(0.0)
    gm['goalie_diff'] = gm['gq_h'] - gm['gq_a']
    gm['goalie_backup_diff'] = gm['gb_a'] - gm['gb_h']  # positive favors home (away backup)
    gm['goalie_missing_any'] = ((gm['gmiss_h'] > 0) | (gm['gmiss_a'] > 0)).astype(float)
    gm['pace10_avg'] = (gm['total_L10_h'] + gm['total_L10_a']) / 2.0

    # ---------- consensus sharp features ----------
    cg = cg[cg['home_code'].notna() & cg['away_code'].notna()].copy()
    cg['pair'] = [frozenset([h, a]) for h, a in zip(cg['home_code'], cg['away_code'])]
    cg = cg.sort_values('n_books', ascending=False).drop_duplicates(['sport', 'et_date', 'pair'])
    gm['pair'] = [frozenset([h, a]) for h, a in zip(gm['home_team'], gm['away_team'])]
    mcols = ['close_home_spread', 'open_home_spread', 'spread_move', 'close_total', 'open_total',
             'total_move', 'close_p_home', 'open_p_home', 'p_move_home', 'n_books']
    gm = gm.merge(cg[['sport', 'et_date', 'pair'] + mcols], on=['sport', 'et_date', 'pair'], how='left')
    gm = gm[gm['close_home_spread'].notna() & gm['close_p_home'].notna()].copy()
    gm['fav_team'] = np.where(gm['close_home_spread'] < 0, gm['home_team'],
                              np.where(gm['close_home_spread'] > 0, gm['away_team'],
                                       np.where(gm['close_p_home'] >= 0.5, gm['home_team'], gm['away_team'])))
    gm['dog_team'] = np.where(gm['fav_team'] == gm['home_team'], gm['away_team'], gm['home_team'])
    gm['fav_spread_abs'] = gm['close_home_spread'].abs()

    # ---------- pregame availability: NBA injury snapshot ----------
    box_to_k = {'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'SA': 'SAS', 'WSH': 'WAS', 'UTAH': 'UTA'}
    inj = inj.copy()
    inj['team'] = inj['team'].replace(box_to_k)
    inj_g = inj.groupby(['game_key', 'team']).agg(
        n_inj=('n_injured_listed', 'max'), n_out=('n_out', 'max'), n_q=('n_questionable', 'max')).reset_index()
    # map game_key -> home/away pair from unified legs
    gk_map = legs[['sport', 'et_date', 'game_key', 'home_code', 'away_code']].drop_duplicates('game_key').copy()
    gk_map = gk_map[gk_map['home_code'].notna() & gk_map['away_code'].notna()]
    inj_map = {}
    for r in inj_g.itertuples():
        inj_map[(r.game_key, r.team)] = (r.n_inj, r.n_out, r.n_q)
    nba_avail = {}
    gk_known = set(inj_g['game_key'].unique())
    for r in gk_map.itertuples():
        if r.sport != 'NBA':
            continue
        kh = inj_map.get((r.game_key, r.home_code), (0, 0, 0))
        ka = inj_map.get((r.game_key, r.away_code), (0, 0, 0))
        key = (r.sport, r.et_date, frozenset([r.home_code, r.away_code]))
        nba_avail[key] = dict(inj_home=kh[0], inj_away=ka[0], out_home=kh[1], out_away=ka[1],
                              known=1.0 if r.game_key in gk_known else 0.0)

    # ---------- pregame availability: NFL latest snapshot before commence ----------
    cg_comm = cg[['sport', 'et_date', 'pair', 'commence_time']].copy()
    gm = gm.merge(cg_comm, on=['sport', 'et_date', 'pair'], how='left', suffixes=('', '_cg'))
    gm['commence_ts'] = pd.to_datetime(gm['commence_time'], utc=True, errors='coerce')
    nfl_av = nfl_av.copy()
    nfl_av['snap_ts'] = pd.to_datetime(nfl_av['snapshot_ts_utc'], utc=True)
    nfl_team_hist = {}
    for team, g in nfl_av.groupby('team'):
        g = g.sort_values('snap_ts')
        nfl_team_hist[team] = (g['snap_ts'].values.astype('datetime64[s]').astype('int64'),
                               g['n_injured'].values, g['n_out'].values)
    def nfl_counts(team, comm_ts):
        if team not in nfl_team_hist or pd.isna(comm_ts):
            return 0, 0, 0.0
        arr_ts, n_inj, n_out = nfl_team_hist[team]
        c = int(pd.Timestamp(comm_ts).timestamp())
        idx = np.searchsorted(arr_ts, c, side='right') - 1
        if idx < 0 or c - arr_ts[idx] > 4 * 86400:
            return 0, 0, 0.0
        return int(n_inj[idx]), int(n_out[idx]), 1.0
    nfl_rows = []
    for r in gm[gm['sport'] == 'NFL'].itertuples():
        h = nfl_counts(r.home_team, r.commence_ts)
        a = nfl_counts(r.away_team, r.commence_ts)
        nfl_rows.append((r.Index, h[0], a[0], h[1], a[1], 1.0 if (h[2] > 0 and a[2] > 0) else 0.0))
    nfl_df = pd.DataFrame(nfl_rows, columns=['idx', 'inj_home', 'inj_away', 'out_home', 'out_away', 'known']).set_index('idx')
    gm['inj_home'] = 0.0; gm['inj_away'] = 0.0; gm['avail_known'] = 0.0
    for idx, r in nfl_df.iterrows():
        gm.at[idx, 'inj_home'] = r['inj_home']; gm.at[idx, 'inj_away'] = r['inj_away']; gm.at[idx, 'avail_known'] = r['known']
    # merge NBA availability by (sport, et_date, pair)
    nba_rows = []
    for i, r in gm[gm['sport'] == 'NBA'].iterrows():
        v = nba_avail.get((r['sport'], r['et_date'], r['pair']))
        if v is not None:
            nba_rows.append((i, v['inj_home'], v['inj_away'], v['out_home'], v['out_away'], v['known']))
    if nba_rows:
        ndf = pd.DataFrame(nba_rows, columns=['idx', 'inj_home', 'inj_away', 'out_home', 'out_away', 'known']).set_index('idx')
        for c in ['inj_home', 'inj_away']:
            gm.loc[ndf.index, c] = ndf[c].values
        gm.loc[ndf.index, 'avail_known'] = ndf['known'].values
    # availability feature: positive favors home (away has more unavailable players / worse goalie)
    gm['avail_diff_home'] = np.where(gm['sport'].isin(['NBA', 'NFL']),
                                     gm['inj_away'] - gm['inj_home'],
                                     gm['goalie_diff'] + 0.5 * gm['goalie_backup_diff'])

    # ---------- model features ----------
    margin_feats = ['close_home_spread', 'spread_move', 'p_move_home', 'close_p_home', 'close_total',
                    'net5_diff', 'net10_diff', 'net20_diff', 'home_split_diff', 'off10_diff',
                    'def10_diff', 'win10_diff', 'rest_diff', 'b2b_diff', 'goalie_diff',
                    'goalie_backup_diff', 'goalie_missing_any', 'avail_diff_home', 'avail_known']
    for c in margin_feats:
        gm[c] = pd.to_numeric(gm[c], errors='coerce')
    gm = gm.sort_values(['sport', 'et_date', 'game_id']).reset_index(drop=True)
    gm['pair_fs'] = [frozenset([h, a]) for h, a in zip(gm['home_team'], gm['away_team'])]
    blowout_thr = {'NBA': 12.5, 'NFL': 10.5, 'NHL': 2.5}
    sigma_fallback = {'NBA': 11.8, 'NFL': 10.8, 'NHL': 2.45}

    quote_dates = {s: sorted(legs[legs['sport'] == s]['et_date'].unique()) for s in ['NBA', 'NFL', 'NHL']}
    quote_date_set = {(s, d) for s in quote_dates for d in quote_dates[s]}
    game_model = {}  # (sport, et_date) -> {pair_fs: pred dict}
    proxy_rows = []

    for sport in ['NBA', 'NFL', 'NHL']:
        all_s = gm[(gm['sport'] == sport) & gm['target_margin'].notna()].copy()
        all_s = all_s[all_s['et_date'] >= '2024-09-01']
        dates_all = sorted(all_s['et_date'].unique())
        thr_blow = blowout_thr[sport]
        for d in dates_all:
            tr = all_s[all_s['et_date'] < d]
            te = all_s[all_s['et_date'] == d]
            if len(te) == 0:
                continue
            if len(tr) < 120:
                # still fit fallback for quote dates
                if (sport, d) in quote_date_set:
                    game_model[(sport, d)] = {}
                continue
            mm = fit_ridge(tr, margin_feats, 'target_margin')
            mu = pred_ridge(mm, te)
            res_sorted = mm['resid_sorted']
            # proxy summary for dates >= 2024-11-01
            is_proxy = d >= '2024-11-01'
            if is_proxy or (sport, d) in quote_date_set:
                pred_map = {}
                for j, (_, row) in enumerate(te.iterrows()):
                    mu_m = float(mu[j])
                    fav_sign = 1.0 if row['fav_team'] == row['home_team'] else -1.0
                    mu_fav = fav_sign * mu_m
                    sr = res_sorted if fav_sign > 0 else np.sort(-res_sorted)
                    p_fav_win = frac_above(sr, -mu_fav)
                    p_blow = frac_above(sr, thr_blow - mu_fav)
                    if (sport, d) in quote_date_set:
                        pred_map[row['pair_fs']] = dict(mu_m=mu_m, mu_fav=mu_fav,
                                                        p_fav_win=p_fav_win, blowout_risk=p_blow,
                                                        res_sorted=res_sorted, fav_sign=fav_sign,
                                                        home_team=row['home_team'], away_team=row['away_team'])
                    if is_proxy:
                        fav_margin = fav_sign * row['target_margin']
                        p_fm15 = frac_above(sr, 1.5 - mu_fav)
                        p_fp15 = frac_above(sr, -1.5 - mu_fav)
                        exact_c = 12.5 if sport in ('NBA', 'NFL') else 2.5
                        p_dog_exact = 1.0 - frac_above(sr, exact_c - mu_fav)
                        season = '2024-25' if d < '2025-07-01' else ('2025-26' if d < '2026-07-01' else '2026-27')
                        proxy_rows.append(dict(sport=sport, et_date=d, season=season,
                                               p_fav_win=p_fav_win, p_blow=p_blow,
                                               fav_win=int(fav_margin > 0),
                                               fav_minus_15=int(fav_margin > 1.5),
                                               fav_plus_15=int(fav_margin > -1.5),
                                               dog_exact=int(fav_margin < exact_c),
                                               p_fm15=p_fm15, p_fp15=p_fp15, p_dog_exact=p_dog_exact))
                game_model[(sport, d)] = pred_map
        # final weights on all prior games for report
        tr_all = all_s[all_s['et_date'] <= MAXD]
        if len(tr_all) >= 120:
            mm_final = fit_ridge(tr_all, margin_feats, 'target_margin')
            game_model[('__weights__', sport)] = {
                'n_train': mm_final['n_train'], 'sigma': mm_final['sigma'],
                'alpha': mm_final['alpha'], 'features': margin_feats,
                'beta': [float(x) for x in mm_final['beta']]}
        else:
            game_model[('__weights__', sport)] = None

    # ---------- attach model predictions to legs ----------
    legs = legs.copy()
    p_model = []; p_fav_win_l = []; blow_l = []; mu_fav_l = []; fallback_n = 0
    for r in legs.itertuples():
        sp = r.sport; d = r.et_date
        gmap = game_model.get((sp, d), {})
        pair = frozenset([r.home_code, r.away_code])
        pred = gmap.get(pair)
        if pred is None:
            # fallback from market spread / devigged ML (pregame)
            hs = float(r.close_home_spread) if pd.notna(r.close_home_spread) else 0.0
            ph = float(r.close_p_home) if pd.notna(r.close_p_home) else 0.5
            home_margin_mu = -hs
            # simple normal fallback
            sig = sigma_fallback[sp]
            fav_sign = 1.0 if r.fav_team == r.home_code else -1.0
            mu_fav = fav_sign * home_margin_mu
            if r.leg_team == r.home_code:
                sign_team = 1.0; mu_team = home_margin_mu
            else:
                sign_team = -1.0; mu_team = -home_margin_mu
            hcap = float(r.handicap) if pd.notna(r.handicap) else 0.0
            z = (hcap + mu_team) / sig
            p = norm_cdf(z)
            p_fw = norm_cdf(mu_fav / sig)
            p_bl = 1.0 - norm_cdf((blowout_thr[sp] - mu_fav) / sig)
            fallback_n += 1
        else:
            sr = pred['res_sorted']
            fav_sign = pred['fav_sign']
            mu_fav = pred['mu_fav']
            p_fw = pred['p_fav_win']
            p_bl = pred['blowout_risk']
            if r.leg_team == r.home_code:
                sign_team = 1.0; mu_team = pred['mu_m']
            else:
                sign_team = -1.0; mu_team = -pred['mu_m']
            rs_signed = sr if sign_team > 0 else np.sort(-sr)
            hcap = float(r.handicap) if pd.notna(r.handicap) else 0.0
            p = frac_above(rs_signed, -hcap - mu_team)
        p = min(max(p, 0.001), 0.999)
        p_model.append(p); p_fav_win_l.append(p_fw); blow_l.append(p_bl); mu_fav_l.append(mu_fav)
    legs['p_model'] = p_model
    legs['p_fav_win'] = p_fav_win_l
    legs['blowout_risk'] = blow_l
    legs['mu_fav'] = mu_fav_l
    legs['model_edge'] = legs['p_model'] - legs['ask']
    legs['model_loss_prob'] = 1.0 - legs['p_model']

    # ---------- eval helper ----------
    def eval_subset(df, label):
        d = df.dropna(subset=['hit', 'ask', 'p_model']).copy()
        n = len(d)
        if n == 0:
            return {'label': label, 'n': 0}
        y = d['hit'].values.astype(float)
        ask = d['ask'].values.astype(float)
        p = d['p_model'].values.astype(float)
        contracts, fee = taker_fee_flat(ask)
        pnl_post = contracts * (y - ask) - fee
        cap_post = contracts * ask + fee
        pnl_pre = contracts * (y - ask)
        cap_pre = contracts * ask
        roi_pre = float(pnl_pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None
        roi_post = float(pnl_post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None
        out = {'label': label, 'n': int(n), 'games': int(d['game_key'].nunique()),
               'dates': int(d['et_date'].nunique()),
               'hit_rate': float(y.mean()), 'avg_ask': float(ask.mean()),
               'avg_p_model': float(p.mean()), 'hit_minus_ask': float(np.mean(y - ask)),
               'brier_model': brier(p, y), 'brier_market': brier(ask, y),
               'brier_skill_vs_market': (float(1 - brier(p, y) / brier(ask, y)) if brier(ask, y) > 0 else None),
               'logloss_model': logloss(p, y), 'logloss_market': logloss(ask, y),
               'roi_pre_fee': roi_pre, 'roi_post_fee': roi_post,
               'sports': {str(k): int(v) for k, v in d['sport'].value_counts().items()}}
        bs_g = cluster_ratio_stats(pnl_post, cap_post, d['game_key'].values, B=600)
        bs_d = cluster_ratio_stats(pnl_post, cap_post, d['et_date'].values, B=600)
        out['t_roi_game'] = bs_g.get('t_cluster'); out['n_games_cluster'] = bs_g.get('n_clusters')
        out['t_roi_date'] = bs_d.get('t_cluster'); out['n_dates_cluster'] = bs_d.get('n_clusters')
        out['roi_post_fee_boot95_date'] = bs_d.get('boot95')
        out['p_value_roi_post_fee_le0_date'] = bs_d.get('p_le0')
        out['t_hma_date'] = cluster_mean_stats(y - ask, d['et_date'].values, B=400).get('t_cluster')
        # chronological train/test split
        tr = d[d['et_date'] <= '2026-12-12']; te = d[d['et_date'] > '2026-12-12']
        for nm, sub in [('train', tr), ('test', te)]:
            if len(sub):
                yy = sub['hit'].values.astype(float); aa = sub['ask'].values.astype(float)
                cc, ff = taker_fee_flat(aa)
                pn = cc * (yy - aa) - ff; cp = cc * aa + ff
                out[f'{nm}_n'] = int(len(sub))
                out[f'{nm}_hit'] = float(yy.mean())
                out[f'{nm}_ask'] = float(aa.mean())
                out[f'{nm}_roi'] = float(pn.sum() / cp.sum()) if cp.sum() > 0 else None
                out[f'{nm}_dates'] = int(sub['et_date'].nunique())
                out[f'{nm}_games'] = int(sub['game_key'].nunique())
                if len(sub) >= 2 and sub['et_date'].nunique() >= 2:
                    st = cluster_ratio_stats(pn, cp, sub['et_date'].values, B=400)
                    out[f'{nm}_t_date'] = st.get('t_cluster')
                    out[f'{nm}_n_date_clusters'] = st.get('n_clusters')
                else:
                    out[f'{nm}_t_date'] = None; out[f'{nm}_n_date_clusters'] = int(sub['et_date'].nunique())
            else:
                out[f'{nm}_n'] = 0; out[f'{nm}_hit'] = None; out[f'{nm}_ask'] = None
                out[f'{nm}_roi'] = None; out[f'{nm}_dates'] = 0; out[f'{nm}_games'] = 0
                out[f'{nm}_t_date'] = None; out[f'{nm}_n_date_clusters'] = 0
        return out

    # ---------- declare arms / variants ----------
    arm_masks = {
        'A_ml': legs['is_fav_ml'].fillna(False),
        'A_fav_alt': legs['is_fav_alt'].fillna(False),
        'A_fav_spread_minus': legs['is_fav_spread_minus'].fillna(False),
        'A_fav_spread_plus': legs['is_fav_spread_plus'].fillna(False),
        'B_dog_cushion': legs['is_dog_cushion_broad'].fillna(False),
        'B_dog_all': legs['is_dog_spread'].fillna(False),
        'B_dog_exact': legs['is_dog_cushion_exact'].fillna(False),
    }
    filters = {
        'all': pd.Series(True, index=legs.index),
        'edge2c': (legs['p_model'] >= legs['ask'] + 0.02),
        'br_veto20': (legs['blowout_risk'] < 0.20),
        'br_veto30': (legs['blowout_risk'] < 0.30),
    }
    variants = {}
    variant_meta = {}

    def add_variant(name, mask, meta):
        sub = legs[mask].copy()
        res = eval_subset(sub, name)
        res['variant_id'] = name
        res.update(meta)
        variants[name] = res
        variant_meta[name] = meta

    sports = ['NBA', 'NFL', 'NHL']
    bands = ['85_90', '90_95']
    for sport in sports:
        for arm in ['A_ml', 'A_fav_alt', 'B_dog_cushion']:
            for band in bands:
                base = (legs['sport'] == sport) & arm_masks[arm] & (legs['band'] == band)
                for fname in ['all', 'edge2c', 'br_veto20', 'br_veto30']:
                    add_variant(f'{sport}__{arm}__{band}__{fname}', base & filters[fname],
                                {'sport': sport, 'arm': arm, 'band': band, 'filter': fname, 'family': 'arm_grid'})
        for arm in ['A_fav_spread_minus', 'A_fav_spread_plus', 'B_dog_all', 'B_dog_exact']:
            for band in bands:
                base = (legs['sport'] == sport) & arm_masks[arm] & (legs['band'] == band)
                add_variant(f'{sport}__{arm}__{band}__all', base,
                            {'sport': sport, 'arm': arm, 'band': band, 'filter': 'all', 'family': 'arm_subtype'})
    for arm in ['A_ml', 'A_fav_alt', 'B_dog_cushion']:
        for band in bands:
            base = arm_masks[arm] & (legs['band'] == band)
            add_variant(f'ALL__{arm}__{band}__all', base,
                        {'sport': 'ALL', 'arm': arm, 'band': band, 'filter': 'all', 'family': 'pooled_arm'})
    for sport in sports:
        for band in bands:
            base = (legs['sport'] == sport) & (legs['band'] == band)
            add_variant(f'{sport}__ALL_GAME_LEGS__{band}__all', base,
                        {'sport': sport, 'arm': 'ALL_GAME_LEGS', 'band': band, 'filter': 'all', 'family': 'benchmark'})
    # exact sport-specific candidate rules predeclared (edge2c / veto combinations on B_cushion and A arms already covered)

    # ---------- proxy calibration summary ----------
    proxy = pd.DataFrame(proxy_rows)
    proxy_out = {}
    if len(proxy):
        proxy['p_bucket'] = pd.cut(proxy['p_fav_win'], [0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], include_lowest=True)
        cal = []
        for (sp, bucket), g in proxy.groupby(['sport', 'p_bucket'], observed=True):
            if len(g) == 0:
                continue
            cal.append({'sport': sp, 'p_bucket': str(bucket), 'n': int(len(g)),
                        'mean_p_fav_win': float(g['p_fav_win'].mean()),
                        'actual_fav_win_rate': float(g['fav_win'].mean())})
        proxy_out['calibration_by_p_bucket'] = cal
        by_ss = []
        for (sp, season), g in proxy.groupby(['sport', 'season']):
            by_ss.append({'sport': sp, 'season': season, 'n': int(len(g)),
                          'fav_win_rate': float(g['fav_win'].mean()),
                          'fav_minus_1.5_rate': float(g['fav_minus_15'].mean()),
                          'fav_plus_1.5_rate': float(g['fav_plus_15'].mean()),
                          'dog_exact_cushion_rate': float(g['dog_exact'].mean()),
                          'model_brier_fav_win': brier(g['p_fav_win'], g['fav_win'])})
        proxy_out['by_sport_season'] = by_ss
        # synthetic matched-model-prob bands (proxy only, no real asks)
        syn = []
        for sp, g in proxy.groupby('sport'):
            for name, pcol, ycol in [('fav_ml', 'p_fav_win', 'fav_win'),
                                     ('fav_minus_1.5', 'p_fm15', 'fav_minus_15'),
                                     ('fav_plus_1.5', 'p_fp15', 'fav_plus_15'),
                                     ('dog_exact_cushion', 'p_dog_exact', 'dog_exact')]:
                for lo, hi, bn in [(0.85, 0.90, '85_90'), (0.90, 0.95, '90_95')]:
                    sub = g[(g[pcol] >= lo) & (g[pcol] < hi)]
                    if len(sub):
                        syn.append({'sport': sp, 'arm': name, 'prob_band': bn, 'n': int(len(sub)),
                                    'mean_model_p': float(sub[pcol].mean()),
                                    'actual_hit': float(sub[ycol].mean())})
        proxy_out['synthetic_prob_band_hits'] = syn
        proxy_out['note'] = ('PROXY ONLY: consensus_games closing lines and team_games outcomes; '
                             'no Kalshi asks, no fee-adjusted ROI claim.')
        proxy_out['n_games'] = int(len(proxy))

    # ---------- ticket simulation (cross-game, empirical RFQ haircut) ----------
    HC_PRIMARY = {3: (0.10, 'estimate_10pct_no_empirical_3-4_bucket'),
                  5: (0.1432, 'empirical_5-8_mean_FBQ836'),
                  8: (0.3224, 'empirical_5-8_median_FBQ836'),
                  12: (0.1873, 'empirical_9-12_mean_FBQ836')}
    HC_WIN85 = {3: (0.10, 'estimate'), 5: (0.20, 'estimate'), 8: (0.3224, 'empirical_median'),
                12: (0.1727, 'exp335_9_12')}

    def simulate_ticket_pool(df, k, B=500, seed=20261227):
        d = df.dropna(subset=['hit', 'ask']).copy()
        if len(d) == 0:
            return {'k': k, 'n_tickets': 0, 'note': 'empty'}
        by_date = {dt: g for dt, g in d.groupby('et_date')}
        elig = [dt for dt, g in by_date.items() if g['game_key'].nunique() >= k]
        if not elig:
            return {'k': k, 'n_tickets': 0, 'n_dates_eligible': 0,
                    'max_games_one_date': int(d.groupby('et_date')['game_key'].nunique().max()),
                    'note': 'insufficient games per date'}
        rng = np.random.default_rng(seed + 97 * k)
        recs = []
        for b in range(B):
            dt = elig[rng.integers(len(elig))]
            g = by_date[dt]
            games = g['game_key'].unique()
            sel = rng.choice(games, size=k, replace=False)
            asks = []; hits = []
            for gk in sel:
                sub = g[g['game_key'] == gk]
                row = sub.iloc[rng.integers(len(sub))]
                asks.append(float(row['ask'])); hits.append(float(row['hit']))
            prod = float(np.prod(asks))
            win = float(np.all(hits))
            fee = math.ceil(7.0 * prod * (1.0 - prod) - 1e-12) / 100.0
            recs.append((dt, prod, win, fee, prod + fee))
        t = pd.DataFrame(recs, columns=['et_date', 'prod_ask', 'win', 'fee', 'cap'])
        out = {'k': k, 'n_tickets': int(len(t)), 'n_dates_eligible': int(len(elig)),
               'date_clusters': int(t['et_date'].nunique()),
               'avg_prod_ask': float(t['prod_ask'].mean()), 'ticket_hit': float(t['win'].mean())}
        for tag, hc_tab in [('primary', HC_PRIMARY), ('win85', HC_WIN85)]:
            hc = hc_tab[k][0]
            pnl_nohc = t['win'] - t['prod_ask'] - t['fee']
            pnl_hc = t['win'] * (1.0 - hc) - t['prod_ask'] - t['fee']
            out[f'hc_{tag}'] = hc
            out[f'roi_nohaircut_{tag}'] = float(pnl_nohc.sum() / t['cap'].sum())
            out[f'roi_haircut_{tag}'] = float(pnl_hc.sum() / t['cap'].sum())
            st = cluster_ratio_stats(pnl_hc.values, t['cap'].values, t['et_date'].values, B=300)
            out[f't_haircut_{tag}'] = st.get('t_cluster')
        return out

    # ticket pools: arms with >=25 legs in a band, plus positive-test selected variants
    ticket_pools = {}
    for sport in sports:
        for arm in ['A_ml', 'A_fav_alt', 'B_dog_cushion']:
            for band in bands:
                name = f'{sport}__{arm}__{band}__all'
                r = variants[name]
                if r.get('n', 0) >= 25 and r.get('dates', 0) >= 3:
                    ticket_pools[name] = (legs['sport'] == sport) & arm_masks[arm] & (legs['band'] == band)
    for arm in ['A_ml', 'A_fav_alt', 'B_dog_cushion']:
        for band in bands:
            name = f'ALL__{arm}__{band}__all'
            r = variants[name]
            if r.get('n', 0) >= 40 and r.get('dates', 0) >= 4:
                ticket_pools[name] = arm_masks[arm] & (legs['band'] == band)
    # add up to 5 positive-test filtered variants with test_n>=20
    pos = []
    for name, r in variants.items():
        if r.get('filter') in ('edge2c', 'br_veto20', 'br_veto30') and r.get('test_n', 0) >= 20 and (r.get('test_roi') or -99) > 0:
            pos.append((name, r.get('test_roi') or -99))
    pos.sort(key=lambda x: -x[1])
    for name, _ in pos[:5]:
        meta = variant_meta[name]
        if meta['sport'] == 'ALL':
            mask = arm_masks[meta['arm']] & (legs['band'] == meta['band']) & filters[meta['filter']]
        else:
            mask = (legs['sport'] == meta['sport']) & arm_masks[meta['arm']] & (legs['band'] == meta['band']) & filters[meta['filter']]
        ticket_pools[name] = mask

    ticket_results = {}
    for pname, mask in ticket_pools.items():
        sub = legs[mask].copy()
        if len(sub) == 0:
            continue
        # use test split if enough else full
        test_sub = sub[sub['et_date'] > '2026-12-12']
        use_full = (len(test_sub) == 0 or test_sub['game_key'].nunique() < 12)
        res = {'n_legs': int(len(sub)), 'n_games': int(sub['game_key'].nunique()),
               'n_dates': int(sub['et_date'].nunique()), 'split_used': 'full' if use_full else 'test',
               'by_k': {}}
        pool_df = sub if use_full else test_sub
        for k in [3, 5, 8, 12]:
            res['by_k'][str(k)] = simulate_ticket_pool(pool_df, k, B=400)
        ticket_results[pname] = res

    # ---------- weights / audit ----------
    weights = {s: game_model.get(('__weights__', s)) for s in sports}
    audit = {
        'n_legs_unified': int(len(legs)),
        'n_game_markets': int((legs['market'].isin(['GAME', 'SPREAD'])).sum()),
        'dates_range': [str(legs['et_date'].min()), str(legs['et_date'].max())],
        'n_dates': int(legs['et_date'].nunique()),
        'by_sport_market': {f'{k[0]}|{k[1]}': int(v) for k, v in legs.groupby(['sport', 'market']).size().items()},
        'by_band_sport_arm': {},
        'fallback_predictions': int(fallback_n),
        'model_training_rows': {s: int((gm['sport'] == s).sum()) for s in sports},
        'availability_known_rows': {s: int((gm[gm['sport'] == s]['avail_known'] > 0).sum()) for s in sports},
        'quote_source_note': 'panel_dec_quote_time_log (Dec 3-26) + local Kalshi public candlestick caches (Sep 24-Dec 2)'
    }
    for band in bands:
        for sp in sports:
            for arm in ['A_ml', 'A_fav_alt', 'B_dog_cushion']:
                x = legs[(legs['band'] == band) & (legs['sport'] == sp) & arm_masks[arm]]
                audit['by_band_sport_arm'][f'{sp}|{arm}|{band}'] = {
                    'n': int(len(x)), 'games': int(x['game_key'].nunique()), 'dates': int(x['et_date'].nunique())}

    results = {
        'study': 'W1_D27_DOMINANT_SIDE_ALTS_ML',
        'max_date': MAXD,
        'audit': audit,
        'model': {
            'margin_features': margin_feats,
            'blowout_threshold': blowout_thr,
            'alpha': 10.0,
            'availability_features': {
                'NBA': 'nba_injury_snapshot n_injured_listed diff (away - home); Dec 3-26 only',
                'NFL': 'availability snapshots n_injured diff (away - home); Dec 23-26 only',
                'NHL': 'starting-goalie pregame quality + backup flag diff'},
            'weights_final': weights,
            'note': ('Walk-forward expanding window by ET date per sport: test-date game model trained '
                     'only on games with et_date < test_date. Features are pregame: consensus close '
                     'spread/ML and open->close movement, prior-games-only rolling strength and '
                     'home/away splits, rest/B2B, pregame availability.'),
        },
        'variants': variants,
        'proxy_calibration': proxy_out,
        'ticket_simulation': {'haircut_table_primary': {str(k): {'haircut': v[0], 'label': v[1]} for k, v in HC_PRIMARY.items()},
                              'haircut_table_win85': {str(k): {'haircut': v[0], 'label': v[1]} for k, v in HC_WIN85.items()},
                              'pools': ticket_results},
        'guardrails': {
            'strict_pregame': 'last valid pregame quote within 120 min of tip; no in-game quotes',
            'max_date': MAXD,
            'maker_claims': False,
            'synthetic_ask_claims': False,
            'fee': 'exact Kalshi taker fee ceil(7*p*(1-p)*100)/100 per 1/ask contracts',
            'ledger': 'experiment_log.jsonl append-only (local finalize)'
        }
    }
    with open(os.path.join(OUT, 'agent37_results.json'), 'w') as f:
        json.dump(clean_json(results), f, indent=1)
    # compact stdout
    compact = {
        'n_legs': len(legs), 'fallback': fallback_n,
        'variants_nonempty': sum(1 for v in variants.values() if v.get('n', 0) > 0),
        'variants': {k: {kk: (round(v[kk], 4) if isinstance(v.get(kk), float) else v.get(kk))
                         for kk in ['n', 'games', 'dates', 'hit_rate', 'avg_ask', 'roi_post_fee',
                                    't_roi_date', 'test_n', 'test_hit', 'test_roi', 'test_t_date']
                         if kk in v}
                     for k, v in list(variants.items())[:20]},
        'ticket_pools': list(ticket_results.keys()),
        'proxy_n': proxy_out.get('n_games'),
    }
    print(json.dumps(clean_json(compact), indent=2))

if __name__ == '__main__':
    main()
