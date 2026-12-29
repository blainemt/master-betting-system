#!/usr/bin/env python3
"""FBQ-269: Latent Minutes-Shock Mixture Model for Same-Player NO Lift.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  research/freebuff_runs/fbq248_same_player_sgp_ask_gap_capped_frontier.json (context only)

Outputs only inside research/freebuff_runs/:
  fbq269_latent_minutes_shock_mixture_same_player_no.py
  fbq269_latent_minutes_shock_mixture_same_player_no.json
  fbq269_latent_minutes_shock_mixture_same_player_no.md
  fbq269_work/eval/*.json (compact frozen-evaluator metrics only)
No database is opened. No live orders/RFQs/APIs. No secrets. No git push.
"""
from __future__ import annotations

import itertools
import json
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings('ignore')

HERE = Path('/workspace/master-betting/research/freebuff_runs')
STUDY = 'FBQ-269'
SEED = 269
B = 1000
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
TAUS = [0.0, 0.01, 0.02, 0.03, 1.0]
STATS = ('pts', 'reb', 'ast', 'tpm')
KS = (2, 3, 4)
EXCLUDED_MMDD = ('11-28', '11-29')
T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def fee(price, coef=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(coef * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


def boot_mean_cluster(values, clusters, seed, B=B):
    """Bootstrap mean of per-row values, resampling clusters."""
    values = np.asarray(values, float)
    n = len(values)
    if n == 0:
        return None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    S = np.bincount(codes, weights=values, minlength=ncl)
    C = np.bincount(codes, minlength=ncl).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    # counts matrix via add.at
    counts = np.zeros((B, ncl), dtype=np.int16)
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1)
    counts = counts.astype(float)
    T = counts @ S
    Tn = counts @ C
    draws = T / np.maximum(Tn, 1.0)
    point = float(values.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {'point': point, 'ci': [float(lo), float(hi)], 'draws': draws, 'n_clusters': int(ncl)}


def boot_roi_cluster(hit_all, cost, clusters, seed, B=B):
    hit_all = np.asarray(hit_all, float)
    cost = np.asarray(cost, float)
    n = len(hit_all)
    if n == 0:
        return None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    S = np.vstack([
        np.bincount(codes, weights=hit_all, minlength=ncl),
        np.bincount(codes, weights=cost, minlength=ncl),
    ])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl), dtype=np.int16)
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1)
    counts = counts.astype(float)
    T = counts @ S.T
    hit = T[:, 0]
    cst = np.maximum(T[:, 1], 1e-12)
    draws = (hit - cst) / cst
    point_roi = float((hit_all.sum() - cost.sum()) / max(cost.sum(), 1e-12))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_pos = float((1.0 + np.sum(draws <= 0)) / (B + 1.0))
    return {'n': int(n), 'n_clusters': int(ncl), 'roi': point_roi,
            'ci': [float(lo), float(hi)], 'p_pos': p_pos, 'draws': draws}


def eval_roi(hit_all, cost, dates, gids, seed):
    if len(hit_all) < 10:
        return None
    d = boot_roi_cluster(hit_all, cost, dates, seed)
    g = boot_roi_cluster(hit_all, cost, gids, seed + 17)
    return {
        'n': int(len(hit_all)),
        'roi': d['roi'],
        'roi_date_ci': d['ci'],
        'roi_gid_ci': g['ci'],
        'p_date': d['p_pos'],
        'p_gid': g['p_pos'],
        'n_dates': d['n_clusters'],
        'n_gids': g['n_clusters'],
        'ci_both_positive': bool(d['ci'][0] > 0 and g['ci'][0] > 0),
    }


def load_forward_gap():
    fwd = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet',
                          columns=['sport', 'season', 'date', 'gid', 'player_key',
                                   'market', 'side', 'line', 'alt_dist', 'ask', 'hit',
                                   'price_source', 'f_p_model'])
    fwd['date'] = fwd['date'].astype(str)
    fwd = fwd[~fwd['date'].str[5:10].isin(EXCLUDED_MMDD)].copy()
    fwd['gap'] = fwd['ask'] - fwd['f_p_model']
    nba = fwd[(fwd.sport == 'NBA') & np.isfinite(fwd.gap) & fwd.hit.isin([0, 1])]
    gap_pool = nba['gap'].to_numpy(float)
    stats = {
        'source': 'fs_parlay_forward_legs.parquet NBA all-side forward gap=ask-f_p_model',
        'n_pool': int(len(gap_pool)),
        'date_min': str(nba.date.min()),
        'date_max': str(nba.date.max()),
        'mean': float(np.mean(gap_pool)) if len(gap_pool) else None,
        'median': float(np.median(gap_pool)) if len(gap_pool) else None,
        'q10': float(np.quantile(gap_pool, .1)) if len(gap_pool) else None,
        'q25': float(np.quantile(gap_pool, .25)) if len(gap_pool) else None,
        'q75': float(np.quantile(gap_pool, .75)) if len(gap_pool) else None,
        'q90': float(np.quantile(gap_pool, .9)) if len(gap_pool) else None,
    }
    return fwd, gap_pool, stats


def load_base():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'player', 'team', 'opp',
            'nv_over', 'over', 'po', 'pu', 'min_mean', 'min_sd', 'pct_min24', 'cv',
            'p_pf36', 'starter_pf', 'spread_proxy_home', 'blowout_proxy',
            'blowout_rate_prior', 'b2b', 'rest_days', 'n_prior',
            'min_actual', 'pf_actual', 'line']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['date'] = b['date_et'].astype(str)
    b = b[~b['date'].str[5:10].isin(EXCLUDED_MMDD)].copy()
    b = b[b.season.isin(['2023-24', '2024-25', '2025-26'])].copy()
    b = b[b.stat.isin(STATS)].copy()
    return b


def player_game_table(b):
    u = b.sort_values(['date', 'gid']).drop_duplicates(['gid', 'pid', 'date'], keep='first').copy()
    u['min_cv'] = u['min_sd'] / u['min_mean'].replace(0, np.nan)
    u['shock_frac'] = norm.cdf(-0.25 * u['min_mean'] / u['min_sd'].replace(0, np.nan))
    u['abs_spread'] = u['spread_proxy_home'].abs()
    u['shock'] = np.where(
        np.isfinite(u['min_mean']) & np.isfinite(u['min_actual']),
        (u['min_actual'] < 0.75 * u['min_mean']).astype(float), np.nan)
    u['player_norm'] = u['player'].astype(str).str.strip().str.lower()
    keep = ['gid', 'pid', 'date', 'season', 'player', 'player_norm', 'team', 'opp',
            'min_mean', 'min_sd', 'min_cv', 'shock_frac', 'pct_min24', 'p_pf36',
            'starter_pf', 'spread_proxy_home', 'abs_spread', 'blowout_rate_prior',
            'b2b', 'rest_days', 'n_prior', 'min_actual', 'shock']
    return u[keep].copy()


FEATURES = ['min_mean', 'min_cv', 'shock_frac', 'pct_min24', 'p_pf36',
            'abs_spread', 'b2b', 'rest_days', 'starter_pf']


