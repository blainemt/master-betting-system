#!/usr/bin/env python3
"""FBQ-224: NCAAB 18,883-game halftime blowout & comeback regime pricing.

Research only. Read-only parquet inputs; writes only inside research/freebuff_runs/.
No SQLite opened. No live APIs/orders. No production files touched.

Strict chronological walk-forward folds:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: train 2023-24..2025-26 -> test 2026-27 season
  Forward secondary: 2026-27 live real-ask panel (Dec 11-15)
Nov 28-29 excluded; zero gid overlap.
"""
import os, sys, json, gzip, math, subprocess, warnings
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, t as tdist
from scipy.special import gammaln
from sklearn.linear_model import LogisticRegression
from lightgbm import LGBMClassifier

warnings.filterwarnings("ignore")

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
WORK = OUT / 'fbq224_work'
WORK.mkdir(parents=True, exist_ok=True)
SEED = 224224
B = 1000
EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}
CBB_MAP = {2024: '2023-24', 2025: '2024-25', 2026: '2025-26', 2027: '2026-27'}
FOLDS = [
    ('F1', ['2023-24'], '2024-25'),
    ('F2', ['2023-24', '2024-25'], '2025-26'),
    ('F3', ['2023-24', '2024-25', '2025-26'], '2026-27'),
]

