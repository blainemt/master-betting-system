#!/usr/bin/env python3
"""FBQ-053: Line-placement regime: discreteness of low-count count pmfs and prop mispricing.

Research only, read-only inputs (no DB access). Walk-forward by season:
  train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26;
  NHL only: train 2023-24..2025-26 -> test 2026-27 YTD (Oct 2026, fs_nhl_contracts_features).
Exclude 2026-11-28/29 from all fitting. Zero-refit Dec 1-16 2026 real-ask check
(fs_parlay_forward_legs.parquet, price_source kalshi_ask).
"""
import os, sys, json, math, time, warnings, subprocess
import numpy as np
import pandas as pd
from scipy.special import gammaln, digamma, expit
from scipy.stats import norm
from scipy.optimize import minimize

warnings.filterwarnings('ignore')
OUT = '/workspace/master-betting/research/freebuff_runs/'
SEED = 20261216
B_BOOT = 1000
MAX_TRAIN = 15000
SMOKE = '--smoke' in sys.argv
LOG = []
EPS = 1e-6


def log(*a):
    s = time.strftime('%H:%M:%S') + ' ' + ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return sanitize(obj.tolist())
    return obj


def logit_np(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return expit(np.clip(np.asarray(x, float), -30, 30))


def fee1(a):
    """Exact Kalshi taker fee per $1-face contract: ceil(7*a*(1-a))/100."""
    a = np.clip(np.asarray(a, float), 1e-4, 1 - 1e-4)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def bh_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    out = np.empty(m)
    out[order] = np.clip(ranked, 0, 1)
    q[ok] = out
    return q


def holm_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    adj = np.maximum.accumulate(np.minimum(1.0, pv[order] * (m - np.arange(m))))
    out = np.empty(m)
    out[order] = adj
    q[ok] = out
    return q


# ---------------- NB2 / ZINB / Hurdle helpers (copied from FBQ-023/035) ----------------
def nb2_p0(mu, alpha):
    mu = np.clip(np.asarray(mu, float), 1e-4, 500)
    alpha = np.clip(np.asarray(alpha, float), 1e-6, 5.0)
    return np.exp(-np.log1p(alpha * mu) / alpha)


def nb2_pmf_grid(mu, alpha, K):
    mu = np.clip(np.asarray(mu, float), 1e-4, 500)
    alpha = np.clip(np.asarray(alpha, float), 1e-6, 5.0)
    r = 1.0 / alpha
    y = np.arange(K + 1, dtype=float)
    lp = (gammaln(y[None, :] + r[:, None]) - gammaln(r[:, None]) - gammaln(y[None, :] + 1)
          + r[:, None] * np.log(r[:, None] / (r[:, None] + mu[:, None]))
          + y[None, :] * np.log((alpha[:, None] * mu[:, None]) / (1.0 + alpha[:, None] * mu[:, None])))
    p = np.exp(np.clip(lp, -700, 50))
    p = p / np.clip(p.sum(axis=1, keepdims=True), 1e-12, None)
    return p


def prep_nb_matrix(train_df, test_df, cols):
    tr = train_df[cols].apply(pd.to_numeric, errors='coerce').astype(float)
    te = test_df[cols].apply(pd.to_numeric, errors='coerce').astype(float)
    med = tr.median()
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    mu = tr.mean(axis=0)
    sd = tr.std(axis=0).replace(0, 1.0).fillna(1.0)
    return ((tr - mu) / sd).values, ((te - mu) / sd).values


def fit_nb2(y, log_anchor, Xb, Xz, L2=1.0, L2z=1.0, maxiter=45, gamma_init=-2.0, truncated=False):
    n = len(y)
    Xb1 = np.column_stack([np.ones(n), Xb])
    Xz1 = np.column_stack([np.ones(n), Xz])
    d1 = Xb1.shape[1]
    d2 = Xz1.shape[1]
    init = np.zeros(d1 + d2)
    init[d1] = gamma_init
    y = np.asarray(y, float)
    log_anchor = np.asarray(log_anchor, float)

    def obj(params):
        beta = params[:d1]
        gamma = params[d1:]
        eta = np.clip(Xb1 @ beta, -2.5, 2.5)
        mu = np.exp(np.clip(log_anchor + eta, -8.0, 6.0))
        loga = np.clip(Xz1 @ gamma, -7.0, 1.5)
        a = np.exp(loga)
        r = 1.0 / a
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1)
              + r * np.log(r / (r + mu))
              + y * np.log(np.clip(mu / (r + mu), 1e-300, None)))
        dl_deta = (y - mu) / (1.0 + a * mu)
        dl_dr = digamma(y + r) - digamma(r) + np.log(r / (r + mu)) + (mu - y) / (r + mu)
        dl_dloga = -r * dl_dr
        if truncated:
            logc = np.log1p(a * mu)
            f0 = np.exp(-logc / a)
            one_m_f0 = np.clip(1.0 - f0, 1e-12, None)
            ll = ll - np.log(one_m_f0)
            corr_eta = f0 * mu / ((1.0 + a * mu) * one_m_f0)
            corr_loga = f0 * (a * mu / (1.0 + a * mu) - logc / a) / one_m_f0
            dl_deta = dl_deta - corr_eta
            dl_dloga = dl_dloga - corr_loga
        nll = -ll.sum() + 0.5 * L2 * np.sum(beta[1:] ** 2) + 0.5 * 0.1 * L2 * beta[0] ** 2 \
            + 0.5 * L2z * np.sum(gamma[1:] ** 2) + 0.5 * 0.1 * L2z * gamma[0] ** 2
        gb = Xb1.T @ dl_deta
        gg = Xz1.T @ dl_dloga
        grad_b = -gb
        grad_b[1:] += L2 * beta[1:]
        grad_b[0] += 0.1 * L2 * beta[0]
        grad_g = -gg
        grad_g[1:] += L2z * gamma[1:]
        grad_g[0] += 0.1 * L2z * gamma[0]
        return nll, np.concatenate([grad_b, grad_g])

    res = minimize(obj, init, jac=True, method='L-BFGS-B',
                   options={'maxiter': maxiter, 'ftol': 1e-7, 'gtol': 1e-4})
    return res.x[:d1], res.x[d1:]


def predict_nb2(params, log_anchor, Xb, Xz):
    beta, gamma = params
    n = len(log_anchor)
    Xb1 = np.column_stack([np.ones(n), Xb])
    Xz1 = np.column_stack([np.ones(n), Xz])
    eta = np.clip(Xb1 @ beta, -2.5, 2.5)
    mu = np.exp(np.clip(np.asarray(log_anchor, float) + eta, -8.0, 6.0))
    loga = np.clip(Xz1 @ gamma, -7.0, 1.5)
    alpha = np.exp(loga)
    return mu, alpha


def fit_zero_zinb(y, f0, Xz, L2=0.5, maxiter=50):
    n = len(y)
    Xz1 = np.column_stack([np.ones(n), Xz])
    y0 = (np.asarray(y) == 0)
    f0 = np.clip(f0, 1e-7, 1 - 1e-7)

    def obj(delta):
        eta = np.clip(Xz1 @ delta, -20, 20)
        p = sigmoid(eta)
        p0 = np.clip(p + (1 - p) * f0, 1e-9, 1.0)
        nll = -np.sum(np.where(y0, np.log(p0), np.log(np.clip(1 - p, 1e-9, 1.0)))) \
            + 0.5 * L2 * np.sum(delta[1:] ** 2) + 0.5 * 0.1 * L2 * delta[0] ** 2
        g = np.where(y0, -(1 - f0) * p * (1 - p) / p0, p)
        grad = Xz1.T @ g
        grad[1:] += L2 * delta[1:]
        grad[0] += 0.1 * L2 * delta[0]
        return nll, grad

    res = minimize(obj, np.zeros(Xz1.shape[1]), jac=True, method='L-BFGS-B',
                   options={'maxiter': maxiter, 'ftol': 1e-7})
    return res.x


def fit_zero_hurdle(y, Xz, L2=0.5, maxiter=50):
    n = len(y)
    Xz1 = np.column_stack([np.ones(n), Xz])
    y0 = (np.asarray(y) == 0)

    def obj(delta):
        eta = np.clip(Xz1 @ delta, -20, 20)
        p = sigmoid(eta)
        nll = -np.sum(np.where(y0, np.log(np.clip(p, 1e-9, 1.0)), np.log(np.clip(1 - p, 1e-9, 1.0)))) \
            + 0.5 * L2 * np.sum(delta[1:] ** 2) + 0.5 * 0.1 * L2 * delta[0] ** 2
        g = np.where(y0, -(1 - p), p)
        grad = Xz1.T @ g
        grad[1:] += L2 * delta[1:]
        grad[0] += 0.1 * L2 * delta[0]
        return nll, grad

    res = minimize(obj, np.zeros(Xz1.shape[1]), jac=True, method='L-BFGS-B',
                   options={'maxiter': maxiter, 'ftol': 1e-7})
    return res.x


def build_pmfs(mu, alpha, pz_zinb, pz_h, mu_pos, alpha_pos, K):
    pmf_nb = nb2_pmf_grid(mu, alpha, K)
    pmf_z = pmf_nb.copy()
    pmf_z[:, 0] = pz_zinb + (1 - pz_zinb) * pmf_nb[:, 0]
    pmf_z[:, 1:] = (1 - pz_zinb[:, None]) * pmf_nb[:, 1:]
    pmf_pos = nb2_pmf_grid(mu_pos, alpha_pos, K)
    sum_pos = np.clip(pmf_pos[:, 1:].sum(axis=1), 1e-9, None)
    pmf_h = np.zeros_like(pmf_pos)
    pmf_h[:, 0] = pz_h
    pmf_h[:, 1:] = (1 - pz_h[:, None]) * pmf_pos[:, 1:] / sum_pos[:, None]
    return pmf_z, pmf_h


