#!/usr/bin/env python3
"""FBQ-194: NBA AST/REB hierarchical minutes x per-minute-rate model vs closing market and GBDT.

Research only. Reads fs_nba_base.parquet (read-only). Does NOT open any SQLite file.
Writes only inside research/freebuff_runs/ (fbq194_work/ and the JSON artifact).

Model (per stat s in {ast, reb}, per fold):
  Stage 1 (minutes): Ridge mean mu_min and |resid|-Ridge sd_min on pregame features,
      plus a low-minutes-regime mixture: p_trunc = logistic(features); low component
      N(mu+delta_low, sd_low). Draws clipped to [0, 48].
  Stage 2 (rate): per-minute EB rate r_i = (prior_stat + k*r0)/(prior_min + k), k chosen
      on the fit window by NB2 likelihood; NB2 regression of realised stat on
      min*r_i*exp(X beta), X = [opp DvP for stat, opp pace, home, b2b, opp_b2b].
  Integration: Monte Carlo over minutes draws -> NB2 counts -> P(stat > line) for main
      line and alt rungs 1..6.

Baselines (same folds, same fit/calib split):
  market  = closing no-vig nv_over
  GBDT    = LightGBM binary, fixed logit(nv_over) init_score (single-stage market-offset)

Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
Each training window is split by date: first 80% = fit, last 20% = calibration/gate.
Nov 28-29 (any season) excluded. One row per (gid, pid, stat) main line.
"""
from __future__ import annotations

import json
import time
import zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, logit
from sklearn.linear_model import LogisticRegression, Ridge

T0 = time.time()
HERE = Path('/workspace/master-betting/research/freebuff_runs')
BASE = HERE / 'fs_nba_base.parquet'
WORK = HERE / 'fbq194_work'
WORK.mkdir(exist_ok=True)
OUT_JSON = HERE / 'fbq194_nba_ast_reb_minutes_rate_accuracy.json'
SEED = 20261221
B = 1000
M = 2000          # Monte Carlo draws per row
MAXMIN = 48.0
SEASONS = ['2023-24', '2024-25', '2025-26']
FOLDS = [
    dict(name='F1', train=['2023-24'], test='2024-25'),
    dict(name='F2', train=['2023-24', '2024-25'], test='2025-26'),
]
STATS = ['ast', 'reb']
K_GRID = [5.0, 10.0, 25.0, 100.0, 300.0, 1000.0]
Z95 = 1.6448536   # one-sided 95% (Wilson gate)
NBINS = 6
ALT = list(range(1, 7))
COLS = [
    'event_id', 'gid', 'pid', 'player', 'team', 'opp', 'date_et', 'season', 'stat', 'line', 'over',
    'actual', 'min', 'ast', 'reb', 'nv_over', 'po', 'pu', 'nbooks_all', 'blowout_proxy',
    'spread_proxy_home', 'rest_days', 'b2b', 'three_in_four', 'games_last7', 'home', 'opp_b2b',
    't_pace', 'dvp_posg_ast', 'dvp_posg_reb', 'p_pf36',
] + [f'{c}_yes_{k}' for c in ['alt_line', 'p_implied', 'hit'] for k in ALT]


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