def fit_shock_model(pg_train, seed):
    tr = pg_train.dropna(subset=['shock']).copy()
    X = tr[FEATURES].astype(float).to_numpy()
    y = tr['shock'].astype(int).to_numpy()
    pipe = Pipeline([
        ('impute', SimpleImputer(strategy='median')),
        ('scale', StandardScaler()),
        ('lr', LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs', random_state=seed)),
    ])
    pipe.fit(X, y)
    return pipe, tr


def predict_shock(pipe, pg):
    X = pg[FEATURES].astype(float).to_numpy()
    return pipe.predict_proba(X)[:, 1]


def thresholds_from_train(base_train):
    min_thr = float(base_train['min_mean'].median())
    pct_thr = float(base_train['pct_min24'].median())
    spr_thr = float(base_train['spread_proxy_home'].abs().median())
    return {'min_mean_median': min_thr, 'pct_min24_median': pct_thr,
            'abs_spread_median': spr_thr}


def attach_tier_regime(pg, thr):
    pg = pg.copy()
    hi = (pg['min_mean'] >= thr['min_mean_median']) & (pg['pct_min24'] >= thr['pct_min24_median'])
    pg['usage_tier'] = np.where(hi, 'high_stable', 'low_stable')
    pg['spread_regime'] = np.where(pg['abs_spread'] <= thr['abs_spread_median'], 'close', 'wide')
    return pg


def build_bundles(base_season, pg_season, feature_frame):
    """Return list of bundle dicts per (K, stat_tuple) for NO side."""
    d = base_season[base_season.stat.isin(STATS)].copy()
    pi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='nv_over', aggfunc='first')
    yi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='over', aggfunc='first')
    if pi.empty:
        return []
    # feature lookup indexed by gid,pid,date
    f = feature_frame.drop_duplicates(['gid', 'pid', 'date']).set_index(['gid', 'pid', 'date'])
    feat_cols = ['min_mean', 'min_cv', 'shock_frac', 'pct_min24', 'p_pf36',
                 'starter_pf', 'abs_spread', 'b2b', 'rest_days', 'shock',
                 'usage_tier', 'spread_regime']
    out = []
    for K in KS:
        for comb in itertools.combinations(STATS, K):
            comb = list(comb)
            if not all(c in pi.columns for c in comb):
                continue
            x = pi[comb].dropna()
            if len(x) == 0:
                continue
            idx = x.index
            p_no = 1.0 - x.to_numpy(float)  # NO fair prob per leg
            y_l = yi.reindex(index=idx)[comb].to_numpy(float)
            if np.isnan(y_l).any():
                ok = ~np.isnan(y_l).any(axis=1)
                idx = idx[ok]
                p_no = p_no[ok]
                y_l = y_l[ok]
            hit_all = np.prod(1.0 - y_l, axis=1)
            prod_p = np.prod(p_no, axis=1)
            rows_idx = pd.MultiIndex.from_arrays([
                idx.get_level_values('gid'), idx.get_level_values('pid'),
                idx.get_level_values('date')], names=['gid', 'pid', 'date'])
            fm = f.reindex(rows_idx).reset_index()
            out.append({
                'K': K,
                'stat_tuple': '+'.join(comb),
                'p_no': p_no.astype(float),
                'hit_all': hit_all.astype(float),
                'prod_p': prod_p.astype(float),
                'gid': np.asarray(idx.get_level_values('gid'), dtype=str),
                'pid': np.asarray(idx.get_level_values('pid'), dtype=str),
                'date': np.asarray(idx.get_level_values('date'), dtype=str),
                'features': fm,
            })
    return out


def concat_bundle_arrays(bundles):
    if not bundles:
        return None
    p = np.vstack([b['p_no'] for b in bundles])
    y = np.concatenate([b['hit_all'] for b in bundles])
    prod_p = np.concatenate([b['prod_p'] for b in bundles])
    gid = np.concatenate([b['gid'] for b in bundles])
    date = np.concatenate([b['date'] for b in bundles])
    K = np.concatenate([np.full(len(b['hit_all']), b['K']) for b in bundles])
    st = np.concatenate([np.full(len(b['hit_all']), b['stat_tuple']) for b in bundles])
    feats = pd.concat([b['features'] for b in bundles], ignore_index=True)
    return {'p_no': p, 'hit_all': y, 'prod_p': prod_p, 'gid': gid, 'date': date,
            'K': K, 'stat_tuple': st, 'features': feats}


def compute_lift_tables(train_bundles, thr):
    rows = []
    for b in train_bundles:
        fm = attach_tier_regime(b['features'], thr)
        rows.append(pd.DataFrame({
            'K': b['K'], 'stat_tuple': b['stat_tuple'],
            'y': b['hit_all'], 'prod_p': b['prod_p'],
            'shock': fm['shock'].fillna(0.0).to_numpy(),
            'tier': fm['usage_tier'].to_numpy(), 'regime': fm['spread_regime'].to_numpy(),
        }))
    df = pd.concat(rows, ignore_index=True)
    L = {}
    for (K, st), g in df.groupby(['K', 'stat_tuple']):
        overall = float(g['y'].sum() / max(g['prod_p'].sum(), 1e-12))
        L[(int(K), st, 'overall')] = overall
        for tier, gg in g.groupby('tier'):
            if len(gg) >= 30 and gg['prod_p'].sum() > 0:
                L[(int(K), st, 'tier', tier)] = float(gg['y'].sum() / gg['prod_p'].sum())
        for (tier, reg), gg in g.groupby(['tier', 'regime']):
            if len(gg) >= 30 and gg['prod_p'].sum() > 0:
                L[(int(K), st, 'cell', tier, reg)] = float(gg['y'].sum() / gg['prod_p'].sum())
        for s in (0.0, 1.0):
            gg = g[g['shock'] == s]
            if len(gg) >= 30 and gg['prod_p'].sum() > 0:
                L[(int(K), st, 'shock' if s == 1 else 'normal')] = float(gg['y'].sum() / gg['prod_p'].sum())
            else:
                L[(int(K), st, 'shock' if s == 1 else 'normal')] = overall
    return L, df


def lookup_L(L, K, st, kind, *args):
    key = (int(K), st, kind) + tuple(args)
    if key in L:
        return L[key]
    if kind == 'cell':
        k2 = (int(K), st, 'tier', args[0])
        if k2 in L:
            return L[k2]
    if kind in ('cell', 'tier'):
        k3 = (int(K), st, 'overall')
        if k3 in L:
            return L[k3]
    if kind in ('shock', 'normal'):
        k3 = (int(K), st, 'overall')
        if k3 in L:
            return L[k3]
    return 1.0


def predict_bundle_models(bundles, L, shock_model, thr):
    """Attach p_mix, p_static_regime, p_static_tier, p_shock to each bundle."""
    out = []
    for b in bundles:
        fm = attach_tier_regime(b['features'], thr)
        ps = predict_shock(shock_model, fm)
        ps = np.clip(ps, 1e-4, 1.0 - 1e-4)
        st = b['stat_tuple']
        K = b['K']
        prod_p = b['prod_p']
        L_sh = np.array([lookup_L(L, K, st, 'shock') for _ in range(len(ps))])
        L_no = np.array([lookup_L(L, K, st, 'normal') for _ in range(len(ps))])
        L_sh = np.clip(L_sh, 0.2, 10.0)
        L_no = np.clip(L_no, 0.2, 10.0)
        p_mix = prod_p * (ps * L_sh + (1.0 - ps) * L_no)
        p_mix = np.clip(p_mix, 1e-6, 1.0 - 1e-6)
        L_cell = np.array([lookup_L(L, K, st, 'cell', t, r)
                           for t, r in zip(fm['usage_tier'], fm['spread_regime'])])
        L_tier = np.array([lookup_L(L, K, st, 'tier', t) for t in fm['usage_tier']])
        p_static_reg = np.clip(prod_p * np.clip(L_cell, 0.2, 10.0), 1e-6, 1.0 - 1e-6)
        p_static_tier = np.clip(prod_p * np.clip(L_tier, 0.2, 10.0), 1e-6, 1.0 - 1e-6)
        nb = dict(b)
        nb.update({'p_shock': ps, 'p_mix': p_mix,
                   'p_static_regime': p_static_reg, 'p_static_tier': p_static_tier,
                   'features': fm})
        out.append(nb)
    return out