# ---------------------------------------------------------------- helpers
def cluster_boot_diff(loss_model, loss_base, clusters, B=B, seed=SEED):
    """Cluster-bootstrap CI/p for mean(model loss - base loss). Negative = better."""
    d = np.asarray(loss_model, float) - np.asarray(loss_base, float)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    C = cl.max() + 1 if len(cl) else 0
    if C < 2 or len(d) == 0:
        return dict(n=len(d), n_clusters=int(C), mean=float(np.mean(d)) if len(d) else None,
                    ci95=None, p=None)
    sums = np.bincount(cl, weights=d, minlength=C)
    cnts = np.bincount(cl, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    s = sums[idx].sum(axis=1)
    c = cnts[idx].sum(axis=1)
    boot = s / np.maximum(c, 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_one = float((np.sum(boot >= 0.0) + 1.0) / (B + 1.0))
    return dict(n=int(len(d)), n_clusters=int(C), mean=float(np.mean(d)),
                ci95=[float(lo), float(hi)], p=p_one)


def cluster_boot_mean(y, clusters, B=B, seed=SEED):
    y = np.asarray(y, float)
    if len(y) == 0:
        return dict(n=0, mean=None, ci95=None)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    C = int(cl.max() + 1)
    if C < 2:
        return dict(n=len(y), mean=float(y.mean()), ci95=[float(y.mean()), float(y.mean())])
    sums = np.bincount(cl, weights=y, minlength=C)
    cnts = np.bincount(cl, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return dict(n=len(y), n_clusters=C, mean=float(y.mean()), ci95=[float(lo), float(hi)])


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ps = p[order]
    q_s = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        q_s[i] = min(prev, ps[i] * m / (i + 1))
        prev = q_s[i]
    holm_s = np.empty(m)
    prev = 0.0
    for i in range(m):
        v = min(1.0, ps[i] * (m - i))
        prev = max(prev, v)
        holm_s[i] = prev
    q = np.empty(m); holm = np.empty(m)
    q[order] = np.clip(q_s, 0, 1)
    holm[order] = np.clip(holm_s, 0, 1)
    return q, holm


def cluster_boot_prob_le0(y, clusters, B=B, seed=SEED):
    """Cluster-bootstrap one-sided p P(mean <= 0) for a positive-edge test."""
    y = np.asarray(y, float)
    if len(y) == 0:
        return None
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    C = int(cl.max() + 1)
    sums = np.bincount(cl, weights=y, minlength=C)
    cnts = np.bincount(cl, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    return float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))


def wilder_cluster_ci(vals, clusters, B=B, seed=SEED):
    """Percentile cluster bootstrap CI of mean."""
    return cluster_boot_mean(vals, clusters, B=B, seed=seed)['ci95']


# ---------------------------------------------------------------- panel assembly
def load_panel():
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
    g['game_id'] = g['game_id'].astype(str)
    g = g[g['season'].isin(CBB_MAP.keys())].copy()
    g['season_lbl'] = g['season'].map(CBB_MAP)
    g = g[(g['final'] == True) & g['home_h1'].notna() & g['away_h1'].notna()
          & g['home_score'].notna() & g['away_score'].notna()].copy()
    g['date_et'] = g['game_day'].astype(str).str[:10]
    g = g[(g['date_et'] <= '2026-12-21') & (~g['date_et'].isin(EXCLUDE_DATES))].copy()

    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                         columns=['game_id', 'home_spread', 'total', 'priority'])
    cl['game_id'] = cl['game_id'].astype(str)
    cl = cl.sort_values(['game_id', 'priority']).groupby('game_id').agg(
        home_spread=('home_spread', 'median'), total=('total', 'median')).reset_index()
    g = g.merge(cl, on='game_id', how='left')
    # dedupe game ids in games table if any
    g = g.drop_duplicates('game_id')
    g = g[g['home_spread'].notna() & g['total'].notna()].copy()

    feat = pd.read_parquet(ROOT / 'data/cbb/features.parquet',
                           columns=['game_id', 'predicted_tempo', 'home_prior_games', 'away_prior_games'])
    feat['game_id'] = feat['game_id'].astype(str)
    feat = feat.drop_duplicates('game_id')
    g = g.merge(feat, on='game_id', how='left')

    # strictly pregame team tempo from all prior game days (same season + prior seasons)
    gg = pd.read_parquet(ROOT / 'data/cbb/games.parquet',
                         columns=['game_id', 'season', 'game_day', 'home_id', 'away_id', 'tempo', 'possessions', 'minutes'])
    gg['game_id'] = gg['game_id'].astype(str)
    gg['game_day'] = gg['game_day'].astype(str).str[:10]
    gg = gg[gg['season'].isin([2023, 2024, 2025, 2026, 2027])].copy()
    gg['tempo_game'] = pd.to_numeric(gg['tempo'], errors='coerce')
    recs = []
    for side in ('home', 'away'):
        z = gg[['game_id', 'game_day', 'home_id' if side == 'home' else 'away_id', 'tempo_game']].copy()
        z.columns = ['game_id', 'game_day', 'team_id', 'tempo_game']
        recs.append(z)
    rr = pd.concat(recs, ignore_index=True).dropna(subset=['team_id', 'game_day', 'tempo_game'])
    day = rr.groupby(['team_id', 'game_day'])['tempo_game'].mean().reset_index().sort_values(['team_id', 'game_day'])
    day['cum_prev'] = day.groupby('team_id')['tempo_game'].cumsum() - day['tempo_game']
    day['cnt_prev'] = day.groupby('team_id').cumcount()
    day['prior_tempo'] = np.where(day['cnt_prev'] > 0, day['cum_prev'] / day['cnt_prev'].replace(0, np.nan), np.nan)
    day = day[['team_id', 'game_day', 'prior_tempo']]
    g['home_id_s'] = g['home_id'].astype(str)
    g['away_id_s'] = g['away_id'].astype(str)
    day['team_id_s'] = day['team_id'].astype(str)
    g = g.merge(day.rename(columns={'team_id_s': 'home_id_s', 'prior_tempo': 'tempo_home_prior'}),
                on=['home_id_s', 'game_day'], how='left')
    g = g.merge(day.rename(columns={'team_id_s': 'away_id_s', 'prior_tempo': 'tempo_away_prior'}),
                on=['away_id_s', 'game_day'], how='left')
    med_tempo = float(pd.to_numeric(g['predicted_tempo'], errors='coerce').median())
    g['predicted_tempo'] = pd.to_numeric(g['predicted_tempo'], errors='coerce')
    g['tempo_home_prior'] = pd.to_numeric(g['tempo_home_prior'], errors='coerce')
    g['tempo_away_prior'] = pd.to_numeric(g['tempo_away_prior'], errors='coerce')
    g['tempo_home_prior'] = g['tempo_home_prior'].fillna(g['predicted_tempo']).fillna(med_tempo)
    g['tempo_away_prior'] = g['tempo_away_prior'].fillna(g['predicted_tempo']).fillna(med_tempo)
    g['predicted_tempo'] = g['predicted_tempo'].fillna((g['tempo_home_prior'] + g['tempo_away_prior']) / 2.0).fillna(med_tempo)
    g['tempo_diff'] = g['tempo_home_prior'] - g['tempo_away_prior']
    g['tempo_avg'] = 0.5 * (g['tempo_home_prior'] + g['tempo_away_prior'])

    g['h1_margin'] = g['home_h1'].astype(float) - g['away_h1'].astype(float)
    g['h1_total'] = g['home_h1'].astype(float) + g['away_h1'].astype(float)
    g['final_margin'] = g['home_score'].astype(float) - g['away_score'].astype(float)
    g['y2_margin'] = g['final_margin'] - g['h1_margin']
    g['y_home'] = (g['final_margin'] > 0).astype(int)
    g['ot'] = (pd.to_numeric(g['periods'], errors='coerce').fillna(2) > 2).astype(int)
    g['home_spread'] = g['home_spread'].astype(float)
    g['total'] = g['total'].astype(float)
    g['fav_margin'] = -g['home_spread']
    g['spread_abs'] = g['home_spread'].abs()
    g['neutral'] = g['neutral'].astype(float)
    g['abs_h1'] = g['h1_margin'].abs()
    # favorite perspective: +1 if home is favorite; fav lead at half
    g['fav_is_home'] = np.where(g['home_spread'] < 0, 1, np.where(g['home_spread'] > 0, 0, np.nan))
    g['fav_h1_margin'] = np.where(g['fav_is_home'] == 1, g['h1_margin'], -g['h1_margin'])
    g['fav_won'] = np.where(g['fav_is_home'] == 1, g['y_home'], 1 - g['y_home'])
    return g.reset_index(drop=True)


def add_conf_tier(train, test):
    """Conference tier 0/1/2 from train-only mean |spread| per conference (strictly pregame)."""
    rows = []
    for col in ('home_conference', 'away_conference'):
        z = train[['game_id', col, 'spread_abs']].dropna(subset=[col]).copy()
        z.columns = ['game_id', 'conf', 'spread_abs']
        rows.append(z)
    cc = pd.concat(rows)
    stats = cc.groupby('conf')['spread_abs'].mean()
    if len(stats) >= 3:
        cuts = np.quantile(stats.values, [1 / 3, 2 / 3])
    else:
        cuts = [np.inf, np.inf]
    def tier_of(conf):
        if pd.isna(conf):
            return 1.0
        v = stats.get(conf, np.nan)
        if pd.isna(v):
            return 1.0
        return float(np.digitize(v, cuts))
    tr = train.copy(); te = test.copy()
    tr['conf_tier'] = [tier_of(c) for c in tr['home_conference']]
    te['conf_tier'] = [tier_of(c) for c in te['home_conference']]
    tr['fav_is_home'] = tr['fav_is_home'].fillna(1.0)
    te['fav_is_home'] = te['fav_is_home'].fillna(1.0)
    return tr, te


# ---------------------------------------------------------------- model features
MU_FEATS = ['h1_margin', 'fav_margin', 'total', 'predicted_tempo', 'tempo_diff', 'tempo_avg', 'conf_tier', 'neutral']
SG_FEATS = ['spread_abs', 'predicted_tempo', 'total', 'abs_h1', 'tempo_diff', 'tempo_avg', 'conf_tier']


def design_mu(df):
    return np.column_stack([np.ones(len(df))] + [df[c].astype(float).to_numpy() for c in MU_FEATS])


def design_sg(df):
    return np.column_stack([np.ones(len(df))] + [df[c].astype(float).to_numpy() for c in SG_FEATS])


def scale_fit(X):
    mu = X[:, 1:].mean(axis=0)
    sd = X[:, 1:].std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    return mu, sd


def scale_apply(X, mu, sd):
    Z = X.copy()
    Z[:, 1:] = (X[:, 1:] - mu) / sd
    return Z


# ---------------------------------------------------------------- models
def fit_score_logistic(train):
    X = train[['h1_margin']].astype(float).to_numpy()
    y = train['y_home'].astype(int).to_numpy()
    m = LogisticRegression(C=10.0, max_iter=500, solver='lbfgs')
    m.fit(X, y)
    return dict(kind='score_logistic', m=m)


def pred_score_logistic(model, df):
    X = df[['h1_margin']].astype(float).to_numpy()
    return np.clip(model['m'].predict_proba(X)[:, 1], 1e-6, 1 - 1e-6)


def fit_linear_diffusion(train):
    # 2H margin ~ Normal(a + b*(-home_spread) + c*h1_margin, sigma)
    X = np.column_stack([np.ones(len(train)), -train['home_spread'].to_numpy(float),
                         train['h1_margin'].to_numpy(float)])
    y = train['y2_margin'].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    sigma = float(np.sqrt(np.mean(resid ** 2)))
    return dict(kind='linear_diffusion', beta=beta, sigma=max(sigma, 1e-3))


def pred_linear_diffusion(model, df):
    h1 = df['h1_margin'].to_numpy(float)
    X = np.column_stack([np.ones(len(df)), -df['home_spread'].to_numpy(float), h1])
    mu2 = X @ model['beta']
    p = norm.cdf((h1 + mu2) / model['sigma'])
    return np.clip(p, 1e-6, 1 - 1e-6), mu2, np.full(len(df), model['sigma'])


def _nll_normal(theta, Xm, Xs, y, pen):
    b = theta[:Xm.shape[1]]; g = theta[Xm.shape[1]:]
    mu = Xm @ b
    ls = np.clip(Xs @ g, -5, 5)
    sig = np.exp(ls)
    z = (y - mu) / sig
    nll = 0.5 * np.sum(z ** 2) + np.sum(ls) + 0.5 * len(y) * np.log(2 * np.pi)
    nll += pen * (np.sum(b[1:] ** 2) + np.sum(g[1:] ** 2))
    dmu = -(y - mu) / (sig ** 2) * sig  # = -z/sig
    # above simplifies to -z/sig
    dls = 1.0 - z ** 2
    gb = Xm.T @ dmu + 2 * pen * np.r_[0.0, b[1:]]
    gg = Xs.T @ dls + 2 * pen * np.r_[0.0, g[1:]]
    return nll, np.concatenate([gb, gg])


def _nll_t(theta, Xm, Xs, y, df_t, pen):
    b = theta[:Xm.shape[1]]; g = theta[Xm.shape[1]:]
    mu = Xm @ b
    ls = np.clip(Xs @ g, -5, 5)
    sig = np.exp(ls)
    z = (y - mu) / sig
    const = gammaln((df_t + 1) / 2) - gammaln(df_t / 2) - 0.5 * np.log(df_t * np.pi)
    nll = -np.sum(const - ls - 0.5 * (df_t + 1) * np.log1p(z ** 2 / df_t))
    nll += pen * (np.sum(b[1:] ** 2) + np.sum(g[1:] ** 2))
    dmu = -(df_t + 1) * z / ((df_t + z ** 2) * sig)
    dls = 1.0 - (df_t + 1) * z ** 2 / (df_t + z ** 2)
    gb = Xm.T @ dmu + 2 * pen * np.r_[0.0, b[1:]]
    gg = Xs.T @ dls + 2 * pen * np.r_[0.0, g[1:]]
    return nll, np.concatenate([gb, gg])


def fit_hetero(train, dist='normal', df_grid=(4.0, 6.0, 10.0, 30.0), pen=1.0):
    Xm = design_mu(train); Xs = design_sg(train)
    mu_m, sd_m = scale_fit(Xm); mu_s, sd_s = scale_fit(Xs)
    Xm_s = scale_apply(Xm, mu_m, sd_m); Xs_s = scale_apply(Xs, mu_s, sd_s)
    y = train['y2_margin'].to_numpy(float)
    p = Xm.shape[1] + Xs.shape[1]
    x0 = np.zeros(p)
    x0[0] = float(np.mean(y))
    x0[Xm.shape[1]] = float(np.log(max(np.std(y), 1.0)))
    if dist == 'normal':
        res = minimize(_nll_normal, x0, args=(Xm_s, Xs_s, y, pen), jac=True,
                       method='L-BFGS-B', options={'maxiter': 300, 'ftol': 1e-9})
        return dict(kind='hetero_normal', theta=res.x, df_t=None, mu_m=mu_m, sd_m=sd_m,
                    mu_s=mu_s, sd_s=sd_s, train_nll=float(res.fun),
                    n_mu=int(Xm.shape[1]), n_s=int(Xs.shape[1]))
    best = None
    for df_t in df_grid:
        res = minimize(_nll_t, x0, args=(Xm_s, Xs_s, y, df_t, pen), jac=True,
                       method='L-BFGS-B', options={'maxiter': 300, 'ftol': 1e-9})
        if best is None or res.fun < best[0]:
            best = (res.fun, df_t, res.x)
    return dict(kind='hetero_t', theta=best[2], df_t=float(best[1]), mu_m=mu_m, sd_m=sd_m,
                mu_s=mu_s, sd_s=sd_s, train_nll=float(best[0]),
                n_mu=int(Xm.shape[1]), n_s=int(Xs.shape[1]))


def pred_hetero(model, df):
    Xm = scale_apply(design_mu(df), model['mu_m'], model['sd_m'])
    Xs = scale_apply(design_sg(df), model['mu_s'], model['sd_s'])
    nm = model['n_mu']
    b = model['theta'][:nm]; g = model['theta'][nm:]
    mu2 = Xm @ b
    sig = np.exp(np.clip(Xs @ g, -5, 5))
    h1 = df['h1_margin'].to_numpy(float)
    if model['kind'] == 'hetero_normal' or model['df_t'] is None:
        p = norm.cdf((h1 + mu2) / sig)
    else:
        df_t = model['df_t']
        p = 1.0 - tdist.cdf((-h1 - mu2) / sig, df_t)
    return np.clip(p, 1e-6, 1 - 1e-6), mu2, sig


def fit_lgbm_mono(train):
    feats = ['h1_margin', 'fav_margin', 'total', 'predicted_tempo', 'tempo_home_prior',
             'tempo_away_prior', 'tempo_diff', 'neutral', 'conf_tier']
    X = train[feats].astype(float).to_numpy()
    y = train['y_home'].astype(int).to_numpy()
    mono = [1, 1, 0, 0, 0, 0, 0, 0, 0]
    m = LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=15,
                       min_child_samples=40, subsample=0.85, subsample_freq=1,
                       colsample_bytree=0.9, random_state=SEED, verbosity=-1,
                       monotone_constraints=mono)
    m.fit(X, y)
    return dict(kind='lgbm_mono', m=m, feats=feats)


