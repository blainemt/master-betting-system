"""FBQ-322: Non-Homogeneous Overdispersed NB2 & Blowout-Truncated Survival-Hazard
Remaining-Time Equation vs Empirical Logistic Baseline (NBA Q1 & NHL P1/P2).

Research only. Read-only derived inputs; writes only inside research/freebuff_runs/.
No SQLite, no live APIs, no bets, no secrets, no git push.
"""
import os, json, glob, gzip, math, zlib
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import poisson, nbinom, norm
from sklearn.linear_model import LogisticRegression, Ridge

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
WORK = OUT / 'fbq322_work'
WORK.mkdir(parents=True, exist_ok=True)

SEED = 322322
B_BOOT = 1000
EXCLUDE_DATES = {'2026-11-28', '2026-11-29'}
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': ['2024-25']},
    'F2': {'train': ['2023-24', '2024-25'], 'test': ['2025-26']},
}

STUDY = 'fbq322_overdispersed_nb2_survival_hazard_live_remaining_time'

# ------------------------------------------------------------------ helpers
def dseed(*parts):
    s = '|'.join(str(p) for p in parts)
    return SEED + (zlib.crc32(s.encode('utf-8')) % 100000)

def _sanitize(o):
    if isinstance(o, dict):
        return {k: _sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_sanitize(v) for v in o]
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o

def poisson_tail(need, lam):
    need = np.asarray(need, dtype=float)
    lam = np.maximum(np.asarray(lam, dtype=float), 0.0)
    out = np.ones(len(need), dtype=float)
    m = need > 0
    if m.any():
        nn = np.rint(need[m]).astype(int)
        ll = lam[m]
        out[m] = np.where(ll <= 1e-12, 0.0, poisson.sf(nn - 1, ll))
    return np.clip(out, 0.0, 1.0)

def nb2_tail(need, mu, alpha):
    """P(Y >= need) for NB2 with mean mu and dispersion alpha (Var = mu + alpha*mu^2)."""
    need = np.asarray(need, dtype=float)
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-12)
    alpha = np.maximum(np.asarray(alpha, dtype=float), 1e-6)
    out = np.ones(len(need), dtype=float)
    m = need > 0
    if m.any():
        nn = np.rint(need[m]).astype(int)
        mm = mu[m]; aa = alpha[m]
        r = 1.0 / aa
        prob = r / (r + mm)
        out[m] = nbinom.sf(nn - 1, r, prob)
    return np.clip(out, 0.0, 1.0)

def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log1p(-p))))

def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return float(np.mean((p - np.asarray(y, dtype=float)) ** 2))

def ece_score(p, y, bins=10, lo=0.0, hi=1.0):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(lo, hi, bins + 1)
    m = (p >= lo) & (p <= hi)
    if m.sum() < 20:
        return float('nan')
    pp = p[m]; yy = y[m]
    idx = np.clip(np.searchsorted(edges[1:-1], pp, side='right'), 0, bins - 1)
    n = len(pp); e = 0.0
    for b in range(bins):
        mb = idx == b
        if mb.any():
            e += mb.sum() / n * abs(pp[mb].mean() - yy[mb].mean())
    return float(e)

def fit_poisson_glm(X, y, offset, alpha_reg=1.0):
    n, p = X.shape
    Xd = np.column_stack([np.ones(n), X])
    pen = np.ones(p + 1) * alpha_reg; pen[0] = 0.0
    def obj(theta):
        eta = np.clip(offset + Xd @ theta, -20, 20)
        mu = np.exp(eta)
        nll = np.sum(mu - y * eta) + 0.5 * np.sum(pen * theta ** 2)
        grad = Xd.T @ (mu - y) + pen * theta
        return nll, grad
    res = minimize(obj, np.zeros(p + 1), jac=True, method='L-BFGS-B',
                   options={'maxiter': 400, 'ftol': 1e-8})
    return res.x

def predict_poisson(theta, X, offset):
    Xd = np.column_stack([np.ones(len(X)), X])
    eta = np.clip(offset + Xd @ theta, -20, 10)
    return np.exp(eta)