def score_prob(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    brier = (p - y) ** 2
    return ll, brier


def compare_models(bundles, model_key, baseline_key, fold, K, metric, seed):
    rows = [b for b in bundles if (K == 'pooled' or b['K'] == K)]
    if not rows:
        return None
    y = np.concatenate([b['hit_all'] for b in rows])
    pm = np.concatenate([b[model_key] for b in rows])
    pb = np.concatenate([b[baseline_key] for b in rows])
    gid = np.concatenate([b['gid'] for b in rows])
    date = np.concatenate([b['date'] for b in rows])
    ll_m, br_m = score_prob(y, pm)
    ll_b, br_b = score_prob(y, pb)
    if metric == 'log_loss':
        diff = ll_m - ll_b
        val_m, val_b = float(ll_m.mean()), float(ll_b.mean())
    else:
        diff = br_m - br_b
        val_m, val_b = float(br_m.mean()), float(br_b.mean())
    d = boot_mean_cluster(diff, date, seed)
    g = boot_mean_cluster(diff, gid, seed + 17)
    if d is None or g is None:
        return None
    p_one = float((1.0 + np.sum(d['draws'] >= 0)) / (B + 1.0))  # H0 diff >= 0 (mixture worse)
    p_gid = float((1.0 + np.sum(g['draws'] >= 0)) / (B + 1.0))
    return {
        'fold': fold, 'K': K, 'metric': metric,
        'model': model_key, 'baseline': baseline_key,
        'n': int(len(y)),
        'model_value': val_m, 'baseline_value': val_b,
        'diff_model_minus_baseline': d['point'],
        'diff_date_ci': d['ci'],
        'diff_gid_ci': g['ci'],
        'p_one_sided_improve_date': p_one,
        'p_one_sided_improve_gid': p_gid,
        'n_dates': d['n_clusters'], 'n_gids': g['n_clusters'],
        'improve_ci_both_lt_zero': bool(d['ci'][1] < 0 and g['ci'][1] < 0),
    }


def eval_top_decile_roi(bundles, key, fold, K, tau, gap_pool, seed, H=H_PRIMARY,
                        top_frac=0.10, selection='shock'):
    rows = [b for b in bundles if b['K'] == K]
    if not rows:
        return None
    # Concatenate arrays and also need per-leg gaps; build per-bundle alignment
    p_no = np.vstack([b['p_no'] for b in rows])
    y = np.concatenate([b['hit_all'] for b in rows])
    ps = np.concatenate([b['p_shock'] for b in rows])
    gids = np.concatenate([b['gid'] for b in rows])
    dates = np.concatenate([b['date'] for b in rows])
    tiers = np.concatenate([b['features']['usage_tier'].astype(str).to_numpy() for b in rows])
    rng = np.random.default_rng(seed)
    gaps = rng.choice(gap_pool, size=p_no.shape, replace=True)
    ask_eff = np.clip(p_no + gaps, 0.01, 0.99)
    gap_mat = ask_eff - p_no
    prod_ask = np.prod(ask_eff, axis=1)
    # selection
    if selection == 'shock':
        if len(ps) == 0:
            return None
        thr = np.quantile(ps, 1.0 - top_frac)
        keep_sel = ps >= thr - 1e-15
    elif selection == 'low_stable':
        keep_sel = tiers == 'low_stable'
    elif selection == 'all':
        keep_sel = np.ones(len(y), dtype=bool)
    else:
        raise ValueError(selection)
    keep_gap = gap_mat.max(axis=1) <= tau + 1e-12
    keep = keep_sel & keep_gap
    n_sel = int(keep_sel.sum())
    n = int(keep.sum())
    if n < 10:
        return {'fold': fold, 'K': K, 'selection': selection, 'tau': float(tau),
                'n_selected': n_sel, 'n': n, 'status': 'n_lt_10'}
    hit_k = y[keep]
    cost = prod_ask[keep] / H
    cost = cost + fee(cost, TAKER)
    res = eval_roi(hit_k, cost, dates[keep], gids[keep], seed + 101 * int(K) + int(tau * 100) + (0 if selection == 'shock' else 991))
    if res is None:
        return None
    # maker fee stress
    cost_m = prod_ask[keep] / H
    cost_m = cost_m + fee(cost_m, MAKER)
    roi_maker = float((hit_k.sum() - cost_m.sum()) / max(cost_m.sum(), 1e-12))
    res.update({
        'fold': fold, 'K': int(K), 'selection': selection, 'tau': float(tau),
        'H': float(H), 'n_selected': n_sel, 'n_total': int(len(y)),
        'retention_of_K': float(n / max(len(y), 1)),
        'roi_maker_stress': roi_maker,
        'mean_p_shock_selected': float(ps[keep].mean()) if selection == 'shock' else None,
        'mean_p_mix_selected': float(np.concatenate([b['p_mix'] for b in rows])[keep].mean()),
        'mean_prod_p_selected': float(np.concatenate([b['prod_p'] for b in rows])[keep].mean()),
    })
    return res


def build_f3_bundles(fwd, L, shock_model, all_pg_latest, thr, train_medians):
    d = fwd[(fwd.sport == 'NBA') & (fwd.date >= '2026-12-01') &
            (fwd.side.astype(str).str.upper() == 'NO') &
            fwd.market.isin(['points', 'rebounds', 'assists', 'threes'])].copy()
    d = d[np.isfinite(d.f_p_model) & np.isfinite(d.ask) & d.hit.isin([0, 1])]
    d = d.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    # latest historical player features by normalized name
    latest = all_pg_latest.set_index('player_norm')
    fwd_map = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}
    out = []
    for K in KS:
        for (gid, pk, side), g in d.groupby(['gid', 'player_key', 'side'], sort=False):
            if g.market.nunique() < K:
                continue
            g = g.drop_duplicates('market')
            for comb in itertools.combinations(g.itertuples(index=False), K):
                ms = sorted([r.market for r in comb])
                st_fwd = '+'.join(ms)
                st_base = '+'.join(fwd_map.get(m, m) for m in ms)
                p_no = np.array([float(r.f_p_model) for r in comb], float)
                ask = np.array([float(r.ask) for r in comb], float)
                hit = np.array([float(r.hit) for r in comb], float)
                prod_p = float(np.prod(p_no))
                hit_all = float(np.prod(hit))
                # stored as 1-element array so downstream concatenation is uniform

                pk_norm = str(pk).strip().lower()
                if pk_norm in latest.index:
                    fr = latest.loc[pk_norm]
                    if isinstance(fr, pd.DataFrame):
                        fr = fr.iloc[-1]
                    row = {
                        'min_mean': fr['min_mean'], 'min_cv': fr['min_cv'],
                        'shock_frac': fr['shock_frac'], 'pct_min24': fr['pct_min24'],
                        'p_pf36': fr['p_pf36'], 'starter_pf': fr['starter_pf'],
                        'abs_spread': train_medians['abs_spread'],
                        'b2b': 0.0, 'rest_days': train_medians['rest_days'],
                    }
                    known = True
                else:
                    row = {f: train_medians[f] for f in FEATURES}
                    known = False
                row['known_player'] = known
                row['gid'] = str(gid)
                row['date'] = str(comb[0].date)
                out.append({
                    'K': K, 'stat_tuple': st_fwd, 'stat_tuple_base': st_base,
                    'p_no': p_no, 'ask': ask, 'hit': hit, 'hit_all': np.array([hit_all], float),
                    'prod_p': np.array([prod_p], float), 'gid': np.array([str(gid)]), 'pid': pk_norm,
                    'date': np.array([str(comb[0].date)]), 'features': pd.DataFrame([row]),
                })
    # predictions
    modeled = []
    for b in out:
        fm = b['features'].copy()
        ps = predict_shock(shock_model, fm)
        ps = float(np.clip(ps[0], 1e-4, 1.0 - 1e-4))
        st = b['stat_tuple_base']
        K = b['K']
        L_sh = np.clip(lookup_L(L, K, st, 'shock'), 0.2, 10.0)
        L_no = np.clip(lookup_L(L, K, st, 'normal'), 0.2, 10.0)
        p_mix = float(np.clip(float(b['prod_p'][0]) * (ps * L_sh + (1 - ps) * L_no), 1e-6, 1.0 - 1e-6))
        nb = dict(b)
        nb.update({'p_shock': np.array([ps]), 'p_mix': np.array([p_mix]),
                   'features': fm})
        modeled.append(nb)
    return modeled