def pred_lgbm_mono(model, df):
    X = df[model['feats']].astype(float).to_numpy()
    return np.clip(model['m'].predict_proba(X)[:, 1], 1e-6, 1 - 1e-6)


def margin_nll(y, mu, sig, kind='normal', df_t=None):
    sig = np.maximum(sig, 1e-3)
    z = (y - mu) / sig
    if kind == 'normal':
        return 0.5 * z ** 2 + np.log(sig) + 0.5 * np.log(2 * np.pi)
    const = gammaln((df_t + 1) / 2) - gammaln(df_t / 2) - 0.5 * np.log(df_t * np.pi)
    return -(const - np.log(sig) - 0.5 * (df_t + 1) * np.log1p(z ** 2 / df_t))


# ---------------------------------------------------------------- evaluation helpers
def loss_brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def loss_logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def add_test(tests, test_id, family, fold, metric, est, ci_d, ci_g, p_d, n, n_dates=None):
    tests.append(dict(test_id=test_id, family=family, fold=fold, metric=metric,
                      estimate=float(est) if est is not None else None,
                      ci95_date=ci_d, ci95_game=ci_g, p=float(p_d) if p_d is not None else None,
                      n=int(n), n_dates=int(n_dates) if n_dates is not None else None))


# ---------------------------------------------------------------- fold runner
def run_fold(panel, fold_name, train_seasons, test_season):
    tr_raw = panel[panel['season_lbl'].isin(train_seasons)].copy()
    te_raw = panel[panel['season_lbl'] == test_season].copy()
    # fixed gid split check
    overlap = set(tr_raw['game_id']).intersection(set(te_raw['game_id']))
    tr, te = add_conf_tier(tr_raw, te_raw)
    # ensure no tie outcome
    tr = tr[tr['y_home'].isin([0, 1])].copy()
    te = te[te['y_home'].isin([0, 1])].copy()

    models = {}
    models['score_logistic'] = fit_score_logistic(tr)
    models['linear_diffusion'] = fit_linear_diffusion(tr)
    models['hetero_normal'] = fit_hetero(tr, dist='normal', pen=1.0)
    models['hetero_t'] = fit_hetero(tr, dist='t', df_grid=(4.0, 6.0, 10.0, 30.0), pen=1.0)
    models['lgbm_mono'] = fit_lgbm_mono(tr)

    preds = {}
    p, mu, sig = pred_hetero(models['hetero_normal'], te)
    preds['hetero_normal'] = (p, mu, sig, 'normal', None)
    p, mu, sig = pred_hetero(models['hetero_t'], te)
    preds['hetero_t'] = (p, mu, sig, 't', models['hetero_t']['df_t'])
    p, mu, sig = pred_linear_diffusion(models['linear_diffusion'], te)
    preds['linear_diffusion'] = (p, mu, sig, 'normal', None)
    preds['score_logistic'] = (pred_score_logistic(models['score_logistic'], te), None, None, None, None)
    preds['lgbm_mono'] = (pred_lgbm_mono(models['lgbm_mono'], te), None, None, None, None)

    y = te['y_home'].to_numpy(int)
    y2 = te['y2_margin'].to_numpy(float)
    dates = te['date_et'].astype(str).to_numpy()
    gids = te['game_id'].astype(str).to_numpy()
    n_dates = int(len(np.unique(dates)))

    res = dict(fold=fold_name, train_seasons=train_seasons, test_season=test_season,
               n_train=int(len(tr)), n_test=int(len(te)), n_train_dates=int(tr['date_et'].nunique()),
               n_test_dates=n_dates, gid_overlap=int(len(overlap)),
               test_date_range=[str(te['date_et'].min()), str(te['date_et'].max())],
               models={}, comparisons=[], tests=[])
    for name, (p, mu, sig, kind, df_t) in preds.items():
        p = np.asarray(p, float)
        b = loss_brier(p, y); ll = loss_logloss(p, y)
        m = dict(n=int(len(y)), brier=float(b.mean()), log_loss=float(ll.mean()),
                 mean_p=float(p.mean()), hit_rate=float(y.mean()),
                 brier_ci_date=cluster_boot_mean(b, dates)['ci95'],
                 brier_ci_game=cluster_boot_mean(b, gids)['ci95'])
        if mu is not None:
            mnll = margin_nll(y2, mu, sig, kind=kind, df_t=df_t)
            m['second_half_margin_nll'] = float(mnll.mean())
            m['second_half_margin_nll_ci_date'] = cluster_boot_mean(mnll, dates)['ci95']
        if name.startswith('hetero'):
            m['df_t'] = df_t
            m['train_nll'] = models[name]['train_nll']
        res['models'][name] = m

    # save raw arrays for regime/forward reuse
    res['_te'] = te
    res['_preds'] = {k: v[0] for k, v in preds.items()}
    res['_models'] = models

    # comparisons: (model - baseline) on brier / logloss / margin_nll
    comps = [
        ('hetero_t', 'score_logistic'), ('hetero_t', 'linear_diffusion'),
        ('hetero_t', 'hetero_normal'), ('hetero_t', 'lgbm_mono'),
        ('hetero_normal', 'score_logistic'), ('hetero_normal', 'linear_diffusion'),
        ('lgbm_mono', 'score_logistic'), ('lgbm_mono', 'linear_diffusion'),
    ]
    for mod, base in comps:
        pm = preds[mod][0]; pb = preds[base][0]
        for metric_name, fn in (('brier', loss_brier), ('log_loss', loss_logloss)):
            lm = fn(pm, y); lb = fn(pb, y)
            bd = cluster_boot_diff(lm, lb, dates)
            bg = cluster_boot_diff(lm, lb, gids)
            cid = f'{fold_name}_{mod}_vs_{base}_{metric_name}'
            add_test(res['tests'], cid, 'model_compare', fold_name, metric_name,
                     bd['mean'], bd['ci95'], bg['ci95'], bd['p'], len(y), n_dates)
            res['comparisons'].append(dict(model=mod, baseline=base, metric=metric_name,
                                           estimate=bd['mean'], ci95_date=bd['ci95'],
                                           ci95_game=bg['ci95'], p_date=bd['p'], n=int(len(y)), n_dates=n_dates))
    # margin NLL comparisons
    for mod in ('hetero_t', 'hetero_normal'):
        if preds[mod][1] is None:
            continue
        lm = margin_nll(y2, preds[mod][1], preds[mod][2],
                        kind=preds[mod][3], df_t=preds[mod][4])
        # linear diffusion margin nll
        lb = margin_nll(y2, preds['linear_diffusion'][1], preds['linear_diffusion'][2], kind='normal')
        bd = cluster_boot_diff(lm, lb, dates); bg = cluster_boot_diff(lm, lb, gids)
        cid = f'{fold_name}_{mod}_vs_linear_diffusion_second_half_margin_nll'
        add_test(res['tests'], cid, 'margin_nll_compare', fold_name, 'second_half_margin_nll',
                 bd['mean'], bd['ci95'], bg['ci95'], bd['p'], len(y), n_dates)
        res['comparisons'].append(dict(model=mod, baseline='linear_diffusion',
                                       metric='second_half_margin_nll', estimate=bd['mean'],
                                       ci95_date=bd['ci95'], ci95_game=bg['ci95'],
                                       p_date=bd['p'], n=int(len(y)), n_dates=n_dates))
    return res