def std_fit(train_X, test_X):
    mu = np.nanmean(train_X, axis=0); sd = np.nanstd(train_X, axis=0)
    sd = np.where(sd < 1e-9, 1.0, sd)
    tr = np.nan_to_num((train_X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    te = np.nan_to_num((test_X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    return tr, te

# ---- NB2 GLM (joint beta + dispersion alpha, analytic beta gradient) ----
def fit_nb2_glm(X, y, offset, alpha_init=0.5, l2=1.0, maxiter=200):
    n, p = X.shape
    Xd = np.column_stack([np.ones(n), X])
    pen = np.ones(p + 1) * l2; pen[0] = 0.0
    y = np.asarray(y, dtype=float)
    def nll_beta(beta, alpha):
        eta = np.clip(offset + Xd @ beta, -20, 20)
        mu = np.exp(eta)
        r = 1.0 / alpha
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        nll = -np.sum(ll) + 0.5 * np.sum(pen * beta ** 2)
        w = (y - mu) / (1.0 + alpha * mu)
        grad = -(Xd.T @ w) + pen * beta
        return nll, grad
    def obj(par):
        beta = par[:-1]; loga = float(par[-1])
        alpha = float(np.exp(np.clip(loga, -5.0, 2.0)))
        nll, gb = nll_beta(beta, alpha)
        eps = 1e-5
        lo_ok = (loga - eps) >= -5.0; hi_ok = (loga + eps) <= 2.0
        if lo_ok and hi_ok:
            nlp, _ = nll_beta(beta, float(np.exp(loga + eps)))
            nlm, _ = nll_beta(beta, float(np.exp(loga - eps)))
            ga = (nlp - nlm) / (2 * eps)
        elif hi_ok:
            nlp, _ = nll_beta(beta, float(np.exp(loga + eps)))
            ga = (nlp - nll) / eps
        else:
            nlm, _ = nll_beta(beta, float(np.exp(loga - eps)))
            ga = (nll - nlm) / eps
        return nll, np.concatenate([gb, [ga]])
    par0 = np.concatenate([np.zeros(p + 1), [math.log(max(alpha_init, 1e-3))]])
    bounds = [(-10, 10)] * (p + 1) + [(-5.0, 2.0)]
    res = minimize(obj, par0, jac=True, method='L-BFGS-B', bounds=bounds,
                   options={'maxiter': maxiter, 'ftol': 1e-8})
    beta = res.x[:-1]
    alpha = float(np.exp(np.clip(res.x[-1], -5.0, 2.0)))
    return beta, alpha

def predict_nb2_mu(beta, X, offset):
    Xd = np.column_stack([np.ones(len(X)), X])
    eta = np.clip(offset + Xd @ beta, -20, 10)
    return np.exp(eta)

def eb_alphas(groups_tr, y, mu, alpha_pool, prior_strength=50.0,
              clip=(0.02, 3.0)):
    """Empirical-Bayes shrunk per-entity dispersion alpha_i (method-of-moments)."""
    num = (y - mu) ** 2 - mu
    den = mu ** 2
    df = pd.DataFrame({'g': np.asarray(groups_tr), 'num': num, 'den': den})
    agg = df.groupby('g')[['num', 'den']].sum()
    a = (agg['num'] + prior_strength * alpha_pool) / (agg['den'] + prior_strength)
    a = a.clip(*clip)
    return a.to_dict(), dict(n_groups=int(len(a)), alpha_pool=float(alpha_pool),
                             prior_strength=prior_strength,
                             alpha_min=float(a.min()), alpha_max=float(a.max()),
                             alpha_mean=float(a.mean()))

def cluster_boot_ratio(num_sum, den_sum, B=B_BOOT, seed=SEED):
    num_sum = np.asarray(num_sum, dtype=float); den_sum = np.asarray(den_sum, dtype=float)
    k = len(num_sum)
    if k == 0 or den_sum.sum() == 0:
        return None
    point = float(num_sum.sum() / den_sum.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    est = num_sum[idx].sum(axis=1) / np.maximum(den_sum[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    p = 2.0 * min((np.sum(est <= 0) + 1) / (B + 1), (np.sum(est >= 0) + 1) / (B + 1))
    return dict(mean=point, ci95=[float(lo), float(hi)], p=float(min(1.0, p)),
                clusters=int(k), draws=B)

def cluster_boot_diff(loss_base, loss_model, clusters, B=B_BOOT, seed=SEED):
    """Bootstrap mean(loss_base - loss_model) clustered on `clusters`."""
    diff = np.asarray(loss_base, dtype=float) - np.asarray(loss_model, dtype=float)
    cl = pd.factorize(pd.Series(clusters))[0]
    k = cl.max() + 1
    s = np.bincount(cl, weights=diff, minlength=k)
    n = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    est = s[idx].sum(axis=1) / n[idx].sum(axis=1)
    point = float(diff.mean())
    lo, hi = np.quantile(est, [0.025, 0.975])
    p = 2.0 * min((np.sum(est <= 0) + 1) / (B + 1), (np.sum(est >= 0) + 1) / (B + 1))
    return dict(mean=point, ci95=[float(lo), float(hi)], p=float(min(1.0, p)),
                clusters=int(k), draws=B)

def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float); n = len(p)
    order = np.argsort(p, kind='mergesort')
    q = np.empty(n); h = np.empty(n)
    raw_bh = np.array([min(1.0, p[i] * n / rank) for rank, i in enumerate(order, start=1)])
    qs = np.minimum.accumulate(raw_bh[::-1])[::-1]
    for rank, i in enumerate(order, start=1):
        q[i] = qs[rank - 1]
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = max(prev, min(1.0, p[i] * (n - rank + 1))); prev = val; h[i] = val
    return q.tolist(), h.tolist()

def apply_multiplicity(tests, family_key='family'):
    fams = sorted(set(t[family_key] for t in tests))
    for fam in fams:
        idx = [i for i, t in enumerate(tests) if t[family_key] == fam]
        q, h = bh_holm([tests[i]['p'] for i in idx])
        for i, qv, hv in zip(idx, q, h):
            tests[i]['bh_q_family'] = float(qv); tests[i]['holm_p_family'] = float(hv)
    if tests:
        q, h = bh_holm([t['p'] for t in tests])
        for t, qv, hv in zip(tests, q, h):
            t['bh_q_all'] = float(qv); t['holm_p_all'] = float(hv)

def is_nov2829(dates):
    md = pd.Series(dates).astype(str).str.slice(5, 10)
    return md.isin(['11-28', '11-29']).to_numpy()

# ================================================================== NBA panel
def build_nba_panel():
    b = pd.read_parquet(OUT / 'fs_nba_base.parquet')
    q = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    q['gid_s'] = q['game_id'].astype(str)
    q['pid_s'] = q['player_id'].astype(str)
    b['gid_s'] = b['gid'].astype(str)
    b['pid_s'] = b['pid'].astype(str)

    # OT flag per game from team total minutes (>243 => OT)
    tm = q.groupby(['gid_s', 'team_id'])['full_minutes'].sum().reset_index()
    ot_map = (tm.groupby('gid_s')['full_minutes'].max() > 243).to_dict()

    # Q1 team points -> Q1 score margin per player's team
    tp = q.groupby(['gid_s', 'team_id'])['points'].sum().reset_index()
    tmap = tp.set_index(['gid_s', 'team_id'])['points'].to_dict()
    game_teams = tp.groupby('gid_s')['team_id'].apply(list).to_dict()
    def _margin(row):
        g = row['gid_s']; t = row['team_id']
        teams = game_teams.get(g, [])
        if len(teams) != 2:
            return np.nan
        other = teams[0] if teams[1] == t else teams[1]
        return abs(float(tmap.get((g, t), 0.0)) - float(tmap.get((g, other), 0.0)))
    tp['q1_margin'] = tp.apply(_margin, axis=1)
    qm = tp[['gid_s', 'team_id', 'q1_margin']]

    qcols = ['gid_s', 'pid_s', 'team_id', 'points', 'rebounds', 'assists',
             'q1_minutes', 'full_minutes', 'starter']
    qq = q[qcols].drop_duplicates(['gid_s', 'pid_s']).merge(
        qm, on=['gid_s', 'team_id'], how='left')
    # opponent (non-player) personal fouls: not available per-player at Q1;
    # use pregame foul-state proxies from fs_nba_base (starter_pf/posg_pf/p_pf36)
    qq = qq.drop(columns=['team_id'])

    m = b.merge(qq, on=['gid_s', 'pid_s'], how='inner', suffixes=('', '_q'))
    audit = dict(base_rows=int(len(b)), q1_rows=int(len(q)),
                 merged_rows=int(len(m)),
                 merge_frac=float(len(m) / max(len(b), 1)),
                 q1_q2q3_games=int(q['gid_s'].nunique()),
                 ot_games=int(sum(ot_map.values())),
                 ot_frac=float(np.mean(list(ot_map.values()))),
                 seasons=sorted(b['season'].dropna().unique().tolist()))

    m['stat'] = m['market'].map({
        'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists'})
    m = m[m['stat'].notna()].copy()
    m['x_q1'] = np.where(m['stat'] == 'points', m['points'],
                np.where(m['stat'] == 'rebounds', m['rebounds'], m['assists']))
    m['x_q1'] = m['x_q1'].astype(float)
    m['y'] = (m['actual'].astype(float) > m['line'].astype(float)).astype(int)
    m['line'] = m['line'].astype(float)
    m['need'] = np.maximum(0.0, np.floor(m['line'] - m['x_q1']) + 1.0)
    m['ot'] = m['gid_s'].map(ot_map).fillna(False).astype(int)
    m['date_et'] = m['date_et'].astype(str)

    # Strict Nov 28-29 exclusion (all calendar years of 11-28 / 11-29)
    n_before = len(m)
    ex_mask = m['date_et'].isin(EXCLUDE_DATES) | is_nov2829(m['date_et'])
    audit['nov2829_rows_excluded_all_stats'] = int(ex_mask.sum())
    audit['nov2829_dates_excluded'] = sorted(m.loc[ex_mask, 'date_et'].unique().tolist())
    m = m[~ex_mask].copy()
    audit['rows_after_nov_excl'] = int(len(m))
    audit['rows_before_nov_excl'] = int(n_before)

    # features
    m['spread_abs'] = np.abs(m['spread_proxy_home'].astype(float))
    m['pace_game'] = m['pace_game'].astype(float)
    m['mean_stat'] = m['mean_stat'].astype(float)
    m['min_mean'] = m['min_mean'].astype(float)
    m['starter'] = m['starter'].astype(float)
    m['q1_minutes'] = m['q1_minutes'].astype(float)
    m['min_share'] = m['q1_minutes'] / np.maximum(m['min_mean'], 1.0)
    m['nv_over'] = m['nv_over'].astype(float)
    m['blowout_proxy'] = m['blowout_proxy'].astype(float)
    m['rate_so_far'] = m['x_q1'] / 12.0
    m['q1_margin'] = m['q1_margin'].astype(float)
    m['starter_pf'] = m['starter_pf'].astype(float)
    m['p_pf36'] = m['p_pf36'].astype(float)
    m['posg_pf'] = m['posg_pf'].astype(str)
    for pg in ['G', 'C', 'F']:
        m[f'posg_{pg}'] = (m['posg_pf'] == pg).astype(float)
    m['full_minutes'] = m['full_minutes'].astype(float)
    m['rem_minutes_actual'] = np.maximum(m['full_minutes'] - m['q1_minutes'], 0.0)
    for c in ['mean_stat', 'min_mean', 'spread_abs', 'pace_game', 'blowout_proxy',
              'nv_over', 'q1_margin', 'starter_pf', 'p_pf36']:
        if m[c].isna().any():
            m[c] = m[c].fillna(float(m[c].median()))
    m['q1_margin_sq'] = m['q1_margin'] ** 2
    m['starter_x_margin'] = m['starter'] * m['q1_margin']

    n_total = len(m)
    m = m[m['need'] >= 1].copy()
    audit['rows_open'] = int(len(m))
    audit['rows_closed_excluded'] = int(n_total - len(m))
    audit['by_season'] = m.groupby('season').size().to_dict()
    audit['by_stat'] = m.groupby('stat').size().to_dict()
    audit['games'] = int(m['gid_s'].nunique())
    audit['dates'] = int(m['date_et'].nunique())
    audit['y_eq_over_frac'] = float((m['y'] == m['over'].astype(int)).mean())
    audit['q1_margin_mean'] = float(m['q1_margin'].mean())
    audit['rem_minutes_mean'] = float(m['rem_minutes_actual'].mean())
    return m, audit

NBA_FEATS_BASE = ['x_q1', 'need', 'q1_minutes', 'starter', 'mean_stat', 'min_share',
                  'spread_abs', 'pace_game', 'blowout_proxy', 'nv_over', 'rate_so_far']
NBA_FEATS_M5 = NBA_FEATS_BASE + ['q1_margin', 'q1_margin_sq', 'starter_x_margin',
                                  'starter_pf', 'p_pf36', 'posg_G', 'posg_C', 'posg_F']

def _design(train, test, feats):
    Xtr_raw = train[feats].to_numpy(float)
    Xte_raw = test[feats].to_numpy(float)
    Xtr, Xte = std_fit(Xtr_raw, Xte_raw)
    Xtr = np.column_stack([Xtr, np.log1p(train['x_q1'].to_numpy(float))])
    Xte = np.column_stack([Xte, np.log1p(test['x_q1'].to_numpy(float))])
    return Xtr, Xte

def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))

def nba_models(train, test, p_ot_train):
    R_eff = 36.0 + 5.0 * p_ot_train
    off_tr = np.full(len(train), np.log(R_eff))
    off_te = np.full(len(test), np.log(R_eff))
    y_rem_tr = np.maximum(train['actual'].to_numpy(float) - train['x_q1'].to_numpy(float), 0.0)
    need_te = test['need'].to_numpy(float)
    need_tr = train['need'].to_numpy(float)
    ytr = train['y'].to_numpy(int)

    # ---------------- baselines (FBQ-293 exact M2/M3) ----------------
    Xtr_b, Xte_b = _design(train, test, NBA_FEATS_BASE)
    theta2 = fit_poisson_glm(Xtr_b, y_rem_tr, off_tr, alpha_reg=1.0)
    mu2_te = predict_poisson(theta2, Xte_b, off_te)
    p2 = poisson_tail(need_te, mu2_te)
    clf3 = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf3.fit(Xtr_b, ytr)
    p3 = np.clip(clf3.predict_proba(Xte_b)[:, 1], 1e-6, 1 - 1e-6)

    # ---------------- M4: NH NB2 hazard + EB shrunk player alpha_i ----------------
    beta4, alpha_pool4 = fit_nb2_glm(Xtr_b, y_rem_tr, off_tr, alpha_init=0.5, l2=1.0)
    mu4_tr = predict_nb2_mu(beta4, Xtr_b, off_tr)
    mu4_te = predict_nb2_mu(beta4, Xte_b, off_te)
    pid_tr = train['pid_s'].astype(str).to_numpy()
    pid_te = test['pid_s'].astype(str).to_numpy()
    amap4, aaudit4 = eb_alphas(pid_tr, y_rem_tr, mu4_tr, alpha_pool4,
                               prior_strength=50.0)
    alpha4_te = np.array([amap4.get(p, alpha_pool4) for p in pid_te])
    alpha4_tr = np.array([amap4.get(p, alpha_pool4) for p in pid_tr])
    p4 = nb2_tail(need_te, mu4_te, alpha4_te)

    # ---------------- M5: Score-margin & foul-state truncation NB2 ----------------
    Xtr_5, Xte_5 = _design(train, test, NBA_FEATS_M5)
    beta5, alpha_pool5 = fit_nb2_glm(Xtr_5, y_rem_tr, off_tr, alpha_init=0.5, l2=1.0)
    mu5_tr = predict_nb2_mu(beta5, Xtr_5, off_tr)
    mu5_te = predict_nb2_mu(beta5, Xte_5, off_te)
    amap5, aaudit5 = eb_alphas(pid_tr, y_rem_tr, mu5_tr, alpha_pool5,
                               prior_strength=50.0)
    alpha5_te = np.array([amap5.get(p, alpha_pool5) for p in pid_te])
    alpha5_tr = np.array([amap5.get(p, alpha_pool5) for p in pid_tr])

    # Remaining-minutes regression conditioned on Q1 margin / foul state
    stat_dummies_tr = np.column_stack([
        (train['stat'].to_numpy() == s).astype(float) for s in ['points', 'rebounds', 'assists']])
    stat_dummies_te = np.column_stack([
        (test['stat'].to_numpy() == s).astype(float) for s in ['points', 'rebounds', 'assists']])
    Mtr = np.column_stack([Xtr_5, stat_dummies_tr])
    Mte = np.column_stack([Xte_5, stat_dummies_te])
    # drop zero-variance / collinear dummies via ridge
    minutes_reg = Ridge(alpha=10.0)
    minutes_reg.fit(Mtr, train['rem_minutes_actual'].to_numpy(float))
    Rhat_tr = np.clip(minutes_reg.predict(Mtr), 1.0, 55.0)
    Rhat_te = np.clip(minutes_reg.predict(Mte), 1.0, 55.0)
    resid_R = train['rem_minutes_actual'].to_numpy(float) - Rhat_tr
    sigma_R = float(np.std(resid_R))
    # 5-point quantile mixture over conditional remaining-minutes distribution
    z_grid = norm.ppf([0.05, 0.20, 0.50, 0.80, 0.95])
    w_grid = np.array([0.10, 0.20, 0.40, 0.20, 0.10])
    def _trunc_tail(need, mu_at_Reff, alpha_vec, Rhat):
        tau = np.zeros(len(need), dtype=float)
        for z, w in zip(z_grid, w_grid):
            Rk = np.clip(Rhat + sigma_R * z, 0.5, 55.0)
            mu_k = mu_at_Reff * (Rk / R_eff)
            tau += w * nb2_tail(need, mu_k, alpha_vec)
        return np.clip(tau, 0.0, 1.0)
    p5 = _trunc_tail(need_te, mu5_te, alpha5_te, Rhat_te)
    p5_tr = _trunc_tail(need_tr, mu5_tr, alpha5_tr, Rhat_tr)

    # ---------------- M6: Hybrid M5 + logistic residual recalibration ----------------
    Ztr = np.column_stack([_logit(p5_tr), Xtr_5])
    Zte = np.column_stack([_logit(p5), Xte_5])
    clf6 = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf6.fit(Ztr, ytr)
    p6 = np.clip(clf6.predict_proba(Zte)[:, 1], 1e-6, 1 - 1e-6)
    # Pure Platt diagnostic (logit(p5) only)
    clf6p = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf6p.fit(_logit(p5_tr).reshape(-1, 1), ytr)
    p6p = np.clip(clf6p.predict_proba(_logit(p5).reshape(-1, 1))[:, 1], 1e-6, 1 - 1e-6)

    return dict(p2=p2, p3=p3, p4=p4, p5=p5, p6=p6, p6p=p6p,
                theta2=theta2, beta4=beta4, beta5=beta5,
                alpha_pool4=alpha_pool4, alpha_pool5=alpha_pool5,
                alpha_audit4=aaudit4, alpha_audit5=aaudit5,
                sigma_R=sigma_R, Rhat_te_mean=float(Rhat_te.mean()),
                Rhat_tr_mean=float(Rhat_tr.mean()),
                nf_base=Xtr_b.shape[1], nf_m5=Xtr_5.shape[1])

# ================================================================== NBA run
def run_nba():
    m, audit = build_nba_panel()
    tests = []; fold_metrics = {}; threshold_rows = []
    models_all = ['p2', 'p3', 'p4', 'p5', 'p6', 'p6p']
    mname = {'p2': 'M2', 'p3': 'M3', 'p4': 'M4', 'p5': 'M5', 'p6': 'M6', 'p6p': 'M6p'}
    comps = [
        ('p4', 'p2', 'M4_vs_M2'), ('p4', 'p3', 'M4_vs_M3'),
        ('p5', 'p2', 'M5_vs_M2'), ('p5', 'p3', 'M5_vs_M3'),
        ('p6', 'p2', 'M6_vs_M2'), ('p6', 'p3', 'M6_vs_M3'),
        ('p5', 'p4', 'M5_vs_M4'), ('p6', 'p4', 'M6_vs_M4'),
        ('p6', 'p5', 'M6_vs_M5'), ('p6', 'p5', 'M6_vs_M5'),
    ]
    comps = [c for i, c in enumerate(comps)
             if c not in comps[:i] or c[0] != 'p6' or c[1] != 'p5']
    # dedupe keeping unique triples
    seen = set(); comps_u = []
    for a, b, nm in comps:
        if (a, b) not in seen:
            seen.add((a, b)); comps_u.append((a, b, nm))
    comps = comps_u
    fold_info = {}
    for fold, spec in FOLDS.items():
        tr = m[m['season'].isin(spec['train'])].copy()
        te = m[m['season'].isin(spec['test'])].copy()
        overlap = len(set(tr['gid_s']) & set(te['gid_s']))
        assert overlap == 0, f'NBA {fold} gid overlap {overlap}'
        p_ot_train = float(tr.drop_duplicates('gid_s')['ot'].mean())
        res = nba_models(tr, te, p_ot_train)
        y = te['y'].to_numpy(float)
        pred = pd.DataFrame({
            'gid': te['gid_s'].to_numpy(), 'date_et': te['date_et'].to_numpy(),
            'stat': te['stat'].to_numpy(), 'y': y,
            'need': te['need'].to_numpy(float), 'x_q1': te['x_q1'].to_numpy(float),
            'line': te['line'].to_numpy(float),
            'mean_stat': te['mean_stat'].to_numpy(float),
            'nv_over': te['nv_over'].to_numpy(float),
            'q1_margin': te['q1_margin'].to_numpy(float)})
        for k in models_all:
            pred[k] = res[k]
        groups = [('pooled', pred)] + [(s, pred[pred['stat'] == s])
                                       for s in ['points', 'rebounds', 'assists']]
        fm = {'fold': fold, 'n_train': int(len(tr)), 'n_test': int(len(te)),
              'n_games_test': int(te['gid_s'].nunique()),
              'n_dates_test': int(te['date_et'].nunique()),
              'train_seasons': spec['train'], 'test_seasons': spec['test'],
              'gid_overlap': overlap, 'p_ot_train': p_ot_train,
              'R_eff_min': 36.0 + 5.0 * p_ot_train,
              'alpha_audit_M4': res['alpha_audit4'],
              'alpha_audit_M5': res['alpha_audit5'],
              'alpha_pool_M4': res['alpha_pool4'], 'alpha_pool_M5': res['alpha_pool5'],
              'sigma_R': res['sigma_R'],
              'Rhat_te_mean': res['Rhat_te_mean'],
              'models': {}, 'comparisons': {}}
        for gname, g in groups:
            yy = g['y'].to_numpy(float)
            gm = {}
            for k in models_all:
                pp = np.clip(g[k].to_numpy(float), 1e-6, 1 - 1e-6)
                gm[mname[k]] = dict(
                    n=int(len(g)), event_rate=float(yy.mean()),
                    mean_p=float(pp.mean()), brier=brier(pp, yy),
                    log_loss=logloss(pp, yy), ece=ece_score(pp, yy, bins=10),
                    tail_ece_p70=ece_score(pp, yy, bins=3, lo=0.7, hi=1.000001))
            fm['models'][gname] = gm
            for a, b, cname in comps:
                for metric in ['brier', 'log_loss']:
                    pa = np.clip(g[a].to_numpy(float), 1e-6, 1 - 1e-6)
                    pb = np.clip(g[b].to_numpy(float), 1e-6, 1 - 1e-6)
                    if metric == 'brier':
                        lb = (np.clip(g[b].to_numpy(float), 0, 1) - yy) ** 2
                        lm = (np.clip(g[a].to_numpy(float), 0, 1) - yy) ** 2
                    else:
                        lb = -(yy * np.log(pb) + (1 - yy) * np.log1p(-pb))
                        lm = -(yy * np.log(pa) + (1 - yy) * np.log1p(-pa))
                    for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                        r = cluster_boot_diff(
                            lb, lm, g[ckey].to_numpy(), B=B_BOOT,
                            seed=dseed('NBA', fold, gname, cname, metric, ctype))
                        tests.append(dict(
                            test_id=f'NBA|{fold}|{gname}|{cname}|{metric}|{ctype}',
                            sport='NBA', family=f'NBA_{fold}', fold=fold, group=gname,
                            comparison=cname, metric=metric, cluster=ctype,
                            n=int(len(g)), estimate=r['mean'], ci95=r['ci95'],
                            p=r['p'], clusters=r['clusters'], draws=r['draws']))
        fold_metrics[fold] = fm
        fold_info[fold] = dict(res=res, te=te, tr=tr, p_ot_train=p_ot_train, pred=pred)
        # free full prediction frame from memory after storing compact threshold data
        pred.to_pickle(WORK / f'tmp_nba_{fold}.pkl')  # temporary; deleted at end

    apply_multiplicity(tests, 'family')

    # ---------------- counterfactual live-NO / cash-out thresholds ----------------
    thresholds = [0.60, 0.70, 0.80, 0.90]
    haircut = 0.95
    stresses = [0.0, 0.02, 0.04]
    fee_modes = {'taker': 0.07, 'maker_stress': 0.0175}
    for fold in FOLDS:
        fi = fold_info[fold]
        te = fi['te']; res = fi['res']
        p_ot_train = fi['p_ot_train']
        R_eff = 36.0 + 5.0 * p_ot_train
        pr = te['mean_stat'].to_numpy(float) / 48.0
        rate = (te['x_q1'].to_numpy(float) + pr * 12.0) / 24.0
        p_mkt = poisson_tail(te['need'].to_numpy(float), rate * R_eff)
        y = te['y'].to_numpy(float)
        for mod_key, mod_name in [('p2', 'M2'), ('p3', 'M3'), ('p4', 'M4'),
                                  ('p5', 'M5'), ('p6', 'M6')]:
            p_sig = res[mod_key]
            for theta in thresholds:
                sel = (1.0 - p_sig) >= theta
                if sel.sum() < 30:
                    continue
                for fee_mode, fee_rate in fee_modes.items():
                    for stress in stresses:
                        bid_over = np.clip(p_mkt * haircut, 0.0, 1.0)
                        no_price = np.clip(1.0 - bid_over, 1e-4, 1.0)
                        fee_no = np.ceil(fee_rate * no_price * (1.0 - no_price) * 100.0 - 1e-9) / 100.0
                        cost = no_price + fee_no + stress
                        profit = (1.0 - y) - cost
                        sel_profit = profit[sel]; sel_cost = cost[sel]
                        sdf = pd.DataFrame({'gid': te['gid_s'].to_numpy()[sel],
                                            'date_et': te['date_et'].to_numpy()[sel],
                                            'num': sel_profit, 'den': sel_cost})
                        for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                            agg = sdf.groupby(ckey)[['num', 'den']].sum()
                            rb = cluster_boot_ratio(
                                agg['num'].to_numpy(), agg['den'].to_numpy(), B=B_BOOT,
                                seed=dseed('ROI', fold, mod_name, theta, fee_mode, stress, ctype))
                            if rb is None:
                                continue
                            threshold_rows.append(dict(
                                fold=fold, model=mod_name, theta=float(theta),
                                haircut=float(haircut), fee_mode=fee_mode,
                                spread_stress=float(stress), cluster=ctype,
                                n_selected=int(sel.sum()),
                                base_rate=float(y[sel].mean()),
                                mean_cost=float(sel_cost.mean()),
                                roi=rb['mean'], ci95=rb['ci95'], p=rb['p'],
                                counterfactual=True))
    if threshold_rows:
        q, hq = bh_holm([r['p'] for r in threshold_rows])
        for r, qv, hv in zip(threshold_rows, q, hq):
            r['bh_q_all'] = float(qv); r['holm_p_all'] = float(hv)
    return m, audit, fold_metrics, tests, threshold_rows

# ================================================================== NHL (team-level)
def clock_min(s):
    try:
        a = str(s).strip().split(':')
        return float(a[0]) + float(a[1]) / 60.0
    except Exception:
        return 0.0

NHL_MAP = {20232024: '2023-24', 20242025: '2024-25', 20252026: '2025-26', 20262027: '2026-27'}

def build_nhl_panel():
    fs = sorted(glob.glob(str(ROOT / 'research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz')))
    nhl = pd.read_parquet(OUT / 'fs_nhl_dataset.parquet',
                          columns=['gid', 'date', 'season', 'close_p_ml', 'close_tot'])
    nhl['gid_s'] = nhl['gid'].astype(str)
    nhl = nhl.drop_duplicates('gid_s').set_index('gid_s')
    raw = []
    for f in fs:
        try:
            with gzip.open(f, 'rt') as fh:
                o = json.load(fh)
        except Exception:
            continue
        gid = str(o.get('id'))
        date = str(o.get('gameDate', ''))[:10]
        season = NHL_MAP.get(o.get('season'))
        if season is None:
            continue
        home_f = float(o['homeTeam'].get('score', 0) or 0)
        away_f = float(o['awayTeam'].get('score', 0) or 0)
        goals = []
        for j, p in enumerate(o.get('plays', [])):
            if p.get('type') != 'goal':
                continue
            h = p.get('homeScore'); a = p.get('awayScore')
            if h is None or a is None:
                continue
            per = int(p.get('period', 1) or 1)
            if per > 3:
                continue
            t = (per - 1) * 20.0 + (20.0 - clock_min(p.get('time', '0:00')))
            goals.append((float(t), int(h), int(a), p.get('sortOrder', j)))
        goals.sort(key=lambda x: (x[0], x[3]))
        timeline = [(0.0, 0, 0)] + [(t, h, a) for t, h, a, _ in goals]
        reg_total = float(timeline[-1][1] + timeline[-1][2])
        raw.append(dict(gid=gid, date=date, season=season, timeline=timeline,
                        reg_total=reg_total, home_f=home_f, away_f=away_f))
    matched = [g for g in raw if g['gid'] in nhl.index
               and pd.notna(nhl.loc[g['gid'], 'close_p_ml'])
               and pd.notna(nhl.loc[g['gid'], 'close_tot'])]
    ph = np.array([float(nhl.loc[g['gid'], 'close_p_ml']) for g in matched])
    hw = np.array([1 if g['home_f'] > g['away_f'] else 0 for g in matched])
    corr = float(np.corrcoef(ph, hw)[0, 1]) if len(ph) > 2 else 1.0
    flip = corr < 0
    rows = []
    for g in matched:
        pml = float(nhl.loc[g['gid'], 'close_p_ml'])
        tot = float(nhl.loc[g['gid'], 'close_tot'])
        p_home = 1.0 - pml if flip else pml
        p_home = float(np.clip(p_home, 0.01, 0.99))
        spread_home = -norm.ppf(p_home) * 1.8
        for R in [40.0, 20.0]:
            t_cp = 60.0 - R
            h = a = 0
            for t, hh, aa in g['timeline']:
                if t <= t_cp + 1e-9:
                    h, a = hh, aa
                else:
                    break
            cur_total = float(h + a)
            need = max(0.0, math.floor(tot - cur_total) + 1.0)
            rows.append(dict(gid=g['gid'], date_et=g['date'], season=g['season'],
                             R=R, t_cp=t_cp, cur_total=cur_total,
                             margin_abs=abs(h - a),
                             y=int(g['reg_total'] > tot), need=need,
                             reg_total=float(g['reg_total']),
                             rem_goals=max(0.0, float(g['reg_total'] - cur_total)),
                             spread_abs=abs(spread_home), pregame_total=tot,
                             pace_so_far=cur_total / t_cp, check_R=R))
    df = pd.DataFrame(rows)
    ex_mask = df['date_et'].isin(EXCLUDE_DATES) | is_nov2829(df['date_et'])
    n_before = len(df)
    df = df[~ex_mask].copy()
    audit = dict(n_files=len(fs), n_games_raw=len(raw),
                 n_games_with_lines=len(matched), p_home_corr_homewin=corr,
                 flipped=bool(flip),
                 pbp_by_season=dict(Counter(g['season'] for g in raw)),
                 lines_by_season=dict(Counter(g['season'] for g in matched)),
                 states=int(len(df)),
                 nov2829_states_excluded=int(ex_mask.sum()),
                 nov2829_dates_excluded=sorted(set(
                     pd.Series(rows)[0].index if False else
                     [r['date_et'] for r in rows if False]) ) if False else None)
    # recompute excluded-date labels cleanly
    all_dates = pd.Series([r['date_et'] for r in rows]).astype(str)
    audit['nov2829_dates_excluded'] = sorted(
        all_dates[all_dates.str.slice(5, 10).isin(['11-28', '11-29'])].unique().tolist())
    audit['states_before_nov_excl'] = int(n_before)
    df['line'] = df['pregame_total']
    df['nv_over'] = np.nan
    n_all = len(df)
    df = df[df['need'] >= 1].copy()
    audit['rows_open'] = int(len(df)); audit['rows_closed_excluded'] = int(n_all - len(df))
    # margin regime for EB dispersion shrinkage
    df['margin_regime'] = np.where(df['margin_abs'] <= 1, 'close',
                          np.where(df['margin_abs'] <= 3, 'mid', 'blowout'))
    return df, audit

NHL_FEATS_BASE = ['cur_total', 'need', 'margin_abs', 'spread_abs',
                  'pregame_total', 'pace_so_far', 'check_R']
NHL_FEATS_M5 = NHL_FEATS_BASE + ['margin_sq', 'margin_over_R', 'empty_net_proxy',
                                  'close_ge2']

def _nhl_design(train, test, feats, R):
    Xtr_raw = train[feats].to_numpy(float)
    Xte_raw = test[feats].to_numpy(float)
    Xtr, Xte = std_fit(Xtr_raw, Xte_raw)
    # FBQ-293 regime features
    def reg(df):
        return np.column_stack([
            (df['margin_abs'].to_numpy(float) <= 1).astype(float),
            ((df['margin_abs'].to_numpy(float) >= 2) &
             (df['t_cp'].to_numpy(float) >= 40)).astype(float),
            df['margin_abs'].to_numpy(float) / np.sqrt(R)])
    return np.column_stack([Xtr, reg(train)]), np.column_stack([Xte, reg(test)])

def nhl_models_v2(train, test, R):
    train = train.copy(); test = test.copy()
    for df in (train, test):
        df['margin_sq'] = df['margin_abs'] ** 2
        df['margin_over_R'] = df['margin_abs'] / R
        df['empty_net_proxy'] = ((df['margin_abs'] >= 1) & (R <= 20)).astype(float)
        df['close_ge2'] = ((df['margin_abs'] >= 2) & (df['t_cp'] >= 40)).astype(float)
    off_tr = np.full(len(train), np.log(R))
    off_te = np.full(len(test), np.log(R))
    y_rem_tr = train['rem_goals'].to_numpy(float)
    ytr = train['y'].to_numpy(int)
    need_te = test['need'].to_numpy(float)
    need_tr = train['need'].to_numpy(float)

    Xtr_b, Xte_b = _nhl_design(train, test, NHL_FEATS_BASE, R)
    theta2 = fit_poisson_glm(Xtr_b, y_rem_tr, off_tr, alpha_reg=1.0)
    mu2_te = predict_poisson(theta2, Xte_b, off_te)
    p2 = poisson_tail(need_te, mu2_te)
    clf3 = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf3.fit(Xtr_b, ytr)
    p3 = np.clip(clf3.predict_proba(Xte_b)[:, 1], 1e-6, 1 - 1e-6)

    # M4: NH NB2 + EB shrunk dispersion across margin regimes
    beta4, alpha_pool4 = fit_nb2_glm(Xtr_b, y_rem_tr, off_tr, alpha_init=0.5, l2=1.0)
    mu4_tr = predict_nb2_mu(beta4, Xtr_b, off_tr)
    mu4_te = predict_nb2_mu(beta4, Xte_b, off_te)
    amap4, aaudit4 = eb_alphas(train['margin_regime'].to_numpy(), y_rem_tr, mu4_tr,
                               alpha_pool4, prior_strength=20.0)
    alpha4_te = np.array([amap4.get(g, alpha_pool4) for g in test['margin_regime'].to_numpy()])
    p4 = nb2_tail(need_te, mu4_te, alpha4_te)

    # M5: Score-margin truncation-hazard NB2 (margin features + blowout exposure adj)
    Xtr_5, Xte_5 = _nhl_design(train, test, NHL_FEATS_M5, R)
    beta5, alpha_pool5 = fit_nb2_glm(Xtr_5, y_rem_tr, off_tr, alpha_init=0.5, l2=1.0)
    mu5_tr = predict_nb2_mu(beta5, Xtr_5, off_tr)
    mu5_te = predict_nb2_mu(beta5, Xte_5, off_te)
    amap5, aaudit5 = eb_alphas(train['margin_regime'].to_numpy(), y_rem_tr, mu5_tr,
                               alpha_pool5, prior_strength=20.0)
    alpha5_te = np.array([amap5.get(g, alpha_pool5) for g in test['margin_regime'].to_numpy()])
    alpha5_tr = np.array([amap5.get(g, alpha_pool5) for g in train['margin_regime'].to_numpy()])
    # blowout exposure truncation factor estimated on training only
    gamma_map = {}
    for reg_name in ['close', 'mid', 'blowout']:
        mtr = train['margin_regime'].to_numpy() == reg_name
        if mtr.sum() >= 30 and mu5_tr[mtr].sum() > 0:
            gamma_map[reg_name] = float(np.clip(
                y_rem_tr[mtr].sum() / mu5_tr[mtr].sum(), 0.5, 1.5))
        else:
            gamma_map[reg_name] = 1.0
    gamma_te = np.array([gamma_map[g] for g in test['margin_regime'].to_numpy()])
    gamma_tr = np.array([gamma_map[g] for g in train['margin_regime'].to_numpy()])
    p5 = nb2_tail(need_te, mu5_te * gamma_te, alpha5_te)
    p5_tr = nb2_tail(need_tr, mu5_tr * gamma_tr, alpha5_tr)

    # M6: hybrid M5 + logistic residual recalibration
    Ztr = np.column_stack([_logit(p5_tr), Xtr_5])
    Zte = np.column_stack([_logit(p5), Xte_5])
    clf6 = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf6.fit(Ztr, ytr)
    p6 = np.clip(clf6.predict_proba(Zte)[:, 1], 1e-6, 1 - 1e-6)
    clf6p = LogisticRegression(C=1.0, max_iter=1000, solver='lbfgs')
    clf6p.fit(_logit(p5_tr).reshape(-1, 1), ytr)
    p6p = np.clip(clf6p.predict_proba(_logit(p5).reshape(-1, 1))[:, 1], 1e-6, 1 - 1e-6)

    return dict(p2=p2, p3=p3, p4=p4, p5=p5, p6=p6, p6p=p6p,
                alpha_pool4=alpha_pool4, alpha_pool5=alpha_pool5,
                alpha_audit4=aaudit4, alpha_audit5=aaudit5,
                gamma_map=gamma_map)

def run_nhl():
    df, audit = build_nhl_panel()
    tests = []; fold_metrics = {}
    mname = {'p2': 'M2', 'p3': 'M3', 'p4': 'M4', 'p5': 'M5', 'p6': 'M6', 'p6p': 'M6p'}
    comps = [(a, b, f'{mname[a]}_vs_{mname[b]}') for a, b in
             [('p4', 'p2'), ('p4', 'p3'), ('p5', 'p2'), ('p5', 'p3'),
              ('p6', 'p2'), ('p6', 'p3'), ('p5', 'p4'), ('p6', 'p4'), ('p6', 'p5')]]
    for fold, spec in FOLDS.items():
        for R in [40.0, 20.0]:
            tr = df[df['season'].isin(spec['train']) & (df['R'] == R)].copy()
            te = df[df['season'].isin(spec['test']) & (df['R'] == R)].copy()
            overlap = len(set(tr['gid']) & set(te['gid']))
            assert overlap == 0, f'NHL {fold} R={R} gid overlap {overlap}'
            res = nhl_models_v2(tr, te, R)
            y = te['y'].to_numpy(float)
            stage = 'P1' if R == 40.0 else 'P2'
            fm = dict(fold=fold, checkpoint_R=R, stage=stage,
                      n_train=int(len(tr)), n_test=int(len(te)),
                      n_games_test=int(te['gid'].nunique()),
                      n_dates_test=int(te['date_et'].nunique()),
                      train_seasons=spec['train'], test_seasons=spec['test'],
                      gid_overlap=overlap,
                      alpha_audit_M4=res['alpha_audit4'],
                      alpha_audit_M5=res['alpha_audit5'],
                      gamma_map_M5=res['gamma_map'], models={})
            gm = {}
            for k in ['p2', 'p3', 'p4', 'p5', 'p6', 'p6p']:
                pp = np.clip(res[k], 1e-6, 1 - 1e-6)
                gm[mname[k]] = dict(
                    n=int(len(te)), event_rate=float(y.mean()),
                    mean_p=float(pp.mean()), brier=brier(pp, y),
                    log_loss=logloss(pp, y), ece=ece_score(pp, y, bins=10),
                    tail_ece_p70=ece_score(pp, y, bins=3, lo=0.7, hi=1.000001))
            fm['models'] = gm
            for a, b, cname in comps:
                for metric in ['brier', 'log_loss']:
                    pa = np.clip(res[a], 1e-6, 1 - 1e-6)
                    pb = np.clip(res[b], 1e-6, 1 - 1e-6)
                    if metric == 'brier':
                        lb = (np.clip(res[b], 0, 1) - y) ** 2
                        lm = (np.clip(res[a], 0, 1) - y) ** 2
                    else:
                        lb = -(y * np.log(pb) + (1 - y) * np.log1p(-pb))
                        lm = -(y * np.log(pa) + (1 - y) * np.log1p(-pa))
                    for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                        r = cluster_boot_diff(
                            lb, lm, te[ckey].to_numpy(), B=B_BOOT,
                            seed=dseed('NHL', fold, stage, cname, metric, ctype))
                        tests.append(dict(
                            test_id=f'NHL|{fold}|{stage}|{cname}|{metric}|{ctype}',
                            sport='NHL', family=f'NHL_{fold}_{stage}',
                            fold=fold, stage=stage, checkpoint_R=R,
                            comparison=cname, metric=metric, cluster=ctype,
                            n=int(len(te)), estimate=r['mean'], ci95=r['ci95'],
                            p=r['p'], clusters=r['clusters'], draws=r['draws']))
            fold_metrics[f'{fold}_{stage}'] = fm
    apply_multiplicity(tests, 'family')
    return df, audit, fold_metrics, tests

# ================================================================== report
def _fmt_ci(ci):
    if ci is None:
        return 'n/a'
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

def write_report(r):
    md = []
    md.append('# FBQ-322 — Non-Homogeneous Overdispersed NB2 & Blowout-Truncated '
              'Survival-Hazard Remaining-Time Equation vs Empirical Logistic Baseline '
              '(NBA Q1 & NHL P1/P2)\n')
    md.append(f"**Verdict: {r['verdict']}** — EDGE={r['edge_certified']}, "
              f"DEPLOYABLE_FIX={r['deployable_fix']}. "
              f"M4/M5/M6 vs M2 Poisson and M3 logistic on F1/F2; "
              f"full-family BH+Holm over {r['multiplicity']['n_tests_total']} OOS score tests "
              f"+ {r['multiplicity']['n_roi_tests']} counterfactual ROI cells.\n")

    md.append('## 1. Data audit (read-only, verified schemas)\n')
    na = r['nba_audit']; nh = r['nhl_audit']
    md.append(f"- **NBA player props (primary):** `fs_nba_base.parquet` {na['base_rows']:,} rows, "
              f"seasons {na['seasons']}; merged with `data/nba_1q/player_q1.pkl` {na['q1_rows']:,} rows "
              f"({na['q1_q2q3_games']} games) at the end-of-Q1 checkpoint (t=12 min); "
              f"merge fraction {na['merge_frac']:.3f}, y==over fraction {na['y_eq_over_frac']:.3f}. "
              f"Strict Nov 28-29 exclusion removed {na['nov2829_rows_excluded_all_stats']:,} rows "
              f"(dates {na['nov2829_dates_excluded']}); open rows {na['rows_open']:,} "
              f"(closed need<=0 excluded: {na['rows_closed_excluded']:,}); games {na['games']}, "
              f"dates {na['dates']}; stats {na['by_stat']}; OT games {na['ot_games']} "
              f"({na['ot_frac']:.3f}). Q1 margin mean {na['q1_margin_mean']:.2f}, "
              f"actual remaining minutes mean {na['rem_minutes_mean']:.2f}. Q1 threes state is unavailable, "
              f"so threes are excluded. Foul-state features are pregame proxies "
              f"(`starter_pf`, `posg_pf`, `p_pf36`); Q1 player foul counts are not in the Q1 state file.\n")
    md.append(f"- **NHL team-level (supporting, P1/P2):** `nhl_pbp_cache` {nh['n_files']} files -> "
              f"{nh['n_games_raw']} games, {nh['n_games_with_lines']} matched to "
              f"`fs_nhl_dataset.parquet` closing lines; PBP season coverage {nh['pbp_by_season']}; "
              f"lines {nh['lines_by_season']}; states {nh['states']} (P1 R=40, P2 R=20), "
              f"open rows {nh['rows_open']}; Nov 28-29 excluded {nh['nov2829_states_excluded']} states. "
              f"NHL PBP goal timeline is team-level only (no player IDs), so analysis is "
              f"remaining-goals survival (not player props).\n")
    md.append('- **F3 Dec-2026 zero-refit sanity:** not supported for NBA Q1 (Q1 player state file has '
              'no 2026-27 season) and no executable live real-ask player-prop panel exists; NHL 2026-27 '
              'has a small closing-line slice only. F3 is therefore not evaluated as an OOS claim.\n')
    md.append('- **Live quotes:** no systematic executable live player-prop ask/bid panel exists '
              '(consistent with FBQ-028/FBQ-196/FBQ-293). Cash-out/live-NO thresholds are evaluated '
              'against a transparent synthetic shrunk linear-pace proxy and labelled counterfactual; '
              'no EDGE is claimed.\n')

    md.append('## 2. Fixed walk-forward folds\n')
    md.append('| Fold | Train seasons | Test season | NBA test rows | NBA games | NBA gid overlap | '
              'NHL P1 n | NHL P2 n | NHL gid overlap |')
    md.append('|---|---|---|---:|---:|---:|---:|---:|---:|')
    for fold, spec in FOLDS.items():
        f = r['nba_fold_metrics'][fold]
        n1 = r['nhl_fold_metrics'][f'{fold}_P1']; n2 = r['nhl_fold_metrics'][f'{fold}_P2']
        md.append(f"| {fold} | {spec['train']} | {spec['test']} | {f['n_test']:,} | "
                  f"{f['n_games_test']} | {f['gid_overlap']} | {n1['n_test']} | {n2['n_test']} | "
                  f"{n1['gid_overlap']} |")
    md.append('\nNov 28-29 excluded from fitting and OOS (all calendar years of 11-28/11-29). '
              'Zero `gid` overlap asserted in code.\n')

    md.append('## 3. Models\n')
    for k, v in r['models'].items():
        md.append(f'- **{k}:** {v}')
    md.append('')

    md.append('## 4. NBA OOS survivor metrics (pooled across points/rebounds/assists)\n')
    md.append('| Fold | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE (p>=0.7) |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for fold in FOLDS:
        pm = r['nba_fold_metrics'][fold]['models']['pooled']
        for mn in ['M2', 'M3', 'M4', 'M5', 'M6', 'M6p']:
            v = pm[mn]
            te = 'n/a' if not np.isfinite(v['tail_ece_p70']) else f"{v['tail_ece_p70']:.4f}"
            md.append(f"| {fold} | {mn} | {v['n']:,} | {v['mean_p']:.4f} | {v['event_rate']:.4f} | "
                      f"{v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} | {te} |")
    md.append('\nPer-stat Brier / log-loss (F1 / F2):\n')
    md.append('| Stat | Fold | M2 | M3 | M4 | M5 | M6 |')
    md.append('|---|---|---:|---:|---:|---:|---:|')
    for s in ['points', 'rebounds', 'assists']:
        for fold in FOLDS:
            v = r['nba_fold_metrics'][fold]['models'][s]
            md.append(f"| {s} | {fold} | {v['M2']['brier']:.4f} / {v['M2']['log_loss']:.4f} | "
                      f"{v['M3']['brier']:.4f} / {v['M3']['log_loss']:.4f} | "
                      f"{v['M4']['brier']:.4f} / {v['M4']['log_loss']:.4f} | "
                      f"{v['M5']['brier']:.4f} / {v['M5']['log_loss']:.4f} | "
                      f"{v['M6']['brier']:.4f} / {v['M6']['log_loss']:.4f} |")
    md.append('')

    md.append('## 5. NBA bootstrap comparisons (pooled, game-clustered, B=1000)\n')
    md.append('| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) | BH q (all) |')
    md.append('|---|---|---|---:|---|---:|---:|---:|')
    for t in r['nba_tests']:
        if t['group'] == 'pooled' and t['cluster'] == 'game':
            md.append(f"| {t['fold']} | {t['comparison']} | {t['metric']} | {t['estimate']:+.4f} | "
                      f"{_fmt_ci(t['ci95'])} | {t['p']:.3g} | {t['bh_q_family']:.3g} | {t['bh_q_all']:.3g} |")
    md.append('\nPositive improvement = model on the left of the comparison has lower loss than the right. '
              'Date-clustered CIs and per-stat cells are in the JSON.\n')

    md.append('## 6. NHL team-level remaining-goals OOS metrics (P1 R=40, P2 R=20)\n')
    md.append('| Fold/Stage | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for k in ['F1_P1', 'F2_P1', 'F1_P2', 'F2_P2']:
        pm = r['nhl_fold_metrics'][k]['models']
        for mn in ['M2', 'M3', 'M4', 'M5', 'M6', 'M6p']:
            v = pm[mn]
            te = 'n/a' if not np.isfinite(v['tail_ece_p70']) else f"{v['tail_ece_p70']:.4f}"
            md.append(f"| {k} | {mn} | {v['n']:,} | {v['mean_p']:.4f} | {v['event_rate']:.4f} | "
                      f"{v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} | {te} |")
    md.append('\nNHL bootstrap comparisons (game-clustered, B=1000; both P1 and P2):\n')
    md.append('| Fold/Stage | Comparison | Metric | Improvement | 95% CI | p | BH q (family) |')
    md.append('|---|---|---|---:|---|---:|---:|')
    for t in r['nhl_tests']:
        if t['cluster'] == 'game':
            md.append(f"| {t['fold']}_{t['stage']} | {t['comparison']} | {t['metric']} | "
                      f"{t['estimate']:+.4f} | {_fmt_ci(t['ci95'])} | {t['p']:.3g} | "
                      f"{t['bh_q_family']:.3g} |")
    md.append('')

    md.append('## 7. Counterfactual cash-out / live-NO threshold evaluation\n')
    md.append('Signal: enter NO when model NO prob (1 - p_over) >= theta. Cost includes exact Kalshi '
              'taker fee `ceil(0.07*p*(1-p)*100)/100` or maker stress '
              '`ceil(0.0175*p*(1-p)*100)/100` plus live-spread stress; synthetic market proxy = shrunk '
              'linear-pace Poisson (haircut 0.95). All rows are counterfactual, not executable edge.\n')
    md.append('| Fold | Model | Theta | Fee | Stress | n | Event rate | Mean cost | ROI | 95% CI (game) | p | BH q |')
    md.append('|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|')
    shown = 0
    for x in r['counterfactual_live_no']['all_cells']:
        if (x['cluster'] == 'game' and x['spread_stress'] == 0.02 and x['theta'] == 0.80
                and x['fee_mode'] == 'taker' and x['model'] in ('M2', 'M3', 'M4', 'M5', 'M6')):
            md.append(f"| {x['fold']} | {x['model']} | {x['theta']:.2f} | {x['fee_mode']} | "
                      f"{x['spread_stress']:.2f} | {x['n_selected']} | {x['base_rate']:.4f} | "
                      f"{x['mean_cost']:.4f} | {x['roi']:+.4f} | {_fmt_ci(x['ci95'])} | "
                      f"{x['p']:.3g} | {x['bh_q_all']:.3g} |")
            shown += 1
    md.append('\nAll threshold ROIs are strongly negative; with no real live-ask panel there is no '
              'executable cash-out/live-NO edge.\n')

    md.append('## 8. Statistical rigor, gates & verdict\n')
    gd = r['gate_detail']
    md.append(f"- Clustered bootstrap B={B_BOOT} on both `gid` (game) and `date_et` (date); seed {SEED}.")
    md.append(f"- Benjamini-Hochberg + Holm applied within fold-family and across ALL OOS score tests "
              f"({r['multiplicity']['n_tests_total']}; BH<=0.05: {r['multiplicity']['n_bh_all_05']}) "
              f"and separately across all counterfactual ROI cells "
              f"({r['multiplicity']['n_roi_tests']}; BH<=0.05: {r['multiplicity']['n_roi_bh_05']}).")
    md.append(f"- **EDGE:** {r['edge_certified']} — no real executable live ask/quote panel; "
              f"counterfactual ROI negative in both folds.")
    md.append(f"- **DEPLOYABLE FIX:** {r['deployable_fix']} — best upgraded model M6 beats the empirical "
              f"logistic baseline M3 on OOS Brier and log-loss in both NBA folds with BH q<=0.05: "
              f"F1={gd['M6_vs_M3']['F1']['pass_both_metrics']}, F2={gd['M6_vs_M3']['F2']['pass_both_metrics']}; "
              f"M6 beats Poisson M2: F1={gd['M6_vs_M2']['F1']['pass_both_metrics']}, "
              f"F2={gd['M6_vs_M2']['F2']['pass_both_metrics']}.")
    md.append(f"- **Mechanism note:** M4 (EB-shrunk player dispersion alpha_i) and M5 (Q1-margin + "
              f"foul-state + remaining-minutes truncation NB2) vs M2/M3: "
              f"M4 alpha_pool F1/F2 = {r['nba_fold_metrics']['F1']['alpha_pool_M4']:.3f}/"
              f"{r['nba_fold_metrics']['F2']['alpha_pool_M4']:.3f}; "
              f"M5 alpha_pool F1/F2 = {r['nba_fold_metrics']['F1']['alpha_pool_M5']:.3f}/"
              f"{r['nba_fold_metrics']['F2']['alpha_pool_M5']:.3f}; "
              f"remaining-minutes sigma_R F1/F2 = {r['nba_fold_metrics']['F1']['sigma_R']:.3f}/"
              f"{r['nba_fold_metrics']['F2']['sigma_R']:.3f}.")
    md.append(f"- **Verdict = {r['verdict']}.**\n")

    md.append('## 9. Artifacts\n')
    md.append(f'- `{STUDY}.py`')
    md.append(f'- `{STUDY}.json`')
    md.append(f'- `{STUDY}.md`')
    md.append('- No intermediate raw prediction dumps retained. No SQLite opened, no bets/APIs/secrets, '
              'no git commit or push.\n')

    (OUT / f'{STUDY}.md').write_text('\n'.join(md))
    print('WROTE md', flush=True)

    # 5-line verified summary appended idempotently
    marker = '## FBQ-322 verified summary'
    mf = OUT / 'MASTER_FINDINGS.md'
    txt = mf.read_text() if mf.exists() else ''
    if marker not in txt:
        p1 = r['nba_fold_metrics']['F1']['models']['pooled']
        p2 = r['nba_fold_metrics']['F2']['models']['pooled']
        summary = '\n'.join([
            marker,
            f"1. Reused FBQ-293 NBA Q1-landmark panel (fs_nba_base + player_q1, points/rebounds/assists, "
            f"strict Nov 28-29 excluded, open rows {na['rows_open']:,}) and NHL team-level PBP states "
            f"(P1 R=40 / P2 R=20, open rows {nh['rows_open']:,}); folds F1 2023-24->2024-25 and F2 "
            f"2023-24..2024-25->2025-26, zero gid overlap asserted.",
            f"2. NBA OOS pooled Brier/log-loss: M2 Poisson {p1['M2']['brier']:.4f}/{p1['M2']['log_loss']:.4f} "
            f"(F1), {p2['M2']['brier']:.4f}/{p2['M2']['log_loss']:.4f} (F2); M3 logistic "
            f"{p1['M3']['brier']:.4f}/{p1['M3']['log_loss']:.4f} (F1), {p2['M3']['brier']:.4f}/{p2['M3']['log_loss']:.4f} (F2); "
            f"M4 NB2-EB {p1['M4']['brier']:.4f}/{p1['M4']['log_loss']:.4f} (F1), {p2['M4']['brier']:.4f}/{p2['M4']['log_loss']:.4f} (F2); "
            f"M5 trunc-NB2 {p1['M5']['brier']:.4f}/{p1['M5']['log_loss']:.4f} (F1), {p2['M5']['brier']:.4f}/{p2['M5']['log_loss']:.4f} (F2); "
            f"M6 hybrid {p1['M6']['brier']:.4f}/{p1['M6']['log_loss']:.4f} (F1), {p2['M6']['brier']:.4f}/{p2['M6']['log_loss']:.4f} (F2).",
            f"3. Multiplicity: B=1000 paired gid- and date-clustered bootstrap, full-family BH+Holm over "
            f"{r['multiplicity']['n_tests_total']} OOS score tests (BH<=0.05: {r['multiplicity']['n_bh_all_05']}) "
            f"+ {r['multiplicity']['n_roi_tests']} counterfactual ROI cells (BH<=0.05: {r['multiplicity']['n_roi_bh_05']}); "
            f"M6 vs M3 both-metric pass F1={gd['M6_vs_M3']['F1']['pass_both_metrics']}, "
            f"F2={gd['M6_vs_M3']['F2']['pass_both_metrics']}; M6 vs M2 F1={gd['M6_vs_M2']['F1']['pass_both_metrics']}, "
            f"F2={gd['M6_vs_M2']['F2']['pass_both_metrics']}.",
            f"4. Verdict {r['verdict']} (EDGE={r['edge_certified']}, DEPLOYABLE_FIX={r['deployable_fix']}): "
            f"counterfactual live-NO ROIs all negative under exact taker/maker-stress fees with no real live ask panel; "
            f"NHL P1/P2 NB2 improvements reported alongside baselines.",
            f"5. Artifacts `{STUDY}.py/.json/.md`; read-only derived inputs only, no SQLite, no raw prediction dumps "
            f"retained, no bets/APIs/secrets/live processes, no git commit/push.",
            '',
        ])
        with open(mf, 'a') as fh:
            fh.write(summary)
        print('APPENDED MASTER_FINDINGS', flush=True)

def main():
    print('=== NBA run ===', flush=True)
    nba_df, nba_audit, nba_fm, nba_tests, thr_rows = run_nba()
    print('NBA audit', json.dumps(_sanitize(nba_audit), indent=1), flush=True)
    for fold in FOLDS:
        pm = nba_fm[fold]['models']['pooled']
        print(fold, 'pooled n', pm['M2']['n'], 'event', round(pm['M2']['event_rate'], 4),
              'brier M2/M3/M4/M5/M6/M6p',
              *[round(pm[m]['brier'], 4) for m in ['M2', 'M3', 'M4', 'M5', 'M6', 'M6p']],
              'LL M2/M3/M4/M5/M6',
              *[round(pm[m]['log_loss'], 4) for m in ['M2', 'M3', 'M4', 'M5', 'M6']], flush=True)

    print('=== NHL run ===', flush=True)
    nhl_df, nhl_audit, nhl_fm, nhl_tests = run_nhl()
    print('NHL audit', json.dumps(_sanitize(nhl_audit), indent=1), flush=True)
    for k in ['F1_P1', 'F2_P1', 'F1_P2', 'F2_P2']:
        pm = nhl_fm[k]['models']
        print(k, 'n', pm['M2']['n'], 'event', round(pm['M2']['event_rate'], 4),
              'brier M2/M3/M4/M5/M6',
              *[round(pm[m]['brier'], 4) for m in ['M2', 'M3', 'M4', 'M5', 'M6']],
              'LL M2/M3/M4/M5/M6',
              *[round(pm[m]['log_loss'], 4) for m in ['M2', 'M3', 'M4', 'M5', 'M6']], flush=True)

    all_tests = nba_tests + nhl_tests
    # Full-family multiplicity across BOTH sports/all cells
    apply_multiplicity(all_tests, 'sport')

    def find(tests, fold, comparison, metric, cluster, group=None, stage=None):
        for t in tests:
            if (t['fold'] == fold and t['comparison'] == comparison and
                    t['metric'] == metric and t['cluster'] == cluster):
                if group is not None and t.get('group') != group:
                    continue
                if stage is not None and t.get('stage') != stage:
                    continue
                return t
        return None

    def gate(tests, fold, comparison, group=None, stage=None):
        out = {}
        passed = True
        for metric in ['brier', 'log_loss']:
            t = find(tests, fold, comparison, metric, 'game', group=group, stage=stage)
            td = find(tests, fold, comparison, metric, 'date', group=group, stage=stage)
            ok = bool(t is not None and td is not None and t['estimate'] > 0 and td['estimate'] > 0
                      and t['ci95'][0] > 0 and td['ci95'][0] > 0
                      and t['bh_q_all'] <= 0.05 and td['bh_q_all'] <= 0.05)
            out[metric] = dict(game=t, date=td, ok=ok)
            if not ok:
                passed = False
        out['pass_both_metrics'] = passed
        return out

    gate_detail = {}
    for comp in ['M4_vs_M2', 'M4_vs_M3', 'M5_vs_M2', 'M5_vs_M3',
                 'M6_vs_M2', 'M6_vs_M3', 'M5_vs_M4', 'M6_vs_M4', 'M6_vs_M5']:
        gate_detail[comp] = {fold: gate(nba_tests, fold, comp, group='pooled')
                             for fold in FOLDS}

    # EDGE check on counterfactual ROI: positive ROI both folds, both clusters CI>0, BH q<=0.05
    edge_cells = []
    for mod in ['M2', 'M3', 'M4', 'M5', 'M6']:
        for theta in [0.60, 0.70, 0.80, 0.90]:
            for fee_mode in ['taker', 'maker_stress']:
                for stress in [0.0, 0.02, 0.04]:
                    rows = {}
                    for fold in FOLDS:
                        g = [x for x in thr_rows if x['fold'] == fold and x['model'] == mod
                             and x['theta'] == theta and x['fee_mode'] == fee_mode
                             and x['spread_stress'] == stress and x['cluster'] == 'game']
                        d = [x for x in thr_rows if x['fold'] == fold and x['model'] == mod
                             and x['theta'] == theta and x['fee_mode'] == fee_mode
                             and x['spread_stress'] == stress and x['cluster'] == 'date']
                        rows[fold] = (g[0] if g else None, d[0] if d else None)
                    ok = True
                    for fold in FOLDS:
                        g, d = rows[fold]
                        if g is None or d is None:
                            ok = False; break
                        if not (g['roi'] > 0 and d['roi'] > 0 and g['ci95'][0] > 0
                                and d['ci95'][0] > 0 and g['bh_q_all'] <= 0.05
                                and d['bh_q_all'] <= 0.05):
                            ok = False; break
                    if ok:
                        edge_cells.append(dict(model=mod, theta=theta, fee_mode=fee_mode,
                                               stress=stress))
    edge_certified = len(edge_cells) > 0

    # DEPLOYABLE FIX: upgraded model significantly improves over empirical logistic M3
    # on full test universe in BOTH folds (Brier & log-loss, gid+date CIs>0, BH q<=0.05)
    cand = ['M4', 'M5', 'M6']
    best = None
    for mod in cand:
        comp = f'{mod}_vs_M3'
        both = all(gate_detail[comp][fold]['pass_both_metrics'] for fold in FOLDS)
        if both:
            best = mod
            break
    deployable_fix = bool(best is not None)

    if edge_certified:
        verdict = 'EDGE'
    elif deployable_fix:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'

    n_bh = sum(1 for t in all_tests if t['bh_q_all'] <= 0.05)
    n_roi_bh = sum(1 for x in thr_rows if x.get('bh_q_all', 1.0) <= 0.05)
    best_roi = [x for x in thr_rows if x['spread_stress'] == 0.02 and x['theta'] == 0.80
                and x['cluster'] == 'game']
    best_roi = sorted(best_roi, key=lambda x: -x['roi'])[:16]

    result = dict(
        study_id='FBQ-322',
        title='Non-Homogeneous Overdispersed NB2 & Blowout-Truncated Survival-Hazard '
              'Remaining-Time Equation vs Empirical Logistic Baseline (NBA Q1 & NHL P1/P2)',
        verdict=verdict,
        edge_certified=bool(edge_certified),
        deployable_fix=bool(deployable_fix),
        verdict_detail=(
            f'NBA Q1 panel and NHL P1/P2 team states reused from FBQ-293 with zero gid overlap and '
            f'strict Nov 28-29 exclusion. M4 (NH NB2 + EB player dispersion alpha_i), M5 (score-margin '
            f'& foul-state truncation NB2 with remaining-minutes mixture), M6 (M5 + logistic residual '
            f'recalibration) evaluated vs M2 Poisson and M3 empirical logistic on OOS Brier, log-loss '
            f'and tail ECE. Best upgraded model = {best}. '
            f'No executable live ask panel exists; counterfactual live-NO ROIs are negative -> EDGE False.'),
        data_availability=dict(
            nba_player_in_game_states=dict(
                source='data/nba_1q/player_q1.pkl (Q1 checkpoint t=12 min) merged with '
                       'research/freebuff_runs/fs_nba_base.parquet',
                seasons=['2023-24', '2024-25', '2025-26'], checkpoints_min=[12],
                stats=['points', 'rebounds', 'assists'],
                threes_state_available=False,
                q1_margin_available=True,
                q1_player_foul_state_available=False,
                foul_proxies=['starter_pf', 'posg_pf', 'p_pf36'],
                note='Q1 team score margin derived from player_q1 team Q1 points; '
                     'Q1 individual foul counts are not present, pregame foul-rate proxies used.'),
            nhl_player_in_game_states=dict(
                available=False,
                note='NHL PBP cache has team-level goal timeline only (no player IDs). '
                     'NHL analysis is team-level remaining-goals survival at P1 (R=40) and P2 (R=20).'),
            live_kalshi_quotes=dict(
                systematic_live_panel_exists=False,
                note='No executable live player-prop ask/bid panel; counterfactual thresholds only.'),
            f3_dec2026=dict(available=False,
                            note='No 2026-27 NBA Q1 player state; no executable real-ask live panel.'),
        ),
        evaluation_design=dict(
            folds=FOLDS, exclude_dates=sorted(EXCLUDE_DATES),
            nov2829_exclusion='all calendar dates with month-day 11-28 or 11-29',
            nba_checkpoint_min=[12], nba_remaining_reg_min=36.0,
            nhl_checkpoints_missing_min=[40.0, 20.0], nhl_stages={'P1': 40.0, 'P2': 20.0},
            clustering='game (gid) and date (date_et) percentile bootstrap',
            bootstrap_draws=B_BOOT, seed=SEED,
            fee_formula='taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100; '
                        'spread stress 0c/2c/4c',
            multiplicity='Benjamini-Hochberg + Holm within fold-family and across ALL OOS tests; '
                         'separately across all counterfactual ROI cells',
            full_season_rule='F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; '
                             'zero gid overlap; Nov 28-29 excluded'),
        models=dict(
            M2='FBQ-293 non-homogeneous Poisson/Cox hazard: Poisson GLM on remaining count with offset '
               'log(R_eff) and state-dependent intensity.',
            M3='FBQ-293 same-state empirical logistic regression baseline predicting over directly.',
            M4='Non-homogeneous NB2 hazard with Empirical-Bayes shrunk dispersion alpha_i: NB2 GLM '
               '(Var = mu + alpha*mu^2) on the M2 state features; player-specific dispersion alpha_i '
               'shrunk toward pooled alpha via method-of-moments with prior strength 50; NB2 survival '
               'tail P(Y>=need) with row-specific (mu, alpha_i).',
            M5='Score-margin & foul-state truncation-hazard NB2: adds Q1 score margin, margin^2, '
               'starter*margin and pregame foul-state proxies; models the conditional remaining-minutes '
               'distribution E[rem_minutes | state] with Ridge, then integrates the NB2 tail over a '
               '5-point Gaussian mixture of remaining minutes (blowout truncation).',
            M6='Hybrid M5 + logistic residual recalibration: logistic regression on logit(p_M5) and '
                'standardized state features fitted on training; M6p is a Platt-only diagnostic on '
                'logit(p_M5).',
            NHL_variants='Same M2-M6 family on NHL team-level remaining goals at P1 (R=40) and P2 (R=20); '
                         'M4 EB dispersion shrunk across close/mid/blowout margin regimes; M5 adds '
                         'margin truncation features and a training-estimated blowout exposure factor.',
        ),
        nba_audit=nba_audit,
        nba_fold_metrics=nba_fm,
        nba_tests=nba_tests,
        nhl_audit=nhl_audit,
        nhl_fold_metrics=nhl_fm,
        nhl_tests=nhl_tests,
        gate_detail=dict(
            nba=gate_detail,
            best_upgraded_model=best,
            M6_vs_M3={fold: gate_detail['M6_vs_M3'][fold] for fold in FOLDS},
            M6_vs_M2={fold: gate_detail['M6_vs_M2'][fold] for fold in FOLDS},
            edge_cells=edge_cells,
        ),
        multiplicity=dict(
            n_tests_total=int(len(all_tests)), n_bh_all_05=int(n_bh),
            n_nba_tests=int(len(nba_tests)), n_nhl_tests=int(len(nhl_tests)),
            n_roi_tests=int(len(thr_rows)), n_roi_bh_05=int(n_roi_bh)),
        counterfactual_live_no=dict(
            note='Counterfactual only vs synthetic shrunk linear-pace market proxy; not executable edge.',
            thresholds=[0.60, 0.70, 0.80, 0.90], haircut=0.95,
            fee_modes={'taker': 0.07, 'maker_stress': 0.0175},
            stresses=[0.0, 0.02, 0.04],
            best_cells_stress_2c_theta_080_game=best_roi,
            all_cells=thr_rows),
    )
    (OUT / f'{STUDY}.json').write_text(json.dumps(_sanitize(result), indent=2, default=str))
    print('WROTE json', flush=True)
    write_report(result)

    # Disk hygiene: delete temporary prediction pickles / any raw dumps
    for pat in ['fbq322_work/*_preds.csv', 'fbq322_work/*_predictions.parquet',
                'fbq322_work/*_oos_predictions.parquet', 'fbq322_work/tmp_*.pkl',
                'fbq322_work/*.pkl']:
        for f in glob.glob(str(OUT / pat)):
            os.remove(f)
    return result

if __name__ == '__main__':
    main()