def eval_f3_roi(bundles, K, tau, seed, H=H_PRIMARY, top_frac=0.10):
    rows = [b for b in bundles if b['K'] == K]
    if not rows:
        return None
    p_no = np.vstack([b['p_no'] for b in rows])
    ask = np.vstack([b['ask'] for b in rows])
    y = np.concatenate([b['hit_all'] for b in rows])
    ps = np.concatenate([b['p_shock'] for b in rows])
    gids = np.concatenate([b['gid'] for b in rows])
    dates = np.concatenate([b['date'] for b in rows])
    gap_mat = ask - p_no  # real ask - fair model NO prob
    prod_ask = np.prod(ask, axis=1)
    thr = np.quantile(ps, 1.0 - top_frac)
    keep_sel = ps >= thr - 1e-15
    keep_gap = gap_mat.max(axis=1) <= tau + 1e-12
    keep = keep_sel & keep_gap
    if int(keep.sum()) < 5:
        return {'fold': 'F3_2026-27_Dec', 'K': K, 'selection': 'shock', 'tau': float(tau),
                'n_selected': int(keep_sel.sum()), 'n': int(keep.sum()), 'status': 'n_lt_5'}
    hit_k = y[keep]
    cost = prod_ask[keep] / H
    cost = cost + fee(cost, TAKER)
    res = eval_roi(hit_k, cost, dates[keep], gids[keep], seed)
    if res is None:
        return None
    cost_m = prod_ask[keep] / H
    cost_m = cost_m + fee(cost_m, MAKER)
    res.update({
        'fold': 'F3_2026-27_Dec', 'K': int(K), 'selection': 'shock', 'tau': float(tau),
        'H': float(H), 'n_selected': int(keep_sel.sum()), 'n_total': int(len(y)),
        'retention_of_K': float(keep.sum() / max(len(y), 1)),
        'roi_maker_stress': float((hit_k.sum() - cost_m.sum()) / max(cost_m.sum(), 1e-12)),
        'mean_p_shock_selected': float(ps[keep].mean()),
        'mean_p_mix_selected': float(np.concatenate([b['p_mix'] for b in rows])[keep].mean()),
        'mean_prod_p_selected': float(np.concatenate([b['prod_p'] for b in rows])[keep].mean()),
        'ask_eff': None,
    })
    return res


def run_frozen_eval(oos_rows, variant, note):
    eval_dir = HERE / 'fbq269_work' / 'eval'
    eval_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(oos_rows)
    if len(df) < 50:
        return {'variant': variant, 'status': 'too_few_rows', 'n': int(len(df))}
    preds = eval_dir / f'{variant}.csv'
    out = eval_dir / f'{variant}_metrics.json'
    df.to_csv(preds, index=False)
    cmd = [sys.executable, str(HERE / 'frozen_evaluator.py'), 'eval',
           '--preds', str(preds), '--study-id', STUDY, '--variant-id', variant,
           '--family', 'latent_minutes_shock_mixture', '--status', 'discard',
           '--liquidity', 'taker', '--stake', 'contract', '--bootstrap', '1000',
           '--note', note, '--out', str(out), '--no-log']
    try:
        proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            return {'variant': variant, 'status': 'error', 'returncode': proc.returncode,
                    'stderr': proc.stderr[-1000:], 'stdout': proc.stdout[-1000:]}
        obj = json.loads(proc.stdout)
        m = obj.get('metrics', {})
        res = {'variant': variant, 'status': 'ok',
               'n': m.get('n'), 'hit_rate': m.get('hit_rate'),
               'brier_model': m.get('brier_model'), 'brier_market': m.get('brier_market'),
               'brier_skill_vs_market': m.get('brier_skill_vs_market'),
               'log_loss_model': m.get('log_loss_model'),
               'log_loss_market': m.get('log_loss_market'),
               'roi_pre_fee': m.get('roi_pre_fee'),
               'roi_post_fee': m.get('roi_post_fee'),
               'roi_post_fee_ci_cluster': m.get('roi_post_fee_boot95_cluster'),
               'p_value_roi_post_fee_le0': m.get('p_value_roi_post_fee_le0'),
               'metrics_json': str(out.relative_to(HERE))}
        return res
    finally:
        try:
            preds.unlink()
        except FileNotFoundError:
            pass


def fmt_ci(ci, scale=100, digits=2):
    if ci is None or ci[0] is None or not np.isfinite(ci[0]):
        return 'NA'
    return f'[{ci[0]*scale:+.{digits}f}%, {ci[1]*scale:+.{digits}f}%]'


def fmt_ci_dec(ci, digits=4):
    if ci is None or ci[0] is None or not np.isfinite(ci[0]):
        return 'NA'
    return f'[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]'


def fmt_num(x, digits=4):
    if x is None or not np.isfinite(x):
        return 'NA'
    return f'{x:.{digits}f}'