def fit_dist(train, test, feat_mean, feat_disp, anchor_col, y_col, Kmax, label):
    tr = train[train[y_col].notna() & (pd.to_numeric(train[anchor_col], errors='coerce').fillna(0) > 0)].copy()
    if len(tr) > MAX_TRAIN:
        tr = tr.sample(n=MAX_TRAIN, random_state=SEED).reset_index(drop=True)
    te = test.copy()
    med_anchor = float(pd.to_numeric(tr[anchor_col], errors='coerce').median()) if len(tr) else 0.5
    tr_anchor = pd.to_numeric(tr[anchor_col], errors='coerce').fillna(med_anchor).clip(0.03, 200).values.astype(float)
    te_anchor = pd.to_numeric(te[anchor_col], errors='coerce').fillna(med_anchor).clip(0.03, 200).values.astype(float)
    ytr = pd.to_numeric(tr[y_col], errors='coerce').fillna(0).clip(lower=0).values.astype(float)
    fm = [c for c in feat_mean if c in tr.columns and c in te.columns]
    fd = [c for c in feat_disp if c in tr.columns and c in te.columns]
    Xb_tr, Xb_te = prep_nb_matrix(tr, te, fm)
    Xz_tr, Xz_te = prep_nb_matrix(tr, te, fd)
    log(f'  fit {label}: n_train={len(tr)} n_test={len(te)} n_feat_m={len(fm)} n_feat_d={len(fd)}')
    log_anchor_tr = np.log(tr_anchor)
    log_anchor_te = np.log(te_anchor)
    beta, gamma = fit_nb2(ytr, log_anchor_tr, Xb_tr, Xz_tr, L2=1.0, L2z=1.0, maxiter=45)
    mu_tr, alpha_tr = predict_nb2((beta, gamma), log_anchor_tr, Xb_tr, Xz_tr)
    mu_te, alpha_te = predict_nb2((beta, gamma), log_anchor_te, Xb_te, Xz_te)
    # ZINB
    f0_tr = nb2_p0(mu_tr, alpha_tr)
    d_zinb = fit_zero_zinb(ytr, f0_tr, Xz_tr, L2=0.5, maxiter=45)
    Xz1_tr = np.column_stack([np.ones(len(tr)), Xz_tr])
    Xz1_te = np.column_stack([np.ones(len(te)), Xz_te])
    pz_tr = sigmoid(Xz1_tr @ d_zinb)
    pz_te = sigmoid(Xz1_te @ d_zinb)
    # Hurdle
    d_hurdle = fit_zero_hurdle(ytr, Xz_tr, L2=0.5, maxiter=45)
    pzh_tr = sigmoid(Xz1_tr @ d_hurdle)
    pzh_te = sigmoid(Xz1_te @ d_hurdle)
    pos = ytr > 0
    if pos.sum() >= 80:
        bp, gp = fit_nb2(ytr[pos], log_anchor_tr[pos], Xb_tr[pos], Xz_tr[pos], L2=1.0, L2z=1.0,
                         maxiter=35, truncated=True)
        mu_pos_tr, alpha_pos_tr = predict_nb2((bp, gp), log_anchor_tr, Xb_tr, Xz_tr)
        mu_pos_te, alpha_pos_te = predict_nb2((bp, gp), log_anchor_te, Xb_te, Xz_te)
    else:
        mu_pos_tr, alpha_pos_tr = mu_tr, alpha_tr
        mu_pos_te, alpha_pos_te = mu_te, alpha_te
    # grid size: cover max observed/line
    max_y = int(max(np.nanmax(ytr) if len(ytr) else 0,
                    pd.to_numeric(te[y_col], errors='coerce').max() if len(te) else 0,
                    pd.to_numeric(te['line'], errors='coerce').max() if 'line' in te else 0))
    K = int(max(Kmax, max_y) + 2)
    pmf_z_tr, pmf_h_tr = build_pmfs(mu_tr, alpha_tr, pz_tr, pzh_tr, mu_pos_tr, alpha_pos_tr, K)
    pmf_z_te, pmf_h_te = build_pmfs(mu_te, alpha_te, pz_te, pzh_te, mu_pos_te, alpha_pos_te, K)
    return dict(pmf_z_tr=pmf_z_tr, pmf_h_tr=pmf_h_tr, pmf_z_te=pmf_z_te, pmf_h_te=pmf_h_te,
                mu_tr=mu_tr, alpha_tr=alpha_tr, mu_te=mu_te, alpha_te=alpha_te,
                pz_te=pz_te, pzh_te=pzh_te, n_train=len(tr), n_test=len(te))


def pmf_line_stats(pmf, lines):
    """Per-row pmf stats at half-point/integer lines."""
    pmf = np.asarray(pmf, float)
    n, K = pmf.shape
    lines = np.asarray(lines, float)
    floor = np.floor(lines).astype(int)
    ceil = np.ceil(lines).astype(int)
    ar = np.arange(n)
    # integers bracketing the count threshold: floor(line) and floor(line)+1
    # (for half-point lines this equals floor/ceil; for integer strike lines floor+1 is the next integer)
    idx_f = np.clip(floor, 0, K - 1)
    idx_c = np.clip(floor + 1, 0, K - 1)
    m_floor = pmf[ar, idx_f]
    m_ceil = pmf[ar, idx_c]
    adj = m_floor + m_ceil
    cum = np.cumsum(pmf, axis=1)
    k_over = floor + 1
    kk = np.clip(k_over - 1, 0, K - 1)
    surv = np.where(k_over <= 0, 1.0, 1.0 - cum[ar, kk])
    p_over = np.clip(surv, 1e-6, 1 - 1e-6)
    ks = np.arange(K, dtype=float)
    mean = pmf @ ks
    var = np.maximum(pmf @ (ks ** 2) - mean ** 2, 1e-12)
    sd = np.sqrt(var)
    mode = np.argmax(pmf, axis=1)
    median = np.argmax(cum >= 0.5, axis=1)
    p_norm = np.clip(1.0 - norm.cdf((lines - mean) / np.maximum(sd, 1e-6)), 1e-6, 1 - 1e-6)
    return dict(p_over=p_over, p_norm=p_norm, adj_mass=adj, m_floor=m_floor, m_ceil=m_ceil,
                mean=mean, sd=sd, mode=mode, median=median,
                line_minus_mode=lines - mode, line_minus_median=lines - median)


# ---------------- logistic blend correction ----------------
def fit_logit_blend(df, feats, ycol='y', L2=1e-3):
    X = np.column_stack([np.ones(len(df))] + [np.asarray(df[f], float) for f in feats])
    y = np.asarray(df[ycol], float)
    d = X.shape[1]

    def obj(th):
        eta = np.clip(X @ th, -30, 30)
        p = expit(eta)
        nll = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
        nll += 0.5 * L2 * np.sum(th[1:] ** 2)
        g = X.T @ (p - y)
        g[1:] += L2 * th[1:]
        return nll, g

    res = minimize(obj, np.zeros(d), jac=True, method='L-BFGS-B',
                   options={'maxiter': 200, 'ftol': 1e-10})
    return res.x


def predict_logit_blend(theta, df, feats):
    X = np.column_stack([np.ones(len(df))] + [np.asarray(df[f], float) for f in feats])
    return sigmoid(X @ theta)


# ---------------- data panels ----------------
NBA_FEAT_MEAN = ['line', 'fair', 'n_prior', 'mean_stat', 'sd_stat', 'cv', 'min_mean', 'min_sd',
                 'p_min_lt24', 'p_min_lt20', 'prior_over_main', 'p_pf36', 'blowout_proxy', 'pace_game',
                 't_net_rtg', 'ot_net_rtg', 'home', 'b2b', 'starter_pf', 'dvp_stat', 'med_stat', 'rate_proxy']
NBA_FEAT_DISP = ['sd_stat', 'cv', 'mean_stat', 'min_mean', 'min_sd', 'p_min_lt24', 'p_min_lt20',
                 'p_pf36', 'blowout_proxy', 'spread_proxy_home', 'blowout_rate_prior', 'n_prior',
                 'line', 'pace_game', 'starter_pf', 'rate_proxy', 'fair']
NBA_KMAX = {'ast': 45, 'reb': 45, 'tpm': 25, 'pts': 90}

NFL_FEAT_MEAN = ['line', 'fair', 'f_ewm5_stat', 'f_ewm5_usage', 'f_target_share', 'f_wopr', 'f_route',
                 'f_snap', 'f_spread', 'f_abs_spread', 'f_total', 'f_implied', 'f_rest', 'f_wind',
                 'f_temp', 'f_is_qb', 'f_is_rb', 'f_is_wr', 'f_is_te']
NFL_FEAT_DISP = ['f_ewm5_stat', 'f_ewm5_usage', 'f_target_share', 'f_wopr', 'f_route', 'f_snap',
                 'f_spread', 'f_abs_spread', 'f_total', 'line', 'fair', 'f_is_rb', 'f_is_wr', 'f_is_te']

NHL_FEAT_MEAN = ['line', 'fair', 'f_toi', 'f_pp_toi', 'f_pp_share', 'f_rate_prior', 'f_rate_prior3',
                 'f_shifts', 'f_toi_trend', 'f_close_ml', 'f_close_tot', 'f_backup', 'f_rest']
NHL_FEAT_DISP = ['f_toi', 'f_pp_share', 'f_rate_prior', 'f_rate_prior3', 'f_shifts', 'f_toi_trend',
                 'f_close_ml', 'f_close_tot', 'line', 'fair', 'f_backup']