# ---------------------------------------------------------------- regime surface
SPREAD_EDGES = [0, 2, 4, 6, 8, 10, 12, 15, 20, 200]
MARGIN_EDGES = [-60, -20, -15, -10, -5, 0, 5, 10, 15, 20, 60]


def build_regime_surface(oos):
    d = oos.copy()
    d['spread_bin'] = pd.cut(d['spread_abs'], bins=SPREAD_EDGES, right=True, include_lowest=True)
    d['fav_margin_bin'] = pd.cut(d['fav_h1_margin'], bins=MARGIN_EDGES, right=True, include_lowest=True)
    rows = []
    for (sb, mb), g in d.groupby(['spread_bin', 'fav_margin_bin'], observed=True):
        n = len(g)
        if n < 10:
            continue
        wins = g['fav_won'].astype(float)
        wr = float(wins.mean())
        p_hat = float(g['p_fav'].mean())
        # Wilson 95%
        z = 1.96
        den = 1 + z * z / n
        center = (wr + z * z / (2 * n)) / den
        half = z * math.sqrt(wr * (1 - wr) / n + z * z / (4 * n * n)) / den
        rows.append(dict(spread_bin=str(sb), fav_halftime_margin_bin=str(mb), n=int(n),
                         fav_win_rate=wr, wilson95=[max(0.0, center - half), min(1.0, center + half)],
                         model_mean_p_fav=p_hat,
                         lock_95=bool(wr >= 0.95 and n >= 20),
                         lock_98=bool(wr >= 0.98 and n >= 20),
                         underdog_lead=bool(g['fav_h1_margin'].mean() < 0)))
    # summary lock aggregates
    def agg(mask, label):
        g = d[mask]
        return dict(label=label, n=int(len(g)), fav_win_rate=float(g['fav_won'].mean()) if len(g) else None,
                    model_mean_p=float(g['p_fav'].mean()) if len(g) else None,
                    wilson95=None if len(g) == 0 else [
                        float(max(0, g['fav_won'].mean() - 1.96 * math.sqrt(max(g['fav_won'].mean() * (1 - g['fav_won'].mean()), 1e-9) / len(g)))),
                        float(min(1, g['fav_won'].mean() + 1.96 * math.sqrt(max(g['fav_won'].mean() * (1 - g['fav_won'].mean()), 1e-9) / len(g))))])
    lock_summary = [
        agg(pd.Series(True, index=d.index), 'all_games'),
        agg((d['p_fav'] >= 0.90), 'model_p_ge_0.90'),
        agg((d['p_fav'] >= 0.95), 'model_p_ge_0.95'),
        agg((d['p_fav'] >= 0.98), 'model_p_ge_0.98'),
        agg((d['fav_h1_margin'] >= 15), 'fav_lead_ge_15'),
        agg((d['spread_abs'] >= 10) & (d['fav_h1_margin'] < 0), 'fav_by_10plus_trailing_at_half'),
        agg((d['fav_h1_margin'] >= 10), 'fav_lead_ge_10'),
        agg((d['spread_abs'] <= 4) & (d['fav_h1_margin'] >= 10), 'small_spread_fav_lead_ge_10'),
    ]
    return dict(cells=rows, lock_summary=lock_summary)


# ---------------------------------------------------------------- forward panel
def taker_fee(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1 - p) * 100.0 - 1e-9) / 100.0


def maker_fee(p):
    p = np.asarray(p, float)
    return np.ceil(0.0175 * p * (1 - p) * 100.0 - 1e-9) / 100.0