def main():
    log('Loading base and forward data')
    base = load_base()
    fwd, gap_pool, gap_stats = load_forward_gap()
    log(f'Base rows {len(base)}; gap pool n={len(gap_pool)}')
    pg_all = player_game_table(base)

    fold_defs = {
        'F1_2024-25': {'train': ['2023-24'], 'test': '2024-25'},
        'F2_2025-26': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
    }
    all_folds = {}
    comparison_tests = []
    roi_cells = []
    oos_rows_mix, oos_rows_static = [], []
    registry_tests = []  # (label, fold, kind, p, extra_ref)

    for fi, (fold, fd) in enumerate(fold_defs.items()):
        log(f'Fold {fold}: train={fd["train"]} test={fd["test"]}')
        train_base = base[base.season.isin(fd['train'])].copy()
        test_base = base[base.season == fd['test']].copy()
        if set(train_base.gid.astype(str)) & set(test_base.gid.astype(str)):
            raise RuntimeError(f'gid overlap in {fold}')
        train_pg = pg_all[pg_all.season.isin(fd['train'])].copy()
        test_pg = pg_all[pg_all.season == fd['test']].copy()
        thr = thresholds_from_train(train_base)
        shock_model, tr_pg_fit = fit_shock_model(train_pg, SEED + 10 * fi)
        # classifier diagnostics
        test_fit = test_pg.dropna(subset=['shock']).copy()
        if len(test_fit):
            ps_diag = predict_shock(shock_model, test_fit)
            try:
                auc = float(roc_auc_score(test_fit['shock'].astype(int), ps_diag))
            except Exception:
                auc = None
        else:
            auc = None
        log(f'  shock model AUC(test diagnostic)={auc}')
        train_pg_tr = attach_tier_regime(train_pg, thr)
        test_pg_te = attach_tier_regime(test_pg, thr)
        train_bundles_raw = build_bundles(train_base, train_pg_tr, train_pg_tr)
        test_bundles_raw = build_bundles(test_base, test_pg_te, test_pg_te)
        L, train_bundle_df = compute_lift_tables(train_bundles_raw, thr)
        train_bundles = predict_bundle_models(train_bundles_raw, L, shock_model, thr)
        test_bundles = predict_bundle_models(test_bundles_raw, L, shock_model, thr)
        log(f'  bundles train={len(train_bundles)} test={len(test_bundles)}')
        fold_info = {
            'train_seasons': fd['train'], 'test_season': fd['test'],
            'feature_thresholds': thr,
            'shock_model_auc_test_diagnostic': auc,
            'n_train_player_games_fit': int(len(tr_pg_fit)),
            'n_test_player_games': int(len(test_pg)),
            'shock_rate_train_fit': float(tr_pg_fit['shock'].mean()) if len(tr_pg_fit) else None,
            'lift_tables_count': int(len(L)),
            'train_bundle_counts': {f'K{b["K"]}|{b["stat_tuple"]}': int(len(b['hit_all'])) for b in train_bundles},
            'test_bundle_counts': {f'K{b["K"]}|{b["stat_tuple"]}': int(len(b['hit_all'])) for b in test_bundles},
            'shock_rate_test_player_games': float(test_pg['shock'].mean()) if test_pg['shock'].notna().any() else None,
            'mean_p_shock_test': float(np.mean(np.concatenate([b['p_shock'] for b in test_bundles]))) if test_bundles else None,
        }

        # model comparisons
        for K in (2, 3, 4, 'pooled'):
            for metric in ('log_loss', 'brier'):
                for baseline in ('p_static_regime', 'p_static_tier'):
                    res = compare_models(test_bundles, 'p_mix', baseline, fold, K, metric,
                                         SEED + 1000 * (fi + 1) + 100 * (K if K != 'pooled' else 9) + (0 if metric == 'log_loss' else 7) + (0 if baseline == 'p_static_regime' else 31))
                    if res is None:
                        continue
                    comparison_tests.append(res)
                    registry_tests.append({
                        'kind': 'proper_score_diff', 'label': f'{fold}|K{K}|{metric}|vs_{baseline}',
                        'fold': fold, 'p_primary': res['p_one_sided_improve_date'],
                        'p_gid': res['p_one_sided_improve_gid'],
                    })

        # ROI top-decile shock risk and static low_stable comparisons
        for K in (2, 3, 4):
            for tau in TAUS:
                res_mix = eval_top_decile_roi(test_bundles, 'p_mix', fold, K, tau, gap_pool,
                                              SEED + 5000 + 100 * fi + 10 * K + int(tau * 100),
                                              selection='shock')
                if res_mix is not None:
                    res_mix['variant'] = 'mixture_top_decile_shock'
                    roi_cells.append(res_mix)
                    if 'p_date' in res_mix:
                        registry_tests.append({
                            'kind': 'roi_positive', 'label': f'{fold}|K{K}|tau{tau:.2f}|mixture_top_decile',
                            'fold': fold, 'p_primary': res_mix['p_date'], 'p_gid': res_mix['p_gid'],
                        })
                res_low = eval_top_decile_roi(test_bundles, 'p_mix', fold, K, tau, gap_pool,
                                              SEED + 7000 + 100 * fi + 10 * K + int(tau * 100),
                                              selection='low_stable')
                if res_low is not None:
                    res_low['variant'] = 'static_low_stable'
                    roi_cells.append(res_low)
                    if 'p_date' in res_low:
                        registry_tests.append({
                            'kind': 'roi_positive', 'label': f'{fold}|K{K}|tau{tau:.2f}|static_low_stable',
                            'fold': fold, 'p_primary': res_low['p_date'], 'p_gid': res_low['p_gid'],
                        })

        # OOS rows for frozen evaluator
        for b in test_bundles:
            n = len(b['hit_all'])
            for i in range(n):
                oos_rows_mix.append({
                    'outcome': int(b['hit_all'][i]), 'date': str(b['date'][i]),
                    'gid': str(b['gid'][i]), 'p_market': float(b['prod_p'][i]),
                    'p_model': float(b['p_mix'][i]),
                })
                oos_rows_static.append({
                    'outcome': int(b['hit_all'][i]), 'date': str(b['date'][i]),
                    'gid': str(b['gid'][i]), 'p_market': float(b['prod_p'][i]),
                    'p_model': float(b['p_static_regime'][i]),
                })

        all_folds[fold] = {'info': fold_info,
                           'best_comparisons': sorted(comparison_tests[-12:], key=lambda r: r['diff_model_minus_baseline'])[:8]}

    # F3 zero-refit Dec 2026 sanity check
    log('F3 Dec 2026 zero-refit sanity check')
    full_base = base.copy()
    full_pg = pg_all.copy()
    thr_all = thresholds_from_train(full_base)
    full_pg = attach_tier_regime(full_pg, thr_all)
    shock_model_all, tr_pg_all = fit_shock_model(full_pg, SEED + 999)
    train_bundles_all_raw = build_bundles(full_base, full_pg, full_pg)
    L_all, _ = compute_lift_tables(train_bundles_all_raw, thr_all)
    # latest features per normalized player name
    all_pg_latest = full_pg.sort_values(['date', 'gid']).drop_duplicates('player_norm', keep='last')
    train_medians = {f: float(full_pg[f].median()) for f in FEATURES}
    f3_bundles = build_f3_bundles(fwd, L_all, shock_model_all, all_pg_latest, thr_all, train_medians)
    f3_counts = {f'K{K}': int(sum(len(b['hit_all']) for b in f3_bundles if b['K'] == K)) for K in KS}
    log(f'  F3 NO bundles counts {f3_counts}')
    f3_roi = []
    for K in KS:
        for tau in TAUS:
            res = eval_f3_roi(f3_bundles, K, tau, SEED + 90000 + 10 * K + int(tau * 100))
            if res is not None:
                f3_roi.append(res)
                if 'p_date' in res:
                    registry_tests.append({
                        'kind': 'roi_positive', 'label': f'F3|K{K}|tau{tau:.2f}|mixture_top_decile',
                        'fold': 'F3_2026-27_Dec', 'p_primary': res['p_date'], 'p_gid': res['p_gid'],
                    })
    f3_summary = {
        'available_note': 'NBA Dec 2026 forward legs have no 2026-27 lagged minutes features. '
                          'Shock risk uses last-known 2025-26 player features mapped by normalized name '
                          '(unknown players imputed to training medians), abs_spread=training median, '
                          'rest_days=training median, b2b=0. Zero-refit model fitted on all historical '
                          'seasons (2023-24..2025-26); Dec outcomes are not used for fitting.',
        'counts_NO_bundles': f3_counts,
        'player_feature_coverage_known': float(np.mean([bool(b['features']['known_player'].iloc[0]) for b in f3_bundles])) if f3_bundles else None,
        'shock_model_auc_historical_fit': None,
        'roi_cells': f3_roi,
    }

    # Multiplicity adjustments across all registry tests
    if registry_tests:
        pvals = np.array([r['p_primary'] for r in registry_tests], float)
        qbh = bh_adjust(pvals)
        pholm = holm_adjust(pvals)
        pgid = np.array([r['p_gid'] for r in registry_tests], float)
        qbh_g = bh_adjust(pgid)
        pholm_g = holm_adjust(pgid)
        for i, r in enumerate(registry_tests):
            r['q_bh_date'] = float(qbh[i])
            r['p_holm_date'] = float(pholm[i])
            r['q_bh_gid'] = float(qbh_g[i])
            r['p_holm_gid'] = float(pholm_g[i])
    # attach multiplicity back to comparison tests and roi cells
    by_label = {r['label']: r for r in registry_tests}
    for c in comparison_tests:
        lab = f"{c['fold']}|K{c['K']}|{c['metric']}|vs_{c['baseline']}"
        rr = by_label.get(lab, {})
        c['q_bh_date'] = rr.get('q_bh_date')
        c['q_bh_gid'] = rr.get('q_bh_gid')
        c['p_holm_date'] = rr.get('p_holm_date')
        c['p_holm_gid'] = rr.get('p_holm_gid')
    for c in roi_cells:
        if c.get('variant') == 'mixture_top_decile_shock':
            lab = f"{c['fold']}|K{c['K']}|tau{c['tau']:.2f}|mixture_top_decile"
        else:
            lab = f"{c['fold']}|K{c['K']}|tau{c['tau']:.2f}|static_low_stable"
        rr = by_label.get(lab, {})
        c['q_bh_date'] = rr.get('q_bh_date')
        c['q_bh_gid'] = rr.get('q_bh_gid')
        c['p_holm_date'] = rr.get('p_holm_date')
        c['p_holm_gid'] = rr.get('p_holm_gid')
    for c in f3_roi:
        lab = f"F3|K{c['K']}|tau{c['tau']:.2f}|mixture_top_decile"
        rr = by_label.get(lab, {})
        c['q_bh_date'] = rr.get('q_bh_date')
        c['q_bh_gid'] = rr.get('q_bh_gid')

    # Gates
    # DEPLOYABLE FIX: mixture beats static usage-tier lift baseline on OOS log-loss & Brier
    # in BOTH F1 and F2, 95% CI < 0 and BH q <= 0.05.
    def comp_ok(c):
        return bool(c and c['improve_ci_both_lt_zero'] and
                    c['q_bh_date'] is not None and c['q_bh_date'] <= 0.05 and
                    c['q_bh_gid'] is not None and c['q_bh_gid'] <= 0.05)
    deploy_cells = {}
    for c in comparison_tests:
        if c['baseline'] != 'p_static_regime':
            continue
        key = (c['fold'], c['K'], c['metric'])
        deploy_cells[key] = comp_ok(c)
    deploy_gate = all(deploy_cells.get((fold, K, metric), False)
                      for fold in ('F1_2024-25', 'F2_2025-26')
                      for K in (2, 3, 4, 'pooled')
                      for metric in ('log_loss', 'brier'))
    # sensitivity: vs static_tier_only
    deploy_cells_tier_only = {}
    for c in comparison_tests:
        if c['baseline'] != 'p_static_tier':
            continue
        key = (c['fold'], c['K'], c['metric'])
        deploy_cells_tier_only[key] = comp_ok(c)
    deploy_gate_tier_only = all(deploy_cells_tier_only.get((fold, K, metric), False)
                                for fold in ('F1_2024-25', 'F2_2025-26')
                                for K in (2, 3, 4, 'pooled')
                                for metric in ('log_loss', 'brier'))

    # EDGE: top-decile shock-risk K=2/K=3 NO bundles positive post-fee ROI under H=0.7705 + ask-gap
    # in F1, F2 (CI > 0, BH q <= 0.05) and F3 non-negative.
    def roi_ok(c):
        if not c or 'roi' not in c:
            return False
        return bool(c['ci_both_positive'] and c['q_bh_date'] is not None and c['q_bh_date'] <= 0.05
                    and c['q_bh_gid'] is not None and c['q_bh_gid'] <= 0.05)
    edge_rows = []
    for K in (2, 3):
        for tau in TAUS:
            f1 = next((c for c in roi_cells if c['variant'] == 'mixture_top_decile_shock' and
                       c['fold'] == 'F1_2024-25' and c['K'] == K and abs(c['tau'] - tau) < 1e-12), None)
            f2 = next((c for c in roi_cells if c['variant'] == 'mixture_top_decile_shock' and
                       c['fold'] == 'F2_2025-26' and c['K'] == K and abs(c['tau'] - tau) < 1e-12), None)
            f3 = next((c for c in f3_roi if c['K'] == K and abs(c['tau'] - tau) < 1e-12), None)
            ok1, ok2 = roi_ok(f1), roi_ok(f2)
            f3_roi_v = f3.get('roi') if f3 and 'roi' in f3 else None
            f3_ok = bool(f3_roi_v is not None and f3_roi_v >= 0)
            edge_rows.append({
                'K': K, 'tau': tau, 'H': H_PRIMARY,
                'F1': f1, 'F2': f2, 'F3': f3,
                'F1_ok': ok1, 'F2_ok': ok2, 'F3_nonneg': f3_ok,
                'edge_pass': bool(ok1 and ok2 and f3_ok),
            })
    edge_gate = any(r['edge_pass'] for r in edge_rows)
    verdict = 'EDGE' if edge_gate else ('DEPLOYABLE FIX' if deploy_gate else 'NO EDGE')
    log(f'VERDICT={verdict} deploy={deploy_gate} deploy_tier_only={deploy_gate_tier_only} edge={edge_gate}')

    # Frozen evaluator on OOS primary mixture and static baseline
    log('Running frozen evaluator on OOS predictions')
    frozen_mix = run_frozen_eval(oos_rows_mix, 'fbq269_primary_mixture_oos_F1F2',
                                 'FBQ-269 OOS F1+F2 same-player NO K=2..4 bundles; shock mixture p_model')
    frozen_static = run_frozen_eval(oos_rows_static, 'fbq269_static_baseline_oos_F1F2',
                                    'FBQ-269 OOS F1+F2 same-player NO K=2..4 bundles; static bucket lift baseline')
    log(f'Frozen eval mixture={frozen_mix.get("status")} static={frozen_static.get("status")}')

    payload = {
        'study': STUDY, 'seed': SEED, 'B': B,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'hypothesis': 'A two-component latent minutes-shock mixture, with P(shock|X) fitted strictly on '
                      'lagged pregame features, isolates high shock-risk same-player NO bundles with '
                      'joint lift above static usage-tier buckets and positive post-fee ROI.',
        'data': {
            'base_rows': int(len(base)), 'base_seasons': {str(k): int(v) for k, v in base.season.value_counts().items()},
            'forward_gap_pool': gap_stats,
            'excluded_dates': list(EXCLUDED_MMDD),
            'folds': {'F1': 'train 2023-24 -> test 2024-25',
                      'F2': 'train 2023-24..2024-25 -> test 2025-26',
                      'F3': 'zero-refit Dec 2026 real-ask forward sanity check'},
        },
        'features': FEATURES,
        'H_primary': H_PRIMARY,
        'fees': {'taker': TAKER, 'maker_stress': MAKER},
        'folds_detail': all_folds,
        'model_comparisons_OOS': comparison_tests,
        'roi_cells_F1_F2': roi_cells,
        'f3_zero_refit': f3_summary,
        'edge_gate_rows': edge_rows,
        'registry_tests': registry_tests,
        'multiplicity_summary': {
            'n_tests': len(registry_tests),
            'n_bh_date_le_0.05': int(sum(1 for r in registry_tests if r.get('q_bh_date', 1) <= 0.05)),
            'n_holm_date_le_0.05': int(sum(1 for r in registry_tests if r.get('p_holm_date', 1) <= 0.05)),
        },
        'deployable_gate': bool(deploy_gate),
        'deployable_gate_static_tier_only_sensitivity': bool(deploy_gate_tier_only),
        'edge_gate': bool(edge_gate),
        'frozen_evaluator': {'primary_mixture': frozen_mix, 'static_baseline': frozen_static},
    }
    out_json = HERE / 'fbq269_latent_minutes_shock_mixture_same_player_no.json'
    out_json.write_text(json.dumps(payload, indent=1, default=str))
    log('Wrote JSON')

    write_markdown(payload)
    log('Wrote markdown')

    # Append 5-line summary to MASTER_FINDINGS.md (only once)
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-269 verified summary'
    if marker not in mf.read_text():
        # build concise verified numbers
        def find_comp(fold, K, metric, baseline='p_static_regime'):
            return next((c for c in comparison_tests if c['fold'] == fold and c['K'] == K
                         and c['metric'] == metric and c['baseline'] == baseline), None)
        c1 = find_comp('F1_2024-25', 'pooled', 'log_loss')
        c2 = find_comp('F2_2025-26', 'pooled', 'log_loss')
        b1 = find_comp('F1_2024-25', 'pooled', 'brier')
        b2 = find_comp('F2_2025-26', 'pooled', 'brier')
        lines = [
            marker,
            f"1. OOS proper-score comparison (mixture vs FBQ-248 static tier+spread bucket lift, F1/F2 pooled K=2..4): "
            f"log-loss diff F1 {c1['diff_model_minus_baseline']:+.4f} CI {fmt_ci_dec(c1['diff_date_ci'])} q {c1['q_bh_date']:.3f}, "
            f"F2 {c2['diff_model_minus_baseline']:+.4f} CI {fmt_ci_dec(c2['diff_date_ci'])} q {c2['q_bh_date']:.3f}; "
            f"Brier diff F1 {b1['diff_model_minus_baseline']:+.4f} CI {fmt_ci_dec(b1['diff_date_ci'])} q {b1['q_bh_date']:.3f}, "
            f"F2 {b2['diff_model_minus_baseline']:+.4f} CI {fmt_ci_dec(b2['diff_date_ci'])} q {b2['q_bh_date']:.3f}."
            if c1 and c2 and b1 and b2 else '1. Comparison cells unavailable.',
            f"2. Top-decile shock-risk ROI @H=0.7705 taker+ask-gap: " +
            (lambda e: (f"K=2 tau=1.00 F1 ROI {e['F1']['roi']*100:+.2f}% CI {fmt_ci(e['F1']['roi_date_ci'])} q {e['F1']['q_bh_date']:.3f}; "
                        f"F2 {e['F2']['roi']*100:+.2f}% CI {fmt_ci(e['F2']['roi_date_ci'])} q {e['F2']['q_bh_date']:.3f}; "
                        f"F3 {e['F3'].get('roi', float('nan'))*100:+.2f}%" if e['F1'] and e['F2'] else 'cell unavailable'))(
                next((r for r in edge_rows if r['K'] == 2 and abs(r['tau'] - 1.0) < 1e-12), {'F1': None, 'F2': None, 'F3': None})
            ) + '.',
            f"3. Mechanism: lagged pregame shock predictors {FEATURES}; test-fold shock AUC diagnostic "
            f"F1={all_folds['F1_2024-25']['info']['shock_model_auc_test_diagnostic']} "
            f"F2={all_folds['F2_2025-26']['info']['shock_model_auc_test_diagnostic']}; "
            f"F3 uses last-known 2025-26 player features (no 2026-27 lagged minutes in forward panel).",
            f"4. Multiplicity: {len(registry_tests)} tests, BH<=0.05 date {payload['multiplicity_summary']['n_bh_date_le_0.05']}, "
            f"Holm<=0.05 date {payload['multiplicity_summary']['n_holm_date_le_0.05']}; "
            f"DEPLOYABLE_FIX={bool(deploy_gate)} (tier-only sensitivity={bool(deploy_gate_tier_only)}), EDGE={bool(edge_gate)}.",
            f"5. Verdict: **{verdict}**; artifacts `fbq269_latent_minutes_shock_mixture_same_player_no.py`, `.json`, `.md`; "
            f"no DB opened, no bets/APIs/secrets, raw prediction dumps deleted.",
        ]
        with open(mf, 'a') as fh:
            fh.write('\n' + '\n'.join(lines) + '\n')
        log('Appended summary to MASTER_FINDINGS.md')


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-269: Latent Minutes-Shock Mixture Model for Same-Player NO Lift')
    A('')
    A(f"**Verdict: {P['verdict']}**")
    A('')
    A('Research only. Read-only derived files were used. No SQLite database was opened. '
      'No live orders/RFQs/APIs were called. No credential files were read. No git commit or push.')
    A('')
    A('## 1. Hypothesis')
    A('A two-component latent minutes-shock mixture:')
    A('')
    A('`P(all NO | X) = p_shock(X) * P(all NO | shock) + (1 - p_shock(X)) * prod_j P(NO_j | normal)`')
    A('')
    A('where `p_shock(X)` is fitted strictly from lagged pregame features (past games only): '
      f"`{', '.join(P['features'])}`. Shock label in training is realized `min_actual < 0.75 * lagged min_mean`. "
      'The mixture is compared with the FBQ-248 static usage-tier lift baseline on OOS joint log-loss and Brier, '
      'and top-decile shock-risk same-player NO bundles are tested for post-fee ROI under Kalshi taker fee, '
      '`H=0.7705`, and the FBQ-215/248 empirical NBA ask-gap distribution (F3 uses real asks).')
    A('')
    A('## 2. Data and fixed split')
    D = P['data']
    A(f"- `fs_nba_base.parquet`: {D['base_rows']:,} legs across seasons {D['base_seasons']}.")
    A(f"- F1: train 2023-24 -> test 2024-25. F2: train 2023-24..2024-25 -> test 2025-26. "
      f"Zero `gid` overlap; dates {D['excluded_dates']} excluded.")
    A('- F3: zero-refit Dec 2026 real-ask forward sanity check (`fs_parlay_forward_legs.parquet`). '
      'The forward panel has no 2026-27 lagged minutes features; F3 shock risk uses last-known 2025-26 '
      'player features by name and is therefore a secondary approximation.')
    gp = D['forward_gap_pool']
    A(f"- Ask-gap pool: {gp['source']}, n={gp['n_pool']:,}, dates {gp['date_min']}..{gp['date_max']}, "
      f"mean={fmt_num(gp['mean'], 4)}, median={fmt_num(gp['median'], 4)}, q90={fmt_num(gp['q90'], 4)}.")
    A('')
    A('## 3. Fold details')
    A('| Fold | Train seasons | Test season | Shock AUC (test diag) | Shock rate train fit | Mean p_shock test | Train bundles | Test bundles |')
    A('|---|---|---|---:|---:|---:|---:|---:|')
    for fold, v in P['folds_detail'].items():
        i = v['info']
        A(f"| {fold} | {', '.join(i['train_seasons'])} | {i['test_season']} | "
          f"{fmt_num(i['shock_model_auc_test_diagnostic'], 3)} | {fmt_num(i['shock_rate_train_fit'], 3)} | "
          f"{fmt_num(i['mean_p_shock_test'], 4)} | {sum(i['train_bundle_counts'].values()):,} | "
          f"{sum(i['test_bundle_counts'].values()):,} |")
    A('')
    A('## 4. OOS proper-score comparison: mixture vs static usage-tier lift')
    A('Difference is `mixture - static baseline`; negative means mixture is better. '
      'CIs are 95% cluster bootstrap (B=1,000) by date and game; p is one-sided for improvement; '
      'BH/Holm applied across all tests in the study.')
    A('| Fold | K | Metric | Baseline | n | Mixture | Baseline | Diff | Date CI | Game CI | q_BH date | q_BH gid |')
    A('|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|')
    for c in sorted(P['model_comparisons_OOS'], key=lambda x: (x['fold'], str(x['K']), x['metric'], x['baseline'])):
        if c['baseline'] != 'p_static_regime':
            continue
        A(f"| {c['fold']} | {c['K']} | {c['metric']} | static_tier+spread | {c['n']:,} | "
          f"{c['model_value']:.4f} | {c['baseline_value']:.4f} | {c['diff_model_minus_baseline']:+.4f} | "
          f"{fmt_ci_dec(c['diff_date_ci'])} | {fmt_ci_dec(c['diff_gid_ci'])} | "
          f"{fmt_num(c['q_bh_date'], 3)} | {fmt_num(c['q_bh_gid'], 3)} |")
    A('')
    A(f"Static tier-only baseline sensitivity (all 24 fold/K/metric cells pass): "
      f"**{bool(P['deployable_gate_static_tier_only_sensitivity'])}**.")
    A('')
    A('## 5. Top-decile shock-risk NO bundle ROI (F1/F2, H=0.7705, taker fee + ask-gap)')
    A('Top decile = top 10% of test bundles of each K by predicted `p_shock(X)`. '
      '`tau=1.00` means no ask-gap cap; other tau cap `max_i(ask_i - p_no_i) <= tau`. '
      'Cost = product of ask legs / H + exact taker fee `ceil(0.07*p*(1-p)*100)/100`. '
      'Static low_stable cells use the same ask-gap injection for comparison.')
    A('| Fold | K | Variant | tau | n | ROI | Date CI | Game CI | q_BH date | q_BH gid | maker ROI |')
    A('|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|')
    for c in sorted(P['roi_cells_F1_F2'], key=lambda x: (x['fold'], x['K'], x['variant'], x['tau'])):
        if 'roi' not in c:
            continue
        A(f"| {c['fold']} | {c['K']} | {c['variant']} | {c['tau']:.2f} | {c['n']} | "
          f"{c['roi']*100:+.2f}% | {fmt_ci(c['roi_date_ci'])} | {fmt_ci(c['roi_gid_ci'])} | "
          f"{fmt_num(c.get('q_bh_date'), 3)} | {fmt_num(c.get('q_bh_gid'), 3)} | "
          f"{c['roi_maker_stress']*100:+.2f}% |")
    A('')
    A('## 6. Pass/Fail gate cells (K=2,3 top-decile shock risk)')
    A('| K | tau | F1 ROI [date CI] q | F2 ROI [date CI] q | F3 ROI [date CI] | F1 ok | F2 ok | F3 non-neg | edge pass |')
    A('|---:|---:|---|---|---|---|---|---|---|')
    for r in P['edge_gate_rows']:
        f1, f2, f3 = r['F1'], r['F2'], r['F3']
        def cell(x):
            if not x or 'roi' not in x:
                return 'n/a'
            return f"{x['roi']*100:+.2f}% {fmt_ci(x['roi_date_ci'])} q {fmt_num(x.get('q_bh_date'), 3)}"
        f3s = (f"{f3['roi']*100:+.2f}% {fmt_ci(f3['roi_date_ci'])}" if f3 and 'roi' in f3 else 'n/a')
        A(f"| {r['K']} | {r['tau']:.2f} | {cell(f1)} | {cell(f2)} | {f3s} | "
          f"{r['F1_ok']} | {r['F2_ok']} | {r['F3_nonneg']} | {r['edge_pass']} |")
    A('')
    A('## 7. F3 zero-refit Dec 2026 real-ask sanity check')
    F3 = P['f3_zero_refit']
    A(f"- {F3['available_note']}")
    A(f"- NO bundle counts: {F3['counts_NO_bundles']}; known-player feature coverage: "
      f"{fmt_num(F3['player_feature_coverage_known'], 3)}.")
    A('| K | tau | n_selected | n | ROI | Date CI | Game CI | maker ROI |')
    A('|---:|---:|---:|---:|---:|---|---|---:|')
    for c in F3['roi_cells']:
        if 'roi' not in c:
            A(f"| {c['K']} | {c['tau']:.2f} | {c.get('n_selected')} | {c.get('n')} | n/a | n/a | n/a | n/a |")
        else:
            A(f"| {c['K']} | {c['tau']:.2f} | {c['n_selected']} | {c['n']} | {c['roi']*100:+.2f}% | "
              f"{fmt_ci(c['roi_date_ci'])} | {fmt_ci(c['roi_gid_ci'])} | {c['roi_maker_stress']*100:+.2f}% |")
    A('')
    A('## 8. Frozen evaluator and multiplicity')
    fe = P['frozen_evaluator']
    A(f"- Frozen evaluator OOS F1+F2 primary mixture: {fe['primary_mixture']}")
    A(f"- Frozen evaluator OOS F1+F2 static baseline: {fe['static_baseline']}")
    A(f"- Total tests in BH/Holm registry: {P['multiplicity_summary']['n_tests']}; "
      f"BH<=0.05 date: {P['multiplicity_summary']['n_bh_date_le_0.05']}; "
      f"Holm<=0.05 date: {P['multiplicity_summary']['n_holm_date_le_0.05']}.")
    A('')
    A('## 9. Verdict')
    A(f"**{P['verdict']}** — DEPLOYABLE_FIX={bool(P['deployable_gate'])} "
      f"(static tier-only sensitivity={bool(P['deployable_gate_static_tier_only_sensitivity'])}), "
      f"EDGE={bool(P['edge_gate'])}.")
    A('')
    A('Limitations: F3 lacks 2026-27 lagged minutes features and uses last-known 2025-26 player features; '
      'historical ask-gap is injected from the NBA forward panel distribution rather than observed historical '
      'Kalshi combo asks; same-player bundles overlap within player-games; cluster bootstrap accounts for '
      'game/date dependence only; outcome of realized minutes shock is used only as a training label.')
    (HERE / 'fbq269_latent_minutes_shock_mixture_same_player_no.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