# ----------------------------------------------------------------------------
# Fees (exact Kalshi taker/maker formulas from the FBQ-194 contract)
# ----------------------------------------------------------------------------
def fee_taker(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100


def fee_maker_stress(p):
    p = np.asarray(p, float)
    return np.ceil(0.0175 * p * (1 - p) * 100 - 1e-9) / 100


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------
def load_base():
    base = pd.read_parquet(BASE, columns=COLS + ['market', 'pts', 'best_po', 'best_pu'])
    base['pid'] = base['pid'].astype(str)
    base['date'] = pd.to_datetime(base['date_et'])
    return base


def player_game_history(base):
    """Pregame history per (pid, gid) from ALL base rows (no outcome of current game used)."""
    pg = (base.groupby(['pid', 'gid'])
          .agg(date=('date', 'first'), min=('min', 'first'), ast=('ast', 'first'), reb=('reb', 'first'))
          .reset_index()
          .sort_values(['pid', 'date', 'gid'])
          .reset_index(drop=True))
    g = pg.groupby('pid', sort=False)
    for c in ['min', 'ast', 'reb']:
        pg[f'cum_{c}'] = g[c].cumsum() - pg[c]           # strictly prior games
    pg['n_prior'] = g.cumcount()
    pg['pm10'] = g['min'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pg['psd10'] = g['min'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    keep = ['pid', 'gid', 'n_prior', 'cum_min', 'cum_ast', 'cum_reb', 'pm10', 'psd10']
    return pg[keep]


def build_eval(base, pg):
    nov = base['date'].dt.strftime('%m-%d').isin(['11-28', '11-29'])
    ev = base[base['stat'].isin(STATS) & base['season'].isin(SEASONS) & ~nov].copy()
    ev = ev.merge(pg, on=['pid', 'gid'], how='left', validate='many_to_one')
    ev = ev.sort_values(['stat', 'date', 'gid', 'pid']).reset_index(drop=True)
    # Sanity: main-line over label consistent with actual vs line, hit_yes_k consistent with alt rung
    chk_main = ((ev['actual'] > ev['line']).astype(int) == ev['over']).mean()
    chk_alt = {}
    for k in ALT:
        m = ev[f'alt_line_yes_{k}'].notna() & ev[f'hit_yes_{k}'].notna()
        chk_alt[k] = float(((ev.loc[m, 'actual'] > ev.loc[m, f'alt_line_yes_{k}']).astype(int)
                            == ev.loc[m, f'hit_yes_{k}']).mean())
    return ev, dict(main_over_consistency=float(chk_main), alt_hit_consistency=chk_alt)


# ----------------------------------------------------------------------------
# Metrics / statistics
# ----------------------------------------------------------------------------
def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def cluster_boot_ratio(num, den, cl, seed):
    """Cluster bootstrap of sum(num)/sum(den); returns estimate, 95% CI, one- and two-sided p."""
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    g = pd.factorize(pd.Series(cl).astype(str))[0]
    ncl = int(g.max()) + 1
    sn = np.bincount(g, weights=num, minlength=ncl)
    sd = np.bincount(g, weights=den, minlength=ncl)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    bn = sn[picks].sum(1)
    bd = sd[picks].sum(1)
    boot = bn / np.maximum(bd, 1e-12)
    est = float(sn.sum() / max(sd.sum(), 1e-12))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_one = (np.sum(boot <= 0) + 1) / (B + 1)              # H1: ratio > 0
    p_two = min(1.0, 2 * min(np.sum(boot <= 0), np.sum(boot >= 0)) / B)
    return dict(est=est, lo=float(lo), hi=float(hi), p_one_gt0=float(p_one), p_two=float(p_two))


def cluster_boot_mean(diff, cl, seed):
    """Cluster bootstrap of mean(diff). H0: mean = 0 (two-sided p)."""
    return cluster_boot_ratio(diff, np.ones(len(diff)), cl, seed)


def wilson(k, n, z=Z95):
    n = np.asarray(n, float)
    k = np.asarray(k, float)
    nn = np.maximum(n, 1)
    ph = np.where(n > 0, k / nn, 0.5)
    den = 1 + z * z / nn
    c = (ph + z * z / (2 * nn)) / den
    h = z * np.sqrt(ph * (1 - ph) / nn + z * z / (4 * nn * nn)) / den
    return np.clip(c - h, 0, 1), np.clip(c + h, 0, 1)


def mondrian_gate(p_cal, y_cal, p_test, nb=NBINS):
    """Binned conformal-style one-sided bounds: Wilson bounds of calibration hit rate per
    predicted-probability bin (bins = calibration quantiles)."""
    inner = np.unique(np.quantile(p_cal, np.linspace(0, 1, nb + 1)[1:-1]))
    bc = np.searchsorted(inner, p_cal, side='right')
    bt = np.searchsorted(inner, p_test, side='right')
    nbin = len(inner) + 1
    n = np.bincount(bc, minlength=nbin).astype(float)
    k = np.bincount(bc, weights=y_cal, minlength=nbin)
    lo, hi = wilson(k, n)
    return lo[bt], hi[bt]


def gate_bets(lo_over, hi_over, po, pu, over):
    """Taker-fee net per contract for the single side with the larger positive edge."""
    fo = fee_taker(po)
    fu = fee_taker(pu)
    e_over = lo_over - (po + fo)
    e_under = (1 - hi_over) - (pu + fu)
    take = np.maximum(e_over, e_under) > 0
    side = np.where(take, np.where(e_over >= e_under, 1, -1), 0)
    cost = np.where(side == 1, po, np.where(side == -1, pu, 0.0))
    win = np.where(side == 1, over == 1, np.where(side == -1, over == 0, False))
    fee = np.where(side == 1, fo, np.where(side == -1, fu, 0.0))
    net = np.where(take, np.where(win, 1 - cost, -cost) - fee, 0.0)
    fee_m = np.where(side == 1, fee_maker_stress(po), np.where(side == -1, fee_maker_stress(pu), 0.0))
    net_m = np.where(take, np.where(win, 1 - cost, -cost) - fee_m, 0.0)
    return dict(side=side, cost=np.where(take, cost, 0.0), net=net, net_maker=net_m,
                taken=take.astype(float))


# ----------------------------------------------------------------------------
# Stage 1: minutes distribution
# ----------------------------------------------------------------------------
def s1_matrix(df, fill):
    x = pd.DataFrame(index=df.index)
    x['pm10'] = df['pm10'].fillna(fill['pm10'])
    x['pm10_miss'] = df['pm10'].isna().astype(float)
    x['psd10'] = df['psd10'].fillna(fill['psd10'])
    x['abs_spread'] = df['blowout_proxy'].astype(float)
    x['spread_sq'] = x['abs_spread'] ** 2
    x['rest'] = df['rest_days'].fillna(fill['rest'])
    x['b2b'] = df['b2b'].astype(float)
    x['three_in_four'] = df['three_in_four'].astype(float)
    x['games_last7'] = df['games_last7'].astype(float)
    x['p_pf36'] = df['p_pf36'].astype(float)
    x['home'] = df['home'].astype(float)
    x['t_pace'] = df['t_pace'].astype(float) - fill['t_pace']
    return x


def fit_stage1(fit):
    fill = dict(pm10=float(fit['pm10'].median()), psd10=float(fit['psd10'].median()),
                rest=float(fit['rest_days'].median()), t_pace=float(fit['t_pace'].mean()))
    X = s1_matrix(fit, fill)
    mu_s = X.mean()
    sd_s = X.std().replace(0, 1.0)
    Z = ((X - mu_s) / sd_s).values
    y = fit['min'].astype(float).values
    mdl_mu = Ridge(alpha=1.0).fit(Z, y)
    mu_fit = mdl_mu.predict(Z)
    mdl_abs = Ridge(alpha=1.0).fit(Z, np.abs(y - mu_fit))
    sd_fit = np.maximum(1.25 * np.maximum(mdl_abs.predict(Z), 0.5), 1.5)
    low = (y < mu_fit - sd_fit).astype(int)
    mdl_low = LogisticRegression(C=1.0, max_iter=500).fit(Z, low)
    resid = y - mu_fit
    delta_low = float(resid[low == 1].mean())
    sd_low = float(max(resid[low == 1].std(), 1.5))
    return dict(fill=fill, mu_s=mu_s, sd_s=sd_s, mdl_mu=mdl_mu, mdl_abs=mdl_abs, mdl_low=mdl_low,
                delta_low=delta_low, sd_low=sd_low, low_rate_fit=float(low.mean()))


def predict_stage1(s1, df):
    X = s1_matrix(df, s1['fill'])
    Z = ((X - s1['mu_s']) / s1['sd_s']).values
    mu = s1['mdl_mu'].predict(Z)
    sd = np.maximum(1.25 * np.maximum(s1['mdl_abs'].predict(Z), 0.5), 1.5)
    p_trunc = s1['mdl_low'].predict_proba(Z)[:, 1]
    return mu, sd, p_trunc


# ----------------------------------------------------------------------------
# Stage 2: EB per-minute rate + NB2 regression
# ----------------------------------------------------------------------------
def eb_rate(df, stat, r0, k):
    cum_s = df[f'cum_{stat}'].fillna(0).values
    cum_m = df['cum_min'].fillna(0).values
    return (cum_s + k * r0) / (cum_m + k)


def nb_nll_vec(y, mu, theta):
    th = theta
    return -(gammaln(y + th) - gammaln(th) - gammaln(y + 1)
             + th * np.log(th / (th + mu)) + y * np.log(np.maximum(mu, 1e-12) / (th + mu)))


def fit_theta(y, mu):
    f = lambda u: float(np.sum(nb_nll_vec(y, mu, np.exp(u[0]))))
    res = minimize(f, x0=[np.log(5.0)], method='L-BFGS-B', bounds=[(-4, 6)])
    return float(np.exp(res.x[0])), float(res.fun)


def s2_matrix(df, stat, cen):
    x = pd.DataFrame(index=df.index)
    x['dvp'] = df[f'dvp_posg_{stat}'].astype(float) - cen['dvp']
    x['opp_pace'] = df['t_pace'].astype(float) - cen['t_pace']
    x['home'] = df['home'].astype(float)
    x['b2b'] = df['b2b'].astype(float)
    x['opp_b2b'] = df['opp_b2b'].astype(float)
    return x.values


def fit_stage2(fit, stat):
    cen = dict(dvp=float(fit[f'dvp_posg_{stat}'].mean()), t_pace=float(fit['t_pace'].mean()))
    y = fit[stat].astype(float).values
    mins = fit['min'].astype(float).values
    # choose EB strength k by NB2 likelihood on the fit window (intercept-only theta)
    r0 = float(y.sum() / max(mins.sum(), 1.0))
    best = None
    k_scores = {}
    for k in K_GRID:
        r = eb_rate(fit, stat, r0, k)
        mu = mins * r
        th, nll = fit_theta(y, mu)
        k_scores[str(k)] = nll
        if best is None or nll < best[1]:
            best = (k, nll, th)
    k_star = best[0]
    rate_fit = eb_rate(fit, stat, r0, k_star)
    X2 = s2_matrix(fit, stat, cen)
    off = np.log(np.maximum(mins, 0.1) * rate_fit)

    def nll(par):
        c, beta, lth = par[0], par[1:-1], par[-1]
        eta = off + c + X2 @ beta
        return float(np.sum(nb_nll_vec(y, np.exp(eta), np.exp(lth))))

    p0 = np.zeros(X2.shape[1] + 2)
    p0[-1] = np.log(best[2])
    res = minimize(nll, p0, method='L-BFGS-B')
    return dict(k=k_star, r0=r0, cen=cen, c=float(res.x[0]), beta=res.x[1:-1],
                theta=float(np.exp(res.x[-1])), k_nll=k_scores, converged=bool(res.success))


def stage2_rate(s2, df, stat):
    """Per-minute rate multiplier (pregame) for NB2 mean = minutes * rate."""
    r = eb_rate(df, stat, s2['r0'], s2['k'])
    X2 = s2_matrix(df, stat, s2['cen'])
    return r * np.exp(s2['c'] + X2 @ s2['beta'])


# ----------------------------------------------------------------------------
# Monte Carlo integration: P(stat > line) for main line and alt rungs
# ----------------------------------------------------------------------------
def mc_probs(df, s1, s2, stat, seed, chunk=1000):
    mu, sd, p_trunc = predict_stage1(s1, df)
    rate = stage2_rate(s2, df, stat)
    lines_main = df['line'].values.astype(float)
    alt_lines = {k: df[f'alt_line_yes_{k}'].values.astype(float) for k in ALT}
    n = len(df)
    p_main = np.zeros(n)
    p_alt = {k: np.full(n, np.nan) for k in ALT}
    rng = np.random.default_rng(seed)
    for a in range(0, n, chunk):
        b = min(n, a + chunk)
        m = b - a
        low = rng.random((m, M)) < p_trunc[a:b, None]
        z1 = rng.standard_normal((m, M))
        z2 = rng.standard_normal((m, M))
        mins = np.where(low,
                        (mu[a:b] + s1['delta_low'])[:, None] + s1['sd_low'] * z1,
                        mu[a:b][:, None] + sd[a:b][:, None] * z2)
        mins = np.clip(mins, 0.0, MAXMIN)
        lam = rng.gamma(shape=s2['theta'], scale=(mins * rate[a:b, None]) / s2['theta'])
        y = rng.poisson(lam)
        p_main[a:b] = (y > lines_main[a:b, None]).mean(1)
        for k in ALT:
            L = alt_lines[k][a:b]
            ok = np.isfinite(L)
            if ok.any():
                pk = np.full(m, np.nan)
                pk[ok] = (y[ok] > L[ok, None]).mean(1)
                p_alt[k][a:b] = pk
    return p_main, p_alt


# ----------------------------------------------------------------------------
# GBDT market-offset baseline (fixed hyper-parameters, no early stopping)
# ----------------------------------------------------------------------------
GBDT_FEATS = ['line', 'exp_mu', 'rate', 'n_prior', 'pm10', 'psd10', 'rest', 'b2b', 'three_in_four',
              'games_last7', 'home', 't_pace', 'dvp', 'abs_spread', 'p_pf36', 'nbooks_all']


def gbdt_frame(df, stat, rate_k, fill):
    x = pd.DataFrame(index=df.index)
    x['line'] = df['line'].astype(float)
    x['rate'] = rate_k
    x['pm10'] = df['pm10'].fillna(fill['pm10'])
    x['psd10'] = df['psd10'].fillna(fill['psd10'])
    x['exp_mu'] = x['pm10'] * rate_k
    x['n_prior'] = df['n_prior'].astype(float)
    x['rest'] = df['rest_days'].fillna(fill['rest'])
    x['b2b'] = df['b2b'].astype(float)
    x['three_in_four'] = df['three_in_four'].astype(float)
    x['games_last7'] = df['games_last7'].astype(float)
    x['home'] = df['home'].astype(float)
    x['t_pace'] = df['t_pace'].astype(float)
    x['dvp'] = df[f'dvp_posg_{stat}'].astype(float)
    x['abs_spread'] = df['blowout_proxy'].astype(float)
    x['p_pf36'] = df['p_pf36'].astype(float)
    x['nbooks_all'] = df['nbooks_all'].astype(float)
    return x[GBDT_FEATS]


def fit_gbdt(fit, stat, s2k, fill):
    rate_fit = eb_rate(fit, stat, s2k['r0'], s2k['k'])
    X = gbdt_frame(fit, stat, rate_fit, fill)
    y = fit['over'].astype(float).values
    init = logit(np.clip(fit['nv_over'].values.astype(float), 1e-4, 1 - 1e-4))
    params = dict(objective='binary', learning_rate=0.03, num_leaves=15, min_data_in_leaf=200,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
                  verbosity=-1, seed=SEED, num_threads=2, deterministic=True)
    ds = lgb.Dataset(X, label=y, init_score=init, free_raw_data=False)
    return lgb.train(params, ds, num_boost_round=200)


def predict_gbdt(model, df, stat, s2k, fill):
    rate = eb_rate(df, stat, s2k['r0'], s2k['k'])
    X = gbdt_frame(df, stat, rate, fill)
    raw = model.predict(X, raw_score=True)
    init = logit(np.clip(df['nv_over'].values.astype(float), 1e-4, 1 - 1e-4))
    return expit(init + raw)


# ----------------------------------------------------------------------------
# Per (fold, stat) run
# ----------------------------------------------------------------------------
def run_fold_stat(ev, fold, stat, seed):
    tr_all = ev[(ev['stat'] == stat) & ev['season'].isin(fold['train'])].sort_values('date')
    te = ev[(ev['stat'] == stat) & (ev['season'] == fold['test'])].copy()
    n = len(tr_all)
    cut_date = tr_all['date'].iloc[int(0.8 * n)]
    fit = tr_all[tr_all['date'] < cut_date].copy()
    cal = tr_all[tr_all['date'] >= cut_date].copy()
    log(f"{fold['name']} {stat}: fit={len(fit)} cal={len(cal)} test={len(te)} cut={cut_date.date()}")

    s1 = fit_stage1(fit)
    s2 = fit_stage2(fit, stat)
    log(f"  stage2 k*={s2['k']} theta={s2['theta']:.3f} beta={np.round(s2['beta'], 4).tolist()} conv={s2['converged']}")

    out = {}
    for name, df in [('cal', cal), ('test', te)]:
        p2, palt = mc_probs(df, s1, s2, stat, seed=seed + (0 if name == 'cal' else 1))
        out[name] = dict(p2s=p2, alt=palt)

    fill = dict(pm10=float(fit['pm10'].median()), rest=float(fit['rest_days'].median()),
                psd10=float(fit['psd10'].median()))
    gb = fit_gbdt(fit, stat, s2, fill)
    gb_cal = predict_gbdt(gb, cal, stat, s2, fill)
    gb_te = predict_gbdt(gb, te, stat, s2, fill)

    # Blend weight chosen on calibration slice only
    yc = cal['over'].values.astype(float)
    mk_c = cal['nv_over'].values.astype(float)
    ws = np.linspace(0, 1, 21)
    w_cal = float(ws[np.argmin([brier(yc, w * out['cal']['p2s'] + (1 - w) * mk_c) for w in ws])])

    te_df = te.copy()
    te_df['p_mkt'] = te['nv_over'].values
    te_df['p_2s'] = out['test']['p2s']
    te_df['p_gbdt'] = gb_te
    te_df['p_blend'] = w_cal * out['test']['p2s'] + (1 - w_cal) * te['nv_over'].values
    # Variant: Platt recalibration of the two-stage probability, fit on calibration slice only
    lg = lambda p: logit(np.clip(p, 1e-6, 1 - 1e-6)).reshape(-1, 1)
    platt = LogisticRegression(C=1e6, max_iter=1000).fit(lg(out['cal']['p2s']), yc)
    te_df['p_2s_platt'] = platt.predict_proba(lg(out['test']['p2s']))[:, 1]
    platt_coef = [float(platt.intercept_[0]), float(platt.coef_[0][0])]
    te_df['p_2s_cal_grid_w'] = w_cal
    # Mondrian gates: calibrated on the cal slice only
    gate_rows = {}
    for mname, pc, pt in [
        ('2s', out['cal']['p2s'], te_df['p_2s'].values),
        ('gbdt', gb_cal, te_df['p_gbdt'].values),
        ('market', mk_c, te_df['p_mkt'].values),
    ]:
        lo, hi = mondrian_gate(pc, yc, pt)
        bets = gate_bets(lo, hi, te_df['po'].values, te_df['pu'].values, te_df['over'].values)
        for kk, vv in bets.items():
            te_df[f'{mname}_{kk}'] = vv
        te_df[f'{mname}_lo'] = lo
        te_df[f'{mname}_hi'] = hi
    # Alt-rung probabilities (descriptive, 2s only)
    for k in ALT:
        te_df[f'p2s_alt_{k}'] = out['test']['alt'][k]
    te_df['fold'] = fold['name']
    te_df['stat_name'] = stat
    te_df['date_s'] = te_df['date_et']
    diag = dict(fit_rows=len(fit), cal_rows=len(cal), test_rows=len(te), cut_date=str(cut_date.date()),
                stage2=dict(k=s2['k'], k_nll=s2['k_nll'], theta=s2['theta'], c=s2['c'],
                            beta=dict(zip(['dvp', 'opp_pace', 'home', 'b2b', 'opp_b2b'], s2['beta'].tolist())),
                            converged=s2['converged'], r0=s2['r0']),
                stage1=dict(delta_low=s1['delta_low'], sd_low=s1['sd_low'], low_rate_fit=s1['low_rate_fit']),
                w_cal=w_cal, platt_intercept_slope=platt_coef, gbdt_rounds=200)
    return te_df, diag, cal, out['cal']['p2s'], gb_cal, mk_c


def main():
    log('loading base (read-only parquet)')
    base = load_base()
    pg = player_game_history(base)
    ev, checks = build_eval(base, pg)
    log(f'eval rows: {len(ev)}  checks={checks}')

    frames = []
    diags = {}
    for fi, fold in enumerate(FOLDS):
        for si, stat in enumerate(STATS):
            seed = SEED + 100 * fi + 10 * si
            te_df, diag, *_ = run_fold_stat(ev, fold, stat, seed)
            frames.append(te_df)
            diags[f"{fold['name']}_{stat}"] = diag
    allte = pd.concat(frames, ignore_index=True)
    allte['gid'] = allte['gid'].astype(str)
    keep = ['fold', 'stat_name', 'gid', 'pid', 'date_et', 'line', 'over', 'nv_over', 'po', 'pu',
            'p_mkt', 'p_2s', 'p_gbdt', 'p_blend', 'p_2s_platt', 'p_2s_cal_grid_w',
            '2s_side', '2s_cost', '2s_net', '2s_net_maker', '2s_taken', '2s_lo', '2s_hi',
            'gbdt_side', 'gbdt_cost', 'gbdt_net', 'gbdt_net_maker', 'gbdt_taken', 'gbdt_lo', 'gbdt_hi',
            'market_side', 'market_cost', 'market_net', 'market_net_maker', 'market_taken', 'market_lo', 'market_hi',
            ] + [f'p2s_alt_{k}' for k in ALT] + [f'alt_line_yes_{k}' for k in ALT] + [f'p_implied_yes_{k}' for k in ALT] + [f'hit_yes_{k}' for k in ALT]
    allte[keep].to_parquet(WORK / 'fbq194_oos_predictions.parquet', index=False)
    log(f"wrote predictions {len(allte)} rows -> fbq194_work/fbq194_oos_predictions.parquet")

    # ---------------- metrics & tests ----------------
    tests = []   # (name, p-value dict)
    cells = {}
    models = ['market', 'gbdt', '2s']
    pcol = {'market': 'p_mkt', 'gbdt': 'p_gbdt', '2s': 'p_2s', 'blend': 'p_blend', '2s_platt': 'p_2s_platt'}
    for fold in FOLDS:
        for cell in ['pooled', 'ast', 'reb']:
            d = allte[allte['fold'] == fold['name']]
            if cell != 'pooled':
                d = d[d['stat_name'] == cell]
            y = d['over'].values.astype(float)
            cl_g = d['gid'].values
            cl_d = d['date_et'].values
            key = f"{fold['name']}|{cell}"
            rec = dict(n_test=int(len(d)), n_games=int(d['gid'].nunique()), n_dates=int(d['date_et'].nunique()),
                       metrics={}, roi_gate={}, brier_diff={}, logloss_diff={})
            for m in models + ['blend', '2s_platt']:
                p = d[pcol[m]].values
                rec['metrics'][m] = dict(brier=brier(y, p), logloss=logloss(y, p))
            seed_c = SEED + zlib.crc32(key.encode()) % 1000
            for m in ['2s', 'gbdt', 'market']:
                num = d[f'{m}_net'].values
                den = d[f'{m}_cost'].values
                r_date = cluster_boot_ratio(num, den, cl_d, seed_c + 1)
                r_game = cluster_boot_ratio(num, den, cl_g, seed_c + 2)
                nm = d[f'{m}_net_maker'].values
                r_mk = cluster_boot_ratio(nm, den, cl_d, seed_c + 3)
                rec['roi_gate'][m] = dict(
                    n_taken=int(d[f'{m}_taken'].sum()),
                    roi=r_date['est'], date_ci95=[r_date['lo'], r_date['hi']], date_p_one=r_date['p_one_gt0'],
                    game_ci95=[r_game['lo'], r_game['hi']], game_p_one=r_game['p_one_gt0'],
                    maker_stress_roi=r_mk['est'], maker_stress_date_ci95=[r_mk['lo'], r_mk['hi']],
                    total_stake=float(den.sum()), total_net=float(num.sum()))
                tests.append((f"ROI|{key}|{m}", r_date['p_one_gt0']))
            for a, b in [('2s', 'market'), ('2s', 'gbdt'), ('gbdt', 'market'), ('blend', 'market'),
                         ('2s_platt', 'market'), ('2s_platt', 'gbdt')]:
                pa = d[pcol[a]].values
                pb = d[pcol[b]].values
                for metric in ['brier', 'logloss']:
                    if metric == 'brier':
                        diff = (pa - y) ** 2 - (pb - y) ** 2
                    else:
                        pa_c = np.clip(pa, 1e-9, 1 - 1e-9)
                        pb_c = np.clip(pb, 1e-9, 1 - 1e-9)
                        diff = -(y * np.log(pa_c) + (1 - y) * np.log(1 - pa_c)) + (y * np.log(pb_c) + (1 - y) * np.log(1 - pb_c))
                    rd = cluster_boot_mean(diff, cl_d, seed_c + 4)
                    rg = cluster_boot_mean(diff, cl_g, seed_c + 5)
                    tgt = rec['brier_diff'] if metric == 'brier' else rec['logloss_diff']
                    tgt[f'{a}_minus_{b}'] = dict(est=rd['est'], date_ci95=[rd['lo'], rd['hi']], date_p_two=rd['p_two'],
                                                 game_ci95=[rg['lo'], rg['hi']], game_p_two=rg['p_two'])
                    tests.append((f"{metric}|{key}|{a}-{b}", rd['p_two']))
            cells[key] = rec

    # Multiplicity: BH and Holm across all tests in this run
    names = [t[0] for t in tests]
    pv = np.array([t[1] for t in tests], float)
    n_t = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    bh = np.minimum.accumulate((ranked * n_t / np.arange(1, n_t + 1))[::-1])[::-1]
    holm = np.maximum.accumulate((n_t - np.arange(n_t)) * ranked)
    q = np.empty(n_t); h = np.empty(n_t)
    q[order] = np.clip(bh, 0, 1); h[order] = np.clip(holm, 0, 1)
    mult = {names[i]: dict(p=float(pv[i]), q_bh=float(q[i]), p_holm=float(h[i])) for i in range(n_t)}

    # Verdict (pooled AST+REB, both folds)
    def pooled(fold):
        return cells[f"{fold}|pooled"]
    edge_ok = all(
        pooled(f['name'])['roi_gate']['2s']['date_ci95'][0] > 0
        and mult[f"ROI|{f['name']}|pooled|2s"]['q_bh'] <= 0.05
        for f in FOLDS)
    def deploy_check(model):
        return all(
            all(pooled(f['name'])['brier_diff'][f'{model}_minus_{b}']['date_ci95'][1] < 0
                and pooled(f['name'])['brier_diff'][f'{model}_minus_{b}']['game_ci95'][1] < 0
                and pooled(f['name'])['logloss_diff'][f'{model}_minus_{b}']['date_ci95'][1] < 0
                and pooled(f['name'])['logloss_diff'][f'{model}_minus_{b}']['game_ci95'][1] < 0
                for b in ['market', 'gbdt'])
            for f in FOLDS)
    deploy_ok = deploy_check('2s')
    deploy_platt_ok = deploy_check('2s_platt')
    verdict = 'EDGE' if edge_ok else ('DEPLOYABLE FIX' if deploy_ok else 'NO EDGE')

    # Alt-rung descriptive scoring (2s MC probabilities vs vig-inclusive implied price; not in BH family)
    alt_desc = {}
    for fold in FOLDS:
        d = allte[allte['fold'] == fold['name']]
        rows = {}
        for k in ALT:
            m = (d[f'p2s_alt_{k}'].notna() & d[f'hit_yes_{k}'].notna()
                 & d[f'p_implied_yes_{k}'].notna())
            if m.sum() == 0:
                continue
            y = d.loc[m, f'hit_yes_{k}'].values.astype(float)
            rows[str(k)] = dict(n=int(m.sum()),
                                brier_2s=brier(y, d.loc[m, f'p2s_alt_{k}'].values),
                                brier_implied_vig_incl=brier(y, d.loc[m, f'p_implied_yes_{k}'].values),
                                logloss_2s=logloss(y, d.loc[m, f'p2s_alt_{k}'].values),
                                logloss_implied_vig_incl=logloss(y, d.loc[m, f'p_implied_yes_{k}'].values))
        alt_desc[fold['name']] = rows

    # Optimal blend weight diagnostics (OOS grid, not used for verdict)
    grid = {}
    for fold in FOLDS:
        d = allte[allte['fold'] == fold['name']]
        y = d['over'].values.astype(float)
        grid[fold['name']] = {f'{w:.2f}': brier(y, w * d['p_2s'].values + (1 - w) * d['p_mkt'].values)
                              for w in np.linspace(0, 1, 11)}
    out = dict(
        task='FBQ-194', created='2026-12-21',
        verdict=verdict,
        verdict_rule=dict(EDGE='2s+gate ROI date-clustered CI>0 in F1 and F2 (pooled) and BH q<=0.05',
                          DEPLOYABLE_FIX='2s beats market and GBDT on Brier and logloss in both folds, game & date CI upper<0'),
        edge_criteria_met=bool(edge_ok), deploy_criteria_met=bool(deploy_ok),
        deploy_criteria_met_platt_variant=bool(deploy_platt_ok),
        data=dict(source='fs_nba_base.parquet (read-only)', sqlite_opened=False,
                  base_rows_all=int(len(base)), eval_rows=int(len(ev)),
                  checks=checks, excluded='Nov 28-29 (all seasons)', seasons=SEASONS,
                  folds=[dict(name=f['name'], train=f['train'], test=f['test']) for f in FOLDS],
                  no_2026_27_ytd='fs_nba_base ends 2026-04-12 (2025-26 season); no 2026-27 rows available'),
        settings=dict(B=B, MC_draws=M, seed=SEED, fee_taker='ceil(0.07*p*(1-p)*100)/100',
                      fee_maker_stress='ceil(0.0175*p*(1-p)*100)/100', ask_proxy='po (over) / pu (under) consensus closing implied prices',
                      gate='Mondrian (calibration-quantile bins, 6 bins) Wilson one-sided 95% bounds; calibration = last 20% of training by date',
                      blend_weight='chosen on calibration slice only'),
        diagnostics=diags,
        cells=cells,
        multiplicity=mult,
        blend_weight_grid_oos_brier=grid,
        alt_rung_descriptive=alt_desc,
        excluded_limits=['teammate availability not reconstructable: injury_espn_events.csv covers only 2026-12-08..2026-12-17',
                         'alt-rung market probabilities p_implied_yes_k are vig-inclusive (not de-vigged); alt results descriptive only',
                         'no 2026-27 YTD fold'],
        runtime_sec=round(time.time() - T0, 1),
    )
    OUT_JSON.write_text(json.dumps(out, indent=2, default=lambda o: o.item() if hasattr(o, 'item') else str(o)))
    log(f'verdict={verdict} wrote {OUT_JSON.name}')


if __name__ == '__main__':
    main()