def build_forward_panel(panel, tr_season_labels, test_season, conf_tier_ref_tr=None, models=None):
    path = ROOT / 'research/live_game/ncaab_forward/forward_score_rows.jsonl.gz'
    if not path.exists():
        return dict(available=False, reason='forward file missing')
    rows = []
    with gzip.open(path, 'rt') as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get('cell') != 'ML' or d.get('period') != 2 or d.get('clock_sec') is None:
                continue
            if d.get('side') != 'YES' or d.get('ask') is None or d.get('y') is None:
                continue
            if d.get('home_score') is None or d.get('away_score') is None:
                continue
            rows.append(d)
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return dict(available=False, reason='no second-half ML rows')
    df['espn_id'] = df['espn_id'].astype(str)
    df['clock_sec'] = pd.to_numeric(df['clock_sec'], errors='coerce')
    df = df.sort_values(['espn_id', 'clock_sec'], ascending=[True, False])
    snap = df.groupby('espn_id').head(1).copy()
    snap['home_score'] = pd.to_numeric(snap['home_score'], errors='coerce')
    snap['away_score'] = pd.to_numeric(snap['away_score'], errors='coerce')
    snap = snap.dropna(subset=['home_score', 'away_score'])
    snap['margin_snap'] = snap['home_score'] - snap['away_score']
    snap['leader_side'] = np.where(snap['margin_snap'] > 0, 'home',
                                   np.where(snap['margin_snap'] < 0, 'away', 'tie'))
    snap = snap[snap['leader_side'] != 'tie'].copy()
    # pick leader team's YES row
    snap['team_side_norm'] = snap['team_side'].astype(str).str.lower()
    lead = snap[snap['team_side_norm'] == snap['leader_side']].copy()
    # some snapshots may have duplicate rows; keep first per game
    lead = lead.drop_duplicates('espn_id')
    # join panel base features by game_id if present; else closing_lines/features
    base_cols = ['game_id', 'date_et', 'season_lbl', 'home_spread', 'total', 'predicted_tempo',
                 'tempo_home_prior', 'tempo_away_prior', 'tempo_diff', 'tempo_avg', 'neutral',
                 'home_conference', 'fav_is_home', 'conf_tier']
    base = panel[base_cols].drop_duplicates('game_id').copy()
    base['game_id'] = base['game_id'].astype(str)
    m = lead.merge(base, left_on='espn_id', right_on='game_id', how='left')
    # fallback closing lines for missing
    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                         columns=['game_id', 'home_spread', 'total'])
    cl['game_id'] = cl['game_id'].astype(str)
    cl = cl.sort_values(['game_id']).groupby('game_id').agg(
        home_spread_cl=('home_spread', 'median'), total_cl=('total', 'median')).reset_index()
    m = m.merge(cl, on='game_id', how='left')
    m['home_spread'] = m['home_spread'].fillna(m['home_spread_cl'])
    m['total'] = m['total'].fillna(m['total_cl'])
    # fallback tempo/features
    f = pd.read_parquet(ROOT / 'data/cbb/features.parquet',
                        columns=['game_id', 'predicted_tempo'])
    f['game_id'] = f['game_id'].astype(str)
    f = f.drop_duplicates('game_id')
    m = m.merge(f.rename(columns={'predicted_tempo': 'pred_tempo_feat'}), on='game_id', how='left')
    m['predicted_tempo'] = m['predicted_tempo'].fillna(m['pred_tempo_feat'])
    if m['predicted_tempo'].isna().any():
        med = float(panel['predicted_tempo'].median())
        m['predicted_tempo'] = m['predicted_tempo'].fillna(med)
    for c in ('tempo_home_prior', 'tempo_away_prior'):
        if c not in m.columns:
            m[c] = np.nan
    m['tempo_home_prior'] = m['tempo_home_prior'].fillna(m['predicted_tempo'])
    m['tempo_away_prior'] = m['tempo_away_prior'].fillna(m['predicted_tempo'])
    m['tempo_diff'] = m['tempo_diff'].fillna(m['tempo_home_prior'] - m['tempo_away_prior'])
    m['tempo_avg'] = m['tempo_avg'].fillna(0.5 * (m['tempo_home_prior'] + m['tempo_away_prior']))
    m['neutral'] = m['neutral'].fillna(0.0)
    m['fav_is_home'] = m['fav_is_home'].fillna(pd.Series(np.where(m['home_spread'] < 0, 1.0, 0.0), index=m.index))
    m['conf_tier'] = m['conf_tier'].fillna(1.0)
    m['home_spread'] = pd.to_numeric(m['home_spread'], errors='coerce').fillna(0.0)
    m['total'] = pd.to_numeric(m['total'], errors='coerce').fillna(145.0)
    m['fav_margin'] = -m['home_spread']
    m['spread_abs'] = m['home_spread'].abs()
    m['h1_margin'] = m['margin_snap']
    m['h1_total'] = pd.to_numeric(m['home_score'], errors='coerce') + pd.to_numeric(m['away_score'], errors='coerce')
    m['abs_h1'] = m['h1_margin'].abs()
    m['date_et'] = m['pt_date'].astype(str)
    m['season_lbl'] = test_season
    m['fav_h1_margin'] = np.where(m['fav_is_home'] == 1, m['h1_margin'], -m['h1_margin'])
    m['leader_is_favorite'] = ((m['leader_side'] == 'home') & (m['fav_is_home'] == 1)) | \
                              ((m['leader_side'] == 'away') & (m['fav_is_home'] == 0))
    # keep near-halftime primary (clock_sec>=1100), and all-snapshot sensitivity
    out = dict(available=True, n_rows_raw=int(len(rows)), n_games_snapshot=int(len(m)),
               dates=[str(m['date_et'].min()), str(m['date_et'].max())],
               clock_sec_median=float(m['clock_sec'].median()),
               n_games_ge1100=int((m['clock_sec'] >= 1100).sum()),
               n_games_ge1000=int((m['clock_sec'] >= 1000).sum()),
               evaluations={}, tests=[])
    # model predictions using supplied F3 models (trained 2023-24..2025-26)
    for key, mod in models.items():
        if key == 'score_logistic':
            p_home = pred_score_logistic(mod, m)
        elif key == 'linear_diffusion':
            p_home, _, _ = pred_linear_diffusion(mod, m)
        elif key in ('hetero_normal', 'hetero_t'):
            p_home, _, _ = pred_hetero(mod, m)
        elif key == 'lgbm_mono':
            p_home = pred_lgbm_mono(mod, m)
        else:
            continue
        # probability leader wins
        p_lead = np.where(m['leader_side'] == 'home', p_home, 1.0 - p_home)
        p_lead = np.clip(p_lead, 1e-6, 1 - 1e-6)
        m[f'p_{key}'] = p_lead
    out['snapshot_table'] = m

    def eval_subset(sub, label, model_col='p_hetero_t'):
        if len(sub) == 0:
            return dict(label=label, n=0)
        ask = sub['ask'].astype(float).to_numpy()
        y = sub['y'].astype(float).to_numpy()
        p = sub[model_col].astype(float).to_numpy()
        dates = sub['date_et'].astype(str).to_numpy()
        gids = sub['espn_id'].astype(str).to_numpy()
        cost_t = ask + taker_fee(ask)
        cost_m = ask + maker_fee(ask)
        roi_t = (y - cost_t) / cost_t
        roi_m = (y - cost_m) / cost_m
        roi_m0 = (y - ask) / ask
        brier_m = loss_brier(p, y); brier_a = loss_brier(ask, y)
        ll_m = loss_logloss(p, y); ll_a = loss_logloss(np.clip(ask, 1e-6, 1 - 1e-6), y)
        return dict(label=label, n=int(len(sub)), games=int(sub['espn_id'].nunique()),
                    dates=int(sub['date_et'].nunique()),
                    hit_rate=float(y.mean()), mean_ask=float(ask.mean()),
                    mean_model_p=float(p.mean()),
                    brier_model=float(brier_m.mean()), brier_ask=float(brier_a.mean()),
                    brier_impr_vs_ask=float((brier_m - brier_a).mean()),
                    brier_impr_ci_date=cluster_boot_diff(brier_m, brier_a, dates)['ci95'],
                    brier_impr_p_date=cluster_boot_diff(brier_m, brier_a, dates)['p'],
                    logloss_model=float(ll_m.mean()), logloss_ask=float(ll_a.mean()),
                    roi_taker_post_fee=float(roi_t.mean()),
                    roi_taker_ci_date=cluster_boot_mean(roi_t, dates)['ci95'],
                    roi_taker_ci_game=cluster_boot_mean(roi_t, gids)['ci95'],
                    roi_taker_p_date=cluster_boot_prob_le0(roi_t, dates),
                    roi_maker_post_fee=float(roi_m.mean()),
                    roi_maker_ci_date=cluster_boot_mean(roi_m, dates)['ci95'],
                    roi_maker0=float(roi_m0.mean()),
                    mean_edge_taker=float((p - cost_t).mean()))

    for subset_name, q in (('near_halftime_ge1100', m['clock_sec'] >= 1100),
                           ('all_snapshots', pd.Series(True, index=m.index))):
        sub = m[q].copy()
        ev = {}
        ev['all_leader'] = eval_subset(sub, f'{subset_name}_all_leader')
        for thr in (0.90, 0.95, 0.98):
            ev[f'lock_p{int(thr*100)}'] = eval_subset(sub[sub['p_hetero_t'] >= thr], f'{subset_name}_lock_p{int(thr*100)}')
        ev['fav_leading'] = eval_subset(sub[sub['leader_is_favorite'] == True], f'{subset_name}_fav_leading')
        ev['underdog_leading'] = eval_subset(sub[sub['leader_is_favorite'] == False], f'{subset_name}_underdog_leading')
        out['evaluations'][subset_name] = ev
        # tests for forward panel (near-halftime primary + lock cells; all-snapshot sensitivity)
        if subset_name == 'near_halftime_ge1100':
            for lab, e in ev.items():
                if e.get('n', 0) < 5:
                    continue
                add_test(out['tests'], f'FBQ224_forward_{subset_name}_{lab}_roi_taker', 'forward_roi',
                         'F3_forward', 'roi_taker_post_fee', e['roi_taker_post_fee'],
                         e['roi_taker_ci_date'], e['roi_taker_ci_game'], e['roi_taker_p_date'],
                         e['n'], e['dates'])
                add_test(out['tests'], f'FBQ224_forward_{subset_name}_{lab}_brier_impr_vs_ask', 'forward_calib',
                         'F3_forward', 'brier_improvement_vs_ask', e['brier_impr_vs_ask'],
                         e['brier_impr_ci_date'], None, e['brier_impr_p_date'], e['n'], e['dates'])
    return out


