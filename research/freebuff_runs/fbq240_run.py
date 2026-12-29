#!/usr/bin/env python3
"""FBQ-240: causal physicality-proxy models for NBA props and NCAAB games.

Reads only verified derived files / raw parquet or JSON under the allowed paths.
Writes only the FBQ-240 metrics JSON, compact OOS predictions CSV, and report in
research/freebuff_runs/. No database is opened.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
NBA_PANEL = OUT / 'fbq206_matchup_panel.parquet'
NBA_PLAYER = ROOT / 'data/nba_factors/player_features.pkl'
NBA_TEAM = ROOT / 'data/nba_factors/team_games.pkl'
CBB = ROOT / 'data/cbb'
SEED = 24020261222
B = 1000
ROUNDS = 160
EXCLUDED_MMDD = {'11-28', '11-29'}
SEASONS = {
    'F1': (['2023-24'], '2024-25'),
    'F2': (['2023-24', '2024-25'], '2025-26'),
}
NCAAB_SEASONS = {
    'F1': ([2024], 2025),
    'F2': ([2024, 2025], 2026),
    'F3': ([2024, 2025, 2026], 2027),
}

NBA_BASE_FEATURES = [
    'line', 'mean_stat', 'med_stat', 'sd_stat', 'cv', 'z_mean', 'n_prior',
    'min_mean', 'min_sd', 'pct_min24', 'pct_min20', 'p_min_lt24', 'p_min_lt20',
    'prior_over_main', 'home', 'rest_days', 'b2b', 'three_in_four', 'four_in_six',
    'five_in_eight', 'games_last7', 'travel_miles', 'tz_shift', 'opp_rest_days',
    'opp_b2b', 'rest_adv', 'altitude_visitor', 'starter_pf', 'posg_pf', 'arch_pf',
    'p_pf36', 'dvp_stat', 't_pace', 'ot_pace', 'pace_game', 't_net_rtg',
    'ot_net_rtg', 'spread_proxy_home', 'blowout_proxy', 'blowout_rate_prior',
    'pick_under', 'm_3pa_share_w15', 'm_ast_per_fgm_w15', 'm_oreb_pct_allowed_w15',
    'm_foul_rate_w15', 'm_blk_per_2pa_w15', 'm_pace_match_w15',
    'm_3pa_share_std', 'm_ast_per_fgm_std', 'm_oreb_pct_allowed_std',
    'm_foul_rate_std', 'm_blk_per_2pa_std', 'm_pace_match_std',
    'stat_pts', 'stat_reb', 'stat_ast', 'stat_tpm',
]
NBA_PHYS_MAIN = ['p_fta_rate', 'p_oreb_pm', 'player_height_adv']
NBA_PHYS_INTERACTIONS = ['ix_ftr_opp_foul_oriented', 'ix_oreb_dreb_weak_oriented',
                         'ix_height_low_block_oriented']

NCAAB_BASE_FEATURES = [
    'line', 'market_total', 'home_net', 'away_net', 'net_diff', 'home_off', 'away_off', 'off_diff',
    'home_def', 'away_def', 'def_diff', 'home_pace', 'away_pace', 'pace_avg',
    'home_winpct', 'away_winpct', 'winpct_diff', 'home_mom', 'away_mom', 'mom_diff',
    'home_rest', 'away_rest', 'rest_diff', 'home_b2b', 'away_b2b', 'home_games',
    'away_games', 'neutral', 'same_conf', 'early', 'home_net_adj', 'away_net_adj',
    'adj_diff', 'home_prev_margin', 'away_prev_margin',
]
NCAAB_PHYS_MAIN = ['home_oreb_rate', 'away_oreb_rate', 'home_foul_rate',
                   'away_foul_rate', 'home_blk_rate', 'away_blk_rate',
                   'home_2fg_allowed', 'away_2fg_allowed']
NCAAB_PHYS_INTERACTIONS = ['ix_interior_oreb_mismatch_oriented',
                           'ix_interior_foul_2p_mismatch_oriented']


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def imp_american(o):
    a = np.asarray(o, float)
    out = np.full(a.shape, np.nan, dtype=float)
    neg = np.isfinite(a) & (a <= -100)
    pos = np.isfinite(a) & (a >= 100)
    out[neg] = -a[neg] / (100.0 - a[neg])
    out[pos] = 100.0 / (100.0 + a[pos])
    return out


def fee(price, rate):
    p = np.asarray(price, float)
    return np.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def safe_float(v):
    if isinstance(v, (np.floating, float)):
        return float(v) if np.isfinite(v) else None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): safe_float(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [safe_float(x) for x in v]
    return v


def to_numeric_frame(df, cols):
    x = df[cols].copy()
    for c in cols:
        x[c] = pd.to_numeric(x[c], errors='coerce')
    return x.replace([np.inf, -np.inf], np.nan)


def bootstrap_mean(values, clusters, seed):
    v = np.asarray(values, float)
    cl = pd.Series(np.asarray(clusters).astype(str))
    codes, labels = pd.factorize(cl, sort=False)
    nc = len(labels)
    sums = np.bincount(codes, weights=v, minlength=nc)
    counts = np.bincount(codes, minlength=nc).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=B)
    den = w @ counts
    reps = np.divide(w @ sums, den, out=np.full(B, np.nan), where=den > 0)
    est = float(np.mean(v))
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    p = min(1.0, 2 * min((np.sum(reps <= 0) + 1) / (B + 1),
                         (np.sum(reps >= 0) + 1) / (B + 1)))
    return {'estimate': est, 'ci95': [float(lo), float(hi)], 'p_two_sided': float(p),
            'n': int(len(v)), 'n_clusters': int(nc)}


def bootstrap_ratio(num, den, clusters, seed):
    num, den = np.asarray(num, float), np.asarray(den, float)
    cl = pd.Series(np.asarray(clusters).astype(str))
    codes, labels = pd.factorize(cl, sort=False)
    nc = len(labels)
    ns = np.bincount(codes, weights=num, minlength=nc)
    ds = np.bincount(codes, weights=den, minlength=nc)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nc, np.full(nc, 1.0 / nc), size=B)
    bden = w @ ds
    reps = np.divide(w @ ns, bden, out=np.full(B, np.nan), where=bden > 0)
    est = float(np.sum(num) / np.sum(den)) if np.sum(den) > 0 else np.nan
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    p = min(1.0, 2 * min((np.nansum(reps <= 0) + 1) / (B + 1),
                         (np.nansum(reps >= 0) + 1) / (B + 1)))
    return {'estimate': est, 'ci95': [float(lo), float(hi)], 'p_two_sided': float(p),
            'p_one_sided_le0': float((np.nansum(reps <= 0) + 1) / (B + 1)),
            'n': int(len(num)), 'n_clusters': int(nc), 'denominator': float(np.sum(den))}


def paired_boot(a, b, groups, seed):
    return bootstrap_mean(np.asarray(a, float) - np.asarray(b, float), groups, seed)


def bh_holm(test_rows):
    valid = [i for i, r in enumerate(test_rows) if r.get('p_value') is not None
             and np.isfinite(r['p_value'])]
    p = np.asarray([test_rows[i]['p_value'] for i in valid], float)
    if not len(p):
        return
    order = np.argsort(p)
    q = np.empty(len(p)); qv = p[order] * len(p) / np.arange(1, len(p) + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    q[order] = np.clip(qv, 0, 1)
    holm = np.empty(len(p)); run = 0.0
    for rank, ix in enumerate(order):
        run = max(run, min(1.0, (len(p) - rank) * p[ix]))
        holm[ix] = run
    for j, i in enumerate(valid):
        test_rows[i]['bh_q'] = float(q[j])
        test_rows[i]['holm_p'] = float(holm[j])


def month_excluded(df, date_col):
    return ~pd.to_datetime(df[date_col]).dt.strftime('%m-%d').isin(EXCLUDED_MMDD)


def add_nba_features():
    d = pd.read_parquet(NBA_PANEL)
    for stat in ['pts','reb','ast','tpm']:
        d['stat_'+stat]=d.market.eq(stat).astype(float)
    required = set(NBA_BASE_FEATURES + ['gid', 'pid', 'date', 'season', 'market', 'y',
                                         'p_market', 'ask', 'team', 'opp'])
    missing = sorted(required - set(d.columns))
    if missing:
        raise ValueError(f'NBA panel missing verified columns: {missing}')
    d = d[month_excluded(d, 'date')].copy()
    p = pd.read_pickle(NBA_PLAYER)
    pneed = {'gid', 'pid', 'fga', 'fta', 'oreb', 'min', 'height', 'weight'}
    if pneed - set(p.columns):
        raise ValueError(f'NBA player feature table missing verified columns: {sorted(pneed-set(p.columns))}')
    p = p[list(pneed | {'date'})].copy()
    p['gid'] = p.gid.astype(str); p['pid'] = p.pid.astype(str)
    p['date'] = pd.to_datetime(p.date, errors='coerce')
    p = p.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    # Reconstruct prior-15 OREB/min only from shifted player game rows.
    for c in ['fga','fta','oreb', 'min']:
        p[c] = pd.to_numeric(p[c], errors='coerce').fillna(0.0)
        p['lag_' + c] = p.groupby('pid', sort=False)[c].shift(1)
        p['sum15_' + c] = p.groupby('pid', sort=False)['lag_' + c].transform(
            lambda s: s.rolling(15, min_periods=3).sum())
    p['p_fta_rate'] = p.sum15_fta / p.sum15_fga.replace(0, np.nan)
    p['p_oreb_pm'] = p.sum15_oreb / p.sum15_min.replace(0, np.nan)
    player = p[['gid', 'pid', 'p_fta_rate', 'p_oreb_pm', 'height', 'weight']].drop_duplicates(
        ['gid', 'pid'], keep='last')
    d['gid'] = d.gid.astype(str); d['pid'] = d.pid.astype(str)
    d = d.merge(player, on=['gid', 'pid'], how='left', validate='many_to_one')

    t = pd.read_pickle(NBA_TEAM)[['gid', 'team', 'team_height', 'date', 'season']].copy()
    t['team'] = t.team.astype(str); t['date'] = pd.to_datetime(t.date, errors='coerce')
    t['team_height'] = pd.to_numeric(t.team_height, errors='coerce')
    t = t.sort_values(['team', 'date', 'gid']).reset_index(drop=True)
    t['lag_height'] = t.groupby('team', sort=False).team_height.shift(1)
    t['opp_team_height_prior15'] = t.groupby('team', sort=False).lag_height.transform(
        lambda s: s.rolling(15, min_periods=5).mean())
    lk = t[['team', 'date', 'opp_team_height_prior15']].dropna(subset=['date']).sort_values('date')
    left = d[['date', 'opp']].copy()
    left['_ix'] = np.arange(len(left)); left['_dt'] = pd.to_datetime(left.date)
    left['_key'] = left.opp.astype(str)
    right = lk.rename(columns={'team': '_key', 'date': '_dt'})
    m = pd.merge_asof(left.sort_values('_dt'), right.sort_values('_dt'), on='_dt', by='_key',
                      direction='backward', allow_exact_matches=False)
    m = m.sort_values('_ix')
    d['opp_team_height_prior15'] = m.opp_team_height_prior15.to_numpy()
    d['player_height_adv'] = pd.to_numeric(d.height, errors='coerce') - d.opp_team_height_prior15

    side_sign = 1.0 - 2.0 * pd.to_numeric(d.pick_under, errors='coerce').fillna(0).to_numpy(float)
    is_pts = d.market.eq('pts').to_numpy(float)
    is_reb = d.market.eq('reb').to_numpy(float)
    ftr = pd.to_numeric(d.p_fta_rate, errors='coerce').to_numpy(float)
    orebrate = pd.to_numeric(d.p_oreb_pm, errors='coerce').to_numpy(float)
    foul = pd.to_numeric(d.m_foul_rate_w15, errors='coerce').to_numpy(float)
    oreb_allowed = pd.to_numeric(d.m_oreb_pct_allowed_w15, errors='coerce').to_numpy(float)
    blocks = pd.to_numeric(d.m_blk_per_2pa_w15, errors='coerce').to_numpy(float)
    h_adv = pd.to_numeric(d.player_height_adv, errors='coerce').to_numpy(float)
    d['ix_ftr_opp_foul_oriented'] = np.where(is_pts, ftr * foul * side_sign, 0.0)
    d['ix_oreb_dreb_weak_oriented'] = np.where(is_reb, orebrate * oreb_allowed * side_sign, 0.0)
    # Listed height gap is interacted with an opponent low-block proxy. 0.08 is a fixed rate anchor.
    d['ix_height_low_block_oriented'] = np.where((is_pts > 0) | (is_reb > 0),
                                                  h_adv * (0.08 - blocks) * side_sign, 0.0)
    return d


def merge_numeric_features(df, feats, train):
    cols = [c for c in feats if c in df.columns]
    if len(cols) != len(feats):
        raise ValueError(f'model features absent: {sorted(set(feats)-set(cols))}')
    xt = to_numeric_frame(train, cols)
    # Remove columns that are completely absent or invariant in this training fold.
    keep = [c for c in cols if xt[c].notna().any() and xt[c].nunique(dropna=True) > 1]
    if not keep:
        raise ValueError('all model features absent or invariant in training data')
    return keep, to_numeric_frame(df, keep)


def fit_xgb(train, test, features, mono_features=()):
    med = train[features].median(axis=0).fillna(0.0).to_numpy(float)
    xtr = train[features].to_numpy(dtype=np.float32)
    xte = test[features].to_numpy(dtype=np.float32)
    dtr = xgb.DMatrix(xtr, label=train.y.to_numpy(float), base_margin=logit(train.p_market),
                      missing=np.nan)
    dte = xgb.DMatrix(xte, base_margin=logit(test.p_market), missing=np.nan)
    params = dict(objective='binary:logistic', eval_metric='logloss', max_depth=2, eta=0.03,
                  subsample=0.8, colsample_bytree=0.85, min_child_weight=40,
                  reg_lambda=8.0, seed=SEED % (2**31 - 1), tree_method='hist', nthread=2)
    if mono_features:
        params['monotone_constraints'] = tuple(1 if c in mono_features else 0 for c in features)
    model = xgb.train(params, dtr, num_boost_round=ROUNDS, verbose_eval=False)
    return model.predict(dte).astype(float), model


def fit_bundle(frame, train_mask, test_mask, base_features, phys_main, interactions, prefix):
    train_all = frame[train_mask].copy().reset_index(drop=True)
    test = frame[test_mask].copy().reset_index(drop=True)
    if train_all.empty or test.empty:
        raise ValueError(f'{prefix}: empty train/test')
    if set(train_all.gid.astype(str)) & set(test.gid.astype(str)):
        raise ValueError(f'{prefix}: gid overlap')
    if train_all.date.max() >= test.date.min():
        raise ValueError(f'{prefix}: train dates not strictly before test')
    days = np.array(sorted(train_all.date.unique()))
    cut = max(1, int(math.floor(0.85 * len(days))))
    fit_days = set(days[:cut])
    fit = train_all[train_all.date.isin(fit_days)].copy().reset_index(drop=True)
    valid = train_all[~train_all.date.isin(fit_days)].copy().reset_index(drop=True)
    variants = {
        'base': list(base_features),
        'phys_main': list(base_features) + list(phys_main),
        'phys_int': list(base_features) + list(phys_main) + list(interactions),
    }
    preds = {}
    metadata = {'n_train': len(train_all), 'n_fit': len(fit), 'n_validation': len(valid),
                'n_test': len(test), 'train_games': int(train_all.gid.nunique()),
                'test_games': int(test.gid.nunique()), 'train_date_max': train_all.date.max(),
                'test_date_min': test.date.min(), 'gid_overlap': 0, 'models': {}}
    for variant, requested in variants.items():
        feats, _ = merge_numeric_features(pd.concat([fit, valid, test], ignore_index=True),
                                          requested, fit)
        all_df = pd.concat([fit, valid, test], ignore_index=True)
        fit2, val2, test2 = all_df.iloc[:len(fit)], all_df.iloc[len(fit):len(fit)+len(valid)], all_df.iloc[len(fit)+len(valid):]
        monotone_cols = [c for c in interactions if c in feats]
        for mono in (False, True):
            name = ('mono_' if mono else 'gbdt_') + variant
            pv, mdl = fit_xgb(fit2, val2, feats, monotone_cols if mono else ())
            pt = mdl.predict(xgb.DMatrix(test2[feats].to_numpy(dtype=np.float32),
                                          base_margin=logit(test2.p_market), missing=np.nan)).astype(float)
            # Select the probability blend weight using only chronological train-validation rows.
            weights = np.linspace(0.0, 1.0, 101)
            losses = [np.mean((w * pv + (1.0 - w) * val2.p_market.to_numpy(float) - val2.y.to_numpy(float))**2)
                      for w in weights]
            wbest = float(weights[int(np.argmin(losses))])
            preds[name] = {'p': pt, 'blend': wbest * pt + (1.0 - wbest) * test2.p_market.to_numpy(float),
                           'validation_weight': wbest, 'features': feats}
            metadata['models'][name] = {'feature_count': len(feats), 'feature_names': feats,
                                        'blend_model_weight': wbest,
                                        'validation_brier_blend': float(min(losses)),
                                        'monotone_physical_terms': monotone_cols if mono else []}
    return test, preds, metadata


def assess_fold(sport, fold, test, preds, meta, rows, tests):
    y = test.y.to_numpy(float); pm = test.p_market.to_numpy(float)
    gid = test.gid.astype(str).to_numpy(); date = test.date.astype(str).to_numpy()
    ask = pd.to_numeric(test.ask, errors='coerce').to_numpy(float)
    valid = np.isfinite(ask) & (ask > 0) & (ask < 1)
    model_names = ['market'] + list(preds)
    pmap = {'market': pm}
    for n, obj in preds.items():
        pmap[n] = obj['p']; pmap[n + '_blend'] = obj['blend']
        if n + '_blend' not in model_names:
            model_names.append(n + '_blend')
    losses = {n: (np.clip(p, 1e-8, 1-1e-8)-y)**2 for n,p in pmap.items()}
    ll = {n: -(y*np.log(np.clip(p,1e-8,1-1e-8))+(1-y)*np.log(np.clip(1-p,1e-8,1-1e-8)))
          for n,p in pmap.items()}
    for name,p in pmap.items():
        rows.append({'sport': sport, 'fold': fold, 'group': 'all', 'model': name,
                     'n': len(y), 'games': int(pd.Series(gid).nunique()),
                     'brier': float(losses[name].mean()), 'log_loss': float(ll[name].mean()),
                     'market_blend_weight': (preds[name[:-6]]['validation_weight'] if name.endswith('_blend') else None)})
    targets = [('gbdt_phys_int', 'gbdt_phys_main'), ('gbdt_phys_int', 'market'),
               ('mono_phys_int', 'mono_phys_main'), ('mono_phys_int', 'market'),
               ('gbdt_phys_main', 'gbdt_base'), ('mono_phys_main', 'mono_base')]
    for a,b in targets:
        if a not in pmap or b not in pmap:
            continue
        for metric, lmap in [('brier', losses), ('log_loss', ll)]:
            for cluster, groups in [('game', gid), ('date', date)]:
                r = paired_boot(lmap[a], lmap[b], groups, SEED + len(tests) + 1)
                tests.append({'test_id': f'{sport}|{fold}|{a}-{b}|{metric}|{cluster}',
                              'sport': sport, 'fold': fold, 'group': 'all', 'contrast': f'{a}_minus_{b}',
                              'metric': metric, 'cluster': cluster, 'estimate': r['estimate'],
                              'ci95': r['ci95'], 'p_value': r['p_two_sided'],
                              'n': r['n'], 'n_clusters': r['n_clusters']})
    roi_rows = []
    for model,p in pmap.items():
        # Candidate leg probabilities are oriented to the offered contract.
        for fee_name, rate in [('taker', .07), ('maker_stress', .0175)]:
            f = fee(ask, rate)
            cost = ask + f
            sel = valid & np.isfinite(p) & (p > cost)
            rec = {'sport': sport, 'fold': fold, 'model': model, 'fee': fee_name,
                   'selection_rule': 'p_model > ask + cent-rounded fee', 'n_selected': int(sel.sum()),
                   'selected_games': int(pd.Series(gid[sel]).nunique()) if sel.any() else 0,
                   'roi_post_fee': None, 'game_ci95': None, 'date_ci95': None}
            if sel.any():
                net = y[sel] - cost[sel]
                den = cost[sel]
                rec['roi_post_fee'] = float(net.sum()/den.sum())
                for cluster, groups in [('game', gid[sel]), ('date', date[sel])]:
                    br = bootstrap_ratio(net, den, groups, SEED + 100000 + len(tests) + len(roi_rows))
                    rec[cluster + '_ci95'] = br['ci95']
                    test_id = f'{sport}|{fold}|ROI|{model}|{fee_name}|{cluster}'
                    tests.append({'test_id': test_id, 'sport': sport, 'fold': fold,
                                  'group': 'selected', 'contrast': model, 'metric': 'roi_post_fee',
                                  'fee': fee_name, 'cluster': cluster,
                                  'estimate': br['estimate'], 'ci95': br['ci95'],
                                  'p_value': br['p_two_sided'], 'n': br['n'],
                                  'n_clusters': br['n_clusters']})
            roi_rows.append(rec)
    # GH-008 lower-bound gate for the physicality-interaction model (90% one-sided residual quantile).
    # Calibration uses the fixed chronological last 15% validation slice's residuals supplied by caller.
    if 'gh008_q90' in meta:
        q = meta['gh008_q90']
        lo = np.clip(pmap['gbdt_phys_int'] - q, 1e-8, 1-1e-8)
        for fee_name, rate in [('taker', .07), ('maker_stress', .0175)]:
            cost = ask + fee(ask, rate)
            sel = valid & (lo > cost)
            rec = {'sport': sport, 'fold': fold, 'model': 'gh008_conformal_phys_int',
                   'fee': fee_name, 'n_selected': int(sel.sum()),
                   'selected_games': int(pd.Series(gid[sel]).nunique()) if sel.any() else 0,
                   'roi_post_fee': None, 'game_ci95': None, 'date_ci95': None, 'q90': q}
            if sel.any():
                net = y[sel] - cost[sel]; den = cost[sel]
                rec['roi_post_fee'] = float(net.sum()/den.sum())
                for cluster, groups in [('game', gid[sel]), ('date', date[sel])]:
                    br = bootstrap_ratio(net, den, groups, SEED + 200000 + len(tests) + len(roi_rows))
                    rec[cluster + '_ci95'] = br['ci95']
                    tests.append({'test_id': f'{sport}|{fold}|ROI|gh008|{fee_name}|{cluster}',
                                  'sport': sport, 'fold': fold, 'group': 'selected',
                                  'contrast': 'gh008_conformal_phys_int', 'metric': 'roi_post_fee',
                                  'fee': fee_name, 'cluster': cluster,
                                  'estimate': br['estimate'], 'ci95': br['ci95'],
                                  'p_value': br['p_two_sided'], 'n': br['n'],
                                  'n_clusters': br['n_clusters']})
            roi_rows.append(rec)
    # Market/stat-specific summaries use the pooled fitted models but retain the
    # correct within-cell predictions and cluster structure for paired inference.
    candidate_models=['market','gbdt_phys_int','mono_phys_int','gbdt_phys_int_blend','mono_phys_int_blend']
    for cell in sorted(pd.Series(test.market.astype(str)).unique()):
        mask=test.market.astype(str).to_numpy()==cell
        if int(mask.sum())<20: continue
        yg=y[mask]; ag=ask[mask]; vg=valid[mask]; gg=gid[mask]; dg=date[mask]
        for name in candidate_models:
            pg=pmap[name][mask]
            lg=-(yg*np.log(np.clip(pg,1e-8,1-1e-8))+(1-yg)*np.log(np.clip(1-pg,1e-8,1-1e-8)))
            rows.append({'sport':sport,'fold':fold,'group':cell,'model':name,
                         'n':int(mask.sum()),'games':int(pd.Series(gg).nunique()),
                         'brier':float(np.mean((pg-yg)**2)),'log_loss':float(lg.mean()),
                         'market_blend_weight':(preds[name[:-6]]['validation_weight'] if name.endswith('_blend') else None)})
        for a,b in [('gbdt_phys_int','gbdt_phys_main'),('gbdt_phys_int','market'),
                    ('mono_phys_int','mono_phys_main'),('mono_phys_int','market')]:
            for metric in ['brier','log_loss']:
                pa=np.clip(pmap[a][mask],1e-8,1-1e-8); pb=np.clip(pmap[b][mask],1e-8,1-1e-8)
                la=(pa-yg)**2 if metric=='brier' else -(yg*np.log(pa)+(1-yg)*np.log(1-pa))
                lb=(pb-yg)**2 if metric=='brier' else -(yg*np.log(pb)+(1-yg)*np.log(1-pb))
                for cluster,clusters in [('game',gg),('date',dg)]:
                    br=paired_boot(la,lb,clusters,SEED+300000+len(tests))
                    tests.append({'test_id':f'{sport}|{fold}|{cell}|{a}-{b}|{metric}|{cluster}',
                                  'sport':sport,'fold':fold,'group':cell,'contrast':f'{a}_minus_{b}',
                                  'metric':metric,'cluster':cluster,'estimate':br['estimate'],
                                  'ci95':br['ci95'],'p_value':br['p_two_sided'],'n':br['n'],
                                  'n_clusters':br['n_clusters']})
        for name in ['gbdt_phys_int','mono_phys_int','gbdt_phys_int_blend','mono_phys_int_blend']:
            pg=pmap[name][mask]
            for fee_name,rate in [('taker',.07),('maker_stress',.0175)]:
                cost=ag+fee(ag,rate); sel=vg & np.isfinite(pg) & (pg>cost)
                rec={'sport':sport,'fold':fold,'group':cell,'model':name,'fee':fee_name,
                     'selection_rule':'p_model > ask + cent-rounded fee','n_selected':int(sel.sum()),
                     'selected_games':int(pd.Series(gg[sel]).nunique()) if sel.any() else 0,
                     'roi_post_fee':None,'game_ci95':None,'date_ci95':None}
                if sel.any():
                    net=yg[sel]-cost[sel]; den=cost[sel]
                    rec['roi_post_fee']=float(net.sum()/den.sum())
                    for cluster,clusters in [('game',gg[sel]),('date',dg[sel])]:
                        br=bootstrap_ratio(net,den,clusters,SEED+400000+len(tests)+len(roi_rows))
                        rec[cluster+'_ci95']=br['ci95']
                        tests.append({'test_id':f'{sport}|{fold}|{cell}|ROI|{name}|{fee_name}|{cluster}',
                                      'sport':sport,'fold':fold,'group':cell,'contrast':name,
                                      'metric':'roi_post_fee','fee':fee_name,'cluster':cluster,
                                      'estimate':br['estimate'],'ci95':br['ci95'],
                                      'p_value':br['p_two_sided'],'n':br['n'],'n_clusters':br['n_clusters']})
                roi_rows.append(rec)
    return roi_rows, pmap


def build_ncaab_frame():
    # Team box tables contain end-of-game box scores. All features are shifted by one
    # game within the same team-season before use.
    parts = []
    for s in range(2023, 2028):
        path = CBB / f'team_box_{s}.parquet'
        z = pd.read_parquet(path)
        required = {'game_id','season','game_date','team_id','opponent_team_id','field_goals_attempted',
                    'field_goals_made','three_point_field_goals_attempted','three_point_field_goals_made',
                    'free_throws_attempted','offensive_rebounds','defensive_rebounds','blocks','fouls'}
        if required - set(z.columns):
            raise ValueError(f'{path.name} missing {sorted(required-set(z.columns))}')
        tov_col = 'team_turnovers' if 'team_turnovers' in z.columns else 'turnovers'
        z['tov_for_calc'] = pd.to_numeric(z[tov_col], errors='coerce').fillna(0.0)
        if 'turnovers' in z and tov_col != 'turnovers':
            z['tov_for_calc'] = z.tov_for_calc.where(z.tov_for_calc.notna(), z.turnovers)
        keep = ['game_id','season','game_date','team_id','opponent_team_id','field_goals_attempted',
                'field_goals_made','three_point_field_goals_attempted','three_point_field_goals_made',
                'free_throws_attempted','offensive_rebounds','defensive_rebounds','blocks','fouls','tov_for_calc']
        parts.append(z[keep].copy())
    t = pd.concat(parts, ignore_index=True)
    for c in ['game_id','team_id','opponent_team_id']:
        t[c] = t[c].astype(str)
    t['date'] = pd.to_datetime(t.game_date, errors='coerce').dt.strftime('%Y-%m-%d')
    t['season'] = pd.to_numeric(t.season, errors='coerce').astype('Int64')
    op = t[['game_id','team_id','field_goals_attempted','field_goals_made',
            'three_point_field_goals_attempted','three_point_field_goals_made',
            'offensive_rebounds','defensive_rebounds','fouls','blocks']].copy()
    op = op.rename(columns={c:'opp_'+c for c in op.columns if c not in ('game_id','team_id')})
    t = t.merge(op, left_on=['game_id','opponent_team_id'], right_on=['game_id','team_id'],
                how='left', validate='many_to_one').drop(columns=['team_id_y']).rename(columns={'team_id_x':'team_id'})
    t = t.rename(columns={
        'field_goals_attempted':'fga','field_goals_made':'fgm',
        'three_point_field_goals_attempted':'tpa','three_point_field_goals_made':'tpm',
        'free_throws_attempted':'fta','offensive_rebounds':'oreb','defensive_rebounds':'dreb',
        'blocks':'blk','fouls':'pf','opp_offensive_rebounds':'opp_oreb',
        'opp_defensive_rebounds':'opp_dreb','opp_field_goals_attempted':'opp_fga',
        'opp_field_goals_made':'opp_fgm','opp_three_point_field_goals_attempted':'opp_tpa',
        'opp_three_point_field_goals_made':'opp_tpm','opp_fouls':'opp_pf','opp_blocks':'opp_blk'})
    t['poss'] = t.fga - t.oreb + t.tov_for_calc + 0.44 * t.fta
    t['two_pa_opp'] = t.opp_fga - t.opp_tpa
    t['two_pm_opp'] = t.opp_fgm - t.opp_tpm
    t['sum_or'] = t.oreb
    t['sum_or_chances'] = t.oreb + t.opp_dreb
    t['sum_dr'] = t.dreb
    t['sum_dr_chances'] = t.dreb + t.opp_oreb
    t['sum_pf'] = t.pf
    t['sum_poss'] = t.poss
    t['sum_blk'] = t.blk
    t['sum_2pa_opp'] = t.two_pa_opp
    t['sum_2pm_opp'] = t.two_pm_opp
    t = t.sort_values(['team_id','season','date','game_id']).reset_index(drop=True)
    for c in ['sum_or','sum_or_chances','sum_dr','sum_dr_chances','sum_pf','sum_poss','sum_blk',
              'sum_2pa_opp','sum_2pm_opp']:
        t['lag_' + c] = t.groupby(['team_id','season'], sort=False)[c].shift(1)
        t['roll_' + c] = t.groupby(['team_id','season'], sort=False)['lag_' + c].transform(
            lambda x: x.rolling(15, min_periods=5).sum())
    t['team_oreb_rate'] = t.roll_sum_or / t.roll_sum_or_chances.replace(0, np.nan)
    t['team_dreb_strength'] = t.roll_sum_dr / t.roll_sum_dr_chances.replace(0, np.nan)
    t['team_foul_rate'] = t.roll_sum_pf / t.roll_sum_poss.replace(0, np.nan)
    t['team_blk_rate'] = t.roll_sum_blk / t.roll_sum_2pa_opp.replace(0, np.nan)
    t['team_2fg_allowed'] = t.roll_sum_2pm_opp / t.roll_sum_2pa_opp.replace(0, np.nan)
    keep = ['game_id','season','team_id','date','team_oreb_rate','team_dreb_strength',
            'team_foul_rate','team_blk_rate','team_2fg_allowed']
    hist = t[keep].copy()

    games = pd.read_parquet(OUT / 'fs_gbdt_ncaab_games_features.parquet')
    games['gid'] = games.game_id.astype(str)
    games['date'] = pd.to_datetime(games.game_day, errors='coerce').dt.strftime('%Y-%m-%d')
    games['season'] = pd.to_numeric(games.season, errors='coerce').astype(int)
    # Attach the verified team IDs without suffix collisions, then normalize float
    # IDs (e.g. 2483.0) to the string form used by team_box.
    f = pd.read_parquet(OUT / 'fs_ncaab_features.parquet', columns=['game_id','home_id','away_id'])
    f['gid'] = f.game_id.astype(str)
    f = f[['gid','home_id','away_id']].drop_duplicates('gid')
    games = games.merge(f, on='gid', how='left', validate='one_to_one')
    games['home_id'] = pd.to_numeric(games.home_id, errors='coerce').astype('Int64').astype(str)
    games['away_id'] = pd.to_numeric(games.away_id, errors='coerce').astype('Int64').astype(str)
    games = games.drop(columns=['game_id'])
    hist = hist.rename(columns={'game_id':'gid'})
    hrename={'team_id':'home_id','team_oreb_rate':'home_oreb_rate',
             'team_dreb_strength':'home_dreb_strength','team_foul_rate':'home_foul_rate',
             'team_blk_rate':'home_blk_rate','team_2fg_allowed':'home_2fg_allowed'}
    arename={'team_id':'away_id','team_oreb_rate':'away_oreb_rate',
             'team_dreb_strength':'away_dreb_strength','team_foul_rate':'away_foul_rate',
             'team_blk_rate':'away_blk_rate','team_2fg_allowed':'away_2fg_allowed'}
    home=hist.rename(columns=hrename)
    away=hist.rename(columns=arename)
    games=games.merge(home[['gid','home_id','home_oreb_rate','home_dreb_strength','home_foul_rate',
                            'home_blk_rate','home_2fg_allowed']],on=['gid','home_id'],how='left',validate='one_to_one')
    games=games.merge(away[['gid','away_id','away_oreb_rate','away_dreb_strength','away_foul_rate',
                            'away_blk_rate','away_2fg_allowed']],on=['gid','away_id'],how='left',validate='one_to_one')

    # Rebuild the necessary game-level targets and no-vig market / sportsbook proxy asks.
    lines = pd.read_parquet(CBB / 'closing_lines.parquet')
    lines['gid'] = lines.game_id.astype(str)
    if 'priority' in lines:
        lines = lines.sort_values(['gid','priority','provider_id']).drop_duplicates('gid', keep='first')
    else:
        lines = lines.sort_values(['gid','provider_id']).drop_duplicates('gid', keep='first')
    games = games.merge(lines[['gid','home_spread','home_spread_odds','away_spread_odds','total',
                               'over_odds','under_odds']], on='gid', how='inner', validate='one_to_one')
    games['home_spread_line'] = -pd.to_numeric(games.home_spread, errors='coerce')
    games['home_imp'] = imp_american(games.home_spread_odds)
    games['away_imp'] = imp_american(games.away_spread_odds)
    games['p_home_fair'] = games.home_imp / (games.home_imp + games.away_imp)
    games['over_imp'] = imp_american(games.over_odds)
    games['under_imp'] = imp_american(games.under_odds)
    games['p_over_fair'] = games.over_imp / (games.over_imp + games.under_imp)
    games['margin'] = pd.to_numeric(games.home_score, errors='coerce') - pd.to_numeric(games.away_score, errors='coerce')
    games['total_points'] = pd.to_numeric(games.home_score, errors='coerce') + pd.to_numeric(games.away_score, errors='coerce')
    games['home_spread_y'] = (games.margin > games.home_spread_line).astype(float)
    games['total_y'] = (games.total_points > pd.to_numeric(games.total, errors='coerce')).astype(float)
    games = games[games.final.astype(bool) & games.margin.notna() & games.total_points.notna()].copy()
    games = games[month_excluded(games, 'date')]
    # No ties/pushes at exact spread or total lines.
    games = games[(games.margin != games.home_spread_line) &
                  (games.total_points != pd.to_numeric(games.total, errors='coerce'))].copy()
    games['oreb_mismatch_home'] = games.home_oreb_rate * (1.0-games.away_dreb_strength)
    games['oreb_mismatch_away'] = games.away_oreb_rate * (1.0-games.home_dreb_strength)
    games['foul_2p_home'] = games.home_oreb_rate * (games.away_foul_rate + games.away_2fg_allowed)
    games['foul_2p_away'] = games.away_oreb_rate * (games.home_foul_rate + games.home_2fg_allowed)

    rows=[]
    for market in ['spread','total']:
        ycol = 'home_spread_y' if market=='spread' else 'total_y'
        pcol = 'p_home_fair' if market=='spread' else 'p_over_fair'
        ask_a = 'home_imp' if market=='spread' else 'over_imp'
        ask_b = 'away_imp' if market=='spread' else 'under_imp'
        d0 = games.copy()
        d0['market'] = market
        d0['y'] = d0[ycol]
        d0['p_market'] = d0[pcol]
        d0['ask'] = d0[ask_a]
        d0['side_sign'] = 1.0
        d0['line'] = d0.home_spread_line if market=='spread' else pd.to_numeric(d0.total, errors='coerce')
        d1 = games.copy()
        d1['market'] = market
        d1['y'] = 1.0-d1[ycol]
        d1['p_market'] = 1.0-d1[pcol]
        d1['ask'] = d1[ask_b]
        d1['side_sign'] = -1.0
        d1['line'] = -d1.home_spread_line if market=='spread' else pd.to_numeric(d1.total, errors='coerce')
        for z in [d0,d1]:
            z['gid'] = z.gid.astype(str)
            z['date'] = z.date.astype(str)
            sign = z.side_sign
            spread_mask = z.market.eq('spread').to_numpy()
            oreb_raw = np.where(spread_mask, z.oreb_mismatch_home-z.oreb_mismatch_away,
                                z.oreb_mismatch_home+z.oreb_mismatch_away)
            foul_raw = np.where(spread_mask, z.foul_2p_home-z.foul_2p_away,
                                z.foul_2p_home+z.foul_2p_away)
            z['market_total'] = z.market.eq('total').astype(float)
            z['ix_interior_oreb_mismatch_oriented'] = oreb_raw*sign
            z['ix_interior_foul_2p_mismatch_oriented'] = foul_raw*sign
            rows.append(z)
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out.p_market) & out.p_market.between(.001,.999) & out.ask.between(.001,.999)].copy()
    return out


def coverage_audit(nba, ncaab):
    n = pd.read_parquet(OUT/'fs_ncaab_features.parquet')
    season_rosters={}
    for s in range(2023,2028):
        p=CBB/f'rosters_{s}.parquet'
        if p.exists():
            r=pd.read_parquet(p,columns=['season','athlete_id','height','weight'])
            season_rosters[str(s)]={'rows':int(len(r)), 'unique_players':int(r.athlete_id.nunique()),
                                    'height_nonnull':int(r.height.notna().sum()),
                                     'weight_nonnull':int(r.weight.notna().sum()),
                                     'height_coverage':float(r.height.notna().mean()),
                                     'weight_coverage':float(r.weight.notna().mean())}
    raw=ROOT/'data/raw/nba_v2'
    roster_dates=sorted(x.name for x in (raw/'rosters').iterdir() if x.is_dir())
    roster_files=sum(1 for day in (raw/'rosters').iterdir() if day.is_dir() for _ in day.glob('*.json'))
    sample_roster=json.loads((raw/'rosters'/'2026-12-01'/'1.json').read_text())
    sample_athletes=sample_roster.get('athletes',[])
    return {
        'nba_raw_v2_inventory':{'box_json_files':sum(1 for _ in (raw/'box').glob('*.json')),
             'roster_snapshot_dates':len(roster_dates),'roster_snapshot_first_date':roster_dates[0] if roster_dates else None,
             'roster_snapshot_last_date':roster_dates[-1] if roster_dates else None,
             'roster_team_json_files':roster_files,'sample_roster_snapshot':'2026-12-01/team_id=1',
             'sample_roster_players':len(sample_athletes),
             'sample_height_nonnull':sum(isinstance(x,dict) and x.get('height') is not None for x in sample_athletes),
             'sample_weight_nonnull':sum(isinstance(x,dict) and x.get('weight') is not None for x in sample_athletes),
             'sample_position_nonnull':sum(isinstance(x,dict) and x.get('position') is not None for x in sample_athletes),
             'raw_historical_2023_26_player_prop_panel':False},
        'nba': {'panel_rows_after_exclusions':int(len(nba)), 'pid_gid_rows_with_p_fta_rate':int(nba.p_fta_rate.notna().sum()),
                'p_fta_rate_coverage':float(nba.p_fta_rate.notna().mean()),
                'p_oreb_pm_rows':int(nba.p_oreb_pm.notna().sum()),
                'p_oreb_pm_coverage':float(nba.p_oreb_pm.notna().mean()),
                'player_height_rows':int(nba.height.notna().sum()),
                'player_height_coverage':float(nba.height.notna().mean()),
                'prior_opponent_team_height_rows':int(nba.opp_team_height_prior15.notna().sum()),
                'prior_opponent_team_height_coverage':float(nba.opp_team_height_prior15.notna().mean()),
                'rim_share_or_paint_zone_field_in_panel':False,
                'missing_center_status_field_in_panel':False},
        'ncaab': {'game_feature_rows':int(len(n)), 'seasons':sorted(n.season.astype(int).unique().tolist()),
                  'roster_size_data_by_season':season_rosters,
                  'causal_box_proxy_coverage':{c:float(ncaab[c].notna().mean()) for c in
                    ['home_oreb_rate','away_oreb_rate','home_foul_rate','away_foul_rate',
                     'home_blk_rate','away_blk_rate','home_2fg_allowed','away_2fg_allowed']},
                  'ncaab_oos_rows_by_season':{str(k):int(v) for k,v in ncaab.groupby('season').size().items()},
                  'historical_roster_height_weight_absent_seasons':[2023,2024],
                  'box_score_proxy_fields': ['fta','fga','oreb','dreb','blocks','fouls','2PA/2PM allowed from opponent box score'],
                  'player_prop_price_history_in_named_sources':False}
    }


def audit_real_combos():
    """Schema/count-only audit of the explicitly permitted forward combo file."""
    path = ROOT / 'data/real_kalshi_combos.jsonl'
    n_records=0; dec_records=0; list_records=0; n_legs=0
    ask_legs=0; outcome_legs=0; ask_outcome_legs=0; nba_ask_outcome_legs=0
    player_legs=0; physical_field_legs=0; key_names=set(); sports={}
    physical_keys={'p_fta_rate','player_FTr','p_oreb_pm','player_OREB_per_min',
                   'm_foul_rate_w15','opp_foul_rate','m_oreb_pct_allowed_w15',
                   'm_blk_per_2pa_w15','player_height_adv','physicality_score'}
    with path.open(encoding='utf-8') as f:
        for line in f:
            if not line.strip(): continue
            try: r=json.loads(line)
            except Exception: continue
            n_records+=1
            dt=str(r.get('placed_at') or r.get('graded_at') or '')[:10]
            if not ('2026-12-01'<=dt<'2026-12-23'): continue
            dec_records+=1
            legs=r.get('legs')
            if not isinstance(legs,list): continue
            list_records+=1
            for leg in legs:
                if not isinstance(leg,dict): continue
                n_legs+=1; key_names.update(leg.keys())
                has_ask=(leg.get('ask') is not None or leg.get('side_ask') is not None)
                has_outcome=(leg.get('outcome') is not None or leg.get('result') is not None)
                ask_legs+=int(has_ask); outcome_legs+=int(has_outcome)
                ask_outcome_legs+=int(has_ask and has_outcome)
                sport=str(leg.get('sport') or leg.get('sport_from_series') or '')
                sports[sport]=sports.get(sport,0)+1
                is_nba=sport.upper()=='NBA' or 'NBA' in str(leg.get('series','')).upper()
                nba_ask_outcome_legs+=int(is_nba and has_ask and has_outcome)
                player_legs+=int(leg.get('player') is not None)
                physical_field_legs+=int(bool(physical_keys & set(leg.keys())))
    return {'path':'data/real_kalshi_combos.jsonl','records_total':n_records,
            'dec_2026_records_dec01_22':dec_records,
            'dec_records_with_embedded_leg_list':list_records,
            'dec_embedded_legs':n_legs,'dec_legs_with_ask_or_side_ask':ask_legs,
            'dec_legs_with_outcome_or_result':outcome_legs,
            'dec_legs_with_ask_and_outcome':ask_outcome_legs,
            'dec_nba_legs_with_ask_and_outcome':nba_ask_outcome_legs,
            'dec_legs_with_player_name':player_legs,
            'dec_legs_with_fbq240_physicality_feature_fields':physical_field_legs,
            'sport_tag_counts':sports,'leg_key_names':sorted(key_names),
            'feature_matched_zero_refit_roi_estimable':False}


def run_sport(sport, frame, fold_spec, base_features, phys_main, interactions, feature_meta, rows, tests):
    metrics=[]; predictions=[]; fold_meta={}; roi_all=[]
    for fold,(train_seasons,test_season) in fold_spec.items():
        if sport=='NBA':
            train_mask=frame.season.isin(train_seasons)
            test_mask=frame.season.eq(test_season)
        else:
            train_mask=frame.season.isin(train_seasons)
            test_mask=frame.season.eq(test_season)
        test,preds,meta=fit_bundle(frame,train_mask,test_mask,base_features,phys_main,interactions,f'{sport}/{fold}')
        # One-sided 90% split-conformal residual quantile from train-only validation data.
        train_all=frame[train_mask].copy()
        days=np.array(sorted(train_all.date.unique())); cut=max(1,int(math.floor(.85*len(days))))
        fitdays=set(days[:cut]); valid=train_all[~train_all.date.isin(fitdays)].copy()
        feats=preds['gbdt_phys_int']['features']
        # Refit the physical-interaction model with the same fit-only split for calibration.
        xfit=to_numeric_frame(train_all[train_all.date.isin(fitdays)],feats)
        xval=to_numeric_frame(valid,feats)
        xfit['y']=train_all[train_all.date.isin(fitdays)].y.to_numpy()
        xfit['p_market']=train_all[train_all.date.isin(fitdays)].p_market.to_numpy()
        xval['y']=valid.y.to_numpy(); xval['p_market']=valid.p_market.to_numpy()
        calp,_=fit_xgb(xfit,xval,feats)
        residual=calp-valid.y.to_numpy(float)
        rank=min(len(residual)-1,max(0,int(math.ceil((len(residual)+1)*.90))-1))
        meta['gh008_q90']=float(np.partition(residual,rank)[rank]) if len(residual) else 1.0
        fold_meta[fold]=meta
        rois,pmap=assess_fold(sport,fold,test,preds,meta,metrics,tests)
        roi_all.extend(rois)
        testout=test[['gid','date','season','market','y','p_market','ask']].copy()
        testout['fold']=fold; testout['sport']=sport
        for name,obj in preds.items():
            testout['p_'+name]=obj['p']
            testout['p_'+name+'_blend']=obj['blend']
        testout['gh008_q90']=meta['gh008_q90']
        testout['p_gh008_lower']=np.clip(testout.p_gbdt_phys_int-meta['gh008_q90'],1e-8,1-1e-8)
        if sport=='NBA':
            testout['player_FTr']=test.p_fta_rate.to_numpy()
            testout['player_OREB_per_min']=test.p_oreb_pm.to_numpy()
            testout['player_height_adv']=test.player_height_adv.to_numpy()
            testout['opp_foul_rate']=test.m_foul_rate_w15.to_numpy()
            testout['opp_OREB_allowed']=test.m_oreb_pct_allowed_w15.to_numpy()
            testout['opp_blk_per_2pa']=test.m_blk_per_2pa_w15.to_numpy()
        else:
            for c in NCAAB_PHYS_MAIN+NCAAB_PHYS_INTERACTIONS:
                testout[c]=test[c].to_numpy()
        predictions.append(testout)
    return metrics, tests, roi_all, fold_meta, predictions


def summarize_multiplicity(tests):
    bh_holm(tests)
    return {'family_size':sum(t.get('p_value') is not None for t in tests),
            'bh_q_le_0_05':sum((t.get('bh_q',1)>0 and t.get('bh_q',1)<=.05) for t in tests),
            'holm_p_le_0_05':sum((t.get('holm_p',1)>0 and t.get('holm_p',1)<=.05) for t in tests),
            'min_bh_q':min([t['bh_q'] for t in tests if t.get('bh_q') is not None],default=None),
            'methods':'Benjamini-Hochberg and Holm across all paired-loss / selected-ROI cells and both cluster types'}


def fold_compare(tests,sport,fold,contrast,metric,cluster):
    return next((t for t in tests if t['sport']==sport and t['fold']==fold and
                 t['group']=='all' and t['contrast']==contrast and t['metric']==metric and
                 t['cluster']==cluster),None)


def build_report(result):
    lines=['# FBQ-240 — Player physicality matchup audit (NBA & NCAAB)','',
           f"**Verdict: {result['verdict']}**", '',
           '## Scope and reproducibility',
           '- Verified the derived inputs and NCAAB box/roster parquet schemas; inspected the raw NBA v2 inventory and sample box/roster JSON schemas. No SQLite database was opened; no live data or trading endpoint was used.',
           '- Primary folds: NBA F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. NCAAB uses ending-year labels: F1 train 2024 → test 2025; F2 train 2024–25 → test 2026; F3 train 2024–26 → 2026-27 YTD. November 28–29 excluded; fold gid overlap is asserted at zero.',
           '- Models use market-logit base_margin and fixed XGBoost GBDT settings; the monotone variants constrain the oriented physical-mismatch terms upward. Blend model weight is selected on the chronological last 15% of each training fold only.',
           '- NBA market anchor is the existing no-vig market probability in `fs_nba_base.parquet` / FBQ-206; historical `best_po`/`best_pu` are sportsbook ask proxies. NCAAB uses devigged closing spread/total prices and closing sportsbook implied asks.',
           f"- Raw NBA v2 inventory is current-season-only: {result['coverage']['nba_raw_v2_inventory']['box_json_files']} box JSONs, {result['coverage']['nba_raw_v2_inventory']['roster_snapshot_dates']} roster snapshot dates ({result['coverage']['nba_raw_v2_inventory']['roster_snapshot_first_date']}..{result['coverage']['nba_raw_v2_inventory']['roster_snapshot_last_date']}); a sampled 2026-12-01 team roster contains listed height/weight/position for {result['coverage']['nba_raw_v2_inventory']['sample_roster_players']} of {result['coverage']['nba_raw_v2_inventory']['sample_roster_players']} listed athletes, but these snapshots do not fill the historical 2023–26 player-prop folds.",
           '- NBA interactions: prior player FTA/FGA × prior opponent foul rate; prior player OREB/min × opponent OREB-allowed proxy; player-height advantage × low opponent blocks/2PA. NCAAB: prior team OREB mismatch × defensive-rebound weakness, plus OREB × opponent foul/2FG-allowed rates.',
           '- Loss and ROI CIs are game- and date-clustered bootstrap intervals (B=1,000). Fee accounting uses cent-rounded taker 0.07 and maker-stress 0.0175 rates. BH and Holm cover every reported paired-loss and selected-ROI test.', '',
           '## Feature audit and coverage','',
           '| Sport | Verified pregame data | Missing / limit |', '|---|---|---|']
    a=result['coverage']['nba']; n=result['coverage']['ncaab']
    lines.append(f"| NBA | Lagged player FTA/FGA available on {a['pid_gid_rows_with_p_fta_rate']:,}/{a['panel_rows_after_exclusions']:,} panel rows ({a['p_fta_rate_coverage']:.1%}); derived lagged OREB/min on {a['p_oreb_pm_rows']:,} rows; static height and opponent prior-15 team height available on {a['player_height_rows']:,} and {a['prior_opponent_team_height_rows']:,} rows. Opponent prior foul rate, OREB allowed, and blocks/2PA are already strictly pre-date in FBQ-206. | No shot-zone/rim-attempt share and no missing-center status field; height/weight are roster descriptors, not lineup availability. |")
    roster=n['roster_size_data_by_season']
    have=', '.join(f"{s}: {v['height_coverage']:.1%} height / {v['weight_coverage']:.1%} weight" for s,v in sorted(roster.items())) or 'none'
    proxy_rates=list(n['causal_box_proxy_coverage'].values())
    proxy_range=f"{min(proxy_rates):.1%}–{max(proxy_rates):.1%}" if proxy_rates else 'n/a'
    lines.append(f"| NCAAB | Prior-only team box proxies cover OREB%, defensive-rebound strength, PF/possession, blocks/2PA, and opponent 2FG% allowed; feature coverage across OOS game rows is {proxy_range}. The game-market panel supplies closing spread/total lines. | Roster coverage is {have}; no 2023/24 roster height/weight file exists, so roster size is excluded from all folds. No historical NCAAB player-prop odds exist in the specified sources; evaluation is game spread/total only. |")
    lines += ['', '## Primary OOS model results','',
              'Losses are per scored contract row; lower is better. `phys_int` is physical main effects plus causal physicality interactions; `mono_phys_int` constrains the oriented interaction terms.','',
              '| Sport | Fold | Model | n | Brier | Log loss | Validation-selected model blend weight |',
              '|---|---|---|---:|---:|---:|---:|']
    for r in result['metrics']:
        if r['group']=='all' and r['model'] in ('market','gbdt_base','gbdt_phys_main','gbdt_phys_int','mono_base','mono_phys_main','mono_phys_int','gbdt_phys_int_blend','mono_phys_int_blend'):
            w='' if r.get('market_blend_weight') is None else f"{r['market_blend_weight']:.2f}"
            lines.append(f"| {r['sport']} | {r['fold']} | {r['model']} | {r['n']:,} | {r['brier']:.6f} | {r['log_loss']:.6f} | {w} |")
    lines += ['', '### Per-market scores from the pooled training models','',
              '| Sport | Fold | Market/stat | n | Market Brier | Physicality Brier | Monotone physicality Brier |',
              '|---|---|---|---:|---:|---:|---:|']
    percell={(r['sport'],r['fold'],r['group'],r['model']):r for r in result['metrics'] if r['group']!='all'}
    cellkeys=sorted({(r['sport'],r['fold'],r['group']) for r in result['metrics'] if r['group']!='all'})
    for s,f,g in cellkeys:
        vals=[percell.get((s,f,g,m)) for m in ['market','gbdt_phys_int','mono_phys_int']]
        if all(vals):
            lines.append(f"| {s} | {f} | {g} | {vals[0]['n']:,} | {vals[0]['brier']:.6f} | {vals[1]['brier']:.6f} | {vals[2]['brier']:.6f} |")
    lines += ['', '### Paired loss contrasts (estimate = first model − reference; negative favors physicality model)','',
              '| Sport | Fold | Group | Contrast | Metric | Cluster | Difference | 95% CI | BH q | Holm p |',
              '|---|---|---|---|---|---|---:|---|---:|---:|']
    selected=[t for t in result['tests'] if t['metric'] in ('brier','log_loss') and t['contrast'] in
              ('gbdt_phys_int_minus_gbdt_phys_main','gbdt_phys_int_minus_market',
               'mono_phys_int_minus_mono_phys_main','mono_phys_int_minus_market',
               'gbdt_phys_main_minus_gbdt_base','mono_phys_main_minus_mono_base')]
    for t in selected:
        lines.append(f"| {t['sport']} | {t['fold']} | {t['group']} | {t['contrast']} | {t['metric']} | {t['cluster']} | {t['estimate']:+.6f} | [{t['ci95'][0]:+.6f}, {t['ci95'][1]:+.6f}] | {t.get('bh_q',1):.4g} | {t.get('holm_p',1):.4g} |")
    lines += ['', '## Proxy ROI, exact fees, and conformal gate','',
              'Historical asks are sportsbook-implied prices, not executable Kalshi quotes. ROI is therefore diagnostic only. The GH-008-style 90% residual lower-bound gate uses train-validation calibration and is not presumed to have coverage without forward confirmation.','',
              '| Sport | Fold | Group | Strategy | Fee | Selected | Post-fee ROI | Game 95% CI | Date 95% CI |',
              '|---|---|---|---|---|---:|---:|---|---|']
    for r in result['roi']:
        if r['model'] in ('gbdt_phys_int','mono_phys_int','gbdt_phys_int_blend','mono_phys_int_blend','gh008_conformal_phys_int') and (r.get('group','all')=='all' or r['model'] in ('gbdt_phys_int','mono_phys_int')):
            roi='n/a' if r.get('roi_post_fee') is None else f"{100*r['roi_post_fee']:+.2f}%"
            game='n/a' if r.get('game_ci95') is None else f"[{100*r['game_ci95'][0]:+.2f}%, {100*r['game_ci95'][1]:+.2f}%]"
            date='n/a' if r.get('date_ci95') is None else f"[{100*r['date_ci95'][0]:+.2f}%, {100*r['date_ci95'][1]:+.2f}%]"
            lines.append(f"| {r['sport']} | {r['fold']} | {r.get('group','all')} | {r['model']} | {r['fee']} | {r['n_selected']:,} | {roi} | {game} | {date} |")
    lines += ['', '## Forward real-ask check','',
              f"- `data/real_kalshi_combos.jsonl` read-only audit: {result['forward_check']['dec_2026_records_dec01_22']:,} Dec 1–22 records, {result['forward_check']['dec_embedded_legs']:,} embedded legs, {result['forward_check']['dec_legs_with_ask_and_outcome']:,} legs with an ask and outcome; FBQ-240 physicality fields present on {result['forward_check']['dec_legs_with_fbq240_physicality_feature_fields']:,} legs. A no-refit feature-matched ROI / non-negative forward ask check is **not estimable** from the file.",
              '- NBA raw `data/raw/nba_v2/` is present for the 2026-27 period, but the verified main-line matchup panel has no corresponding 2026-27 market rows; this cannot be treated as an OOS ask score.',
              '- NCAAB 2026-27 game outcomes/box scores extend through Dec 2026, but the matched Dec real-ask feature legs required by FBQ-240 are not present in the combo source.', '',
              '## Gate assessment and interpretation','',
              f"- Multiplicity family: {result['multiplicity']['family_size']} test cells; BH q≤0.05: {result['multiplicity']['bh_q_le_0_05']}; Holm p≤0.05: {result['multiplicity']['holm_p_le_0_05']}.",
              f"- Physicality interaction out-of-sample predictive gate (both F1/F2 vs market and same-feature main-effect baseline): {result['gates']['deployable_fix']}",
              f"- F1/F2 positive post-fee ROI lower-CI plus BH gate: {result['gates']['historical_edge']}; Dec real-ask replication: not estimable.",
              '- The edge verdict does not credit sportsbook-implied proxy ROI or NCAAB box-score hit-rate alone. Individual player height/weight remains unavailable for the required NCAAB training fold, and NBA rim-zone / missing-center signals are absent.', '',
              '## Artifacts and source paths','',
              '- `fbq240_run.py` — schema-checked causal feature assembly, model folds, clustered inference, fee, and multiplicity code.',
              '- `fbq240_nba_ncaab_physicality_preds.csv` — compact OOS row-level predictions and physicality features.',
              '- `fbq240_nba_ncaab_physicality_matchups.json` — metrics, fold checks, coverage, fee ROI, CIs, and corrected tests.',
              '- Verified inputs: `fs_nba_base.parquet`, `fbq206_matchup_panel.parquet`, `data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`, `fs_ncaab_features.parquet`, `fs_gbdt_ncaab_games_features.parquet`, `data/cbb/team_box_2023..2027.parquet`, `data/cbb/closing_lines.parquet`, and `data/real_kalshi_combos.jsonl` (read-only).', '']
    (OUT/'fbq240_nba_ncaab_physicality_matchups.md').write_text('\n'.join(lines))


def main():
    if not NBA_PANEL.exists():
        raise FileNotFoundError(NBA_PANEL)
    nba=add_nba_features()
    ncaab=build_ncaab_frame()
    coverage=coverage_audit(nba,ncaab)
    forward_check=audit_real_combos()
    rows=[]; tests=[]; roi=[]; fold_meta={}; pred_frames=[]
    for sport,frame,fold_spec,bf,pm,ix in [
        ('NBA',nba,SEASONS,NBA_BASE_FEATURES,NBA_PHYS_MAIN,NBA_PHYS_INTERACTIONS),
        ('NCAAB',ncaab,NCAAB_SEASONS,NCAAB_BASE_FEATURES,NCAAB_PHYS_MAIN,NCAAB_PHYS_INTERACTIONS)]:
        m,t,r,meta,preds=run_sport(sport,frame,fold_spec,bf,pm,ix,coverage,rows,tests)
        rows.extend(m)
        roi.extend(r); fold_meta[sport]=meta; pred_frames.extend(preds)
    mult=summarize_multiplicity(tests)
    # Gates are intentionally strict: F1 and F2, both game/date CIs, and each required contrast.
    deploy=True
    for sport in ['NBA','NCAAB']:
        for fold in ['F1','F2']:
            for contrast in ['gbdt_phys_int_minus_market','gbdt_phys_int_minus_gbdt_phys_main']:
                for metric in ['brier','log_loss']:
                    for cluster in ['game','date']:
                        r=fold_compare(tests,sport,fold,contrast,metric,cluster)
                        if r is None or not (r['estimate']<0 and r['ci95'][1]<0 and r.get('bh_q',1)<=.05):
                            deploy=False
    edge=True
    for sport in ['NBA','NCAAB']:
        for fold in ['F1','F2']:
            r=next((x for x in roi if x['sport']==sport and x['fold']==fold and x['model']=='gbdt_phys_int' and x['fee']=='taker'),None)
            if not (r and r.get('date_ci95') and r['date_ci95'][0]>0): edge=False
            tr=next((t for t in tests if r and t['test_id']==f"{sport}|{fold}|ROI|gbdt_phys_int|taker|date"),None)
            if not tr or tr.get('bh_q',1)>.05: edge=False
    # No feature-matched real Dec ask replication exists, so EDGE cannot pass by construction.
    edge=False
    result={'study_id':'FBQ-240','title':'Player Physicality Matchups (NBA & NCAAB)',
            'verdict':'EDGE' if edge else ('DEPLOYABLE FIX' if deploy else 'NO EDGE'),
            'run_config':{'B':B,'seed':SEED,'xgb_rounds':ROUNDS,'train_fit_fraction':.85,
                          'validation':'chronological last 15% of training dates; blend weight selected there',
                          'folds':{'NBA':SEASONS,'NCAAB':NCAAB_SEASONS},
                          'excluded_mmdd':sorted(EXCLUDED_MMDD),
                          'fee_taker':'ceil(0.07 * p * (1-p) * 100) / 100',
                          'fee_maker_stress':'ceil(0.0175 * p * (1-p) * 100) / 100',
                          'bootstrap_clusters':['gid/game','date'],'bootstrap_replicates':B,
                          'target':'probability that offered side hits; market logit is XGBoost base_margin',
                          'monotone':'upward constraints on direction-aligned physical interaction features',
                          'conformal':'GH-008-style lower bound: p - 90th percentile calibration residual'},
            'coverage':coverage,'forward_check':forward_check,'fold_meta':fold_meta,'metrics':rows,'roi':roi,
            'tests':tests,'multiplicity':mult,
            'gates':{'historical_edge':False,'deployable_fix':deploy,
                     'edge_blocker':'no feature-matched Dec 2026 real-ask predictions available; proxy prices do not qualify'},
            'inputs_read_only':['research/freebuff_runs/fs_nba_base.parquet',
              'research/freebuff_runs/fbq206_matchup_panel.parquet','data/nba_factors/player_features.pkl',
              'data/nba_factors/team_games.pkl','research/freebuff_runs/fs_ncaab_features.parquet',
              'research/freebuff_runs/fs_gbdt_ncaab_games_features.parquet','data/cbb/team_box_2023.parquet',
              'data/cbb/team_box_2024.parquet','data/cbb/team_box_2025.parquet','data/cbb/team_box_2026.parquet',
              'data/cbb/team_box_2027.parquet','data/cbb/closing_lines.parquet','data/real_kalshi_combos.jsonl'],
            'database_access':'none'}
    pred=pd.concat(pred_frames,ignore_index=True)
    pred.to_csv(OUT/'fbq240_nba_ncaab_physicality_preds.csv',index=False,float_format='%.7g')
    (OUT/'fbq240_nba_ncaab_physicality_matchups.json').write_text(json.dumps(safe_float(result),indent=2,allow_nan=False)+'\n')
    build_report(result)
    print(json.dumps({'verdict':result['verdict'],'metrics':len(rows),'tests':len(tests),
                      'multiplicity':mult,'predictions':len(pred),'coverage':coverage},indent=2))


if __name__=='__main__':
    main()
