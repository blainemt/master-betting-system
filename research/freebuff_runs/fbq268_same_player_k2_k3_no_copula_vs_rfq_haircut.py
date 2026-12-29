#!/usr/bin/env python3
"""FBQ-268: Same-Player Cross-Stat K=2 & K=3 NO Lower-Tail Copula Pricing
(pts+reb, pts+ast, pts+tpm, reb+ast, reb+tpm, ast+tpm and 4 K=3 triples)
vs Exact Empirical Kalshi RFQ Haircut (H=0.7705).

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  research/freebuff_runs/fbq248_same_player_sgp_ask_gap_capped_frontier.json (context only)
  data/real_kalshi_combos.jsonl NOT opened here (summary already in FBQ-248)

Outputs only inside research/freebuff_runs/:
  fbq268_same_player_k2_k3_no_copula_vs_rfq_haircut.py
  fbq268_same_player_k2_k3_no_copula_vs_rfq_haircut.json
  fbq268_same_player_k2_k3_no_copula_vs_rfq_haircut.md
No SQLite opened, no bets, no credentials, no git push.
"""
from __future__ import annotations

import itertools
import json
import math
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.stats import t as student_t, chi2, multivariate_normal
from scipy.optimize import minimize_scalar

HERE = Path('/workspace/master-betting/research/freebuff_runs')
STUDY = 'FBQ-268'
SEED = 268
B = 1000
F_FRAC = 0.01
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
T0 = time.time()
STATS = ('pts', 'reb', 'ast', 'tpm')
K2_TUPLES = [tuple(c) for c in itertools.combinations(STATS, 2)]
K3_TUPLES = [tuple(c) for c in itertools.combinations(STATS, 3)]
ALL_TUPLES = K2_TUPLES + K3_TUPLES
TIERS = ['high_stable', 'low_stable', 'all']
COPULAS = ['gaussian', 'student_t', 'clayton', 'survival_gumbel']
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}


def log(msg):
    print(f'[{time.time()-T0:7.1f}s] {msg}', flush=True)


def shash(s):
    return zlib.crc32(str(s).encode()) % 100000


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


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


# ===========================================================================
# Copula math (equicorrelation for Gaussian / Student-t; exchangeable closed
# forms for Clayton and rotated (Survival) Gumbel).
# ===========================================================================
def gh_nodes(n):
    x, w = np.polynomial.hermite.hermgauss(n)
    return np.sqrt(2.0) * x, w / np.sqrt(np.pi)


W_N, WT_N = gh_nodes(40)
W_T, WT_T = gh_nodes(20)
M_T = 16
NU_GRID = [2.0, 3.0, 5.0, 10.0, 30.0]
_VNODE_CACHE = {}


def v_nodes(nu):
    key = float(nu)
    if key not in _VNODE_CACHE:
        _VNODE_CACHE[key] = chi2.ppf((np.arange(M_T) + 0.5) / M_T, df=nu)
    return _VNODE_CACHE[key]