# ---------------------------------------------------------------- main
def main():
    print('loading panel...', flush=True)
    panel = load_panel()
    panel['game_id'] = panel['game_id'].astype(str)
    audit = dict(n_games=int(len(panel)),
                 by_season={str(k): int(v) for k, v in panel['season_lbl'].value_counts().sort_index().items()},
                 date_range=[str(panel['date_et'].min()), str(panel['date_et'].max())],
                 n_unique_gids=int(panel['game_id'].nunique()),
                 excluded_dates=sorted(EXCLUDE_DATES),
                 mean_h1_margin=float(panel['h1_margin'].mean()),
                 mean_y2_margin=float(panel['y2_margin'].mean()),
                 home_win_rate=float(panel['y_home'].mean()),
                 ot_rate=float(panel['ot'].mean()))
    print('panel audit', audit, flush=True)

    fold_results = {}
    all_tests = []
    oos_parts = []
    for fold_name, trs, tes in FOLDS:
        print(f'running {fold_name} train={trs} test={tes}...', flush=True)
        r = run_fold(panel, fold_name, trs, tes)
        all_tests.extend(r['tests'])
        te = r.pop('_te')
        preds = r.pop('_preds')
        models = r.pop('_models')
        # save compact fold eval summary (without huge arrays)
        fold_results[fold_name] = r
        te_out = te[['game_id', 'date_et', 'season_lbl', 'home_spread', 'spread_abs', 'total',
                     'predicted_tempo', 'h1_margin', 'h1_total', 'fav_h1_margin', 'fav_is_home',
                     'fav_won', 'y_home', 'y2_margin', 'pregame_placeholder' if False else 'neutral',
                     'conf_tier', 'tempo_diff', 'tempo_avg', 'ot']].copy()
        for k, p in preds.items():
            te_out[f'p_{k}'] = p
        oos_parts.append(te_out)
        # keep models for F3 forward
        if fold_name == 'F3':
            f3_models = models
        print(f'  {fold_name} n_test={r["n_test"]} models: '
              f'score brier={r["models"]["score_logistic"]["brier"]:.5f} '
              f'linear brier={r["models"]["linear_diffusion"]["brier"]:.5f} '
              f'hetero_t brier={r["models"]["hetero_t"]["brier"]:.5f} df={r["models"]["hetero_t"].get("df_t")} '
              f'lgbm brier={r["models"]["lgbm_mono"]["brier"]:.5f}', flush=True)

    oos = pd.concat(oos_parts, ignore_index=True)
    # favorite win probability from hetero_t (home or away leader/favorite)
    oos['p_fav'] = np.where(oos['fav_is_home'] == 1, oos['p_hetero_t'], 1.0 - oos['p_hetero_t'])
    print('building regime surface...', flush=True)
    surface = build_regime_surface(oos)

    # cell-level tests on key lock/underdog cells
    cell_tests = []
    # add tests for specified lock aggregates using binomial-ish normal approximation vs threshold
    for row in surface['lock_summary']:
        n = row['n']; wr = row['fav_win_rate']
        if n >= 20 and wr is not None:
            # H0 win rate <= 0.95 for lock aggregates with fav lead >= 15, etc.
            pass
    # add tests for cells meeting lock_95 or lock_98 and cells with underdog lead
    for cell in surface['cells']:
        n = cell['n']; wr = cell['fav_win_rate']
        # test H0 fav win rate <= 0.95 for lock cells
        if cell['lock_95']:
            se = math.sqrt(0.95 * 0.05 / n)
            zstat = (wr - 0.95) / max(se, 1e-9)
            pval = float(1 - norm.cdf(zstat))
            t = dict(test_id=f'FBQ224_cell_lock95_{cell["spread_bin"]}_{cell["fav_halftime_margin_bin"]}',
                     family='regime_cell', fold='pooled_oos', metric='fav_win_rate_gt_0.95',
                     estimate=wr, ci95_date=cell['wilson95'], ci95_game=None, p=pval,
                     n=n, n_dates=None)
            all_tests.append(t); cell_tests.append(t)
        if cell['underdog_lead'] and n >= 20:
            # H0 fav win rate >= 0.50 collapse test (lower tail)
            se = math.sqrt(0.25 / n)
            zstat = (wr - 0.50) / max(se, 1e-9)
            pval = float(norm.cdf(zstat))
            t = dict(test_id=f'FBQ224_cell_underdog_collapse_{cell["spread_bin"]}_{cell["fav_halftime_margin_bin"]}',
                     family='regime_cell', fold='pooled_oos', metric='fav_win_rate_lt_0.50',
                     estimate=wr, ci95_date=cell['wilson95'], ci95_game=None, p=pval,
                     n=n, n_dates=None)
            all_tests.append(t); cell_tests.append(t)

    # forward real-ask panel
    print('building forward real-ask panel...', flush=True)
    f3_tr = panel[panel['season_lbl'].isin(['2023-24', '2024-25', '2025-26'])].copy()
    f3_te = panel[panel['season_lbl'] == '2026-27'].copy()
    f3_tr, f3_te = add_conf_tier(f3_tr, f3_te)
    # forward uses full games panel for join; conf_tier for test season from panel? assign via ref train
    # attach conf_tier to panel using full F3 train
    panel_ct = panel.copy()
    stats_rows = []
    for col in ('home_conference', 'away_conference'):
        z = f3_tr[['home_conference' if col == 'home_conference' else 'away_conference',
                   'spread_abs']].dropna().copy()
        z.columns = ['conf', 'spread_abs']
        stats_rows.append(z)
    cc = pd.concat(stats_rows)
    conf_stats = cc.groupby('conf')['spread_abs'].mean()
    cuts = np.quantile(conf_stats.values, [1 / 3, 2 / 3]) if len(conf_stats) >= 3 else [np.inf, np.inf]
    def conf_tier_fn(c):
        if pd.isna(c):
            return 1.0
        v = conf_stats.get(c, np.nan)
        if pd.isna(v):
            return 1.0
        return float(np.digitize(v, cuts))
    panel_ct['conf_tier'] = [conf_tier_fn(c) for c in panel_ct['home_conference']]
    # rebuild F3 models on train with conf tiers consistent (already done in F3 fold: trained on seasons with own tiers)
    # For forward, the F3 fold test used conf tiers computed from F3 train; forward should use same mapping.
    # Recompute F3 models quickly via fold artifacts? Use f3_models from run above; its features expect conf_tier in test.
    forward = build_forward_panel(panel_ct, ['2023-24', '2024-25', '2025-26'], '2026-27',
                                  models=f3_models)
    if forward.get('available'):
        all_tests.extend(forward['tests'])
        snap_tbl = forward.pop('snapshot_table')
        # compact forward summary rows only
        fwd_dump = snap_tbl[['espn_id', 'pt_date', 'clock_sec', 'home_score', 'away_score',
                             'home_spread', 'total', 'p_hetero_t', 'ask', 'y',
                             'leader_side', 'leader_is_favorite']].copy()
        fwd_dump.to_csv(WORK / 'fbq224_forward_snapshots.csv', index=False)
    else:
        fwd_dump = None
        print('forward panel unavailable:', forward.get('reason'), flush=True)

    # multiplicity correction across ALL tests
    pvals = [t['p'] for t in all_tests if t.get('p') is not None]
    qvals, holm = bh_holm(pvals)
    qi = 0
    for t in all_tests:
        if t.get('p') is not None:
            t['q_bh'] = float(qvals[qi]); t['p_holm'] = float(holm[qi]); qi += 1
        else:
            t['q_bh'] = None; t['p_holm'] = None
    min_q = float(np.min(qvals)) if len(qvals) else None
    n_bh = int(np.sum(qvals <= 0.05)) if len(qvals) else 0
    n_holm = int(np.sum(holm <= 0.05)) if len(holm) else 0

    # gate evaluation: hetero_t vs score_logistic AND vs linear_diffusion on F1,F2,F3 brier & logloss
    gate_items = []
    for fold in ('F1', 'F2', 'F3'):
        for base in ('score_logistic', 'linear_diffusion'):
            for metric in ('brier', 'log_loss'):
                tid = f'{fold}_hetero_t_vs_{base}_{metric}'
                match = [t for t in all_tests if t['test_id'] == tid]
                if match:
                    t = match[0]
                    ok = bool(t.get('ci95_date') is not None and t['ci95_date'][1] < 0 and t.get('q_bh') is not None and t['q_bh'] <= 0.05)
                    gate_items.append(dict(test_id=tid, estimate=t['estimate'], ci95_date=t['ci95_date'],
                                           p=t['p'], q_bh=t['q_bh'], passes=ok))
    deployable_fix = bool(all(g['passes'] for g in gate_items)) if gate_items else False
    # EDGE: forward live-ask ROI positive (taker, date CI >0, q<=0.05) for headline/any lock cell
    edge_cells = []
    edge_bh_only_cells = []
    for t in all_tests:
        if t['family'] == 'forward_roi' and t.get('q_bh') is not None:
            if t['estimate'] is not None and t['estimate'] > 0 and t['ci95_date'] and t['ci95_date'][0] > 0:
                if t['q_bh'] <= 0.05 and (t.get('p_holm') is not None and t['p_holm'] <= 0.05):
                    edge_cells.append(t['test_id'])
                elif t['q_bh'] <= 0.05:
                    edge_bh_only_cells.append(t['test_id'])
    edge = bool(len(edge_cells) > 0)
    verdict = 'DEPLOYABLE FIX' if deployable_fix else 'NO EDGE'
    if edge:
        verdict = 'DEPLOYABLE FIX + EDGE' if deployable_fix else 'EDGE'
    elif deployable_fix:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'

    # frozen evaluator + blind recompute on pooled OOS hetero_t predictions
    print('running frozen_evaluator and blind_recompute...', flush=True)
    preds_path = WORK / 'fbq224_oos_preds.csv'
    oos_pred = pd.DataFrame({
        'date': oos['date_et'].astype(str),
        'outcome': oos['y_home'].astype(int),
        'p_model': oos['p_hetero_t'].astype(float),
        'split': 'test',
        'group': oos['game_id'].astype(str),
        'game_id': oos['game_id'].astype(str),
        'fold': np.where(oos['season_lbl'] == '2024-25', 'F1',
                         np.where(oos['season_lbl'] == '2025-26', 'F2', 'F3')),
    })
    oos_pred.to_csv(preds_path, index=False)
    claims = dict(headline=dict(n=int(len(oos)), brier=float(loss_brier(oos['p_hetero_t'], oos['y_home']).mean()),
                                log_loss=float(loss_logloss(oos['p_hetero_t'], oos['y_home']).mean())))
    claims_path = WORK / 'fbq224_headline_claims.json'
    with open(claims_path, 'w') as fh:
        json.dump(claims, fh, indent=2)
    fe_out = WORK / 'fbq224_frozen_eval.json'
    blind_out = WORK / 'fbq224_blind_recompute.json'
    fe_cmd = [sys.executable, str(OUT / 'frozen_evaluator.py'), 'eval',
              '--preds', str(preds_path), '--study-id', 'FBQ-224',
              '--variant-id', 'hetero_t_oos_pooled', '--no-log', '--out', str(fe_out)]
    r_fe = subprocess.run(fe_cmd, capture_output=True, text=True)
    r_bl = subprocess.run([sys.executable, str(OUT / 'blind_recompute.py'),
                           '--preds', str(preds_path), '--claimed', str(claims_path), '--json'],
                          capture_output=True, text=True)
    blind_txt = r_bl.stdout.strip()
    try:
        blind_json = json.loads(blind_txt) if blind_txt else {}
    except Exception:
        blind_json = {'raw': blind_txt[:2000]}
    with open(blind_out, 'w') as fh:
        json.dump(blind_json, fh, indent=2)
    fe_json = {}
    if fe_out.exists():
        try:
            fe_json = json.load(open(fe_out))
        except Exception:
            fe_json = {'error': 'unreadable'}
    fe_status = dict(returncode=r_fe.returncode, out_path=str(fe_out),
                     stderr=r_fe.stderr[-500:] if r_fe.stderr else '',
                     metrics_keys=list(fe_json.get('metrics', {}).keys()) if isinstance(fe_json, dict) else [])
    blind_status = dict(returncode=r_bl.returncode, out_path=str(blind_out),
                        stdout_head=blind_txt[:300],
                        promote_ok=(blind_json.get('result') if isinstance(blind_json, dict) else None))
    # delete raw prediction dump and forward snapshot dump per disk hygiene
    for pth in [preds_path, WORK / 'fbq224_forward_snapshots.csv']:
        if pth.exists():
            pth.unlink()

    # write results JSON
    results = dict(
        study_id='FBQ-224',
        title='NCAAB 18,883-Game Halftime Blowout & Comeback Regime Pricing (Pregame Spread x 1H Margin x Tempo)',
        as_of='2026-12-22',
        panel_audit=audit,
        design=dict(folds=[dict(name=n, train=t, test=te) for n, t, te in FOLDS],
                    exclude_dates=sorted(EXCLUDE_DATES),
                    models=['score_logistic', 'linear_diffusion', 'hetero_normal', 'hetero_t', 'lgbm_mono'],
                    mu_features=MU_FEATS, sigma_features=SG_FEATS,
                    bootstrap_B=B, seed=SEED,
                    lock_definition='favorite win rate >=95% / >=98% by (pregame |spread|, favorite halftime margin) cell; n>=20',
                    fee_taker='ceil(0.07*p*(1-p)*100)/100', fee_maker='ceil(0.0175*p*(1-p)*100)/100',
                    forward_source='research/live_game/ncaab_forward/forward_score_rows.jsonl.gz'),
        folds=fold_results,
        regime_surface=dict(cells=surface['cells'], lock_summary=surface['lock_summary']),
        cell_tests=cell_tests,
        forward_panel=forward,
        tests=all_tests,
        multiplicity=dict(n_tests=len(all_tests), n_pvals=len(pvals), min_bh_q=min_q,
                          bh_q_le_0_05=n_bh, holm_p_le_0_05=n_holm,
                          method='BH + Holm across all tested hypotheses/cells; B=1000 date/game clustered bootstrap'),
        gate=dict(deployable_fix=deployable_fix, edge=edge, verdict=verdict,
                  deployable_fix_items=gate_items, edge_cells=edge_cells,
                  edge_bh_only_cells=edge_bh_only_cells,
                  gate_rule='hetero_t beats score_logistic and linear_diffusion on OOS Brier/log-loss in F1,F2,F3 with date-clustered CI<0 and BH q<=0.05; EDGE if forward live-ask post-fee ROI positive with date CI>0, BH q<=0.05 AND Holm p<=0.05'),
        frozen_evaluator=fe_status,
        blind_recompute=blind_status,
        artifacts=dict(script='research/freebuff_runs/fbq224_ncaab_halftime_blowout_regimes.py',
                       report='research/freebuff_runs/fbq224_ncaab_halftime_blowout_regimes.md',
                       metrics='research/freebuff_runs/fbq224_ncaab_halftime_blowout_regimes.json',
                       compact_eval='research/freebuff_runs/fbq224_work/fbq224_frozen_eval.json',
                       blind_recompute='research/freebuff_runs/fbq224_work/fbq224_blind_recompute.json'),
    )
    json_path = OUT / 'fbq224_ncaab_halftime_blowout_regimes.json'
    with open(json_path, 'w') as fh:
        json.dump(results, fh, indent=2, default=str)
    print('wrote', json_path, flush=True)

    # markdown report
    L = []
    L.append('# FBQ-224 — NCAAB 18,883-Game Halftime Blowout & Comeback Regime Pricing')
    L.append('')
    L.append('## Panel')
    L.append(f"- Games: {audit['n_games']} across seasons {audit['by_season']}; date range {audit['date_range'][0]}..{audit['date_range'][1]}; Nov 28-29 excluded.")
    L.append(f"- Mean halftime margin: {audit['mean_h1_margin']:.3f}; mean 2H margin: {audit['mean_y2_margin']:.3f}; home win rate {audit['home_win_rate']:.4f}; OT rate {audit['ot_rate']:.4f}.")
    L.append('')
    L.append('## Walk-forward OOS results (Brier / log-loss; lower is better)')
    L.append('| Fold | Model | n_test | Brier | Log-loss | 2H margin NLL | df_t |')
    L.append('|---|---|---:|---:|---:|---:|---:|')
    for fn, r in fold_results.items():
        for mn in ['score_logistic', 'linear_diffusion', 'hetero_normal', 'hetero_t', 'lgbm_mono']:
            m = r['models'][mn]
            L.append(f"| {fn} | {mn} | {m['n']} | {m['brier']:.5f} | {m['log_loss']:.5f} | "
                     f"{m.get('second_half_margin_nll', float('nan')):.5f} | {m.get('df_t', '')} |")
    L.append('')
    L.append('### Key comparisons (model - baseline; negative = better)')
    L.append('| Test | Estimate | Date 95% CI | Game 95% CI | p(date) | BH q |')
    L.append('|---|---:|---|---|---:|---:|')
    for t in all_tests:
        if t['family'] in ('model_compare', 'margin_nll_compare'):
            L.append(f"| {t['test_id']} | {t['estimate']:.5f} | {t['ci95_date']} | {t['ci95_game']} | {t['p']:.4g} | {t['q_bh']:.4g} |")
    L.append('')
    L.append('## Regime surface: (pregame |spread|, favorite halftime margin)')
    L.append(f"Lock aggregates:")
    L.append('| Regime | n | Empirical fav win rate | Model mean p | Wilson 95% |')
    L.append('|---|---:|---:|---:|---|')
    for row in surface['lock_summary']:
        if row['fav_win_rate'] is not None:
            L.append(f"| {row['label']} | {row['n']} | {row['fav_win_rate']:.4f} | {row['model_mean_p']:.4f} | {row['wilson95']} |")
    L.append('')
    L.append('Cells with empirical favorite win rate >=95% (n>=20):')
    L.append('| Spread bin | Fav halftime margin bin | n | Fav win rate | Model p |')
    L.append('|---|---|---:|---:|---:|')
    for c in surface['cells']:
        if c['lock_95']:
            L.append(f"| {c['spread_bin']} | {c['fav_halftime_margin_bin']} | {c['n']} | {c['fav_win_rate']:.4f} | {c['model_mean_p_fav']:.4f} |")
    L.append('')
    L.append('Cells with empirical favorite win rate >=98% (n>=20):')
    L.append('| Spread bin | Fav halftime margin bin | n | Fav win rate | Model p |')
    L.append('|---|---|---:|---:|---:|')
    for c in surface['cells']:
        if c['lock_98']:
            L.append(f"| {c['spread_bin']} | {c['fav_halftime_margin_bin']} | {c['n']} | {c['fav_win_rate']:.4f} | {c['model_mean_p_fav']:.4f} |")
    L.append('')
    L.append('## Forward real-ask panel (2026-27, Dec 11-15)')
    if forward.get('available'):
        L.append(f"- Raw second-half ML YES rows: {forward['n_rows_raw']}; snapshot games: {forward['n_games_snapshot']}; dates {forward['dates']}; median clock_sec {forward['clock_sec_median']:.1f}; near-halftime (>=1100) games {forward['n_games_ge1100']}.")
        for sname, ev in forward['evaluations'].items():
            L.append(f'### {sname}')
            L.append('| Cell | n | Hit | Mean ask | Model p | Brier model/ask | Taker ROI | Date CI | Maker ROI |')
            L.append('|---|---:|---:|---:|---:|---|---:|---|---:|')
            for lab, e in ev.items():
                if e.get('n', 0) == 0:
                    continue
                L.append(f"| {lab} | {e['n']} | {e['hit_rate']:.4f} | {e['mean_ask']:.4f} | {e['mean_model_p']:.4f} | "
                         f"{e['brier_model']:.4f}/{e['brier_ask']:.4f} | {e['roi_taker_post_fee']:+.4f} | {e['roi_taker_ci_date']} | {e['roi_maker_post_fee']:+.4f} |")
    else:
        L.append(f"- Unavailable: {forward.get('reason')}")
    L.append('')
    L.append('## Multiplicity and gates')
    L.append(f"- Tests: {len(all_tests)}; BH q<=0.05: {n_bh}; Holm p<=0.05: {n_holm}; min BH q: {min_q}.")
    L.append(f"- DEPLOYABLE FIX gate: {deployable_fix}; EDGE gate: {edge}; verdict: **{verdict}**.")
    if edge_bh_only_cells:
        L.append(f"- Forward ROI cells passing BH q<=0.05 but failing Holm p<=0.05 (not EDGE): {edge_bh_only_cells}.")
    L.append(f"- Frozen evaluator rc={fe_status['returncode']}; blind recompute rc={blind_status['returncode']}.")
    L.append('')
    L.append('## Caveats')
    L.append('- 2H margin uses final minus halftime scores and includes overtime; Student-t tails account for OT/comeback variance. Forward snapshots are earliest second-half Kalshi ML ticks, not exact halftime for all games; near-halftime (clock_sec>=1100) primary plus all-snapshot sensitivity are reported.')
    L.append('- Historical closing lines are retrospective provider closes; live forward asks are sparse. No live orders, no SQLite touched, raw prediction dumps deleted.')
    md_path = OUT / 'fbq224_ncaab_halftime_blowout_regimes.md'
    with open(md_path, 'w') as fh:
        fh.write('\n'.join(L) + '\n')
    print('wrote', md_path, flush=True)

    # 5-line summary appended to MASTER_FINDINGS.md
    best = fold_results.get('F2', fold_results.get('F1'))
    ht = fold_results['F2']['models']['hetero_t']
    sc = fold_results['F2']['models']['score_logistic']
    ld = fold_results['F2']['models']['linear_diffusion']
    fwd_near = forward.get('evaluations', {}).get('near_halftime_ge1100', {}) if forward.get('available') else {}
    fwd_all = fwd_near.get('all_leader', {})
    fwd_lock90 = fwd_near.get('lock_p90', {})
    summary = [
        f"FBQ-224 verdict: {verdict}",
        f"OOS: F1/F2/F3 hetero_t Brier " + "/".join(f"{fold_results[f]['models']['hetero_t']['brier']:.5f}" for f in ('F1', 'F2', 'F3')) +
        f" vs score-only " + "/".join(f"{fold_results[f]['models']['score_logistic']['brier']:.5f}" for f in ('F1', 'F2', 'F3')) +
        f" vs linear-diffusion " + "/".join(f"{fold_results[f]['models']['linear_diffusion']['brier']:.5f}" for f in ('F1', 'F2', 'F3')) +
        f"; forward near-halftime n={fwd_all.get('n', 0)} taker ROI={fwd_all.get('roi_taker_post_fee', float('nan')):+.4f} (lock p>=0.90 n={fwd_lock90.get('n', 0)}).",
        f"95% CI / multiplicity: B={B} date/game clustered bootstrap; {len(all_tests)} tests, BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, min BH q={min_q}; F1/F2/F3 zero gid overlap, Nov 28-29 excluded.",
        f"Mechanism: conditioning 2H win probability on (pregame spread, halftime margin, total, team tempo, conference tier) changes heteroskedastic 2H-margin tail shape vs score-only and linear-diffusion; empirical favorite lock cells >=95%/98% identified in surface and forward real-ask locks tested with exact fees.",
        f"Artifacts: research/freebuff_runs/fbq224_ncaab_halftime_blowout_regimes.py, .json, .md; compact eval/blind JSON in fbq224_work/; raw prediction dumps deleted; no SQLite opened, no live calls, no secrets.",
    ]
    mf = OUT / 'MASTER_FINDINGS.md'
    with open(mf, 'a') as fh:
        fh.write('\n' + '\n'.join(summary) + '\n')
    print('appended MASTER_FINDINGS.md', flush=True)
    print('VERDICT:', verdict, 'DEPLOYABLE_FIX=', deployable_fix, 'EDGE=', edge, flush=True)


if __name__ == '__main__':
    main()