def load_nba():
    df = pd.read_parquet(OUT + 'fs_nba_base.parquet')
    df = df[df['stat'].isin(['ast', 'reb', 'tpm', 'pts'])].copy()
    df['date'] = df['date_et'].astype(str)
    df = df[~df['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    df['sport'] = 'NBA'
    df['stat_id'] = 'NBA_' + df['stat'].astype(str)
    df['stat_label'] = df['stat'].astype(str)
    df['y'] = pd.to_numeric(df['over'], errors='coerce')
    df['fair'] = pd.to_numeric(df['nv_over'], errors='coerce')
    df['ask_over'] = pd.to_numeric(df['best_po'], errors='coerce').fillna(pd.to_numeric(df['po'], errors='coerce'))
    df['ask_under'] = pd.to_numeric(df['best_pu'], errors='coerce').fillna(pd.to_numeric(df['pu'], errors='coerce'))
    df['cnt'] = pd.to_numeric(df['actual'], errors='coerce')
    df['line'] = pd.to_numeric(df['line'], errors='coerce')
    df['anchor'] = pd.to_numeric(df['mean_stat'], errors='coerce')
    for c in ['posg_pf', 'arch_pf']:
        if c in df.columns:
            df[c] = df[c].astype('category').cat.codes.astype(float)
    need = set(NBA_FEAT_MEAN + NBA_FEAT_DISP) - {'rate_proxy', 'fair', 'line'}
    for c in list(need):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    df['rate_proxy'] = pd.to_numeric(df['mean_stat'], errors='coerce') / pd.to_numeric(df['min_mean'], errors='coerce').clip(lower=1.0)
    df['spread_proxy_home'] = pd.to_numeric(df['spread_proxy_home'], errors='coerce') if 'spread_proxy_home' in df.columns else np.nan
    df['blowout_rate_prior'] = pd.to_numeric(df['blowout_rate_prior'], errors='coerce') if 'blowout_rate_prior' in df.columns else np.nan
    ok = df['y'].isin([0, 1]) & df['line'].notna() & df['fair'].between(0.001, 0.999) \
        & df['ask_over'].between(0.001, 0.999) & df['ask_under'].between(0.001, 0.999) \
        & df['anchor'].notna() & (df['anchor'] > 0) & df['cnt'].notna()
    df = df[ok].reset_index(drop=True)
    log('NBA panel', len(df), df.groupby(['stat_id', 'season']).size().to_dict())
    return df


def _legs_main(sport, market, stat_id, stat_label, animal_kind):
    legs = pd.read_parquet(OUT + 'fs_parlay_legs.parquet')
    s = legs[(legs['sport'] == sport) & (legs['market'] == market) & (legs['alt_dist'] == 0)].copy()
    s['date'] = s['date'].astype(str)
    s = s[~s['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    y = s[s['side'] == 'YES'].copy()
    n = s[s['side'] == 'NO'].copy()
    y = y.rename(columns={'ask': 'ask_over', 'fair': 'fair_yes', 'hit': 'hit_over'})
    n = n[['season', 'date', 'gid', 'player_key', 'line', 'ask', 'fair', 'hit', 'actual']].rename(
        columns={'ask': 'ask_under', 'fair': 'fair_no', 'hit': 'hit_no', 'actual': 'actual_no'})
    df = y.merge(n, on=['season', 'date', 'gid', 'player_key', 'line'], how='left')
    df['sport'] = sport
    df['stat_id'] = stat_id
    df['stat_label'] = stat_label
    df['fair'] = pd.to_numeric(df['fair_yes'], errors='coerce')
    df['y'] = pd.to_numeric(df['hit_over'], errors='coerce')
    df['line'] = pd.to_numeric(df['line'], errors='coerce')
    df['ask_over'] = pd.to_numeric(df['ask_over'], errors='coerce')
    df['ask_under'] = pd.to_numeric(df['ask_under'], errors='coerce')
    df['cnt'] = pd.to_numeric(df['actual'], errors='coerce')
    if animal_kind == 'NFL':
        for c in NFL_FEAT_MEAN + NFL_FEAT_DISP:
            if c in df.columns and c not in ('line', 'fair'):
                df[c] = pd.to_numeric(df[c], errors='coerce')
        df['anchor'] = pd.to_numeric(df['f_ewm5_stat'], errors='coerce')
    else:
        for c in NHL_FEAT_MEAN + NHL_FEAT_DISP:
            if c in df.columns and c not in ('line', 'fair'):
                df[c] = pd.to_numeric(df[c], errors='coerce')
        df['anchor'] = (pd.to_numeric(df['f_toi'], errors='coerce').clip(1, 30)
                        * pd.to_numeric(df['f_rate_prior'], errors='coerce').clip(0.05, 20) / 60.0)
    ok = df['y'].isin([0, 1]) & df['line'].notna() & df['fair'].between(0.001, 0.999) \
        & df['ask_over'].between(0.001, 0.999) & df['ask_under'].between(0.001, 0.999) \
        & df['anchor'].notna() & (df['anchor'] > 0) & df['cnt'].notna()
    df = df[ok].reset_index(drop=True)
    log(f'{stat_id} panel', len(df), df.groupby('season').size().to_dict(),
        'match_no', float(df['ask_under'].notna().mean()))
    return df


def load_nhl_2026_nc():
    nc = pd.read_parquet(OUT + 'fs_nhl_contracts_features.parquet')
    s = nc[nc['season'] == '2026-27'].copy()
    s['date'] = s['date'].astype(str)
    s = s[~s['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    s['_dev'] = (pd.to_numeric(s['market_p'], errors='coerce') - 0.5).abs()
    s = s.sort_values(['books', '_dev'], ascending=[False, True]).drop_duplicates(['gid', 'pid', 'stat'], keep='first')
    s['sport'] = 'NHL'
    s['stat_id'] = 'NHL_' + s['stat'].astype(str)
    s['stat_label'] = s['stat'].astype(str)
    s['fair'] = pd.to_numeric(s['market_p'], errors='coerce')
    s['y'] = pd.to_numeric(s['y'], errors='coerce')
    s['line'] = pd.to_numeric(s['line'], errors='coerce')
    s['ask_over'] = 1.0 / pd.to_numeric(s['over_decimal'], errors='coerce')
    s['ask_under'] = 1.0 / pd.to_numeric(s['under_decimal'], errors='coerce')
    s['cnt'] = pd.to_numeric(s['actual'], errors='coerce')
    # common NHL feature names from nc columns
    s['f_toi'] = pd.to_numeric(s['toi_prior'], errors='coerce')
    s['f_pp_toi'] = pd.to_numeric(s['pp_toi_prior'], errors='coerce')
    s['f_pp_share'] = pd.to_numeric(s['pp_share_prior'], errors='coerce')
    s['f_shifts'] = pd.to_numeric(s['shifts_prior'], errors='coerce')
    s['f_toi_trend'] = pd.to_numeric(s['toi_trend'], errors='coerce')
    s['f_close_ml'] = pd.to_numeric(s['close_p_ml'], errors='coerce')
    s['f_close_tot'] = pd.to_numeric(s['close_tot'], errors='coerce')
    s['f_backup'] = pd.to_numeric(s['backup'], errors='coerce')
    s['f_rest'] = pd.to_numeric(s['rest'], errors='coerce')
    rate = np.where(s['stat'] == 'sog', pd.to_numeric(s['sog_rate60_prior'], errors='coerce'),
                    pd.to_numeric(s['point_rate60_prior'], errors='coerce'))
    rate3 = np.where(s['stat'] == 'sog', pd.to_numeric(s.get('sog_rate60_prior3', np.nan), errors='coerce'),
                     pd.to_numeric(s.get('point_rate60_prior3', np.nan), errors='coerce'))
    s['f_rate_prior'] = rate
    s['f_rate_prior3'] = rate3
    s['anchor'] = s['f_toi'].clip(1, 30) * s['f_rate_prior'].clip(0.05, 20) / 60.0
    for c in NHL_FEAT_MEAN + NHL_FEAT_DISP:
        if c in s.columns and c not in ('line', 'fair'):
            s[c] = pd.to_numeric(s[c], errors='coerce')
    ok = s['y'].isin([0, 1]) & s['line'].notna() & s['fair'].between(0.001, 0.999) \
        & s['ask_over'].between(0.001, 0.999) & s['ask_under'].between(0.001, 0.999) \
        & s['anchor'].notna() & (s['anchor'] > 0) & s['cnt'].notna()
    s = s[ok].reset_index(drop=True)
    log('NHL 2026-27 nc panel', len(s), s.groupby('stat_id').size().to_dict())
    return s


# ---------------- bootstrap metrics ----------------
METRIC_KEYS = ['under_bias', 'brier_market', 'brier_model', 'brier_corr', 'brier_norm',
               'brier_diff_model', 'brier_diff_corr', 'bss_model', 'bss_corr',
               'roi_all', 'roi_pre_all', 'roi_sel']


def add_decision_cols(df, p_model_col='p_corr'):
    d = df.copy()
    y = d['y'].to_numpy(float)
    pm = d['fair'].to_numpy(float)
    pmod = d['p_model'].to_numpy(float)
    pcorr = d[p_model_col].to_numpy(float)
    pnorm = d['p_norm'].to_numpy(float)
    ao = d['ask_over'].to_numpy(float)
    au = d['ask_under'].to_numpy(float)
    d['_y'] = y
    d['_pm'] = pm
    d['_pmod'] = pmod
    d['_pcorr'] = pcorr
    d['_pnorm'] = pnorm
    d['_bm'] = (pm - y) ** 2
    d['_bmod'] = (pmod - y) ** 2
    d['_bcorr'] = (pcorr - y) ** 2
    d['_bnorm'] = (pnorm - y) ** 2
    fav_over = pcorr >= 0.5
    buy_price = np.where(fav_over, ao, au)
    buy_win = np.where(fav_over, y, 1.0 - y)
    pside = np.where(fav_over, pcorr, 1.0 - pcorr)
    fee = fee1(buy_price)
    edge = pside - buy_price
    d['buy_side'] = np.where(fav_over, 'over', 'under')
    d['buy_price'] = buy_price
    d['buy_fee'] = fee
    d['buy_win'] = buy_win
    d['buy_pnl'] = buy_win - buy_price - fee
    d['buy_cost'] = buy_price + fee
    d['buy_pside'] = pside
    d['edge'] = edge
    d['sel'] = edge >= 0.02
    d['_pnl_all'] = d['buy_pnl']
    d['_cost_all'] = d['buy_cost']
    d['_pre_all'] = buy_win - buy_price
    d['_pre_cost'] = buy_price
    d['_n_sel'] = d['sel'].astype(float)
    d['_pnl_sel'] = np.where(d['sel'], d['buy_pnl'], 0.0)
    d['_cost_sel'] = np.where(d['sel'], d['buy_cost'], 0.0)
    return d


def _boot_one_cluster(df, cluster_col, seed, B=B_BOOT):
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    m = len(uniq)
    if m < 2:
        return None
    N = np.bincount(codes, minlength=m).astype(float)
    Sy = np.bincount(codes, weights=df['_y'].values, minlength=m)
    Spm = np.bincount(codes, weights=df['_pm'].values, minlength=m)
    Sbm = np.bincount(codes, weights=df['_bm'].values, minlength=m)
    Sbmod = np.bincount(codes, weights=df['_bmod'].values, minlength=m)
    Sbcorr = np.bincount(codes, weights=df['_bcorr'].values, minlength=m)
    Sbnorm = np.bincount(codes, weights=df['_bnorm'].values, minlength=m)
    Spnl = np.bincount(codes, weights=df['_pnl_all'].values, minlength=m)
    Scost = np.bincount(codes, weights=df['_cost_all'].values, minlength=m)
    Spre = np.bincount(codes, weights=df['_pre_all'].values, minlength=m)
    Spre_c = np.bincount(codes, weights=df['_pre_cost'].values, minlength=m)
    Spnl_s = np.bincount(codes, weights=df['_pnl_sel'].values, minlength=m)
    Scost_s = np.bincount(codes, weights=df['_cost_sel'].values, minlength=m)
    Ssel = np.bincount(codes, weights=df['_n_sel'].values, minlength=m)
    rng = np.random.default_rng(seed)
    p = np.full(m, 1.0 / m)
    w = rng.multinomial(m, p, size=B).astype(float)
    nb = np.clip(w @ N, 1e-12, None)
    w_y = w @ Sy
    w_pm = w @ Spm
    w_bm = np.clip(w @ Sbm, 1e-12, None)
    w_bmod = w @ Sbmod
    w_bcorr = w @ Sbcorr
    w_bnorm = w @ Sbnorm
    w_pnl = w @ Spnl
    w_cost = w @ Scost
    w_pre = w @ Spre
    w_pre_c = w @ Spre_c
    w_pnl_s = w @ Spnl_s
    w_cost_s = w @ Scost_s
    w_sel = w @ Ssel
    draws = {}
    draws['under_bias'] = (w_y - w_pm) / nb
    draws['brier_market'] = w_bm / nb
    draws['brier_model'] = w_bmod / nb
    draws['brier_corr'] = w_bcorr / nb
    draws['brier_norm'] = w_bnorm / nb
    draws['brier_diff_model'] = (w_bmod - w_bm) / nb
    draws['brier_diff_corr'] = (w_bcorr - w_bm) / nb
    draws['bss_model'] = 1.0 - w_bmod / w_bm
    draws['bss_corr'] = 1.0 - w_bcorr / w_bm
    with np.errstate(divide='ignore', invalid='ignore'):
        draws['roi_all'] = np.where(w_cost > 1e-12, w_pnl / np.clip(w_cost, 1e-12, None), np.nan)
        draws['roi_pre_all'] = np.where(w_pre_c > 1e-12, w_pre / np.clip(w_pre_c, 1e-12, None), np.nan)
        draws['roi_sel'] = np.where(w_cost_s > 1e-12, w_pnl_s / np.clip(w_cost_s, 1e-12, None), np.nan)
    return draws


def point_metrics(df):
    y = df['_y'].to_numpy(float)
    pm = df['_pm'].to_numpy(float)
    bm = float(np.mean(df['_bm'].values))
    bmod = float(np.mean(df['_bmod'].values))
    bcorr = float(np.mean(df['_bcorr'].values))
    bnorm = float(np.mean(df['_bnorm'].values))
    out = {
        'n': int(len(df)), 'n_games': int(df['gid'].nunique()), 'n_dates': int(df['date'].nunique()),
        'hit_rate': float(np.mean(y)), 'mean_p_market': float(np.mean(pm)),
        'mean_p_model': float(np.mean(df['_pmod'].values)), 'mean_p_corr': float(np.mean(df['_pcorr'].values)),
        'mean_p_norm': float(np.mean(df['_pnorm'].values)),
        'under_bias': float(np.mean(y - pm)),
        'brier_market': bm, 'brier_model': bmod, 'brier_corr': bcorr, 'brier_norm': bnorm,
        'brier_diff_model': bmod - bm, 'brier_diff_corr': bcorr - bm,
        'bss_model': (1.0 - bmod / bm) if bm > 0 else None,
        'bss_corr': (1.0 - bcorr / bm) if bm > 0 else None,
        'brier_diff_norm': bnorm - bm,
        'n_sel': int(df['sel'].sum()),
        'roi_all': float(df['buy_pnl'].sum() / df['buy_cost'].sum()) if df['buy_cost'].sum() > 0 else None,
        'roi_pre_all': float((df['buy_win'] - df['buy_price']).sum() / df['buy_price'].sum()),
        'roi_sel': (float(df.loc[df['sel'], 'buy_pnl'].sum() / df.loc[df['sel'], 'buy_cost'].sum())
                    if df['sel'].sum() > 0 else None),
        'mean_ask_bought': float(df['buy_price'].mean()),
    }
    return out


def eval_cell(df, label_meta, tests, seed):
    if df is None or len(df) < 5:
        return None
    d = add_decision_cols(df)
    pt = point_metrics(d)
    res = {**label_meta, **pt}
    res['market_minus_hit_over'] = -pt['under_bias']
    for cl, tag in [('gid', 'game'), ('date', 'date')]:
        draws = _boot_one_cluster(d, cl, seed + (17 if cl == 'date' else 31))
        if draws is None:
            for k in METRIC_KEYS:
                res[f'{k}_ci_{tag}'] = [None, None]
                res[f'{k}_p_{tag}'] = None
            continue
        for k in METRIC_KEYS:
            arr = draws[k]
            arr = arr[np.isfinite(arr)]
            if len(arr) == 0:
                res[f'{k}_ci_{tag}'] = [None, None]
                res[f'{k}_p_{tag}'] = None
                continue
            lo, hi = np.percentile(arr, [2.5, 97.5])
            res[f'{k}_ci_{tag}'] = [float(lo), float(hi)]
            if k.startswith('roi'):
                pv = float((np.sum(arr <= 0.0) + 1) / (len(arr) + 1))  # one-sided P(ROI<=0)
            else:
                pv = 2.0 * min(float(np.mean(arr <= 0.0)), float(np.mean(arr >= 0.0)))
                pv = float(np.clip(pv, 1.0 / (len(arr) + 1.0), 1.0))
            res[f'{k}_p_{tag}'] = pv
            tests.append({**label_meta, 'metric': k, 'cluster': tag, 'estimate': res.get(k),
                          'p_value': pv, 'n': pt['n']})
    # under-side edge = -(hit - fair_over), with mirrored CIs
    for tag in ('game', 'date'):
        ci = res.get(f'under_bias_ci_{tag}')
        if ci and ci[0] is not None and ci[1] is not None:
            res[f'market_minus_hit_over_ci_{tag}'] = [float(-ci[1]), float(-ci[0])]
        else:
            res[f'market_minus_hit_over_ci_{tag}'] = [None, None]
        res[f'market_minus_hit_over_p_{tag}'] = res.get(f'under_bias_p_{tag}')
    return res


def contrast_cells(df, mask_hi, mask_lo, label_meta, tests, seed):
    if df is None or mask_hi.sum() < 5 or mask_lo.sum() < 5:
        return None
    d = add_decision_cols(df)
    out = {**label_meta, 'n_high': int(mask_hi.sum()), 'n_low': int(mask_lo.sum())}
    for metric in ['under_bias', 'brier_diff_corr', 'brier_diff_model', 'roi_all']:
        if metric == 'under_bias':
            a = d.loc[mask_hi, '_y'].values - d.loc[mask_hi, '_pm'].values
            b = d.loc[mask_lo, '_y'].values - d.loc[mask_lo, '_pm'].values
            point = float(np.mean(a) - np.mean(b))
        elif metric == 'brier_diff_corr':
            a = d.loc[mask_hi, '_bcorr'].values - d.loc[mask_hi, '_bm'].values
            b = d.loc[mask_lo, '_bcorr'].values - d.loc[mask_lo, '_bm'].values
            point = float(np.mean(a) - np.mean(b))
        elif metric == 'brier_diff_model':
            a = d.loc[mask_hi, '_bmod'].values - d.loc[mask_hi, '_bm'].values
            b = d.loc[mask_lo, '_bmod'].values - d.loc[mask_lo, '_bm'].values
            point = float(np.mean(a) - np.mean(b))
        else:
            point = float(d.loc[mask_hi, 'buy_pnl'].sum() / max(d.loc[mask_hi, 'buy_cost'].sum(), 1e-12)
                          - d.loc[mask_lo, 'buy_pnl'].sum() / max(d.loc[mask_lo, 'buy_cost'].sum(), 1e-12))
        out[metric + '_contrast'] = point
        for cl, tag in [('gid', 'game'), ('date', 'date')]:
            vals_a = d.loc[mask_hi].copy(); vals_a['_val'] = a if metric != 'roi_all' else vals_a['buy_pnl']
            vals_b = d.loc[mask_lo].copy(); vals_b['_val'] = b if metric != 'roi_all' else vals_b['buy_pnl']
            if metric == 'roi_all':
                ra = _boot_ratio_cluster(vals_a, cl, seed + 101)
                rb = _boot_ratio_cluster(vals_b, cl, seed + 202)
                # draw arrays are not paired; use independent draws for conservative CI
                draws = ra - rb
            else:
                ma = _boot_mean_cluster(vals_a, cl, seed + 101)
                mb = _boot_mean_cluster(vals_b, cl, seed + 202)
                draws = ma - mb
            doesnone = None if draws is None else draws[np.isfinite(draws)]
            if doesnone is None or len(doesnone) == 0:
                out[f'{metric}_contrast_ci_{tag}'] = [None, None]
                out[f'{metric}_contrast_p_{tag}'] = None
                continue
            lo, hi = np.percentile(doesnone, [2.5, 97.5])
            if metric == 'roi_all':
                pv = float((np.sum(doesnone <= 0.0) + 1) / (len(doesnone) + 1))
            else:
                pv = 2.0 * min(float(np.mean(doesnone <= 0.0)), float(np.mean(doesnone >= 0.0)))
                pv = float(np.clip(pv, 1.0 / (len(doesnone) + 1.0), 1.0))
            out[f'{metric}_contrast_ci_{tag}'] = [float(lo), float(hi)]
            out[f'{metric}_contrast_p_{tag}'] = pv
            tests.append({**label_meta, 'metric': metric + '_contrast', 'cluster': tag,
                          'estimate': point, 'p_value': pv,
                          'n': int(mask_hi.sum() + mask_lo.sum())})
    return out


def _boot_mean_cluster(d, cl, seed, B=B_BOOT):
    codes, uniq = pd.factorize(d[cl].astype(str), sort=True)
    m = len(uniq)
    if m < 2 or len(d) == 0:
        return None
    N = np.bincount(codes, minlength=m).astype(float)
    S = np.bincount(codes, weights=d['_val'].values, minlength=m)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(m, np.full(m, 1.0 / m), size=B).astype(float)
    den = np.clip(w @ N, 1e-12, None)
    return (w @ S) / den


def _boot_ratio_cluster(d, cl, seed, B=B_BOOT):
    codes, uniq = pd.factorize(d[cl].astype(str), sort=True)
    m = len(uniq)
    if m < 2 or len(d) == 0:
        return None
    Sc = np.bincount(codes, weights=d['buy_cost'].values, minlength=m)
    Sp = np.bincount(codes, weights=d['buy_pnl'].values, minlength=m)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(m, np.full(m, 1.0 / m), size=B).astype(float)
    den = w @ Sc
    return np.where(den > 1e-12, (w @ Sp) / np.clip(den, 1e-12, None), np.nan)


# ---------------- forward Dec 2026 market-anchored shape ----------------
def solve_mu_normal(q, line, alpha):
    """Find mu so that normal approx P(Y > line) = q with sd^2 = mu + alpha*mu^2."""
    q = np.clip(np.asarray(q, float), 1e-4, 1 - 1e-4)
    line = np.asarray(line, float)
    lo = np.full(len(q), 1e-3)
    hi = np.full(len(q), 250.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        sd = np.sqrt(np.maximum(mid + alpha * mid * mid, 1e-10))
        p = 1.0 - norm.cdf((line - mid) / sd)
        go = p < q  # need larger mu
        lo = np.where(go, mid, lo)
        hi = np.where(go, hi, mid)
    return 0.5 * (lo + hi)


def evaluate_forward(hist_panel, fwd_rows, stat_id, display, Kmax, tests, forward_rows_out):
    """Zero-refit market-anchored shape model evaluated on Dec 1-16 2026 Kalshi asks."""
    h = hist_panel[hist_panel['stat_id'] == stat_id].copy()
    if len(h) < 100 or len(fwd_rows) == 0:
        return None
    ya = pd.to_numeric(h['cnt'], errors='coerce').dropna().values.astype(float)
    mu0 = float(np.mean(ya)); var0 = float(np.var(ya, ddof=1)) if len(ya) > 1 else mu0
    alpha = float(np.clip((var0 - mu0) / max(mu0 * mu0, 1e-6), 0.01, 2.0))
    # historical market-anchored pmf shape (for blend fit and cutpoints)
    qh = np.clip(h['fair'].values.astype(float), 1e-4, 1 - 1e-4)
    lh = h['line'].values.astype(float)
    muh = solve_mu_normal(qh, lh, alpha)
    Kh = int(max(Kmax, int(np.ceil(np.nanmax(lh))) + 2))
    pmfh = nb2_pmf_grid(muh, np.full(len(muh), alpha), Kh)
    sth = pmf_line_stats(pmfh, lh)
    hh = h.copy()
    hh['p_pmf'] = sth['p_over']
    hh['p_norm'] = sth['p_norm']
    hh['adj_mass'] = sth['adj_mass']
    hh['p_market'] = qh
    th = fit_logit_blend(hh, ['logit_fair', 'logit_pmf']) if False else None
    # build features explicitly
    hh['logit_fair'] = logit_np(qh)
    hh['logit_pmf'] = logit_np(sth['p_over'])
    theta = fit_logit_blend(hh, ['logit_fair', 'logit_pmf'], ycol='y')
    q33, q67 = np.quantile(sth['adj_mass'], [1.0 / 3.0, 2.0 / 3.0])

    f = fwd_rows.copy()
    side_yes = (f['side'].astype(str).str.upper() == 'YES')
    fair = pd.to_numeric(f['fair'], errors='coerce')
    ask = pd.to_numeric(f['ask'], errors='coerce')
    q_side = fair.fillna(ask).clip(1e-4, 1 - 1e-4)
    q_over = np.where(side_yes, q_side.values, 1.0 - q_side.values)
    line = pd.to_numeric(f['line'], errors='coerce').values.astype(float)
    mu = solve_mu_normal(q_over, line, alpha)
    lf = line
    Kf = int(max(Kmax, int(np.ceil(np.nanmax(lf))) + 2))
    pmf = nb2_pmf_grid(mu, np.full(len(mu), alpha), Kf)
    st = pmf_line_stats(pmf, lf)
    p_pmf_over = st['p_over']
    p_pmf_side = np.where(side_yes, p_pmf_over, 1.0 - p_pmf_over)
    p_corr_over = predict_logit_blend(theta, pd.DataFrame({'logit_fair': logit_np(q_over),
                                                            'logit_pmf': logit_np(p_pmf_over)}),
                                      ['logit_fair', 'logit_pmf'])
    p_corr_side = np.where(side_yes, p_corr_over, 1.0 - p_corr_over)
    hit = pd.to_numeric(f['hit'], errors='coerce').values.astype(float)
    y_over_eq = np.where(side_yes, hit, 1.0 - hit)
    adj = st['adj_mass']
    bucket = np.where(adj < q33, 'low', np.where(adj < q67, 'mid', 'high'))
    price = ask.values.astype(float)
    fee = fee1(price)
    edge = p_corr_side - price
    pnl = hit - price - fee
    cost = price + fee
    out = pd.DataFrame({
        'sport': f['sport'].values, 'stat_id': stat_id, 'date': f['date'].astype(str).values,
        'gid': f['gid'].astype(str).values, 'player_key': f.get('player_key', f['entity']).astype(str).values,
        'market': f['market'].values, 'side': f['side'].values, 'line': line,
        'outcome': hit, 'y_over_eq': y_over_eq, 'p_market_fair': q_side.values,
        'p_market_ask': price, 'p_model_pmf_side': p_pmf_side, 'p_model_corr_side': p_corr_side,
        'p_pmf_over': p_pmf_over, 'p_corr_over': p_corr_over, 'adj_mass': adj,
        'm_floor': st['m_floor'], 'm_ceil': st['m_ceil'],
        'bucket': bucket, 'alpha_mkt': alpha, 'edge': edge, 'fee': fee, 'pnl': pnl, 'cost': cost,
        'sel2': edge >= 0.02, 'sel0': edge >= 0.0,
    })
    forward_rows_out.append(out)

    results = []
    for bkn in ['all', 'low', 'mid', 'high']:
        sub = out if bkn == 'all' else out[out['bucket'] == bkn]
        if len(sub) < 5:
            continue
        # make a temporary evaluation frame with canonical over-equivalent columns
        # Use side-level Brier: market side vs model side; and ROI on side rows.
        tmp = pd.DataFrame({
            'y': sub['outcome'].values, 'fair': sub['p_market_fair'].values,
            'ask_over': sub['p_market_ask'].values, 'ask_under': sub['p_market_ask'].values,
            'p_model': sub['p_model_pmf_side'].values, 'p_norm': sub['p_market_fair'].values,
            'p_corr': sub['p_model_corr_side'].values, 'gid': sub['gid'].values,
            'date': sub['date'].values, 'line': sub['line'].values,
            'side': sub['side'].values, 'adj_mass': sub['adj_mass'].values,
        })
        # For calibration metrics use over-equivalent rows to avoid side mix:
        tmp['y'] = sub['y_over_eq'].values
        tmp['fair'] = np.where(sub['side'].str.upper().values == 'YES',
                               sub['p_market_fair'].values, 1.0 - sub['p_market_fair'].values)
        tmp['p_model'] = sub['p_pmf_over'].values
        tmp['p_norm'] = tmp['fair']
        tmp['p_corr'] = sub['p_corr_over'].values
        tmp['ask_over'] = sub['p_market_ask'].values
        tmp['ask_under'] = sub['p_market_ask'].values
        # ROI directly from side rows (row side bought if edge>=threshold)
        for roi_name, mask in [('roi_sel', sub['sel2'].values), ('roi_all', sub['sel0'].values)]:
            m = mask & np.isfinite(sub['pnl'].values) & (sub['cost'].values > 0)
            if m.sum() > 0:
                tmp[roi_name] = float(np.sum(sub['pnl'].values[m]) / np.sum(sub['cost'].values[m]))
                tmp[roi_name + '_n'] = int(m.sum())
            else:
                tmp[roi_name] = None
                tmp[roi_name + '_n'] = 0
        pt = {
            'n': int(len(sub)), 'n_games': int(sub['gid'].nunique()), 'n_dates': int(sub['date'].nunique()),
            'hit_rate': float(sub['outcome'].mean()),
            'mean_p_market': float(sub['p_market_fair'].mean()),
            'mean_p_model': float(sub['p_model_pmf_side'].mean()),
            'mean_p_corr': float(sub['p_model_corr_side'].mean()),
            'under_bias': float(np.mean(sub['y_over_eq'].values - np.where(
                sub['side'].str.upper().values == 'YES', sub['p_market_fair'].values,
                1.0 - sub['p_market_fair'].values))),
            'brier_market': float(np.mean((tmp['fair'].values - tmp['y'].values) ** 2)),
            'brier_model': float(np.mean((tmp['p_model'].values - tmp['y'].values) ** 2)),
            'brier_corr': float(np.mean((tmp['p_corr'].values - tmp['y'].values) ** 2)),
            'brier_norm': float(np.mean((tmp['p_norm'].values - tmp['y'].values) ** 2)),
            'roi_sel': tmp['roi_sel'].iloc[0] if 'roi_sel' in tmp.columns else None,
            'roi_sel_n': int(tmp['roi_sel_n'].iloc[0]) if 'roi_sel_n' in tmp.columns else 0,
            'roi_all_side': tmp['roi_all'].iloc[0] if 'roi_all' in tmp.columns else None,
            'roi_all_side_n': int(tmp['roi_all_n'].iloc[0]) if 'roi_all_n' in tmp.columns else 0,
        }
        pt['brier_diff_model'] = pt['brier_model'] - pt['brier_market']
        pt['brier_diff_corr'] = pt['brier_corr'] - pt['brier_market']
        pt['bss_corr'] = 1.0 - pt['brier_corr'] / pt['brier_market'] if pt['brier_market'] > 0 else None
        pt['bss_model'] = 1.0 - pt['brier_model'] / pt['brier_market'] if pt['brier_market'] > 0 else None
        rec = {'stat_id': stat_id, 'display': display, 'period': 'dec2026_forward', 'bucket': bkn,
               **pt}
        # bootstrap for bias/brier/roi via helper on tmp side-specific
        seed = SEED + abs(hash((stat_id, bkn, 'fwd'))) % 10000
        for cl, tag in [('gid', 'game'), ('date', 'date')]:
            # bias and brier draws
            codes, uniq = pd.factorize(sub[cl].astype(str), sort=True)
            m = len(uniq)
            if m < 2:
                rec[f'under_bias_ci_{tag}'] = [None, None]; rec[f'under_bias_p_{tag}'] = None
                rec[f'brier_diff_corr_ci_{tag}'] = [None, None]; rec[f'brier_diff_corr_p_{tag}'] = None
                rec[f'roi_sel_ci_{tag}'] = [None, None]; rec[f'roi_sel_p_{tag}'] = None
                continue
            yv = tmp['y'].values; pmv = tmp['fair'].values
            pmodv = tmp['p_model'].values; pcv = tmp['p_corr'].values
            bias_r = yv - pmv
            bd_r = (pcv - yv) ** 2 - (pmv - yv) ** 2
            rng = np.random.default_rng(seed + (13 if cl == 'date' else 29))
            w = rng.multinomial(m, np.full(m, 1.0 / m), size=B_BOOT).astype(float)
            Nsum = np.clip(w @ np.bincount(codes, minlength=m), 1e-12, None)
            bdraw = (w @ np.bincount(codes, weights=bias_r, minlength=m)) / Nsum
            ddraw = (w @ np.bincount(codes, weights=bd_r, minlength=m)) / Nsum
            for nm, arr in [('under_bias', bdraw), ('brier_diff_corr', ddraw)]:
                arr = arr[np.isfinite(arr)]
                lo, hi = np.percentile(arr, [2.5, 97.5])
                pv = 2.0 * min(float(np.mean(arr <= 0.0)), float(np.mean(arr >= 0.0)))
                pv = float(np.clip(pv, 1.0 / (len(arr) + 1.0), 1.0))
                rec[f'{nm}_ci_{tag}'] = [float(lo), float(hi)]
                rec[f'{nm}_p_{tag}'] = pv
                tests.append({'stat_id': stat_id, 'period': 'dec2026_forward', 'bucket': bkn,
                              'metric': nm, 'cluster': tag, 'estimate': rec.get(nm), 'p_value': pv,
                              'n': int(len(sub))})
            # ROI selected bootstrap
            msel = (sub['sel2'].values & np.isfinite(sub['pnl'].values) & (sub['cost'].values > 0))
            if msel.sum() >= 5:
                c2, u2 = pd.factorize(sub.loc[msel, cl].astype(str), sort=True)
                mm = len(u2)
                Sp = np.bincount(c2, weights=sub.loc[msel, 'pnl'].values, minlength=mm)
                Sc = np.bincount(c2, weights=sub.loc[msel, 'cost'].values, minlength=mm)
                rng2 = np.random.default_rng(seed + (41 if cl == 'date' else 53))
                w2 = rng2.multinomial(mm, np.full(mm, 1.0 / mm), size=B_BOOT).astype(float)
                den = w2 @ Sc
                arr = np.where(den > 1e-12, (w2 @ Sp) / np.clip(den, 1e-12, None), np.nan)
                arr = arr[np.isfinite(arr)]
                lo, hi = np.percentile(arr, [2.5, 97.5])
                pv = float((np.sum(arr <= 0.0) + 1) / (len(arr) + 1))
                rec[f'roi_sel_ci_{tag}'] = [float(lo), float(hi)]
                rec[f'roi_sel_p_{tag}'] = pv
                tests.append({'stat_id': stat_id, 'period': 'dec2026_forward', 'bucket': bkn,
                              'metric': 'roi_sel', 'cluster': tag, 'estimate': rec.get('roi_sel'),
                              'p_value': pv, 'n': int(msel.sum())})
            else:
                rec[f'roi_sel_ci_{tag}'] = [None, None]; rec[f'roi_sel_p_{tag}'] = None
        results.append(rec)
    return {'stat_id': stat_id, 'display': display, 'alpha_mkt': alpha, 'blend_theta': theta.tolist(),
            'cutpoints': [float(q33), float(q67)], 'rows': results, 'n_rows': int(len(out))}


# ---------------- main ----------------
def main():
    t0 = time.time()
    primary_stats = ['NBA_ast', 'NBA_reb', 'NBA_tpm', 'NBA_pts', 'NFL_receptions', 'NHL_sog', 'NHL_points']
    display_map = {'NBA_ast': 'NBA AST', 'NBA_reb': 'NBA REB', 'NBA_tpm': 'NBA 3PT', 'NBA_pts': 'NBA PTS (placebo)',
                   'NFL_receptions': 'NFL receptions', 'NHL_sog': 'NHL SOG', 'NHL_points': 'NHL points'}
    low_count_stats = ['NBA_ast', 'NBA_reb', 'NBA_tpm', 'NFL_receptions', 'NHL_sog', 'NHL_points']
    panels = {}
    panels['NBA_ast'] = panels['NBA_reb'] = panels['NBA_tpm'] = panels['NBA_pts'] = load_nba()
    panels['NFL_receptions'] = _legs_main('NFL', 'player_receptions', 'NFL_receptions', 'receptions', 'NFL')
    panels['NHL_sog'] = _legs_main('NHL', 'player_shots_on_goal', 'NHL_sog', 'sog', 'NHL')
    panels['NHL_points'] = _legs_main('NHL', 'player_points', 'NHL_points', 'points', 'NHL')
    nhl_ytd = load_nhl_2026_nc()

    folds = {
        'NBA': [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25'])],
        'NFL': [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25'])],
        'NHL': [('2024-25', ['2023-24']), ('2025-26', ['2023-24', '2024-25']),
                ('2026-27', ['2023-24', '2024-25', '2025-26'])],
    }
    if SMOKE:
        primary_stats = ['NBA_ast']
        folds['NBA'] = [('2024-25', ['2023-24'])]

    all_pred_chunks = []
    cell_rows = []
    tests = []
    fold_info = []
    fit_log = []

    for stat_id in primary_stats:
        sport = stat_id.split('_')[0]
        if stat_id.startswith('NBA_'):
            panel = panels[stat_id]
            stat_col = stat_id.split('_')[1]
            panel = panel[panel['stat_id'] == stat_id]
            feats_m, feats_d = NBA_FEAT_MEAN, NBA_FEAT_DISP
            Kmax = NBA_KMAX[stat_col]
            primary_model = 'hurdle' if stat_id == 'NBA_pts' else 'zinb'
        elif stat_id == 'NFL_receptions':
            panel = panels[stat_id]
            feats_m, feats_d = NFL_FEAT_MEAN, NFL_FEAT_DISP
            Kmax = 20
            primary_model = 'zinb'
        else:
            panel = panels[stat_id]
            feats_m, feats_d = NHL_FEAT_MEAN, NHL_FEAT_DISP
            Kmax = 22 if stat_id == 'NHL_sog' else 14
            primary_model = 'zinb'
        stat_fold_chunks = []
        for fold, tr_seasons in folds[sport]:
            tr = panel[panel['season'].isin(tr_seasons)].copy()
            if fold == '2026-27':
                te = nhl_ytd[nhl_ytd['stat_id'] == stat_id].copy()
                te['fold'] = fold
            else:
                te = panel[panel['season'] == fold].copy()
                te['fold'] = fold
            if len(tr) < 100 or len(te) < 20:
                log(f'skip {stat_id} {fold}: train={len(tr)} test={len(te)}')
                continue
            # zero gid overlap check
            ov = len(set(tr['gid'].astype(str)) & set(te['gid'].astype(str)))
            if ov > 0:
                raise RuntimeError(f'gid overlap {ov} in {stat_id} {fold}')
            tr = tr[~tr['date'].isin(['2026-11-28', '2026-11-29'])].copy()
            te = te[~te['date'].isin(['2026-11-28', '2026-11-29'])].copy()
            if SMOKE:
                tr = tr.head(4000).copy()
                te = te.head(1500).copy()
            log(f'=== {stat_id} fold {fold}: train={len(tr)} test={len(te)} ===')
            dist = fit_dist(tr, te, feats_m, feats_d, 'anchor', 'cnt', Kmax, f'{stat_id} {fold}')
            # train pmf stats
            if primary_model == 'hurdle':
                pmf_tr = dist['pmf_h_tr']
                pmf_te = dist['pmf_h_te']
            else:
                pmf_tr = dist['pmf_z_tr']
                pmf_te = dist['pmf_z_te']
            st_tr = pmf_line_stats(pmf_tr, tr['line'].values.astype(float))
            st_te = pmf_line_stats(pmf_te, te['line'].values.astype(float))
            st_te_z = pmf_line_stats(dist['pmf_z_te'], te['line'].values.astype(float))
            st_te_h = pmf_line_stats(dist['pmf_h_te'], te['line'].values.astype(float))
            q33, q67 = np.quantile(st_tr['adj_mass'], [1.0 / 3.0, 2.0 / 3.0])

            # logistic pmf-minus-market correction fit on train
            tr_corr = pd.DataFrame({
                'y': tr['y'].values.astype(float),
                'logit_fair': logit_np(tr['fair'].values),
                'logit_pmf': logit_np(st_tr['p_over']),
            })
            theta = fit_logit_blend(tr_corr, ['logit_fair', 'logit_pmf'], ycol='y')
            fit_log.append({'stat_id': stat_id, 'fold': fold, 'primary_model': primary_model,
                            'theta_intercept': float(theta[0]), 'theta_logit_fair': float(theta[1]),
                            'theta_logit_pmf': float(theta[2]),
                            'adj_cut_low': float(q33), 'adj_cut_high': float(q67),
                            'alpha_te_mean': float(np.mean(dist['alpha_te'])),
                            'alpha_te_median': float(np.median(dist['alpha_te'])),
                            'mu_te_mean': float(np.mean(dist['mu_te'])),
                            'n_train': int(dist['n_train']), 'n_test': int(dist['n_test'])})

            te = te.reset_index(drop=True)
            te['adj_mass'] = st_te['adj_mass']
            te['m_floor'] = st_te['m_floor']
            te['m_ceil'] = st_te['m_ceil']
            te['pmf_mean'] = st_te['mean']
            te['pmf_sd'] = st_te['sd']
            te['line_minus_mode'] = st_te['line_minus_mode']
            te['line_minus_median'] = st_te['line_minus_median']
            te['p_model'] = st_te['p_over']
            te['p_model_zinb'] = st_te_z['p_over']
            te['p_model_hurdle'] = st_te_h['p_over']
            te['p_norm'] = st_te['p_norm']
            te['p_gap'] = np.clip(te['fair'].values + (st_te['p_over'] - st_te['p_norm']), 1e-4, 1 - 1e-4)
            te_corr = pd.DataFrame({'logit_fair': logit_np(te['fair'].values),
                                    'logit_pmf': logit_np(st_te['p_over'])})
            te['p_corr'] = predict_logit_blend(theta, te_corr, ['logit_fair', 'logit_pmf'])
            te['bucket'] = np.where(st_te['adj_mass'] < q33, 'low',
                                    np.where(st_te['adj_mass'] < q67, 'mid', 'high'))
            te['bucket_bin_high'] = np.where(st_te['adj_mass'] >= np.median(st_tr['adj_mass']), 'high', 'low')
            te['model_primary'] = primary_model
            te['stat_id'] = stat_id
            te['stat'] = display_map[stat_id]
            te['fold'] = fold
            te['strip_actual'] = te['cnt']
            stat_fold_chunks.append(te)
            fold_info.append({'stat_id': stat_id, 'test_season': fold, 'train_seasons': tr_seasons,
                              'n_train': int(len(tr)), 'n_test': int(len(te)),
                              'train_max_date': str(tr['date'].max()), 'test_min_date': str(te['date'].min()),
                              'train_gid_overlap': ov})
            all_pred_chunks.append(te[['y', 'date', 'gid', 'ask_over', 'ask_under', 'fair',
                                       'p_corr', 'p_model', 'p_model_zinb', 'p_model_hurdle', 'p_norm',
                                       'p_gap', 'line', 'cnt', 'stat_id', 'stat', 'fold', 'bucket',
                                       'adj_mass', 'm_floor', 'm_ceil', 'line_minus_mode',
                                       'line_minus_median', 'pmf_mean', 'pmf_sd']].copy())
        if not stat_fold_chunks:
            continue
        stat_all = pd.concat(stat_fold_chunks, ignore_index=True)
        # evaluate fold cells and pooled cells
        for period_name, sub in [('pooled', stat_all)] + [(f, stat_all[stat_all['fold'] == f]) for f in sorted(stat_all['fold'].unique())]:
            if len(sub) < 20:
                continue
            seed_base = SEED + (abs(hash((stat_id, period_name))) % 100000)
            for bkn in ['all', 'low', 'mid', 'high']:
                d = add_decision_cols(sub if bkn == 'all' else sub[sub['bucket'] == bkn])
                meta = {'stat_id': stat_id, 'display': display_map[stat_id], 'period': period_name, 'bucket': bkn}
                res = eval_cell(sub if bkn == 'all' else sub[sub['bucket'] == bkn], meta, tests, seed_base + 7)
                if res is not None:
                    cell_rows.append(res)
            # high-low contrasts
            if (sub['bucket'] == 'high').sum() >= 5 and (sub['bucket'] == 'low').sum() >= 5:
                md = sub['bucket'] == 'high'; ml = sub['bucket'] == 'low'
                meta = {'stat_id': stat_id, 'display': display_map[stat_id], 'period': period_name,
                        'bucket': 'high_minus_low'}
                cr = contrast_cells(sub, md.values, ml.values, meta, tests, seed_base + 13)
                if cr is not None:
                    cell_rows.append(cr)

    # Save primary predictions CSV
    preds_all = pd.concat(all_pred_chunks, ignore_index=True) if all_pred_chunks else pd.DataFrame()
    log('primary preds rows', len(preds_all))

    # pooled low-count aggregate cells (all low-count stats combined, per season and pooled OOS)
    if len(preds_all) and not SMOKE:
        lowc = preds_all[preds_all['stat_id'].isin(low_count_stats)].copy()
        periods_agg = [('pooled', lowc)] + [(f, lowc[lowc['fold'] == f]) for f in sorted(lowc['fold'].astype(str).unique())]
        for pname, sub in periods_agg:
            if len(sub) < 20:
                continue
            seed_agg = SEED + (abs(hash(('LOWCOUNT', pname))) % 100000)
            for bkn in ['all', 'low', 'mid', 'high']:
                ss = sub if bkn == 'all' else sub[sub['bucket'] == bkn]
                meta = {'stat_id': 'LOWCOUNT', 'display': 'Low-count pooled', 'period': pname, 'bucket': bkn}
                res = eval_cell(ss, meta, tests, seed_agg + 7)
                if res is not None:
                    cell_rows.append(res)
            if (sub['bucket'] == 'high').sum() >= 5 and (sub['bucket'] == 'low').sum() >= 5:
                meta = {'stat_id': 'LOWCOUNT', 'display': 'Low-count pooled', 'period': pname,
                        'bucket': 'high_minus_low'}
                cr = contrast_cells(sub, (sub['bucket'] == 'high').values, (sub['bucket'] == 'low').values,
                                    meta, tests, seed_agg + 13)
                if cr is not None:
                    cell_rows.append(cr)
    # canonical column order
    if len(preds_all):
        preds_all['outcome'] = preds_all['y'].astype(int)
        preds_all['p_market'] = preds_all['ask_over']
        preds_all['date'] = preds_all['date'].astype(str)
        preds_out = pd.DataFrame({
            'outcome': preds_all['y'].astype(int), 'date': preds_all['date'].astype(str),
            'gid': preds_all['gid'].astype(str), 'p_market': preds_all['ask_over'].astype(float),
            'p_model': preds_all['p_corr'].astype(float), 'stat_id': preds_all['stat_id'],
            'stat': preds_all['stat'], 'fold': preds_all['fold'], 'bucket': preds_all['bucket'],
            'line': preds_all['line'], 'p_fair': preds_all['fair'].astype(float),
            'p_pmf': preds_all['p_model'].astype(float), 'p_pmf_zinb': preds_all['p_model_zinb'].astype(float),
            'p_pmf_hurdle': preds_all['p_model_hurdle'].astype(float),
            'p_norm': preds_all['p_norm'].astype(float), 'p_gap': preds_all['p_gap'].astype(float),
            'ask_over': preds_all['ask_over'].astype(float), 'ask_under': preds_all['ask_under'].astype(float),
            'adj_mass': preds_all['adj_mass'].astype(float), 'm_floor': preds_all['m_floor'].astype(float),
            'm_ceil': preds_all['m_ceil'].astype(float),
            'line_minus_mode': preds_all['line_minus_mode'].astype(float),
            'line_minus_median': preds_all['line_minus_median'].astype(float),
            'pmf_mean': preds_all['pmf_mean'].astype(float), 'pmf_sd': preds_all['pmf_sd'].astype(float),
            'over': preds_all['y'].astype(int),
        })
        preds_out.to_csv(OUT + 'fbq053_line_placement_count_discreteness_preds.csv', index=False)

    # ---------------- Dec 2026 forward sanity check (zero refit) ----------------
    fwd_results = []
    fwd_rows_out = []
    fwd_pred_chunks = []
    if not SMOKE:
        fwd = pd.read_parquet(OUT + 'fs_parlay_forward_legs.parquet')
        fwd['date'] = fwd['date'].astype(str)
        fwd = fwd[fwd['price_source'] == 'kalshi_ask'].copy()
        fwd = fwd[fwd['date'].between('2026-12-01', '2026-12-16')].copy()
        fwd_map = [('NBA', 'assists', 'NBA_ast', 'NBA AST'), ('NBA', 'rebounds', 'NBA_reb', 'NBA REB'),
                   ('NBA', 'threes', 'NBA_tpm', 'NBA 3PT'), ('NBA', 'points', 'NBA_pts', 'NBA PTS (placebo)'),
                   ('NHL', 'points', 'NHL_points', 'NHL points')]
        hist_for_fwd = {}
        for sp, mk, sid, disp in fwd_map:
            if sid.startswith('NBA_'):
                hist_for_fwd[sid] = panels[sid]
            else:
                hist_for_fwd[sid] = panels[sid]
            fr = fwd[(fwd['sport'] == sp) & (fwd['market'] == mk)].copy()
            fr = fr[fr['ask'].notna() & fr['hit'].notna()]
            fr = fr[fr['ask'].between(0.001, 0.999)]
            fr = fr[~fr['date'].isin(['2026-11-28', '2026-11-29'])]
            if len(fr) == 0:
                continue
            Kmax = 90 if sid == 'NBA_pts' else (25 if sid in ('NBA_ast', 'NBA_reb') else (20 if sid == 'NBA_tpm' else 14))
            res = evaluate_forward(hist_for_fwd[sid], fr, sid, disp, Kmax, tests, fwd_rows_out)
            if res is not None:
                fwd_results.append(res)
        if fwd_rows_out:
            fwd_pred = pd.concat(fwd_rows_out, ignore_index=True)
            fwd_pred['outcome'] = fwd_pred['outcome'].astype(int)
            fwd_pred['p_market'] = fwd_pred['p_market_ask']
            fwd_pred['p_model'] = fwd_pred['p_model_corr_side']
            fwd_pred.to_csv(OUT + 'fbq053_forward_dec2026_preds.csv', index=False)
            fwd_pred_chunks.append(fwd_pred)
        # pooled low-count forward summary
        if fwd_rows_out:
            fp = pd.concat(fwd_rows_out, ignore_index=True)
            fp = fp[fp['stat_id'].isin(['NBA_ast', 'NBA_reb', 'NBA_tpm', 'NHL_points'])].copy()
            for bkn in ['all', 'high', 'low']:
                sub = fp if bkn == 'all' else fp[fp['bucket'] == bkn]
                if len(sub) < 10:
                    continue
                side_yes = sub['side'].str.upper().values == 'YES'
                yv = np.where(side_yes, sub['outcome'].values, 1.0 - sub['outcome'].values)
                pmv = np.where(side_yes, sub['p_market_fair'].values, 1.0 - sub['p_market_fair'].values)
                pmod = sub['p_pmf_over'].values
                pcv = sub['p_corr_over'].values
                bm = float(np.mean((pmv - yv) ** 2)); bmod = float(np.mean((pmod - yv) ** 2)); bcorr = float(np.mean((pcv - yv) ** 2))
                sel = sub['sel2'].values & np.isfinite(sub['pnl'].values) & (sub['cost'].values > 0)
                rec = {
                    'stat_id': 'LOWCOUNT_FWD', 'display': 'Low-count pooled (forward)', 'period': 'dec2026_forward',
                    'bucket': bkn, 'n': int(len(sub)), 'n_games': int(sub['gid'].nunique()),
                    'n_dates': int(sub['date'].nunique()), 'hit_rate': float(sub['outcome'].mean()),
                    'mean_p_market': float(sub['p_market_fair'].mean()),
                    'mean_p_model': float(sub['p_model_pmf_side'].mean()),
                    'mean_p_corr': float(sub['p_model_corr_side'].mean()),
                    'under_bias': float(np.mean(yv - pmv)), 'brier_market': bm, 'brier_model': bmod,
                    'brier_corr': bcorr, 'brier_norm': bm,
                    'brier_diff_model': bmod - bm, 'brier_diff_corr': bcorr - bm,
                    'bss_corr': 1.0 - bcorr / bm if bm > 0 else None,
                    'bss_model': 1.0 - bmod / bm if bm > 0 else None,
                    'roi_sel': float(np.sum(sub['pnl'].values[sel]) / np.sum(sub['cost'].values[sel])) if sel.sum() > 0 else None,
                    'roi_sel_n': int(sel.sum()),
                }
                # bootstrap CIs
                for cl, tag in [('gid', 'game'), ('date', 'date')]:
                    codes, uniq = pd.factorize(sub[cl].astype(str), sort=True)
                    m = len(uniq)
                    if m < 2:
                        continue
                    rng = np.random.default_rng(SEED + abs(hash(('fwdpool', bkn, cl))) % 10000)
                    w = rng.multinomial(m, np.full(m, 1.0 / m), size=B_BOOT).astype(float)
                    N = np.clip(w @ np.bincount(codes, minlength=m), 1e-12, None)
                    bd = (w @ np.bincount(codes, weights=(yv - pmv), minlength=m)) / N
                    dd = (w @ np.bincount(codes, weights=((pcv - yv) ** 2 - (pmv - yv) ** 2), minlength=m)) / N
                    for nm, arr in [('under_bias', bd), ('brier_diff_corr', dd)]:
                        arr = arr[np.isfinite(arr)]
                        lo, hi = np.percentile(arr, [2.5, 97.5])
                        pv = 2.0 * min(float(np.mean(arr <= 0.0)), float(np.mean(arr >= 0.0)))
                        pv = float(np.clip(pv, 1.0 / (len(arr) + 1.0), 1.0))
                        rec[f'{nm}_ci_{tag}'] = [float(lo), float(hi)]
                        rec[f'{nm}_p_{tag}'] = pv
                        tests.append({'stat_id': 'LOWCOUNT_FWD', 'period': 'dec2026_forward', 'bucket': bkn,
                                      'metric': nm, 'cluster': tag, 'estimate': rec.get(nm), 'p_value': pv,
                                      'n': int(len(sub))})
                    if sel.sum() >= 5:
                        c2, u2 = pd.factorize(sub.loc[sel, cl].astype(str), sort=True)
                        mm = len(u2)
                        Sp = np.bincount(c2, weights=sub.loc[sel, 'pnl'].values, minlength=mm)
                        Sc = np.bincount(c2, weights=sub.loc[sel, 'cost'].values, minlength=mm)
                        rng2 = np.random.default_rng(SEED + abs(hash(('fwdpoolroi', bkn, cl))) % 10000)
                        w2 = rng2.multinomial(mm, np.full(mm, 1.0 / mm), size=B_BOOT).astype(float)
                        den = w2 @ Sc
                        arr = np.where(den > 1e-12, (w2 @ Sp) / np.clip(den, 1e-12, None), np.nan)
                        arr = arr[np.isfinite(arr)]
                        lo, hi = np.percentile(arr, [2.5, 97.5])
                        pv = float((np.sum(arr <= 0.0) + 1) / (len(arr) + 1))
                        rec[f'roi_sel_ci_{tag}'] = [float(lo), float(hi)]
                        rec[f'roi_sel_p_{tag}'] = pv
                        tests.append({'stat_id': 'LOWCOUNT_FWD', 'period': 'dec2026_forward', 'bucket': bkn,
                                      'metric': 'roi_sel', 'cluster': tag, 'estimate': rec.get('roi_sel'),
                                      'p_value': pv, 'n': int(sel.sum())})
                fwd_results.append({'stat_id': 'LOWCOUNT_FWD', 'display': 'Low-count pooled (forward)',
                                    'period': 'dec2026_forward', 'bucket': bkn, 'pooled_summary': rec})

    # multiplicity over every bootstrap test run
    for tr in tests:
        tr['p_value'] = None if tr.get('p_value') is None or not math.isfinite(float(tr.get('p_value', np.nan) if tr.get('p_value') is not None else np.nan)) else float(tr['p_value'])
    pvals = [tr.get('p_value') for tr in tests]
    finite_p = [p for p in pvals if p is not None]
    qb = bh_q([p if p is not None else np.nan for p in pvals])
    qh = holm_q([p if p is not None else np.nan for p in pvals])
    for tr, b, h in zip(tests, qb, qh):
        tr['q_bh'] = None if not math.isfinite(float(b)) else float(b)
        tr['q_holm'] = None if not math.isfinite(float(h)) else float(h)

    # attach q-values to cell rows for key tests
    def find_q(stat_id, period, bucket, metric, cluster):
        for tr in tests:
            if (tr.get('stat_id') == stat_id and tr.get('period') == period and tr.get('bucket') == bucket
                    and tr.get('metric') == metric and tr.get('cluster') == cluster):
                return tr.get('q_bh'), tr.get('q_holm')
        return None, None
    for row in cell_rows:
        for m in ['under_bias', 'brier_diff_corr', 'roi_all']:
            if m in row:
                qb_, qh_ = find_q(row.get('stat_id'), row.get('period'), row.get('bucket'), m, 'game')
                row[f'{m}_q_bh'] = qb_
                row[f'{m}_q_holm'] = qh_

    # ---------------- frozen evaluator variants + blind recompute ----------------
    eval_dir = OUT + 'fbq053_eval'
    os.makedirs(eval_dir, exist_ok=True)
    frozen_summary = {}
    blind_result = None
    headline_claim = {}
    if len(preds_all) and not SMOKE:
        sys.path.insert(0, OUT)
        import frozen_evaluator as fe
        # headline: pooled OOS low-count high-adjacency bucket, over side, best book ask
        hl = preds_all[(preds_all['stat_id'].isin(low_count_stats)) & (preds_all['bucket'] == 'high')].copy()
        hl_can = pd.DataFrame({
            'outcome': hl['y'].astype(int), 'date': hl['date'].astype(str), 'gid': hl['gid'].astype(str),
            'p_market': hl['ask_over'].astype(float), 'p_model': hl['p_corr'].astype(float),
            'split': 'test', 'stat_id': hl['stat_id'], 'season': hl['fold'].astype(str),
        })
        hl_path = eval_dir + '/headline_lowcount_high_over.csv'
        hl_can.to_csv(hl_path, index=False)
        try:
            hm = fe.evaluate(hl_can, fe.resolve_columns(hl_can), B=1000)
            headline_claim = {
                'n': hm.get('n'), 'hit_rate': hm.get('hit_rate'), 'brier': hm.get('brier'),
                'brier_model': hm.get('brier_model'), 'brier_market': hm.get('brier_market'),
                'brier_skill_vs_market': hm.get('brier_skill_vs_market'),
                'roi_post_fee': hm.get('roi_post_fee'), 'roi_pre_fee': hm.get('roi_pre_fee'),
            }
        except Exception as e:
            log('headline evaluate error', e)
        variants = []
        variants.append(('headline_lowcount_high_over', hl_path))
        # pooled per-stat high bucket over side
        for sid in primary_stats:
            s = preds_all[(preds_all['stat_id'] == sid) & (preds_all['bucket'] == 'high')].copy()
            if len(s) < 5:
                continue
            can = pd.DataFrame({
                'outcome': s['y'].astype(int), 'date': s['date'].astype(str), 'gid': s['gid'].astype(str),
                'p_market': s['ask_over'].astype(float), 'p_model': s['p_corr'].astype(float), 'split': 'test',
            })
            pth = eval_dir + f'cal_{sid}_pooled_high_over.csv'
            can.to_csv(pth, index=False)
            variants.append((f'cal_{sid}_pooled_high_over', pth))
        # pooled per-stat high bucket traded side (model-favored all rows)
        for sid in primary_stats:
            s = preds_all[(preds_all['stat_id'] == sid) & (preds_all['bucket'] == 'high')].copy()
            if len(s) < 5:
                continue
            d = add_decision_cols(s)
            can = pd.DataFrame({
                'outcome': d['buy_win'].astype(int), 'date': d['date'].astype(str), 'gid': d['gid'].astype(str),
                'p_market': d['buy_price'].astype(float), 'p_model': d['buy_pside'].astype(float), 'split': 'test',
            })
            pth = eval_dir + f'trade_{sid}_pooled_high_favored.csv'
            can.to_csv(pth, index=False)
            variants.append((f'trade_{sid}_pooled_high_favored', pth))
        # headline lowcount high traded + edge>=2pp
        d = add_decision_cols(hl)
        for vname, mask in [('headline_lowcount_high_traded', np.ones(len(d), dtype=bool)),
                            ('headline_lowcount_high_edge2pp', d['sel'].values)]:
            dd = d.loc[mask]
            if len(dd) < 5:
                continue
            can = pd.DataFrame({
                'outcome': dd['buy_win'].astype(int), 'date': dd['date'].astype(str), 'gid': dd['gid'].astype(str),
                'p_market': dd['buy_price'].astype(float), 'p_model': dd['buy_pside'].astype(float),
                'split': 'test',
            })
            pth = eval_dir + f'{vname}.csv'
            can.to_csv(pth, index=False)
            variants.append((vname, pth))
        # forward Dec pooled/stat variants
        if fwd_rows_out:
            fp = pd.concat(fwd_rows_out, ignore_index=True)
            for sid in sorted(fp['stat_id'].unique()):
                s = fp[fp['stat_id'] == sid]
                if len(s) < 5:
                    continue
                can = pd.DataFrame({
                    'outcome': s['outcome'].astype(int), 'date': s['date'].astype(str),
                    'gid': s['gid'].astype(str), 'p_market': s['p_market_ask'].astype(float),
                    'p_model': s['p_model_corr_side'].astype(float), 'split': 'test',
                })
                pth = eval_dir + f'fwd_dec_{sid}_all.csv'
                can.to_csv(pth, index=False)
                variants.append((f'fwd_dec_{sid}_all', pth))
            pl = fp[(fp['stat_id'].isin(['NBA_ast', 'NBA_reb', 'NBA_tpm', 'NHL_points'])) & (fp['bucket'] == 'high')]
            if len(pl) >= 5:
                can = pd.DataFrame({
                    'outcome': pl['outcome'].astype(int), 'date': pl['date'].astype(str),
                    'gid': pl['gid'].astype(str), 'p_market': pl['p_market_ask'].astype(float),
                    'p_model': pl['p_model_corr_side'].astype(float), 'split': 'test',
                })
                pth = eval_dir + 'fwd_dec_lowcount_high.csv'
                can.to_csv(pth, index=False)
                variants.append(('fwd_dec_lowcount_high', pth))
        for vname, pth in variants:
            cmd = [sys.executable, OUT + 'frozen_evaluator.py', 'eval', '--preds', pth,
                   '--study-id', 'FBQ-053', '--variant-id', vname, '--status', 'discard',
                   '--bootstrap', '1000']
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if proc.returncode == 0:
                    j = json.loads(proc.stdout)
                    m = j.get('metrics', {})
                    frozen_summary[vname] = {
                        'n': m.get('n'), 'brier': m.get('brier'), 'brier_model': m.get('brier_model'),
                        'brier_market': m.get('brier_market'),
                        'brier_skill_vs_market': m.get('brier_skill_vs_market'),
                        'roi_post_fee': m.get('roi_post_fee'), 'roi_pre_fee': m.get('roi_pre_fee'),
                        'p_value_roi_post_fee_le0': m.get('p_value_roi_post_fee_le0'),
                        'roi_post_fee_boot95_cluster': m.get('roi_post_fee_boot95_cluster'),
                        'log_row': j.get('log_row'),
                    }
                else:
                    frozen_summary[vname] = {'error': proc.stdout[-500:] + proc.stderr[-500:]}
                    log('frozen eval failed', vname, proc.returncode, proc.stdout[-300:], proc.stderr[-300:])
            except Exception as e:
                frozen_summary[vname] = {'error': str(e)}
                log('frozen eval exception', vname, e)
        # blind recompute on headline slice
        main_json_placeholder = OUT + 'fbq053_line_placement_count_discreteness.json'
        # write intermediate JSON with blind_headline_claim so blind_recompute can read it
        interim = {'blind_headline_claim': headline_claim}
        with open(main_json_placeholder, 'w') as fh:
            json.dump(sanitize(interim), fh, indent=2)
        cmd = [sys.executable, OUT + 'blind_recompute.py', '--preds', hl_path,
               '--claimed', main_json_placeholder, '--claims-path', 'blind_headline_claim', '--json']
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        try:
            blind_result = json.loads(proc.stdout)
        except Exception:
            blind_result = {'raw': proc.stdout[-2000:], 'stderr': proc.stderr[-1000:], 'returncode': proc.returncode}
        blind_result['returncode'] = proc.returncode
        # store relative paths (verifier treats path-like strings as referenced artifacts)
        def _rel(o):
            if isinstance(o, dict):
                return {k: _rel(v) for k, v in o.items()}
            if isinstance(o, list):
                return [_rel(v) for v in o]
            if isinstance(o, str):
                return o.replace(OUT, '')
            return o
        blind_result = _rel(blind_result)
        log('blind_recompute returncode', proc.returncode, 'result', blind_result.get('result'))

    # ---------------- assemble JSON ----------------
    def clean_row(r):
        return sanitize(r)

    # summary of key pooled high-bucket rows
    key_rows = [r for r in cell_rows if r.get('period') == 'pooled' and r.get('bucket') in ('high', 'low', 'all', 'high_minus_low')]
    out_json = {
        'study_id': 'FBQ-053',
        'title': 'Line-placement regime: discreteness of low-count pmfs and prop mispricing',
        'generated_utc': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime()),
        'verdict': None,
        'folds': fold_info,
        'fit_log': fit_log,
        'cells': [clean_row(r) for r in cell_rows],
        'key_pooled_rows': [clean_row(r) for r in key_rows],
        'forward_dec2026': [clean_row(r) for r in fwd_results],
        'multiplicity': {
            'n_tests': len(tests),
            'n_finite_p': len(finite_p),
            'alpha': 0.05,
            'tests': [clean_row(t) for t in tests],
        },
        'frozen_evaluator_variants': sanitize(frozen_summary),
        'blind_headline_claim': sanitize(headline_claim),
        'blind_recompute': sanitize(blind_result),
        'preds_csv': 'fbq053_line_placement_count_discreteness_preds.csv',
        'forward_preds_csv': 'fbq053_forward_dec2026_preds.csv' if fwd_rows_out else None,
    }

    # ---------------- verdict ----------------
    # EDGE requires post-fee ROI > 0 with game/date CI lower >0 on executable prices, n>=50, BH q<=0.05,
    # blind PROMOTE_OK, plus EDGE only on real asks (forward). Otherwise DEPLOYABLE FIX only if a
    # calibration fix (Brier skill) is supported with BH q<=0.05 across low-count pooled OOS; else NO EDGE.
    any_edge = False
    fix_supported = False
    forward_blocks_fix = False
    if len(preds_all) and not SMOKE:
        for r in key_rows:
            if r.get('stat_id') == 'LOWCOUNT' and r.get('bucket') in ('high', 'all'):
                if (r.get('brier_diff_corr') is not None and r.get('brier_diff_corr') < 0
                        and r.get('brier_diff_corr_ci_game') and r['brier_diff_corr_ci_game'][1] is not None
                        and r['brier_diff_corr_ci_game'][1] < 0
                        and r.get('brier_diff_corr_ci_date') and r['brier_diff_corr_ci_date'][1] is not None
                        and r['brier_diff_corr_ci_date'][1] < 0
                        and r.get('brier_diff_corr_q_bh') is not None and r['brier_diff_corr_q_bh'] <= 0.05):
                    fix_supported = True
        for r in fwd_results:
            if 'pooled_summary' in r:
                rr = r['pooled_summary']
                if rr.get('bucket') in ('all', 'high') and rr.get('brier_diff_corr') is not None:
                    ci = rr.get('brier_diff_corr_ci_game') or [None, None]
                    if rr['brier_diff_corr'] > 0 and ci[0] is not None and ci[0] > 0:
                        forward_blocks_fix = True
        if forward_blocks_fix:
            fix_supported = False
        # forward executable EDGE check
        for r in fwd_results:
            if 'pooled_summary' in r:
                rr = r['pooled_summary']
                if (rr.get('roi_sel') is not None and rr.get('roi_sel') > 0
                        and rr.get('roi_sel_ci_game') and rr['roi_sel_ci_game'][0] is not None
                        and rr['roi_sel_ci_game'][0] > 0
                        and rr.get('roi_sel_ci_date') and rr['roi_sel_ci_date'][0] is not None
                        and rr['roi_sel_ci_date'][0] > 0
                        and rr.get('roi_sel_n', 0) >= 50
                        and blind_result and blind_result.get('result') == 'PROMOTE_OK'):
                    any_edge = True
    if any_edge:
        verdict = 'EDGE'
    elif fix_supported:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    out_json['verdict'] = verdict
    out_json['runtime_sec'] = float(time.time() - t0)
    with open(OUT + 'fbq053_line_placement_count_discreteness.json', 'w') as fh:
        json.dump(sanitize(out_json), fh, indent=2)
    log('verdict', verdict, 'runtime', round(time.time() - t0, 1))
    log('DONE', len(cell_rows), 'cells', len(tests), 'tests')


if __name__ == '__main__':
    main()
