#!/usr/bin/env python3
"""FBQ-030: Custom ML objectives head-to-head (log-loss, focal, tail-miss, market-weighted,
direct EV policy, direct Kelly log-wealth) in LightGBM, XGBoost and a numpy residual net.

Read-only study.  Uses existing derived parquet panels in this folder and writes all
outputs only inside research/freebuff_runs/.  Strict chronological walk-forward:
  primary:  train 2023-24 (NCAAB: first 80% of 2024-25) -> val 2024-25 (NCAAB: last 20%)
            -> test held-out 2025-26 (all sports: NBA/NFL/NHL/NCAAB)
  secondary: train first 80% of 2023-24 -> val last 20% 2023-24 -> test 2024-25 (NBA/NFL/NHL)
  forward:  Dec 1-16 2026 real Kalshi asks (NBA): train 2023-24+2024-25 -> val 2025-26
Nov 28-29 are excluded from every fit/evaluation row.  No future leakage.
Fee: exact Kalshi taker fee ceil(0.07*m*(1-m)*100)/100 per contract.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
SEED = 20261216
DRAWS = 200
FMAX_KELLY = 0.25
REG_EV = 0.10
REG_KELLY = 0.05
MAX_ROUNDS = 70
PATIENCE = 8

OBJ_NAMES = [
    'logloss', 'focal_g1', 'focal_g2',
    'tailmiss_w2', 'tailmiss_w4', 'tailmiss_w8',
    'invvar', 'invfee', 'ev_policy', 'kelly_policy',
]
POLICY_OBJS = {'ev_policy', 'kelly_policy'}
PROB_OBJS = set(OBJ_NAMES) - POLICY_OBJS
LEARNERS = ['lgb', 'xgb', 'rn']


def log(msg):
    print(f'[{time.strftime("%H:%M:%S")}] {msg}', flush=True)


def kalshi_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-10) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def finite(x):
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return finite(o)
    if o is None:
        return None
    if isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def p_value(estimate, draws):
    se = float(np.nanstd(draws, ddof=1))
    if not np.isfinite(estimate) or not np.isfinite(se) or se <= 0:
        return 1.0 if estimate == 0 else 0.0
    z = abs(float(estimate)) / se
    return float(math.erfc(z / math.sqrt(2.0)))


def bh_q(values):
    p = np.asarray(values, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if not len(idx):
        return q
    order = idx[np.argsort(p[idx])]
    ranked = p[order] * len(order) / np.arange(1, len(order) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    return q


def holm_p(values):
    p = np.asarray(values, dtype=float)
    adj = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if not len(idx):
        return adj
    order = idx[np.argsort(p[idx])]
    ranked = p[order] * (len(order) - np.arange(len(order)))
    ranked = np.maximum.accumulate(ranked)
    adj[order] = np.minimum(ranked, 1.0)
    return adj


# ----------------------------------------------------------------------------- data

F_PRIMARY = [
    'ask', 'fair', 'vig', 'logit_ask', 'logit_fair', 'line', 'alt_dist', 'side_yes',
    'f_mean', 'f_sd', 'f_z', 'f_min_mean', 'f_min_sd', 'f_pct_min24', 'f_pct_min20',
    'f_prior_over', 'f_prior_miss', 'f_n_prior', 'f_rest_days', 'f_b2b', 'f_pace',
    'f_dvp', 'f_p_pf36', 'f_blowout', 'f_spread', 'f_total', 'f_implied',
    'f_abs_spread', 'f_is_qb', 'f_is_wr', 'f_toi', 'f_pp_share', 'f_close_tot',
    'f_team_gf10', 'f_team_ga10',
]
MARKETS_PRIMARY = ['points', 'rebounds', 'assists', 'threes', 'reception_yds',
                   'receptions', 'rush_yds', 'shots_on_goal', 'goals', 'total',
                   'spread', 'moneyline']
SPORTS = ['NBA', 'NCAAB', 'NFL', 'NHL']
F_MATCH_BASE = ['ask', 'line', 'side_yes', 'cushion', 'z_cushion', 'miss_norm',
                'prior_mean', 'prior_sd', 'prior_min_mean', 'prior_min_sd',
                'pct_min24', 'pct_min20', 'n_prior', 'prior_miss']
MKT_COLS = ['mkt_points', 'mkt_rebounds', 'mkt_assists', 'mkt_threes']
F_MATCH = F_MATCH_BASE + MKT_COLS
F_PRIMARY_ALL = F_PRIMARY + ['mkt_' + m for m in MARKETS_PRIMARY] + ['sport_' + s for s in SPORTS]

MARKET_MAP = {
    'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'tpm': 'threes',
    'player_points': 'points', 'player_shots_on_goal': 'shots_on_goal',
    'player_reception_yds': 'reception_yds', 'player_receptions': 'receptions',
    'player_rush_yds': 'rush_yds', 'goals': 'goals',
}
SPORT_MAP = {'basketball_nba': 'NBA', 'americanfootball_nfl': 'NFL',
             'icehockey_nhl': 'NHL', 'NCAAB': 'NCAAB'}


def add_market_sport_dummies(df, market_col, sport_col, market_list, sports_list):
    for m in market_list:
        df['mkt_' + m] = (df[market_col] == m).astype(np.float32)
    for s in sports_list:
        df['sport_' + s] = (df[sport_col] == s).astype(np.float32)
    return df


def build_primary_panel():
    log('loading fs_parlay_legs.parquet')
    d = pd.read_parquet(ROOT / 'fs_parlay_legs.parquet')
    d['date'] = d['date'].astype(str)
    mmdd = d['date'].str[5:10]
    d = d[~mmdd.isin(['11-28', '11-29'])].copy().reset_index(drop=True)
    d['market_c'] = d['market'].map(MARKET_MAP).fillna(d['market'])
    d['side_yes'] = (d['side'] == 'YES').astype(np.float32)
    d['y'] = d['hit'].astype(np.float32)
    d['ask'] = d['ask'].astype(float).clip(0.01, 0.995)
    d['fair'] = d['fair'].astype(float).clip(0.01, 0.995)
    d['fee'] = kalshi_fee(d['ask'].to_numpy(float)).astype(np.float32)
    d['vig'] = (d['ask'] - d['fair']).astype(np.float32)
    d['logit_ask'] = logit(d['ask']).astype(np.float32)
    d['logit_fair'] = logit(d['fair']).astype(np.float32)
    d['sport'] = d['sport'].map(SPORT_MAP).fillna(d['sport'])
    add_market_sport_dummies(d, 'market_c', 'sport', MARKETS_PRIMARY, SPORTS)
    for c in F_PRIMARY_ALL:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors='coerce').astype(np.float32)
    keep = ['date', 'season', 'gid', 'sport', 'market', 'side', 'line', 'y', 'ask', 'fee', 'fair', 'side_yes'] + F_PRIMARY_ALL
    keep = list(dict.fromkeys(keep))
    return d[keep].copy()


def build_dec_panel():
    log('loading fbq024_dec_legs.parquet (Dec 1-16 2026 real Kalshi NBA asks)')
    d = pd.read_parquet(ROOT / 'fbq024_dec_legs.parquet')
    d['date'] = d['date'].astype(str)
    d = d[~d['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    d['ask'] = pd.to_numeric(d['ask'], errors='coerce')
    d['line'] = pd.to_numeric(d['line'], errors='coerce')
    d['prop_mean'] = pd.to_numeric(d['prior_mean'], errors='coerce')
    d['prop_sd'] = pd.to_numeric(d['prior_sd'], errors='coerce')
    d['y'] = pd.to_numeric(d['hit'], errors='coerce')
    d = d.dropna(subset=['ask', 'line', 'prop_mean', 'prop_sd', 'y']).copy()
    d['ask'] = d['ask'].clip(0.01, 0.995)
    d['fee'] = kalshi_fee(d['ask'].to_numpy(float))
    d['side_yes'] = (d['side'].str.lower() == 'yes').astype(np.float32)
    d['market_c'] = d['market'].map(MARKET_MAP).fillna(d['market'])
    d['sport'] = 'NBA'
    d['fair'] = d['ask']
    d['vig'] = 0.0
    add_market_sport_dummies(d, 'market_c', 'sport', MARKETS_PRIMARY, SPORTS)
    d['cushion'] = np.where(d['side_yes'] == 1, d['prop_mean'] - d['line'], d['line'] - d['prop_mean'])
    d['z_cushion'] = d['cushion'] / d['prop_sd'].clip(lower=0.1)
    z0 = (d['line'] - d['prop_mean']) / d['prop_sd'].clip(lower=0.1)
    d['miss_norm'] = np.where(d['side_yes'] == 1, norm.cdf(z0), 1.0 - norm.cdf(z0))
    d['prior_mean'] = d['prop_mean']
    d['prior_sd'] = d['prop_sd']
    d['prior_min_mean'] = pd.to_numeric(d['prior_min_mean'], errors='coerce')
    d['prior_min_sd'] = pd.to_numeric(d['prior_min_sd'], errors='coerce')
    d['pct_min24'] = pd.to_numeric(d['prior_pct_min24'], errors='coerce')
    d['pct_min20'] = 1.0 - pd.to_numeric(d['prior_p_min_lt20'], errors='coerce')
    d['n_prior'] = pd.to_numeric(d['n_prior'], errors='coerce')
    d['prior_miss'] = pd.to_numeric(d['prior_miss'], errors='coerce')
    for c in F_MATCH:
        if c not in d.columns:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors='coerce').replace([np.inf, -np.inf], np.nan).astype(np.float32)
    d = d.reset_index(drop=True)
    log(f'Dec panel rows={len(d)} dates={d.date.nunique()} ask>=0.8={(d.ask>=0.8).mean():.3f}')
    return d


def add_match_features_nba(legs):
    n = legs[legs['sport'] == 'NBA'].copy()
    n['cushion'] = np.where(n['side_yes'] == 1, n['f_mean'] - n['line'], n['line'] - n['f_mean'])
    n['z_cushion'] = n['cushion'] / n['f_sd'].clip(lower=0.1)
    z0 = (n['line'] - n['f_mean']) / n['f_sd'].clip(lower=0.1)
    n['miss_norm'] = np.where(n['side_yes'] == 1, norm.cdf(z0), 1.0 - norm.cdf(z0))
    n['prior_mean'] = n['f_mean']
    n['prior_sd'] = n['f_sd']
    n['prior_min_mean'] = n['f_min_mean']
    n['prior_min_sd'] = n['f_min_sd']
    n['pct_min24'] = n['f_pct_min24']
    n['pct_min20'] = n['f_pct_min20']
    n['n_prior'] = n['f_n_prior']
    n['prior_miss'] = n['f_prior_miss']
    for c in F_MATCH:
        if c not in n.columns:
            n[c] = np.nan
        n[c] = pd.to_numeric(n[c], errors='coerce').replace([np.inf, -np.inf], np.nan).astype(np.float32)
    return n


# ----------------------------------------------------------------------------- objectives

def make_weights(obj, y, ask, fair, fee):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    if obj.startswith('tailmiss_w'):
        w = 1.0 + (float(obj.split('w')[1]) - 1.0) * ((y < 0.5) & (ask >= 0.80))
        return w.astype(float)
    if obj == 'invvar':
        p = np.clip(ask, 0.02, 0.98)
        w = 1.0 / (p * (1.0 - p))
        w = np.clip(w, 0.0, 100.0)
        return (w / max(w.mean(), 1e-9)).astype(float)
    if obj == 'invfee':
        vig = np.maximum(np.asarray(fair, dtype=float) - ask, 0.0) if fair is not None else 0.0
        hurdle = vig + np.asarray(fee, dtype=float) + 0.01
        w = 1.0 / np.maximum(hurdle, 0.005)
        w = np.clip(w, 0.0, 200.0)
        return (w / max(w.mean(), 1e-9)).astype(float)
    return None


def grad_hess_prob(obj, y, z, ask, fair, fee, weights=None):
    y = np.asarray(y, dtype=float)
    z = np.asarray(z, dtype=float)
    p = sigmoid(z)
    if obj.startswith('focal_g'):
        g = float(obj.split('g')[1])
        pt = np.where(y > 0.5, p, 1.0 - p)
        pt = np.clip(pt, 1e-6, 1.0 - 1e-6)
        s = 2.0 * y - 1.0
        grad = (1.0 - pt) ** g * s * (g * np.log(pt) * pt - (1.0 - pt))
        hess = np.maximum(p * (1.0 - p) * (1.0 - pt) ** g, 1e-6)
        return grad, hess
    grad = p - y
    hess = np.maximum(p * (1.0 - p), 1e-6)
    if weights is not None:
        grad = grad * weights
        hess = np.maximum(hess * weights, 1e-6)
    return grad, hess


def grad_hess_policy(obj, y, z, ask, fee):
    y = np.asarray(y, dtype=float)
    ask = np.asarray(ask, dtype=float)
    fee = np.asarray(fee, dtype=float)
    z = np.asarray(z, dtype=float)
    sig = sigmoid(z)
    if obj == 'ev_policy':
        w = sig
        e = y - ask - fee
        grad = (-e + 2.0 * REG_EV * w) * w * (1.0 - w)
        hess = np.maximum(w * (1.0 - w), 1e-6)
        return grad, hess
    # kelly
    f = FMAX_KELLY * sig
    r = (y - ask - fee) / np.maximum(ask, 1e-4)
    q = np.maximum(1.0 + f * r, 1e-3)
    dloss_df = -r / q + 2.0 * REG_KELLY * f
    dfdz = f * (1.0 - sig)
    grad = dloss_df * dfdz
    hess = np.maximum(sig * (1.0 - sig), 1e-6)
    return grad, hess


def loss_value(obj, y, z, ask, fair, fee, weights=None):
    y = np.asarray(y, dtype=float)
    p = sigmoid(z)
    if obj in ('ev_policy', 'kelly_policy'):
        if obj == 'ev_policy':
            w = p
            e = y - np.asarray(ask, float) - np.asarray(fee, float)
            return float(np.mean(-w * e + REG_EV * w * w))
        f = FMAX_KELLY * p
        r = (y - np.asarray(ask, float) - np.asarray(fee, float)) / np.maximum(np.asarray(ask, float), 1e-4)
        return float(np.mean(-np.log(np.maximum(1.0 + f * r, 1e-3)) + REG_KELLY * f * f))
    if obj.startswith('focal_g'):
        g = float(obj.split('g')[1])
        pt = np.where(y > 0.5, p, 1.0 - p)
        pt = np.clip(pt, 1e-6, 1.0 - 1e-6)
        return float(np.mean(-(1.0 - pt) ** g * np.log(pt)))
    bce = -(y * np.log(np.clip(p, 1e-6, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-6, 1.0)))
    if weights is not None:
        bce = bce * weights
    return float(np.mean(bce))


def transform_output(obj, margin):
    if obj == 'ev_policy':
        return sigmoid(margin)
    if obj == 'kelly_policy':
        return FMAX_KELLY * sigmoid(margin)
    return np.clip(sigmoid(margin), 1e-4, 1.0 - 1e-4)


# ----------------------------------------------------------------------------- learners

def fit_predict_lgb(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval):
    import lightgbm as lgb
    if obj in POLICY_OBJS:
        def obj_fn(yp, data):
            return grad_hess_policy(obj, ytr, yp, atr, fetr)
        def eval_fn(yp, data):
            return 'loss', loss_value(obj, yval, yp, aval, fval, feval_, None), False
    else:
        def obj_fn(yp, data):
            return grad_hess_prob(obj, ytr, yp, atr, ftr, fetr, wtr)
        def eval_fn(yp, data):
            return 'loss', loss_value(obj, yval, yp, aval, fval, feval_, wval), False
    dtr = lgb.Dataset(Xtr, label=ytr, free_raw_data=False)
    dva = lgb.Dataset(Xval, label=yval, reference=dtr, free_raw_data=False)
    params = {
        'objective': obj_fn, 'learning_rate': 0.15, 'num_leaves': 15,
        'min_data_in_leaf': 100, 'feature_fraction': 0.6, 'bagging_fraction': 0.8,
        'bagging_freq': 1, 'lambda_l2': 1.0, 'max_depth': -1, 'max_bin': 63, 'verbose': -1,
        'num_threads': 1, 'seed': SEED, 'deterministic': True, 'force_row_wise': True,
    }
    bst = lgb.train(params, dtr, num_boost_round=MAX_ROUNDS, valid_sets=[dva],
                    feval=eval_fn,
                    callbacks=[lgb.early_stopping(PATIENCE, verbose=False), lgb.log_evaluation(0)])
    best = bst.best_iteration or MAX_ROUNDS
    pred = bst.predict(Xte, num_iteration=best)
    return pred, int(best)


def fit_predict_xgb(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval):
    import xgboost as xgb
    dtr = xgb.DMatrix(Xtr, label=ytr, missing=np.nan)
    dva = xgb.DMatrix(Xval, label=yval, missing=np.nan)
    dte = xgb.DMatrix(Xte, missing=np.nan)
    if obj in POLICY_OBJS:
        def obj_fn(preds, dtrain):
            return grad_hess_policy(obj, ytr, preds, atr, fetr)
        def eval_fn(preds, dtrain):
            return 'loss', loss_value(obj, yval, preds, aval, fval, feval_, None)
    else:
        def obj_fn(preds, dtrain):
            return grad_hess_prob(obj, ytr, preds, atr, ftr, fetr, wtr)
        def eval_fn(preds, dtrain):
            return 'loss', loss_value(obj, yval, preds, aval, fval, feval_, wval)
    params = {
        'eta': 0.15, 'max_depth': 3, 'min_child_weight': 50, 'subsample': 0.8,
        'colsample_bytree': 0.6, 'lambda': 1.0, 'tree_method': 'hist',
        'max_bin': 64, 'nthread': 1, 'seed': SEED, 'base_score': 0.0,
    }
    bst = xgb.train(params, dtr, num_boost_round=MAX_ROUNDS, obj=obj_fn,
                    custom_metric=eval_fn, evals=[(dva, 'val')], maximize=False,
                    early_stopping_rounds=PATIENCE, verbose_eval=False)
    best = (bst.best_iteration + 1) if bst.best_iteration is not None else MAX_ROUNDS
    pred = bst.predict(dte, iteration_range=(0, best))
    return pred, int(best)


def _prep_np(Xtr, Xval, Xte):
    Xtr = np.array(Xtr, dtype=np.float32, copy=True)
    Xval = np.array(Xval, dtype=np.float32, copy=True)
    Xte = np.array(Xte, dtype=np.float32, copy=True)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float32)
    for A in (Xtr, Xval, Xte):
        bad = ~np.isfinite(A)
        if bad.any():
            A[bad] = np.take(med, np.nonzero(bad)[1])
    mu = Xtr.mean(axis=0).astype(np.float32)
    sd = Xtr.std(axis=0).astype(np.float32)
    sd = np.where(sd > 1e-6, sd, 1.0).astype(np.float32)
    Xtr = np.clip((Xtr - mu) / sd, -6.0, 6.0)
    Xval = np.clip((Xval - mu) / sd, -6.0, 6.0)
    Xte = np.clip((Xte - mu) / sd, -6.0, 6.0)
    return Xtr, Xval, Xte


def fit_predict_rn(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval):
    Xtr, Xval, Xte = _prep_np(Xtr, Xval, Xte)
    rng = np.random.default_rng(SEED)
    d = Xtr.shape[1]
    h = 24
    W1 = (rng.standard_normal((d, h)) * math.sqrt(2.0 / max(d, 1))).astype(np.float32)
    b1 = np.zeros(h, dtype=np.float32)
    W2 = (rng.standard_normal((h, h)) * math.sqrt(2.0 / h)).astype(np.float32)
    b2 = np.zeros(h, dtype=np.float32)
    W3 = (rng.standard_normal((h, 1)) * math.sqrt(2.0 / h)).astype(np.float32)
    b3 = np.zeros(1, dtype=np.float32)
    params = [W1, b1, W2, b2, W3, b3]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    step = 0
    lr = 0.012
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    n = len(Xtr)
    bs = 16384

    def forward(X, keep=False):
        z1 = X @ W1 + b1
        a1 = np.maximum(z1, 0.0)
        z2 = a1 @ W2 + b2
        a2 = np.maximum(z2, 0.0)
        h2 = a1 + a2
        z = (h2 @ W3 + b3).ravel()
        if keep:
            return a1, a2, h2, z
        return z

    def grads(Xb, yb, askb, fairb, feeb, wb):
        a1, a2, h2, z = forward(Xb, keep=True)
        if obj in POLICY_OBJS:
            gz, _ = grad_hess_policy(obj, yb, z, askb, feeb)
        else:
            gz, _ = grad_hess_prob(obj, yb, z, askb, fairb, feeb, wb)
        gz = (gz / len(Xb)).astype(np.float32)
        gW3 = h2.T @ gz[:, None]
        gb3 = np.array([gz.sum()], dtype=np.float32)
        gh2 = gz[:, None] @ W3.T
        ga1 = gh2.copy()
        ga2 = gh2 * (a2 > 0)
        gW2 = a1.T @ ga2
        gb2 = ga2.sum(axis=0)
        ga1 = ga1 + (ga2 @ W2.T) * (a1 > 0)
        gW1 = Xb.T @ ga1
        gb1 = ga1.sum(axis=0)
        return [gW1, gb1, gW2, gb2, gW3, gb3]

    best_val = float('inf')
    best_params = [p.copy() for p in params]
    epochs = 6
    for ep in range(epochs):
        perm = rng.permutation(n)
        for i0 in range(0, n, bs):
            idx = perm[i0:i0 + bs]
            gs = grads(Xtr[idx], ytr[idx], atr[idx], ftr[idx], fetr[idx], wtr[idx] if wtr is not None else np.ones(len(idx)))
            step += 1
            for j in range(len(params)):
                # tiny weight decay
                if params[j].ndim == 2:
                    gs[j] = gs[j] + 1e-5 * params[j]
                m[j] = beta1 * m[j] + (1 - beta1) * gs[j]
                v[j] = beta2 * v[j] + (1 - beta2) * (gs[j] ** 2)
                mh = m[j] / (1 - beta1 ** step)
                vh = v[j] / (1 - beta2 ** step)
                params[j] -= lr * mh / (np.sqrt(vh) + eps)
        if ep % 2 == 1 or ep == epochs - 1:
            zv = forward(Xval)
            vl = loss_value(obj, yval, zv, aval, fval, feval_, wval)
            if vl < best_val - 1e-7:
                best_val = vl
                best_params = [p.copy() for p in params]
                stale = 0
            else:
                stale = stale + 1 if 'stale' in locals() else 1
            if stale >= 2 and ep >= 3:
                break
    for j in range(len(params)):
        params[j] = best_params[j]
    return forward(Xte)


def fit_model(obj, learner, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval):
    if learner == 'lgb':
        return fit_predict_lgb(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval)
    if learner == 'xgb':
        return fit_predict_xgb(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval)
    pred = fit_predict_rn(obj, Xtr, ytr, atr, ftr, fetr, Xval, yval, aval, fval, feval_, Xte, wtr, wval)
    return pred, 0


# ----------------------------------------------------------------------------- evaluation

def boot_roi(x, draws=DRAWS, seed=SEED):
    cols = ['date', 'net', 'cost']
    z = x[cols].dropna()
    if z.empty or z['cost'].sum() <= 0:
        return {'roi_pct': None, 'roi_ci_pct': [None, None], 'p_roi': None, 'clusters': 0}
    g = z.groupby('date', sort=False)[['net', 'cost']].sum()
    arr = g.to_numpy(float)
    point = float(arr[:, 0].sum() / max(arr[:, 1].sum(), 1e-12))
    G = len(arr)
    rng = np.random.default_rng(seed)
    sims = np.empty(draws)
    for lo in range(0, draws, 50):
        hi = min(lo + 50, draws)
        ix = rng.integers(0, G, size=(hi - lo, G))
        s = arr[ix].sum(axis=1)
        sims[lo:hi] = s[:, 0] / np.maximum(s[:, 1], 1e-12)
    return {
        'roi_pct': 100.0 * point,
        'roi_ci_pct': [float(v) for v in np.percentile(sims * 100.0, [2.5, 97.5])],
        'p_roi': p_value(point, sims),
        'clusters': int(G),
    }


def eval_slice(df, net, cost):
    if len(df) == 0:
        return {'n': 0}
    x = pd.DataFrame({'date': df['date'].to_numpy(), 'net': np.asarray(net, float),
                      'cost': np.asarray(cost, float), 'y': df['y'].to_numpy(float)})
    br = boot_roi(x)
    daily = x.groupby('date')[['net', 'cost']].sum()
    dr = daily['net'] / daily['cost'].clip(lower=1e-9)
    sharpe = float(dr.mean() / dr.std(ddof=1) * math.sqrt(252.0)) if len(dr) > 2 and dr.std(ddof=1) > 0 else None
    term = 1000.0 + float(x['net'].sum())
    hp = x[x['cost'] > 0]
    ask = df['ask'].to_numpy(float)
    sel = ask >= 0.80
    out = {
        'n': int(len(x)),
        'n_dates': int(x['date'].nunique()),
        'n_games': int(df['gid'].nunique()) if 'gid' in df.columns else None,
        'roi_pct': br['roi_pct'],
        'roi_ci_pct': br['roi_ci_pct'],
        'p_roi': br['p_roi'],
        'clusters': br['clusters'],
        'edge_pp': 100.0 * float((x['y'].to_numpy() - ask).mean()),
        'hit_rate': float(x['y'].mean()),
        'bust_rate': float(1.0 - x['y'].mean()),
        'ask_mean': float(ask.mean()),
        'highprob_n': int(sel.sum()),
        'highprob_bust_rate': float(1.0 - x['y'].to_numpy()[sel].mean()) if sel.any() else None,
        'highprob_ask_mean': float(ask[sel].mean()) if sel.any() else None,
        'sharpe': sharpe,
        'sum_net': float(x['net'].sum()),
        'sum_cost': float(x['cost'].sum()),
        'terminal_wealth_1000': term,
        'terminal_log_wealth_flat1000': float(math.log(max(term, 1e-9) / 1000.0)),
    }
    return out


def evaluate_fold(obj, learner, test_df, margin, train_info=None):
    out = {'model': obj, 'learner': learner}
    margin = np.asarray(margin, dtype=float)
    y = test_df['y'].to_numpy(float)
    ask = test_df['ask'].to_numpy(float)
    fee = test_df['fee'].to_numpy(float)
    net = y - ask - fee
    cost = ask
    out['train_info'] = train_info or {}
    if obj in PROB_OBJS:
        p = transform_output(obj, margin)
        score = p - ask - fee
        out['p_mean'] = float(p.mean())
        out['brier'] = float(np.mean((p - y) ** 2))
        out['logloss'] = float(np.mean(-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))))
        try:
            from sklearn.metrics import roc_auc_score
            out['auc'] = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None
        except Exception:
            out['auc'] = None
        # top decile by edge score
        thr = np.percentile(score, 90.0)
        sel = score >= thr
        out['top_decile'] = eval_slice(test_df.iloc[sel].reset_index(drop=True), net[sel], cost[sel])
        out['top_decile_prob'] = eval_slice(test_df.iloc[np.argsort(-p)[:max(1, int(len(p) * 0.10))]].reset_index(drop=True),
                                            net[np.argsort(-p)[:max(1, int(len(p) * 0.10))]],
                                            cost[np.argsort(-p)[:max(1, int(len(p) * 0.10))]])
        out['all_legs'] = eval_slice(test_df, net, cost)
    else:
        stake = transform_output(obj, margin)
        score = stake
        out['stake_mean'] = float(stake.mean())
        out['stake_nonzero_share'] = float((stake > 1e-4).mean())
        thr = np.percentile(score, 90.0)
        sel = score >= thr
        out['top_decile'] = eval_slice(test_df.iloc[sel].reset_index(drop=True), net[sel], cost[sel])
        # direct policy over all legs: profit = sum stake*net, cost = sum stake*ask
        net_s = stake * net
        cost_s = stake * ask
        x = pd.DataFrame({'date': test_df['date'].to_numpy(), 'net': net_s, 'cost': cost_s})
        br = boot_roi(x)
        daily = x.groupby('date')[['net', 'cost']].sum()
        dr = daily['net'] / daily['cost'].clip(lower=1e-9)
        sharpe = float(dr.mean() / dr.std(ddof=1) * math.sqrt(252.0)) if len(dr) > 2 and dr.std(ddof=1) > 0 else None
        r = net / np.maximum(ask, 1e-4)
        kelly_lw = float(np.sum(np.log(np.maximum(1.0 + stake * r, 1e-6))))
        out['direct_policy'] = {
            'n': int(len(test_df)),
            'roi_pct': br['roi_pct'],
            'roi_ci_pct': br['roi_ci_pct'],
            'p_roi': br['p_roi'],
            'sum_staked_net': float(net_s.sum()),
            'sum_staked_cost': float(cost_s.sum()),
            'mean_stake': float(stake.mean()),
            'sharpe': sharpe,
            'terminal_log_wealth_sumlog': kelly_lw,
            'terminal_log_wealth_flat1000': float(math.log(max(1000.0 + float(net_s.sum()), 1e-9) / 1000.0)),
        }
        out['all_legs'] = eval_slice(test_df, net, cost)
    return out


# ----------------------------------------------------------------------------- splits

def split_primary(df):
    tr = np.zeros(len(df), dtype=bool)
    va = np.zeros(len(df), dtype=bool)
    te = np.zeros(len(df), dtype=bool)
    for sp, g in df.groupby('sport'):
        gi = g.index.to_numpy()
        if sp == 'NCAAB':
            g2 = g[g['season'] == '2024-25']
            dates = np.sort(g2['date'].unique())
            cut = dates[int(len(dates) * 0.8)]
            tr[g2.index[g2['date'] < cut].to_numpy()] = True
            va[g2.index[g2['date'] >= cut].to_numpy()] = True
            te[g.index[g['season'] == '2025-26'].to_numpy()] = True
        else:
            tr[g.index[g['season'] == '2023-24'].to_numpy()] = True
            va[g.index[g['season'] == '2024-25'].to_numpy()] = True
            te[g.index[g['season'] == '2025-26'].to_numpy()] = True
    return tr, va, te


def split_secondary(df):
    tr = np.zeros(len(df), dtype=bool)
    va = np.zeros(len(df), dtype=bool)
    te = np.zeros(len(df), dtype=bool)
    for sp, g in df.groupby('sport'):
        if sp == 'NCAAB':
            continue
        g2 = g[g['season'] == '2023-24']
        dates = np.sort(g2['date'].unique())
        cut = dates[int(len(dates) * 0.8)]
        tr[g2.index[g2['date'] < cut].to_numpy()] = True
        va[g2.index[g2['date'] >= cut].to_numpy()] = True
        te[g.index[g['season'] == '2024-25'].to_numpy()] = True
    return tr, va, te


def subsample_train(df, max_rows=50000):
    if len(df) <= max_rows:
        return df
    rng = np.random.default_rng(SEED)
    idx = np.sort(rng.choice(len(df), size=max_rows, replace=False))
    return df.iloc[idx].reset_index(drop=True)


def trim_val_chrono(val_df, max_rows=20000):
    if len(val_df) <= max_rows:
        return val_df
    s = val_df.sort_values('date')
    return s.iloc[-max_rows:]


# ----------------------------------------------------------------------------- main

def main():
    t0 = time.time()
    df = build_primary_panel()
    dec = build_dec_panel()
    log(f'primary panel rows={len(df)} features={len(F_PRIMARY_ALL)}')

    results = {}
    pred_parts = []
    runs = []
    sport_break = []
    MCODE = {m: i for i, m in enumerate(OBJ_NAMES)}
    LCODE = {m: i for i, m in enumerate(LEARNERS)}
    DCODE = {'2025-26_all': 0, '2024-25_all': 1, 'Dec2026_NBA_realask': 2}

    # ---------------- primary 2025-26 holdout (all sports)
    tr_m, va_m, te_m = split_primary(df)
    train_df = subsample_train(df[tr_m].copy(), 50000)
    val_df = trim_val_chrono(df[va_m].copy())
    test_df = df[te_m].copy().reset_index(drop=True)
    log(f'primary split train={len(train_df)} val={len(val_df)} test={len(test_df)} '
        f'(test per sport: {test_df.groupby("sport").size().to_dict()})')

    Xtr = train_df[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    Xva = val_df[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    Xte = test_df[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    ytr = train_df['y'].to_numpy(float)
    yva = val_df['y'].to_numpy(float)
    atr = train_df['ask'].to_numpy(float); ava = val_df['ask'].to_numpy(float)
    ftr = train_df['fair'].to_numpy(float); fva = val_df['fair'].to_numpy(float)
    fetr = train_df['fee'].to_numpy(float); feva = val_df['fee'].to_numpy(float)

    for obj in OBJ_NAMES:
        wtr = make_weights(obj, ytr, atr, ftr, fetr)
        wva = make_weights(obj, yva, ava, fva, feva)
        for learner in LEARNERS:
            log(f'primary 2025-26 {obj} {learner}')
            margin, best = fit_model(obj, learner, Xtr, ytr, atr, ftr, fetr,
                                     Xva, yva, ava, fva, feva, Xte, wtr, wva)
            ev = evaluate_fold(obj, learner, test_df, margin, {'best_iter': best, 'n_train': len(train_df), 'n_val': len(val_df)})
            ev['dataset'] = '2025-26_all'
            ev['sport_scope'] = 'ALL'
            results[f'2025-26_all|{obj}|{learner}'] = ev
            runs.append(ev)
            out = transform_output(obj, margin).astype(np.float32)
            pred_parts.append(pd.DataFrame({
                'dataset': np.int8(DCODE['2025-26_all']), 'model': np.int8(MCODE[obj]),
                'learner': np.int8(LCODE[learner]), 'row_idx': np.arange(len(test_df), dtype=np.int32),
                'output': out, 'margin': np.asarray(margin, dtype=np.float32),
            }))
            # per-sport breakdown computed immediately (no large in-memory string frame)
            for sp in sorted(test_df['sport'].unique()):
                smask = (test_df['sport'].to_numpy() == sp)
                if smask.sum() < 50:
                    continue
                gs = test_df.loc[smask].reset_index(drop=True)
                o_sp = out[smask].astype(float)
                ask_sp = gs['ask'].to_numpy(float); fee_sp = gs['fee'].to_numpy(float)
                y_sp = gs['y'].to_numpy(float)
                net_sp = y_sp - ask_sp - fee_sp
                score_sp = o_sp if obj in POLICY_OBJS else (o_sp - ask_sp - fee_sp)
                sel_sp = score_sp >= np.percentile(score_sp, 90.0)
                ev_sp = eval_slice(gs[sel_sp].reset_index(drop=True), net_sp[sel_sp], ask_sp[sel_sp])
                sport_break.append({'model': obj, 'learner': learner, 'sport': sp, 'dataset': '2025-26',
                                    'top_decile': ev_sp})
            log(f'  top-decile ROI={ev.get("top_decile",{}).get("roi_pct")} CI={ev.get("top_decile",{}).get("roi_ci_pct")} '
                f'bust={ev.get("top_decile",{}).get("bust_rate")}')
    results['sport_breakdown_2025_26'] = sport_break
    test_df[['date', 'gid', 'sport', 'market', 'side', 'line', 'y', 'ask', 'fee']].to_parquet(
        ROOT / 'fbq030_rows_2025_26.parquet', index=False)

    # ---------------- secondary 2024-25 fold (LightGBM only)
    tr_s, va_s, te_s = split_secondary(df)
    tr2 = subsample_train(df[tr_s].copy(), 30000); va2 = trim_val_chrono(df[va_s].copy()); te2 = df[te_s].copy().reset_index(drop=True)
    log(f'secondary 2024-25 split train={len(tr2)} val={len(va2)} test={len(te2)}')
    Xtr2 = tr2[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    Xva2 = va2[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    Xte2 = te2[F_PRIMARY_ALL].to_numpy(dtype=np.float32)
    for obj in OBJ_NAMES:
        ytr2 = tr2['y'].to_numpy(float); yva2 = va2['y'].to_numpy(float)
        atr2 = tr2['ask'].to_numpy(float); ava2 = va2['ask'].to_numpy(float)
        ftr2 = tr2['fair'].to_numpy(float); fva2 = va2['fair'].to_numpy(float)
        fetr2 = tr2['fee'].to_numpy(float); feva2 = va2['fee'].to_numpy(float)
        wtr2 = make_weights(obj, ytr2, atr2, ftr2, fetr2)
        wva2 = make_weights(obj, yva2, ava2, fva2, feva2)
        log(f'secondary 2024-25 {obj} lgb')
        margin, best = fit_model(obj, 'lgb', Xtr2, ytr2, atr2, ftr2, fetr2,
                                 Xva2, yva2, ava2, fva2, feva2, Xte2, wtr2, wva2)
        ev = evaluate_fold(obj, 'lgb', te2, margin, {'best_iter': best, 'n_train': len(tr2), 'n_val': len(va2)})
        ev['dataset'] = '2024-25_all'
        ev['sport_scope'] = 'NBA/NFL/NHL'
        results[f'2024-25_all|{obj}|lgb'] = ev
        runs.append(ev)
        out = transform_output(obj, margin).astype(np.float32)
        pred_parts.append(pd.DataFrame({
            'dataset': np.int8(DCODE['2024-25_all']), 'model': np.int8(MCODE[obj]),
            'learner': np.int8(LCODE['lgb']), 'row_idx': np.arange(len(te2), dtype=np.int32),
            'output': out, 'margin': np.asarray(margin, dtype=np.float32),
        }))
    te2[['date', 'gid', 'sport', 'market', 'side', 'line', 'y', 'ask', 'fee']].to_parquet(
        ROOT / 'fbq030_rows_2024_25.parquet', index=False)
    sec_counts = {'train_rows': int(len(tr2)), 'val_rows': int(len(va2)), 'test_rows': int(len(te2))}

    del Xtr, Xva, Xte, Xtr2, Xva2, Xte2, tr2, va2

    # ---------------- Dec 2026 real-ask forward NBA (matched features)
    nba_hist = add_match_features_nba(df)
    tr_d = nba_hist[nba_hist['season'].isin(['2023-24', '2024-25'])].copy()
    va_d = nba_hist[nba_hist['season'] == '2025-26'].copy()
    te_d = dec.copy().reset_index(drop=True)
    tr_d = subsample_train(tr_d, 50000)
    va_d = trim_val_chrono(va_d, max_rows=20000)
    log(f'Dec forward split train={len(tr_d)} val={len(va_d)} test={len(te_d)} feats={len(F_MATCH)}')
    Xtrd = tr_d[F_MATCH].to_numpy(dtype=np.float32)
    Xvad = va_d[F_MATCH].to_numpy(dtype=np.float32)
    Xted = te_d[F_MATCH].to_numpy(dtype=np.float32)
    ytrd = tr_d['y'].to_numpy(float); yvad = va_d['y'].to_numpy(float)
    atrd = tr_d['ask'].to_numpy(float); avad = va_d['ask'].to_numpy(float)
    ftrd = tr_d['fair'].to_numpy(float); fvad = va_d['fair'].to_numpy(float)
    fetrd = tr_d['fee'].to_numpy(float); fevad = va_d['fee'].to_numpy(float)

    for obj in OBJ_NAMES:
        wtrd = make_weights(obj, ytrd, atrd, ftrd, fetrd)
        wvad = make_weights(obj, yvad, avad, fvad, fevad)
        for learner in LEARNERS:
            log(f'Dec 2026 NBA {obj} {learner}')
            margin, best = fit_model(obj, learner, Xtrd, ytrd, atrd, ftrd, fetrd,
                                     Xvad, yvad, avad, fvad, fevad, Xted, wtrd, wvad)
            ev = evaluate_fold(obj, learner, te_d, margin, {'best_iter': best, 'n_train': len(tr_d), 'n_val': len(va_d)})
            ev['dataset'] = 'Dec2026_NBA_realask'
            ev['sport_scope'] = 'NBA'
            results[f'Dec2026_NBA_realask|{obj}|{learner}'] = ev
            runs.append(ev)
            out = transform_output(obj, margin).astype(np.float32)
            pred_parts.append(pd.DataFrame({
                'dataset': np.int8(DCODE['Dec2026_NBA_realask']), 'model': np.int8(MCODE[obj]),
                'learner': np.int8(LCODE[learner]), 'row_idx': np.arange(len(te_d), dtype=np.int32),
                'output': out, 'margin': np.asarray(margin, dtype=np.float32),
            }))
            log(f'  top-decile ROI={ev.get("top_decile",{}).get("roi_pct")} CI={ev.get("top_decile",{}).get("roi_ci_pct")} '
                f'bust={ev.get("top_decile",{}).get("bust_rate")}')
    dec_cols = [c for c in ['date', 'gid', 'sport', 'market', 'side', 'line', 'y', 'ask', 'fee'] if c in te_d.columns]
    te_d[dec_cols].to_parquet(ROOT / 'fbq030_rows_dec2026.parquet', index=False)

    # ---------------- multiplicity over primary cells
    tests = []
    for ev in runs:
        ds = ev['dataset']; obj = ev['model']; lr = ev['learner']
        td = ev.get('top_decile', {})
        if td.get('n', 0) >= 50 and td.get('roi_pct') is not None:
            tests.append({'dataset': ds, 'model': obj, 'learner': lr, 'metric': 'top_decile_roi_pct',
                          'estimate': td['roi_pct'], 'ci_lo': td['roi_ci_pct'][0], 'ci_hi': td['roi_ci_pct'][1],
                          'p': td['p_roi'], 'n': td['n'], 'bust_rate': td.get('bust_rate'),
                          'highprob_bust_rate': td.get('highprob_bust_rate'),
                          'sharpe': td.get('sharpe'), 'terminal_log_wealth': td.get('terminal_log_wealth_flat1000')})
        if obj in POLICY_OBJS:
            dp = ev.get('direct_policy', {})
            if dp.get('n', 0) >= 50 and dp.get('roi_pct') is not None:
                tests.append({'dataset': ds, 'model': obj, 'learner': lr, 'metric': 'direct_policy_roi_pct',
                              'estimate': dp['roi_pct'], 'ci_lo': dp['roi_ci_pct'][0], 'ci_hi': dp['roi_ci_pct'][1],
                              'p': dp['p_roi'], 'n': dp['n'], 'bust_rate': None,
                              'highprob_bust_rate': None, 'sharpe': dp.get('sharpe'),
                              'terminal_log_wealth': dp.get('terminal_log_wealth_flat1000')})
        # high-prob subset top decile bust-rate test? store separately below
    # add high-prob (ask>=0.8) top-decile results as tests too
    for ev in runs:
        td = ev.get('top_decile', {})
        if td.get('highprob_n', 0) >= 50 and td.get('highprob_bust_rate') is not None:
            tests.append({'dataset': ev['dataset'], 'model': ev['model'], 'learner': ev['learner'],
                          'metric': 'top_decile_highprob_bust_rate',
                          'estimate': td['highprob_bust_rate'], 'ci_lo': None, 'ci_hi': None,
                          'p': None, 'n': td['highprob_n'], 'bust_rate': td['highprob_bust_rate'],
                          'highprob_bust_rate': td['highprob_bust_rate'], 'sharpe': None,
                          'terminal_log_wealth': None})
    tdf = pd.DataFrame(tests)
    if len(tdf):
        # BH/Holm on ROI tests only (p not None)
        tdf['q_bh'] = np.nan
        tdf['p_holm'] = np.nan
        ok = tdf['p'].notna()
        if ok.any():
            tdf.loc[ok, 'q_bh'] = bh_q(tdf.loc[ok, 'p'].to_numpy(float))
            tdf.loc[ok, 'p_holm'] = holm_p(tdf.loc[ok, 'p'].to_numpy(float))
    results['tests'] = tdf.to_dict(orient='records')

    # summary by model/learner/dataset
    summary_rows = []
    for ev in runs:
        td = ev.get('top_decile', {})
        summary_rows.append({
            'dataset': ev['dataset'], 'model': ev['model'], 'learner': ev['learner'],
            'n_test': ev.get('all_legs', {}).get('n'), 'n_top_decile': td.get('n'),
            'top_decile_roi_pct': td.get('roi_pct'), 'top_decile_roi_ci_lo': td.get('roi_ci_pct', [None, None])[0],
            'top_decile_roi_ci_hi': td.get('roi_ci_pct', [None, None])[1],
            'top_decile_p': td.get('p_roi'),
            'top_decile_hit_rate': td.get('hit_rate'), 'top_decile_bust_rate': td.get('bust_rate'),
            'top_decile_highprob_n': td.get('highprob_n'),
            'top_decile_highprob_bust_rate': td.get('highprob_bust_rate'),
            'top_decile_sharpe': td.get('sharpe'),
            'top_decile_terminal_log_wealth': td.get('terminal_log_wealth_flat1000'),
            'brier': ev.get('brier'), 'logloss': ev.get('logloss'), 'auc': ev.get('auc'),
            'direct_policy_roi_pct': ev.get('direct_policy', {}).get('roi_pct') if 'direct_policy' in ev else None,
            'direct_policy_roi_ci_lo': ev.get('direct_policy', {}).get('roi_ci_pct', [None, None])[0] if 'direct_policy' in ev else None,
            'direct_policy_roi_ci_hi': ev.get('direct_policy', {}).get('roi_ci_pct', [None, None])[1] if 'direct_policy' in ev else None,
            'direct_policy_sharpe': ev.get('direct_policy', {}).get('sharpe') if 'direct_policy' in ev else None,
            'direct_policy_log_wealth': ev.get('direct_policy', {}).get('terminal_log_wealth_flat1000') if 'direct_policy' in ev else None,
        })
    sdf = pd.DataFrame(summary_rows)
    sdf.to_csv(ROOT / 'fbq030_metrics.csv', index=False, na_rep='')
    tdf.to_csv(ROOT / 'fbq030_tests.csv', index=False, na_rep='')

    preds_all = pd.concat(pred_parts, ignore_index=True)
    preds_all.to_parquet(ROOT / 'fbq030_oos_predictions.parquet', index=False)
    log(f'saved predictions rows={len(preds_all)}')

    # compact results JSON (include full ev summaries)
    results['meta'] = {
        'study': 'FBQ-030', 'seed': SEED, 'draws': DRAWS,
        'panel_rows': int(len(df)), 'dec_rows': int(len(dec)),
        'primary_features': F_PRIMARY_ALL, 'matched_features': F_MATCH,
        'n_models': len(OBJ_NAMES), 'objectives': OBJ_NAMES, 'learners': LEARNERS,
        'fmax_kelly': FMAX_KELLY, 'reg_ev': REG_EV, 'reg_kelly': REG_KELLY,
        'splits': {
            'primary_2025_26': {'train_rows': int(tr_m.sum()), 'val_rows': int(len(val_df)), 'test_rows': int(len(test_df))},
            'secondary_2024_25_lgb': sec_counts,
            'dec2026_nba': {'train_rows': int(len(tr_d)), 'val_rows': int(len(va_d)), 'test_rows': int(len(te_d))},
        },
        'runtime_s': None,
    }
    results['meta']['runtime_s'] = float(time.time() - t0)
    with open(ROOT / 'fbq030_custom_objectives.json', 'w') as fh:
        json.dump(sanitize(results), fh, indent=2)
    log('done json+artifacts')


if __name__ == '__main__':
    main()