def bvn_pos(a, b, rho):
    """Bivariate normal CDF for arrays a,b with rho in [0,1)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if rho <= 0:
        return ndtr(a) * ndtr(b)
    if rho >= 0.9999:
        return ndtr(np.minimum(a, b))
    sr = math.sqrt(rho)
    s = math.sqrt(1.0 - rho)
    A = (a[:, None] - sr * W_N[None, :]) / s
    B = (b[:, None] - sr * W_N[None, :]) / s
    return (ndtr(A) * ndtr(B) * WT_N[None, :]).sum(axis=1)


def bvn(a, b, rho):
    if rho >= 0:
        return bvn_pos(a, b, rho)
    return np.clip(ndtr(a) - bvn_pos(a, -b, -rho), 1e-12, 1 - 1e-12)


def gaussian_cdf(u, rho):
    K = u.shape[1]
    a = ndtri(np.clip(u, 1e-7, 1 - 1e-7))
    if K == 2:
        return np.clip(bvn(a[:, 0], a[:, 1], rho), 1e-9, 1 - 1e-9)
    # K=3 equicorrelation rho >= 0
    sr = math.sqrt(max(rho, 0.0))
    s = math.sqrt(max(1.0 - rho, 1e-6))
    A = (a[:, None, :] - sr * W_N[None, :, None]) / s
    vals = ndtr(A).prod(axis=2)
    return np.clip(vals @ WT_N, 1e-9, 1 - 1e-9)


def t_pair_pos(t1, t2, rho, nu):
    """P(T1<=t1,T2<=t2; corr rho>=0, df nu) via chi-square scale mixture."""
    vn = v_nodes(nu)
    scale = np.sqrt(vn / nu)
    a = t1[:, None] * scale[None, :]
    b = t2[:, None] * scale[None, :]
    sr = math.sqrt(rho)
    s = math.sqrt(max(1.0 - rho, 1e-6))
    A = (a[:, :, None] - sr * W_T[None, None, :]) / s
    B = (b[:, :, None] - sr * W_T[None, None, :]) / s
    vals = ndtr(A) * ndtr(B)
    qv = (vals * WT_T[None, None, :]).sum(axis=2)
    return qv.mean(axis=1)


def t_pair_cdf(t1, t2, rho, nu):
    if rho >= 0:
        return np.clip(t_pair_pos(t1, t2, rho, nu), 1e-9, 1 - 1e-9)
    marg = student_t.cdf(t1, nu)
    return np.clip(marg - t_pair_pos(t1, -t2, -rho, nu), 1e-9, 1 - 1e-9)


def t_triple_cdf(u, rho, nu, tq=None):
    if tq is None:
        tq = student_t.ppf(np.clip(u, 1e-7, 1 - 1e-7), nu)
    vn = v_nodes(nu)
    scale = np.sqrt(vn / nu)
    a = tq[:, None, :] * scale[None, :, None]  # n,M,3
    sr = math.sqrt(max(rho, 0.0))
    s = math.sqrt(max(1.0 - rho, 1e-6))
    A = (a[:, :, None, :] - sr * W_T[None, None, :, None]) / s
    vals = ndtr(A).prod(axis=3)
    q = (vals * WT_T[None, None, :]).sum(axis=2).mean(axis=1)
    return np.clip(q, 1e-9, 1 - 1e-9)


def clayton_cdf(u, theta):
    K = u.shape[1]
    uc = np.clip(u, 1e-7, 1 - 1e-7)
    s = np.power(uc, -theta).sum(axis=1) - (K - 1.0)
    s = np.maximum(s, 1e-9)
    return np.clip(np.power(s, -1.0 / theta), 1e-9, 1 - 1e-9)


def _gumbel_cg(u, theta):
    uc = np.clip(u, 1e-7, 1 - 1e-7)
    if uc.ndim == 1:
        uc = uc[:, None]
    terms = np.power(-np.log(uc), theta)
    s = terms.sum(axis=1)
    return np.exp(-np.power(s, 1.0 / theta))


def survival_gumbel_cdf(u, theta):
    K = u.shape[1]
    uc = np.clip(u, 1e-7, 1 - 1e-7)
    if K == 2:
        cg = _gumbel_cg(1.0 - uc, theta)
        q = uc[:, 0] + uc[:, 1] - 1.0 + cg
    else:
        c12 = _gumbel_cg(np.stack([1 - uc[:, 0], 1 - uc[:, 1]], axis=1), theta)
        c13 = _gumbel_cg(np.stack([1 - uc[:, 0], 1 - uc[:, 2]], axis=1), theta)
        c23 = _gumbel_cg(np.stack([1 - uc[:, 1], 1 - uc[:, 2]], axis=1), theta)
        c123 = _gumbel_cg(1.0 - uc, theta)
        q = uc.sum(axis=1) - 2.0 + c12 + c13 + c23 - c123
    return np.clip(q, 1e-9, 1 - 1e-9)


def predict_joint(params, p):
    cop = params['copula']
    u = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    K = u.shape[1]
    if cop == 'gaussian':
        return gaussian_cdf(u, params['rho'])
    if cop == 'student_t':
        nu, rho = params['nu'], params['rho']
        if K == 2:
            tq = student_t.ppf(u, nu)
            return t_pair_cdf(tq[:, 0], tq[:, 1], rho, nu)
        return t_triple_cdf(u, rho, nu)
    if cop == 'clayton':
        return clayton_cdf(u, params['theta'])
    if cop == 'survival_gumbel':
        return survival_gumbel_cdf(u, params['theta'])
    raise ValueError(cop)


def binary_ll(q, y):
    q = np.clip(q, 1e-7, 1 - 1e-7)
    return float(np.sum(y * np.log(q) + (1.0 - y) * np.log(1.0 - q)))


def fit_copula(copula, p, hit):
    """Fit one exchangeable copula on binary NO joint outcomes (train only).
    K=2: exact bivariate likelihood. K=3: pairwise composite likelihood over
    the 3 pairs with shared parameter(s)."""
    u = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    h = np.asarray(hit, float)
    n, K = u.shape
    if n < 50:
        # fallback independence
        if copula == 'gaussian':
            return {'copula': 'gaussian', 'rho': 0.0, 'n_train': int(n), 'fallback': True}
        if copula == 'student_t':
            return {'copula': 'student_t', 'rho': 0.0, 'nu': 30.0, 'n_train': int(n), 'fallback': True}
        if copula == 'clayton':
            return {'copula': 'clayton', 'theta': 0.02, 'n_train': int(n), 'fallback': True}
        return {'copula': 'survival_gumbel', 'theta': 1.0001, 'n_train': int(n), 'fallback': True}
    if K == 2:
        pairs = [(0, 1)]
    else:
        pairs = [(0, 1), (0, 2), (1, 2)]
    y_pairs = [h[:, j] * h[:, k] for j, k in pairs]

    if copula == 'gaussian':
        bounds = (-0.9, 0.95) if K == 2 else (0.0, 0.95)
        a = ndtri(u)

        def obj(rho):
            if K == 2:
                q = np.clip(bvn(a[:, 0], a[:, 1], rho), 1e-7, 1 - 1e-7)
                return -binary_ll(q, y_pairs[0])
            tot = 0.0
            for (j, k), y in zip(pairs, y_pairs):
                q = np.clip(bvn_pos(a[:, j], a[:, k], max(rho, 0.0)), 1e-7, 1 - 1e-7)
                tot += binary_ll(q, y)
            return -tot
        res = minimize_scalar(obj, bounds=bounds, method='bounded',
                              options={'xatol': 1e-3, 'maxiter': 20})
        return {'copula': 'gaussian', 'rho': float(res.x), 'n_train': int(n),
                'neg_ll': float(res.fun), 'fallback': False}

    if copula == 'clayton':
        def obj(theta):
            if K == 2:
                q = clayton_cdf(u, theta)
                return -binary_ll(q, y_pairs[0])
            tot = 0.0
            for (j, k), y in zip(pairs, y_pairs):
                q = clayton_cdf(u[:, [j, k]], theta)
                tot += binary_ll(q, y)
            return -tot
        res = minimize_scalar(obj, bounds=(0.01, 15.0), method='bounded',
                              options={'xatol': 2e-3, 'maxiter': 25})
        return {'copula': 'clayton', 'theta': float(res.x), 'n_train': int(n),
                'neg_ll': float(res.fun), 'fallback': False}

    if copula == 'survival_gumbel':
        bounds = (1.0005, 15.0)

        def obj(theta):
            if K == 2:
                q = survival_gumbel_cdf(u, theta)
                return -binary_ll(q, y_pairs[0])
            tot = 0.0
            for (j, k), y in zip(pairs, y_pairs):
                q = survival_gumbel_cdf(u[:, [j, k]], theta)
                tot += binary_ll(q, y)
            return -tot
        res = minimize_scalar(obj, bounds=bounds, method='bounded',
                              options={'xatol': 2e-3, 'maxiter': 25})
        return {'copula': 'survival_gumbel', 'theta': float(res.x), 'n_train': int(n),
                'neg_ll': float(res.fun), 'fallback': False}

    if copula == 'student_t':
        best = None
        rho_bounds = (-0.85, 0.95) if K == 2 else (0.0, 0.95)
        for nu in NU_GRID:
            tq = student_t.ppf(u, nu)
            if K == 2:
                t1, t2 = tq[:, 0], tq[:, 1]

                def obj(rho):
                    q = t_pair_cdf(t1, t2, rho, nu)
                    return -binary_ll(q, y_pairs[0])
            else:
                def obj(rho):
                    tot = 0.0
                    for (j, k), y in zip(pairs, y_pairs):
                        q = t_pair_cdf(tq[:, j], tq[:, k], rho, nu)
                        tot += binary_ll(q, y)
                    return -tot
            res = minimize_scalar(obj, bounds=rho_bounds, method='bounded',
                                  options={'xatol': 2e-2, 'maxiter': 10})
            val = float(res.fun)
            if best is None or val < best[0]:
                best = (val, float(nu), float(res.x))
        return {'copula': 'student_t', 'rho': best[2], 'nu': best[1],
                'n_train': int(n), 'neg_ll': best[0], 'fallback': False}
    raise ValueError(copula)


# ===========================================================================
# Data loading and ticket construction
# ===========================================================================
def load_hist():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over',
            'min_mean', 'pct_min24', 'spread_proxy_home', 'player']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['date'] = b['date_et'].astype(str)
    b = b[~b['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    b = b[b['stat'].isin(STATS)]
    meta = b.groupby(['gid', 'pid', 'date']).agg(
        season=('season', 'first'), min_mean=('min_mean', 'first'),
        pct_min24=('pct_min24', 'first'),
        spread_proxy_home=('spread_proxy_home', 'first'),
        player=('player', 'first')).reset_index()
    pv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='nv_over', aggfunc='first')
    hv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='over', aggfunc='first')
    pv = pv.rename(columns={s: f'p_{s}' for s in pv.columns})
    hv = hv.rename(columns={s: f'h_{s}' for s in hv.columns})
    wide = meta.merge(pv.reset_index(), on=['gid', 'pid', 'date'], how='left')
    wide = wide.merge(hv.reset_index(), on=['gid', 'pid', 'date'], how='left')
    # NO-side model fair prob and NO-side outcome
    for s in STATS:
        wide[f'pn_{s}'] = 1.0 - wide[f'p_{s}']
        wide[f'hn_{s}'] = 1.0 - wide[f'h_{s}']
    return wide


def load_gap_pool():
    fwd = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet')
    fwd['date'] = fwd['date'].astype(str)
    fwd = fwd[~fwd['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    n = fwd[(fwd.sport == 'NBA') & (fwd.date >= '2026-12-01')].copy()
    n = n[np.isfinite(n.ask) & np.isfinite(n.f_p_model) & n.hit.isin([0, 1])]
    gap = (n['ask'] - n['f_p_model']).to_numpy(float)
    return fwd, gap


def build_hist_tickets(wide):
    """Return dict key=(K, stat_tuple) -> arrays for all seasons."""
    out = {}
    for tup in ALL_TUPLES:
        K = len(tup)
        need = [f'pn_{s}' for s in tup] + [f'hn_{s}' for s in tup]
        sub = wide.dropna(subset=need).copy()
        p = sub[[f'pn_{s}' for s in tup]].to_numpy(float)
        hit = sub[[f'hn_{s}' for s in tup]].to_numpy(float)
        out[(K, '+'.join(tup))] = {
            'K': K, 'stat_tuple': '+'.join(tup), 'tup': tup,
            'p': p, 'hit': hit,
            'season': sub['season'].to_numpy(str),
            'dates': sub['date'].to_numpy(str),
            'gids': sub['gid'].to_numpy(str),
            'min_mean': sub['min_mean'].to_numpy(float),
            'pct_min24': sub['pct_min24'].to_numpy(float),
            'abs_spread': np.abs(sub['spread_proxy_home'].to_numpy(float)),
            'n': len(sub),
        }
    return out


def fold_thresholds(wide, train_seasons):
    tr = wide[wide.season.isin(train_seasons)]
    return {
        'min_mean_median': float(tr['min_mean'].median()),
        'pct_min24_median': float(tr['pct_min24'].median()),
        'abs_spread_median': float(np.abs(tr['spread_proxy_home']).median()),
    }


def tier_labels(tickets, thr):
    mm = tickets['min_mean']
    pm = tickets['pct_min24']
    hi = (mm >= thr['min_mean_median']) & (pm >= thr['pct_min24_median'])
    tier = np.where(hi, 'high_stable', 'low_stable')
    # rows with NaN features are folded into low_stable and flagged in summary
    bad = ~np.isfinite(mm) | ~np.isfinite(pm)
    if bad.any():
        tier = np.where(bad, 'low_stable', tier)
    spread = np.where(tickets['abs_spread'] <= thr['abs_spread_median'], 'close', 'wide')
    return tier, spread


def build_f3_tickets(fwd):
    d = fwd[(fwd.sport == 'NBA') & (fwd.date >= '2026-12-01')].copy()
    d['stat'] = d['market'].map(FWD_MAP)
    d = d[d['stat'].notna()]
    d = d[d['side'] == 'NO']
    d = d[np.isfinite(d.f_p_model) & np.isfinite(d.ask) & d.hit.isin([0, 1])]
    d = d.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    d['date'] = d['date'].astype(str)
    pv = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='f_p_model', aggfunc='first')
    av = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='ask', aggfunc='first')
    hv = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='hit', aggfunc='first')
    out = {}
    for tup in ALL_TUPLES:
        need = [s for s in tup if s in pv.columns]
        if len(need) < len(tup):
            continue
        sub_p = pv[list(tup)].dropna()
        if len(sub_p) == 0:
            continue
        idx = sub_p.index
        p = sub_p.to_numpy(float)
        hit = hv.loc[idx, list(tup)].to_numpy(float)
        ask = av.loc[idx, list(tup)].to_numpy(float)
        out[(len(tup), '+'.join(tup))] = {
            'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
            'p': p, 'hit': hit, 'ask': ask,
            'dates': idx.get_level_values('date').to_numpy(str),
            'gids': idx.get_level_values('gid').to_numpy(str),
            'player_key': idx.get_level_values('player_key').to_numpy(str),
            'n': len(p),
        }
    return out, d


def build_player_tier_map(wide, thr):
    """Latest historical player profile -> tier for F3 mapping using fold thresholds."""
    w = wide.dropna(subset=['min_mean', 'pct_min24']).sort_values('date')
    last = w.groupby(w['player'].astype(str).str.strip().str.lower()).tail(1)
    mp = {}
    for _, r in last.iterrows():
        key = str(r['player']).strip().lower()
        hi = (r['min_mean'] >= thr['min_mean_median']) and (r['pct_min24'] >= thr['pct_min24_median'])
        mp[key] = 'high_stable' if hi else 'low_stable'
    return mp


def inject_ask(p, gap_pool, seed):
    rng = np.random.default_rng(seed)
    n, K = p.shape
    g = rng.choice(gap_pool, size=(n, K), replace=True)
    return np.clip(p + g, 0.01, 0.99)


# ===========================================================================
# Bootstrap + metrics
# ===========================================================================
def boot_roi(hit_all, cost, clusters, seed, B=B):
    n = len(hit_all)
    if n == 0:
        return None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    r = hit_all / np.maximum(cost, 1e-12) - 1.0
    lw = np.log1p(np.maximum(F_FRAC * r, -0.999999))
    S = np.column_stack([
        np.bincount(codes, minlength=ncl),
        np.bincount(codes, weights=hit_all, minlength=ncl),
        np.bincount(codes, weights=cost, minlength=ncl),
        np.bincount(codes, weights=lw, minlength=ncl),
    ])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    T = counts @ S
    cnt = np.maximum(T[:, 0], 1.0)
    roi_b = (T[:, 1] - T[:, 2]) / np.maximum(T[:, 2], 1e-12)
    log_b = T[:, 3] / cnt
    point_roi = float((hit_all.sum() - cost.sum()) / max(cost.sum(), 1e-12))
    point_log = float(lw.mean())
    return {
        'n': int(n), 'n_clusters': int(ncl),
        'roi': point_roi,
        'roi_ci': [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))],
        'p_roi': float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0)),
        'log_wealth_f01': point_log,
        'log_ci': [float(np.percentile(log_b, 2.5)), float(np.percentile(log_b, 97.5))],
    }


def eval_roi_cell(hit_all, cost, dates, gids, seed):
    if len(hit_all) < 30:
        return None
    d = boot_roi(hit_all, cost, dates, seed)
    g = boot_roi(hit_all, cost, gids, seed + 17)
    out = {
        'n': int(len(hit_all)),
        'roi': d['roi'],
        'roi_date_ci': d['roi_ci'],
        'roi_gid_ci': g['roi_ci'],
        'p_date': d['p_roi'],
        'p_gid': g['p_roi'],
        'p_max': max(d['p_roi'], g['p_roi']),
        'log_wealth_f01': d['log_wealth_f01'],
        'log_date_ci': d['log_ci'],
        'pass_ci_both': bool(d['roi_ci'][0] > 0 and g['roi_ci'][0] > 0),
    }
    return out


def boot_mean_diff(diff, clusters, seed, B=B):
    n = len(diff)
    if n == 0:
        return None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    S = np.bincount(codes, weights=diff, minlength=ncl)
    C = np.bincount(codes, minlength=ncl).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    T = counts @ S
    N = counts @ C
    boot = T / np.maximum(N, 1.0)
    return {
        'point': float(diff.mean()),
        'ci': [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
        'p_better': float((1.0 + np.sum(boot >= 0)) / (B + 1.0)),  # alt: diff < 0
    }


def eval_paired_loss(loss_a, loss_b, dates, gids, seed):
    diff = loss_a - loss_b
    d = boot_mean_diff(diff, dates, seed)
    g = boot_mean_diff(diff, gids, seed + 19)
    return {
        'n': int(len(diff)),
        'point_diff': d['point'],
        'diff_date_ci': d['ci'],
        'diff_gid_ci': g['ci'],
        'p_date': d['p_better'],
        'p_gid': g['p_better'],
        'p_max': max(d['p_better'], g['p_better']),
        'beats_ci_both': bool(d['point'] < 0 and d['ci'][1] < 0 and g['ci'][1] < 0),
    }


def brier(y, q):
    q = np.clip(q, 1e-7, 1 - 1e-7)
    return (y - q) ** 2


def logloss(y, q):
    q = np.clip(q, 1e-7, 1 - 1e-7)
    return -(y * np.log(q) + (1 - y) * np.log(1 - q))


def cost_from_prod(prod_ask, H):
    c = prod_ask / H
    return c + fee(c)


def h_crit_curve(hit_all, prod_ask):
    """Smallest H where mean fee-inclusive cost <= mean hit (positive ROI above)."""
    if len(hit_all) == 0:
        return None
    mh = float(np.mean(hit_all))
    if mh <= 0:
        return None
    hs = np.logspace(-1, 2, 400)
    # vectorize cost evaluation across H grid
    c = prod_ask[:, None] / hs[None, :]
    costs = c + fee(c)
    mc = costs.mean(axis=0)
    diff = mc - mh
    idx = np.where(diff <= 0)[0]
    if len(idx) == 0:
        return None
    i = int(idx[0])
    if i == 0:
        return float(hs[0])
    h0, h1 = hs[i - 1], hs[i]
    d0, d1 = diff[i - 1], diff[i]
    if abs(d1 - d0) < 1e-15:
        return float(h1)
    return float(h0 + (h1 - h0) * (-d0) / (d1 - d0))


# ===========================================================================
# Main study
# ===========================================================================
def main():
    log('Loading historical NBA base and F3 forward legs')
    wide = load_hist()
    fwd, gap_pool = load_gap_pool()
    hist_tickets = build_hist_tickets(wide)
    f3_tickets, f3_legs = build_f3_tickets(fwd)
    log(f'Historical tuples: {len(hist_tickets)}; F3 tuples: {len(f3_tickets)}; gap pool n={len(gap_pool)}')
    gap_stats = {
        'pool_n': int(len(gap_pool)),
        'mean': float(np.mean(gap_pool)),
        'median': float(np.median(gap_pool)),
        'q25': float(np.percentile(gap_pool, 25)),
        'q75': float(np.percentile(gap_pool, 75)),
        'q90': float(np.percentile(gap_pool, 90)),
        'source': 'fs_parlay_forward_legs NBA Dec2026 ask - f_p_model',
    }
    log(f'Gap pool stats: {gap_stats}')

    folds = {
        'F1': {'train': ['2023-24'], 'test': '2024-25'},
        'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
    }

    all_roi_tests = []       # F1/F2 ROI records for multiplicity
    all_loss_tests = []      # F1/F2 Brier/logloss comparisons
    cell_rows = []           # compact per-fold cell metrics + fits
    f3_rows = []
    fold_thr_store = {}

    for fold_name, fdef in folds.items():
        log(f'===== Fold {fold_name}: train {fdef["train"]} -> test {fdef["test"]} =====')
        thr = fold_thresholds(wide, fdef['train'])
        fold_thr_store[fold_name] = thr
        log(f'  thresholds: {thr}')

        # attach tier/spread labels per tuple, and inject asks per tuple
        for key, tk in hist_tickets.items():
            tier, spread = tier_labels(tk, thr)
            tk['tier'] = tier
            tk['spread'] = spread
            tr_mask = np.isin(tk['season'], fdef['train'])
            te_mask = tk['season'] == fdef['test']
            tk['train_mask'] = tr_mask
            tk['test_mask'] = te_mask
            if 'ask_train' not in tk:
                tk['ask_train'] = inject_ask(tk['p'], gap_pool, SEED + 11 * tk['K'] + shash(key))
                tk['ask_test'] = inject_ask(tk['p'], gap_pool, SEED + 71 * tk['K'] + shash(key))

        for key, tk in hist_tickets.items():
            K = tk['K']; st = tk['stat_tuple']
            for tier_name in TIERS:
                if tier_name == 'all':
                    tr_m = tk['train_mask']
                    te_m = tk['test_mask']
                    tr_idx_tier = np.ones(len(tk['p']), bool)
                    te_idx_tier = np.ones(len(tk['p']), bool)
                else:
                    tr_m = tk['train_mask'] & (tk['tier'] == tier_name)
                    te_m = tk['test_mask'] & (tk['tier'] == tier_name)
                    tr_idx_tier = tk['tier'] == tier_name
                    te_idx_tier = tk['tier'] == tier_name

                if tr_m.sum() < 50 or te_m.sum() < 30:
                    continue

                p_tr_all = tk['p'][tr_m]
                h_tr_all = tk['hit'][tr_m]
                p_te = tk['p'][te_m]
                h_te = tk['hit'][te_m]
                y_tr = h_tr_all.prod(axis=1)
                y_te = h_te.prod(axis=1)
                prod_p_tr = p_tr_all.prod(axis=1)
                prod_p_te = p_te.prod(axis=1)
                dates_te = tk['dates'][te_m]
                gids_te = tk['gids'][te_m]
                spread_tr = tk['spread'][tr_m]
                spread_te = tk['spread'][te_m]

                # crude bucket lift per spread bucket (train); fallback tier pool
                L_global = float(y_tr.mean() / max(prod_p_tr.mean(), 1e-12))
                L_by_spread = {}
                for sp in ['close', 'wide']:
                    m = spread_tr == sp
                    if m.sum() >= 50:
                        L_by_spread[sp] = float(y_tr[m].mean() / max(prod_p_tr[m].mean(), 1e-12))
                    else:
                        L_by_spread[sp] = L_global
                L_te = np.array([L_by_spread.get(sp, L_global) for sp in spread_te])
                q_bucket = np.clip(L_te * prod_p_te, 1e-7, 1 - 1e-7)

                # train cost / ask products for selection
                ask_tr = tk['ask_train'][tr_m]
                ask_te = tk['ask_test'][te_m]
                cost_tr = cost_from_prod(ask_tr.prod(axis=1), H_PRIMARY)
                cost_te = cost_from_prod(ask_te.prod(axis=1), H_PRIMARY)
                prodask_tr = ask_tr.prod(axis=1)
                prodask_te = ask_te.prod(axis=1)

                for cop in COPULAS:
                    params = fit_copula(cop, p_tr_all, h_tr_all)
                    q_tr = predict_joint(params, p_tr_all)
                    q_te = predict_joint(params, p_te)

                    # ---- train selection metrics (in-sample on train fold) ----
                    tr_all_roi = float((y_tr.sum() - cost_tr.sum()) / max(cost_tr.sum(), 1e-12))
                    sel_tr = q_tr > cost_tr
                    tr_edge_n = int(sel_tr.sum())
                    tr_edge_roi = (float((y_tr[sel_tr].sum() - cost_tr[sel_tr].sum()) /
                                         max(cost_tr[sel_tr].sum(), 1e-12))
                                   if tr_edge_n >= 1 else None)
                    train_selected_edge = bool(tr_edge_n >= 30 and tr_edge_roi is not None and tr_edge_roi > 0)
                    train_selected_all = bool(len(y_tr) >= 30 and tr_all_roi > 0)

                    # ---- test ROI: all rows and copula-edge selected ----
                    seed_base = SEED + 1000 * K + 37 * len(st) + (shash(st) % 97) + \
                        (0 if tier_name == 'high_stable' else 7 if tier_name == 'low_stable' else 13) + \
                        COPULAS.index(cop) * 101
                    test_all = eval_roi_cell(y_te, cost_te, dates_te, gids_te, seed_base + 1)
                    sel_te = q_te > cost_te
                    test_edge = None
                    if sel_te.sum() >= 30:
                        test_edge = eval_roi_cell(y_te[sel_te], cost_te[sel_te],
                                                  dates_te[sel_te], gids_te[sel_te], seed_base + 2)

                    rec = {
                        'fold': fold_name, 'stage': 'walkforward', 'K': K, 'stat_tuple': st,
                        'usage_tier': tier_name, 'copula': cop, 'params': params,
                        'n_train': int(tr_m.sum()), 'n_test': int(te_m.sum()),
                        'train_all_roi': tr_all_roi,
                        'train_edge_n': tr_edge_n,
                        'train_edge_roi': tr_edge_roi,
                        'train_selected_edge': train_selected_edge,
                        'train_selected_all': train_selected_all,
                        'H': H_PRIMARY,
                        'h_crit_emp_all_test': h_crit_curve(y_te, prodask_te),
                        'h_crit_copula_test': h_crit_curve(q_te, prodask_te),
                        'test_all': test_all,
                        'test_edge_n': int(sel_te.sum()),
                        'test_edge': test_edge,
                    }
                    cell_rows.append(rec)

                    for strat, res in [('all', test_all), ('edge', test_edge)]:
                        if res is not None:
                            all_roi_tests.append({
                                'fold': fold_name, 'K': K, 'stat_tuple': st,
                                'usage_tier': tier_name, 'copula': cop,
                                'strategy': strat, 'roi': res['roi'],
                                'p_max': res['p_max'],
                                'pass_ci_both': res['pass_ci_both'],
                                'train_selected': (train_selected_all if strat == 'all' else train_selected_edge),
                            })

                    # ---- paired Brier / log-loss vs independent and bucket ----
                    q_ind = np.clip(prod_p_te, 1e-7, 1 - 1e-7)
                    for metric_name, loss_fn in [('brier', brier), ('logloss', logloss)]:
                        lc = loss_fn(y_te, q_te)
                        for base_name, qb in [('independent', q_ind), ('bucket_lift', q_bucket)]:
                            lb = loss_fn(y_te, qb)
                            res = eval_paired_loss(lc, lb, dates_te, gids_te, seed_base + 300 + len(metric_name) + (0 if base_name == 'independent' else 5))
                            all_loss_tests.append({
                                'fold': fold_name, 'K': K, 'stat_tuple': st,
                                'usage_tier': tier_name, 'copula': cop,
                                'metric': metric_name, 'baseline': base_name,
                                'copula_mean_loss': float(lc.mean()),
                                'baseline_mean_loss': float(lb.mean()),
                                **res,
                            })

                    log(f'  {fold_name} K={K} {st} {tier_name:11s} {cop:15s} '
                        f'rho/theta={params.get("rho", params.get("theta")):.3f} '
                        f'test_all_roi={test_all["roi"] if test_all else None} '
                        f'test_edge_n={int(sel_te.sum())}')
            # end tier loop
        # end tuple loop
        log(f'Fold {fold_name} done; cells so far={len(cell_rows)}')

    # =====================================================================
    # F3 zero-refit forward execution check
    # =====================================================================
    log('===== F3 Dec 2026 real-ask zero-refit forward check =====')
    thr_all = fold_thresholds(wide, ['2023-24', '2024-25', '2025-26'])
    player_tier_map = build_player_tier_map(wide, thr_all)
    f3_tier_cov = {'matched': 0, 'unmatched_imputed_low_stable': 0, 'thresholds': thr_all}
    # fit copulas on all historical seasons (zero-refit on F3)
    for key, tk in hist_tickets.items():
        tier_all, spread_all = tier_labels(tk, thr_all)
        tk['tier_all'] = tier_all
        tk['spread_all'] = spread_all

    # inject no ask for F3; real ask hardcoded in f3_tickets
    for key, tf in f3_tickets.items():
        K = tf['K']; st = tf['stat_tuple']
        # map F3 player tier
        tiers_f3 = []
        for pk in tf['player_key']:
            kk = str(pk).strip().lower()
            t = player_tier_map.get(kk)
            if t is None:
                f3_tier_cov['unmatched_imputed_low_stable'] += 1
                t = 'low_stable'
            else:
                f3_tier_cov['matched'] += 1
            tiers_f3.append(t)
        tf['tier'] = np.array(tiers_f3)
        # historical all-season data for this tuple
        hk = hist_tickets.get(key)
        if hk is None:
            continue
        for tier_name in TIERS:
            if tier_name == 'all':
                tr_mask = np.ones(len(hk['p']), bool)
                te_f3_mask = np.ones(len(tf['p']), bool)
            else:
                tr_mask = hk['tier_all'] == tier_name
                te_f3_mask = tf['tier'] == tier_name
            if tr_mask.sum() < 50 or te_f3_mask.sum() < 10:
                continue
            p_tr = hk['p'][tr_mask]
            h_tr = hk['hit'][tr_mask]
            y_tr = h_tr.prod(axis=1)
            prod_p_tr = p_tr.prod(axis=1)
            L_global = float(y_tr.mean() / max(prod_p_tr.mean(), 1e-12))
            # crude bucket lift using historical spread regime (F3 has no spread feature -> use global L)
            p_te = tf['p'][te_f3_mask]
            h_te = tf['hit'][te_f3_mask]
            ask_te = tf['ask'][te_f3_mask]
            y_te = h_te.prod(axis=1)
            dates_te = tf['dates'][te_f3_mask]
            gids_te = tf['gids'][te_f3_mask]
            q_bucket = np.clip(L_global * p_te.prod(axis=1), 1e-7, 1 - 1e-7)
            prodask_te = ask_te.prod(axis=1)
            cost_te = cost_from_prod(prodask_te, H_PRIMARY)
            for cop in COPULAS:
                params = fit_copula(cop, p_tr, h_tr)
                q_te = predict_joint(params, p_te)
                seed_base = SEED + 90000 + 1000 * K + (shash(st) % 97) + \
                    (0 if tier_name == 'high_stable' else 7 if tier_name == 'low_stable' else 13) + \
                    COPULAS.index(cop) * 101
                res_all = eval_roi_cell(y_te, cost_te, dates_te, gids_te, seed_base + 1)
                sel = q_te > cost_te
                res_edge = None
                if sel.sum() >= 10:
                    res_edge = eval_roi_cell(y_te[sel], cost_te[sel],
                                             dates_te[sel], gids_te[sel], seed_base + 2)
                row = {
                    'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                    'usage_tier': tier_name, 'copula': cop, 'params': params,
                    'n_train': int(tr_mask.sum()), 'n_f3': int(te_f3_mask.sum()),
                    'H': H_PRIMARY,
                    'h_crit_emp_all_f3': h_crit_curve(y_te, prodask_te),
                    'h_crit_copula_f3': h_crit_curve(q_te, prodask_te),
                    'f3_all': res_all,
                    'f3_edge_n': int(sel.sum()),
                    'f3_edge': res_edge,
                }
                # paired loss on F3 as secondary (n large enough)
                if len(y_te) >= 30:
                    q_ind = np.clip(p_te.prod(axis=1), 1e-7, 1 - 1e-7)
                    for metric_name, loss_fn in [('brier', brier), ('logloss', logloss)]:
                        lc = loss_fn(y_te, q_te)
                        for base_name, qb in [('independent', q_ind), ('bucket_lift', q_bucket)]:
                            lb = loss_fn(y_te, qb)
                            lres = eval_paired_loss(lc, lb, dates_te, gids_te,
                                                    seed_base + 300 + len(metric_name) + (0 if base_name == 'independent' else 5))
                            row.setdefault('f3_loss_tests', []).append({
                                'metric': metric_name, 'baseline': base_name,
                                'copula_mean_loss': float(lc.mean()),
                                'baseline_mean_loss': float(lb.mean()), **lres})
                f3_rows.append(row)
                log(f'  F3 K={K} {st} {tier_name:11s} {cop:15s} n={int(te_f3_mask.sum())} '
                    f'f3_all_roi={res_all["roi"] if res_all else None} f3_edge_n={int(sel.sum())}')

    # =====================================================================
    # Multiplicity adjustment and gates
    # =====================================================================
    log('Applying BH + Holm multiplicity correction and gates')
    if all_roi_tests:
        ps = np.array([r['p_max'] for r in all_roi_tests], float)
        qbh = bh_adjust(ps)
        qholm = holm_adjust(ps)
        for r, qb, qh in zip(all_roi_tests, qbh, qholm):
            r['q_bh'] = float(qb)
            r['q_holm'] = float(qh)
    if all_loss_tests:
        for metric in ['brier', 'logloss']:
            idx = [i for i, r in enumerate(all_loss_tests) if r['metric'] == metric]
            ps = np.array([all_loss_tests[i]['p_max'] for i in idx], float)
            qbh = bh_adjust(ps)
            qholm = holm_adjust(ps)
            for i, qb, qh in zip(idx, qbh, qholm):
                all_loss_tests[i]['q_bh'] = float(qb)
                all_loss_tests[i]['q_holm'] = float(qh)

    # helper indexes
    roi_by_key = {}
    for r in all_roi_tests:
        k = (r['K'], r['stat_tuple'], r['usage_tier'], r['copula'], r['strategy'])
        roi_by_key.setdefault(k, {})[r['fold']] = r
    f3_by_key = {}
    for r in f3_rows:
        f3_by_key[(r['K'], r['stat_tuple'], r['usage_tier'], r['copula'])] = r

    edge_candidates = []
    for k, fr in roi_by_key.items():
        if 'F1' not in fr or 'F2' not in fr:
            continue
        f1, f2 = fr['F1'], fr['F2']
        f3 = f3_by_key.get((k[0], k[1], k[2], k[3]))
        f3_roi = None
        f3_pos = False
        if f3 is not None:
            res = f3['f3_all'] if k[4] == 'all' else f3['f3_edge']
            if res is not None:
                f3_roi = res['roi']
                f3_pos = bool(res['roi'] > 0)
        cand = {
            'K': k[0], 'stat_tuple': k[1], 'usage_tier': k[2],
            'copula': k[3], 'strategy': k[4],
            'F1_roi': f1['roi'], 'F1_ci_both': f1['pass_ci_both'], 'F1_q_bh': f1['q_bh'],
            'F2_roi': f2['roi'], 'F2_ci_both': f2['pass_ci_both'], 'F2_q_bh': f2['q_bh'],
            'train_selected_F1': f1['train_selected'],
            'train_selected_F2': f2['train_selected'],
            'f3_roi': f3_roi, 'f3_positive': f3_pos,
        }
        cand['strict_pass'] = bool(
            cand['train_selected_F1'] and cand['train_selected_F2'] and
            cand['F1_roi'] > 0 and cand['F2_roi'] > 0 and
            cand['F1_ci_both'] and cand['F2_ci_both'] and
            cand['F1_q_bh'] <= 0.05 and cand['F2_q_bh'] <= 0.05 and f3_pos)
        edge_candidates.append(cand)

    # DEPLOYABLE FIX: copula beats independent and bucket on Brier/logloss both folds
    loss_by_key = {}
    for r in all_loss_tests:
        k = (r['K'], r['stat_tuple'], r['usage_tier'], r['copula'], r['metric'], r['baseline'])
        loss_by_key.setdefault(k, {})[r['fold']] = r
    deploy_candidates = []
    keys_base = sorted(set((r['K'], r['stat_tuple'], r['usage_tier'], r['copula'])
                           for r in all_loss_tests))
    for kb in keys_base:
        ok_all = True
        detail = {}
        for metric in ['brier', 'logloss']:
            for base in ['independent', 'bucket_lift']:
                kk = kb + (metric, base)
                fr = loss_by_key.get(kk, {})
                d = {}
                for fold in ['F1', 'F2']:
                    r = fr.get(fold)
                    if r is None:
                        d[fold] = None
                        ok_all = False
                    else:
                        d[fold] = {
                            'point_diff': r['point_diff'], 'beats_ci_both': r['beats_ci_both'],
                            'q_bh': r['q_bh'], 'q_holm': r['q_holm'],
                        }
                        if not (r['point_diff'] < 0 and r['beats_ci_both'] and r['q_bh'] <= 0.05):
                            ok_all = False
                detail[f'{metric}_vs_{base}'] = d
        deploy_candidates.append({
            'K': kb[0], 'stat_tuple': kb[1], 'usage_tier': kb[2], 'copula': kb[3],
            'pass_both_folds_all_loss': bool(ok_all), 'detail': detail,
        })

    edge_gate = bool(any(c['strict_pass'] for c in edge_candidates))
    deployable_gate = bool(any(c['pass_both_folds_all_loss'] for c in deploy_candidates))
    if edge_gate:
        verdict = 'EDGE'
    elif deployable_gate:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'

    # Compact summaries
    def summarize_cell(r):
        tr = r['test_all']
        ed = r['test_edge']
        return {
            'fold': r['fold'], 'K': r['K'], 'stat_tuple': r['stat_tuple'],
            'usage_tier': r['usage_tier'], 'copula': r['copula'],
            'params_key': r['params'].get('rho', r['params'].get('theta')),
            'nu': r['params'].get('nu'),
            'n_train': r['n_train'], 'n_test': r['n_test'],
            'train_all_roi': r['train_all_roi'],
            'train_edge_n': r['train_edge_n'], 'train_edge_roi': r['train_edge_roi'],
            'train_selected_edge': r['train_selected_edge'],
            'train_selected_all': r['train_selected_all'],
            'test_all_roi': tr['roi'] if tr else None,
            'test_all_date_ci': tr['roi_date_ci'] if tr else None,
            'test_all_gid_ci': tr['roi_gid_ci'] if tr else None,
            'test_all_pass_ci': tr['pass_ci_both'] if tr else None,
            'test_edge_n': r['test_edge_n'],
            'test_edge_roi': ed['roi'] if ed else None,
            'test_edge_date_ci': ed['roi_date_ci'] if ed else None,
            'test_edge_gid_ci': ed['roi_gid_ci'] if ed else None,
            'test_edge_pass_ci': ed['pass_ci_both'] if ed else None,
            'h_crit_emp_all_test': r['h_crit_emp_all_test'],
            'h_crit_copula_test': r['h_crit_copula_test'],
        }

    def summarize_f3(r):
        return {
            'K': r['K'], 'stat_tuple': r['stat_tuple'], 'usage_tier': r['usage_tier'],
            'copula': r['copula'],
            'params_key': r['params'].get('rho', r['params'].get('theta')),
            'nu': r['params'].get('nu'),
            'n_train': r['n_train'], 'n_f3': r['n_f3'],
            'f3_all_roi': r['f3_all']['roi'] if r['f3_all'] else None,
            'f3_all_date_ci': r['f3_all']['roi_date_ci'] if r['f3_all'] else None,
            'f3_all_gid_ci': r['f3_all']['roi_gid_ci'] if r['f3_all'] else None,
            'f3_edge_n': r['f3_edge_n'],
            'f3_edge_roi': r['f3_edge']['roi'] if r['f3_edge'] else None,
            'h_crit_emp_all_f3': r['h_crit_emp_all_f3'],
            'h_crit_copula_f3': r['h_crit_copula_f3'],
        }

    # Aggregate ROI stats by fold/K/tier/copula/strategy for quick reading
    agg = {}
    for r in all_roi_tests:
        gk = f'{r["fold"]}|{r["K"]}|{r["usage_tier"]}|{r["copula"]}|{r["strategy"]}'
        agg.setdefault(gk, []).append(r)
    agg_summary = {}
    for gk, rows in agg.items():
        agg_summary[gk] = {
            'n_cells': len(rows),
            'mean_roi': float(np.mean([x['roi'] for x in rows])),
            'max_roi': float(np.max([x['roi'] for x in rows])),
            'n_positive_roi': int(sum(x['roi'] > 0 for x in rows)),
            'n_pass_ci_both': int(sum(x['pass_ci_both'] for x in rows)),
            'n_q_bh_le_005': int(sum(x['q_bh'] <= 0.05 for x in rows)),
        }

    # Brier/logloss aggregate: show copula loss vs baselines mean across cells
    loss_agg = {}
    for r in all_loss_tests:
        gk = f'{r["fold"]}|{r["K"]}|{r["usage_tier"]}|{r["copula"]}|{r["metric"]}|{r["baseline"]}'
        loss_agg.setdefault(gk, []).append(r)
    loss_summary = {}
    for gk, rows in loss_agg.items():
        loss_summary[gk] = {
            'n_cells': len(rows),
            'mean_copula_loss': float(np.mean([x['copula_mean_loss'] for x in rows])),
            'mean_baseline_loss': float(np.mean([x['baseline_mean_loss'] for x in rows])),
            'n_copula_better_point': int(sum(x['point_diff'] < 0 for x in rows)),
            'n_beats_ci_both': int(sum(x['beats_ci_both'] for x in rows)),
            'n_q_bh_le_005': int(sum(x['q_bh'] <= 0.05 for x in rows)),
            'n_q_holm_le_005': int(sum(x['q_holm'] <= 0.05 for x in rows)),
        }

    out = {
        'study': STUDY,
        'seed': SEED,
        'B': B,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'hypothesis': ('Lower-leg-count K=2 and K=3 same-player aligned NO bundles '
                       'retain strong lower-tail dependence with less compounded ask-gap '
                       'drag than K=4 and can clear Kalshi F3 real-ask + RFQ H=0.7705 pricing; '
                       'parametric lower-tail copulas beat independent product and crude bucket lift.'),
        'data': {
            'historical_rows': int(len(wide)),
            'seasons': {s: int((wide.season == s).sum()) for s in ['2023-24', '2024-25', '2025-26']},
            'f3_nba_no_leg_rows': int(len(f3_legs)),
            'f3_tuples': int(len(f3_tickets)),
            'gap_pool': gap_stats,
            'excluded_dates': ['11-28', '11-29'],
            'folds': {
                'F1': 'train 2023-24 -> test 2024-25 (injected empirical NBA ask-gap, H=0.7705)',
                'F2': 'train 2023-24..2024-25 -> test 2025-26 (injected empirical NBA ask-gap, H=0.7705)',
                'F3': 'zero-refit Dec 2026 real Kalshi NO ask forward panel, copula fit on 2023-24..2025-26',
            },
        },
        'H_primary': H_PRIMARY,
        'fee_taker': TAKER,
        'fee_maker_stress': MAKER,
        'fold_thresholds': fold_thr_store,
        'f3_tier_coverage': f3_tier_cov,
        'edge_gate': edge_gate,
        'deployable_gate': deployable_gate,
        'n_roi_tests': len(all_roi_tests),
        'n_loss_tests': len(all_loss_tests),
        'edge_candidates': edge_candidates,
        'deploy_candidates': deploy_candidates,
        'cells': [summarize_cell(r) for r in cell_rows],
        'f3_cells': [summarize_f3(r) for r in f3_rows],
        'roi_all_tests': all_roi_tests,
        'loss_all_tests': all_loss_tests,
        'roi_agg': agg_summary,
        'loss_agg': loss_summary,
    }
    out = sanitize(out)
    json_path = HERE / 'fbq268_same_player_k2_k3_no_copula_vs_rfq_haircut.json'
    with open(json_path, 'w') as fh:
        json.dump(out, fh, indent=1)
    log(f'Wrote {json_path} ({json_path.stat().st_size/1e6:.2f} MB)')

    # ---- Markdown report ----
    lines = []
    lines.append('# FBQ-268 — Same-Player K=2 & K=3 NO Lower-Tail Copula vs Kalshi RFQ Haircut (H=0.7705)\n')
    lines.append(f"**Verdict: {verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deployable_gate})\n")
    lines.append(f"- Generated: {out['generated_at']} | seed={SEED} | B={B} | H_primary={H_PRIMARY}")
    lines.append(f"- Historical rows: {len(wide)}; seasons: {out['data']['seasons']}")
    lines.append(f"- F3 NBA NO legs: {len(f3_legs)}; F3 tuples: {len(f3_tickets)}; gap pool n={gap_stats['pool_n']} (median {gap_stats['median']:.4f})")
    lines.append(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec 2026 real asks.")
    lines.append(f"- Multiplicity: {len(all_roi_tests)} ROI tests and {len(all_loss_tests)} paired Brier/log-loss tests; BH and Holm applied.\n")
    lines.append('## Edge gate\n')
    lines.append('No cell passed the strict train-selected, both-fold CI>0, BH q<=0.05, and F3-positive gate.\n'
                 if not edge_gate else 'At least one cell passed the strict edge gate.\n')
    lines.append('## Deployable-fix gate (copula vs independent product and crude bucket lift)\n')
    n_dep_pass = sum(c['pass_both_folds_all_loss'] for c in deploy_candidates)
    lines.append(f'Cells passing both-fold, both-baseline, both-metric Brier+log-loss gate: **{n_dep_pass}** / {len(deploy_candidates)}.\n')
    lines.append('## Best walk-forward test cells (all-rows strategy, by min(F1,F2) ROI)\n')
    keyed = {}
    for c in out['cells']:
        k = (c['K'], c['stat_tuple'], c['usage_tier'], c['copula'])
        keyed.setdefault(k, {})[c['fold']] = c
    rows_best = []
    for k, fr in keyed.items():
        if 'F1' in fr and 'F2' in fr:
            r1, r2 = fr['F1']['test_all_roi'], fr['F2']['test_all_roi']
            if r1 is not None and r2 is not None:
                rows_best.append((min(r1, r2), k, fr))
    rows_best.sort(reverse=True, key=lambda x: x[0])
    lines.append('| K | tuple | tier | copula | F1 ROI (date/gid CI) | F2 ROI (date/gid CI) | F1 H_crit | F2 H_crit | F3 ROI |')
    lines.append('|---|---|---|---|---|---|---|---|---|')
    for _, k, fr in rows_best[:15]:
        c1, c2 = fr['F1'], fr['F2']
        f3 = f3_by_key.get(k)
        f3r = f3['f3_all_roi'] if f3 else None
        lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {c1['test_all_roi']:.4f} ({c1['test_all_date_ci'][0]:.3f},{c1['test_all_date_ci'][1]:.3f}) / "
                     f"({c1['test_all_gid_ci'][0]:.3f},{c1['test_all_gid_ci'][1]:.3f}) | "
                     f"{c2['test_all_roi']:.4f} ({c2['test_all_date_ci'][0]:.3f},{c2['test_all_date_ci'][1]:.3f}) / "
                     f"({c2['test_all_gid_ci'][0]:.3f},{c2['test_all_gid_ci'][1]:.3f}) | "
                     f"{c1['h_crit_emp_all_test'] if c1['h_crit_emp_all_test'] is not None else float('nan'):.3f} | "
                     f"{c2['h_crit_emp_all_test'] if c2['h_crit_emp_all_test'] is not None else float('nan'):.3f} | "
                     f"{f3r if f3r is not None else float('nan'):.4f} |")
    lines.append('\n## F3 Dec 2026 real-ask summary (best cells by F3 all-rows ROI)\n')
    lines.append('| K | tuple | tier | copula | n_f3 | F3 ROI (date CI) | F3 edge n | H_crit emp |')
    lines.append('|---|---|---|---|---|---|---|---|')
    f3_sorted = sorted([r for r in out['f3_cells'] if r['f3_all_roi'] is not None],
                       key=lambda x: x['f3_all_roi'], reverse=True)
    for r in f3_sorted[:15]:
        lines.append(f"| {r['K']} | {r['stat_tuple']} | {r['usage_tier']} | {r['copula']} | {r['n_f3']} | "
                     f"{r['f3_all_roi']:.4f} ({r['f3_all_date_ci'][0]:.3f},{r['f3_all_date_ci'][1]:.3f}) | "
                     f"{r['f3_edge_n']} | {r['h_crit_emp_all_f3'] if r['h_crit_emp_all_f3'] is not None else float('nan'):.3f} |")
    lines.append('\n## Walk-forward ROI aggregate by fold/K/tier/copula/strategy\n')
    lines.append('| key | n_cells | mean ROI | max ROI | n positive | n CI-both>0 | n BH q<=0.05 |')
    lines.append('|---|---|---|---|---|---|---|')
    for gk in sorted(agg_summary):
        a = agg_summary[gk]
        lines.append(f"| {gk} | {a['n_cells']} | {a['mean_roi']:.4f} | {a['max_roi']:.4f} | {a['n_positive_roi']} | {a['n_pass_ci_both']} | {a['n_q_bh_le_005']} |")
    lines.append('\n## Paired Brier/log-loss summary (copula minus baseline; negative = copula better)\n')
    lines.append('| key | n_cells | mean copula loss | mean baseline loss | n better point | n beats CI both | n BH q<=0.05 |')
    lines.append('|---|---|---|---|---|---|---|')
    for gk in sorted(loss_summary):
        a = loss_summary[gk]
        lines.append(f"| {gk} | {a['n_cells']} | {a['mean_copula_loss']:.5f} | {a['mean_baseline_loss']:.5f} | {a['n_copula_better_point']} | {a['n_beats_ci_both']} | {a['n_q_bh_le_005']} |")
    lines.append('\n## Notes\n')
    lines.append('- All NO-side combinations use model fair probability p_no=1-nv_over (historical) and f_p_model (F3); F1/F2 asks are clipped p_no + empirical NBA Dec2026 ask-over-fair gap draws. F3 uses real Kalshi NO ask.')
    lines.append('- Copula families: Gaussian and Student-t equicorrelation (K=3 pairwise composite likelihood fit, multivariate prediction via quadrature), Clayton, and rotated Survival-Gumbel. Fits use train seasons only per fold; F3 uses 2023-24..2025-26 fits with zero F3 refit.')
    lines.append('- Cost: prod(ask)/H + ceil(0.07*p*(1-p)*100)/100, H=0.7705. ROI CIs are B=1000 date- and game-clustered bootstraps. Multiplicity: BH and Holm over p_max=max(p_date,p_gid).')
    lines.append('- F3 tier proxy uses latest historical player min_mean/pct_min24 profile; unmatched players imputed low_stable (see f3_tier_coverage in JSON).')
    md_path = HERE / 'fbq268_same_player_k2_k3_no_copula_vs_rfq_haircut.md'
    with open(md_path, 'w') as fh:
        fh.write('\n'.join(lines) + '\n')
    log(f'Wrote {md_path}')
    log(f'DONE verdict={verdict} edge_gate={edge_gate} deployable_gate={deployable_gate}')


if __name__ == '__main__':
    main()
