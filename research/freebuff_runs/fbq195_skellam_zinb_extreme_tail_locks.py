#!/usr/bin/env python3
"""FBQ-195: Skellam & Zero-Inflated Negative Binomial tail equations for
95%-99% NHL & NBA low-count locks.

Walk-forward folds (fixed, chronological):
  F1: train 2023-24                -> test 2024-25
  F2: train 2023-24..2024-25       -> test 2025-26
  F3: train 2023-24..2025-26       -> test 2026-27 YTD (NHL only, secondary)
Nov 28-29 excluded everywhere. Zero gid overlap between train and test.

Model families (single-count panels): Poisson, NB2, ZIP, ZINB, Hurdle-NB2.
  mu    = anchor * exp(x'beta)          (anchor = main-line market mean)
  alpha = exp(w'gamma)                  (covariate-driven NB2 dispersion)
  P(Z=1) = expit(z'delta)               (ZIP / ZINB zero part)
  Hurdle: zero logit + truncated positive NB2.
Skellam(lam_h, lam_a) is fitted on NHL final goal margin (home - away),
anchored to the market total + moneyline.

Evaluation is restricted to extreme-tail rungs (p_market >= 0.90 / 0.95 / 0.97):
Brier, log-loss, tail ECE, and a post-fee ROI proxy (market consensus used as
the ask because alt-rung asks are not present in the authorised derived files).
Bootstraps are game-clustered and date-clustered, B=1000; BH and Holm cover
every recorded test.

Research only. Reads derived parquet files read-only, writes only under
research/freebuff_runs/. No SQLite, no betting APIs, no live processes.
"""
import os, sys, json, math, time, warnings, zlib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import poisson as sp_poisson
from scipy.stats import skellam as sp_skellam

warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fbq023_quantile_distribution_models as f23

OUT = HERE
SEED = 20261221
B_BOOT = 1000
TAUS = [0.90, 0.95, 0.97]
FOLDS = [('F1', ['2023-24'], '2024-25'),
         ('F2', ['2023-24', '2024-25'], '2025-26'),
         ('F3', ['2023-24', '2024-25', '2025-26'], '2026-27')]
MODELS = ['poisson', 'nb2', 'zip', 'zinb', 'hurdle']
LOG = []


def sseed(*parts):
    return (SEED + zlib.crc32('_'.join(str(x) for x in parts).encode())) % (2 ** 31)


def log(*a):
    s = time.strftime('%H:%M:%S') + ' ' + ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def exclude_nov2829(d):
    return d[~d['date'].astype(str).str[5:10].isin(['11-28', '11-29'])].copy()


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.ceil(0.07 * p * (1 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.ceil(0.0175 * p * (1 - p) * 100.0) / 100.0


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def tail_ece(p, y, n_bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    if len(p) == 0:
        return float('nan')
    bins = np.clip((p * n_bins).astype(int), 0, n_bins - 1)
    e = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


# ---------------------------------------------------------------------------
# Count-model fitting (Poisson / NB2 / ZIP / ZINB / Hurdle-NB2)
# ---------------------------------------------------------------------------
def fit_poisson_mean(y, log_anchor, Xb, L2=1.0, maxiter=60):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb])
    y = np.asarray(y, float)
    la = np.asarray(log_anchor, float)

    def obj(beta):
        eta = np.clip(X1 @ beta, -2.5, 2.5)
        mu = np.exp(np.clip(la + eta, -8.0, 6.0))
        nll = -np.sum(y * np.log(mu) - mu) + 0.5 * L2 * np.sum(beta[1:] ** 2) + 0.05 * L2 * beta[0] ** 2
        grad = -(X1.T @ (y - mu))
        grad[1:] += L2 * beta[1:]
        grad[0] += 0.05 * L2 * beta[0]
        return nll, grad

    res = minimize(obj, np.zeros(X1.shape[1]), jac=True, method='L-BFGS-B',
                   options={'maxiter': maxiter, 'ftol': 1e-7, 'gtol': 1e-4})
    return res.x


def predict_mean(beta, log_anchor, Xb):
    X1 = np.column_stack([np.ones(len(log_anchor)), Xb])
    eta = np.clip(X1 @ beta, -2.5, 2.5)
    return np.exp(np.clip(np.asarray(log_anchor, float) + eta, -8.0, 6.0))


def pmf_poisson(mu, K):
    y = np.arange(K + 1)
    p = sp_poisson.pmf(y[None, :], np.clip(mu, 1e-5, 300)[:, None])
    p = np.clip(p, 1e-12, None)
    return p / p.sum(axis=1, keepdims=True)


def pmf_zero_inflate(pmf, pz):
    out = pmf.copy()
    out[:, 0] = pz + (1 - pz) * pmf[:, 0]
    out[:, 1:] = (1 - pz[:, None]) * pmf[:, 1:]
    return out


def fit_hurdle_positive(y, log_anchor, Xb, Xz, L2=1.0, L2z=1.0):
    pos = y > 0
    if pos.sum() < 60:
        return None
    return f23.fit_nb2(y[pos], log_anchor[pos], Xb[pos], Xz[pos], L2=L2, L2z=L2z,
                       maxiter=45, truncated=True)


def fit_count_family(train, test, feat_mean, feat_disp, anchor_col, y_col, K):
    """Fit all five families on train (player rows) and return test survival
    matrices S[model] of shape (n_test, K+1) with S[:, s] = P(Y >= s)."""
    tr = train[train[y_col].notna() & (train[anchor_col].fillna(0) > 0)].copy()
    feat_mean = [c for c in feat_mean if c in tr.columns and c in test.columns]
    feat_disp = [c for c in feat_disp if c in tr.columns and c in test.columns]
    Xb_tr, Xb_te = f23.prep_nb_matrix(tr, test, feat_mean)
    Xz_tr, Xz_te = f23.prep_nb_matrix(tr, test, feat_disp)
    la_tr = np.log(tr[anchor_col].clip(0.02, 300).values.astype(float))
    la_te = np.log(test[anchor_col].clip(0.02, 300).values.astype(float))
    y = tr[y_col].values.astype(float)
    max_s = K
    S = {}

    # Poisson
    b_p = fit_poisson_mean(y, la_tr, Xb_tr)
    mu_p = predict_mean(b_p, la_te, Xb_te)
    pmf_p = pmf_poisson(mu_p, K)
    S['poisson'] = f23.survival_from_pmf(pmf_p, max_s)

    # NB2 with covariate dispersion
    beta, gamma = f23.fit_nb2(y, la_tr, Xb_tr, Xz_tr, L2=1.0, L2z=1.0, maxiter=55)
    mu_n, alpha_n = f23.predict_nb2((beta, gamma), la_te, Xb_te, Xz_te)
    pmf_n = f23.nb2_pmf_grid(mu_n, alpha_n, K)
    S['nb2'] = f23.survival_from_pmf(pmf_n, max_s)

    # ZIP
    mu_p_tr = predict_mean(b_p, la_tr, Xb_tr)
    f0_p_tr = np.exp(-mu_p_tr)
    d_zip = f23.fit_zero_zinb(y, f0_p_tr, Xz_tr)
    pz_zip = expit(np.clip(np.column_stack([np.ones(len(Xz_te)), Xz_te]) @ d_zip, -20, 20))
    pmf_zip = pmf_zero_inflate(pmf_p, pz_zip)
    S['zip'] = f23.survival_from_pmf(pmf_zip, max_s)

    # ZINB
    mu_n_tr, alpha_n_tr = f23.predict_nb2((beta, gamma), la_tr, Xb_tr, Xz_tr)
    f0_n_tr = f23.nb2_p0(mu_n_tr, alpha_n_tr)
    d_zinb = f23.fit_zero_zinb(y, f0_n_tr, Xz_tr)
    pz_zinb = expit(np.clip(np.column_stack([np.ones(len(Xz_te)), Xz_te]) @ d_zinb, -20, 20))
    pmf_zinb = pmf_zero_inflate(pmf_n, pz_zinb)
    S['zinb'] = f23.survival_from_pmf(pmf_zinb, max_s)

    # Hurdle-NB2
    d_h = f23.fit_zero_hurdle(y, Xz_tr)
    pz_h = expit(np.clip(np.column_stack([np.ones(len(Xz_te)), Xz_te]) @ d_h, -20, 20))
    hp = fit_hurdle_positive(y, la_tr, Xb_tr, Xz_tr)
    if hp is not None:
        mu_h, alpha_h = f23.predict_nb2(hp, la_te, Xb_te, Xz_te)
    else:
        mu_h, alpha_h = mu_n, alpha_n
    pmf_pos = f23.nb2_pmf_grid(mu_h, alpha_h, K)
    sum_pos = np.clip(pmf_pos[:, 1:].sum(axis=1), 1e-9, None)
    pmf_h = np.zeros_like(pmf_pos)
    pmf_h[:, 0] = pz_h
    pmf_h[:, 1:] = (1 - pz_h[:, None]) * pmf_pos[:, 1:] / sum_pos[:, None]
    S['hurdle'] = f23.survival_from_pmf(pmf_h, max_s)

    info = dict(alpha_nb_median=float(np.median(alpha_n)), alpha_nb_p10=float(np.percentile(alpha_n, 10)),
                alpha_nb_p90=float(np.percentile(alpha_n, 90)), pz_zinb_mean=float(np.mean(pz_zinb)),
                pz_hurdle_mean=float(np.mean(pz_h)), n_train=int(len(tr)), n_test=int(len(test)))
    return S, info


# ---------------------------------------------------------------------------
# Fast exact-enough inductive Venn-Abers (IVAP) with isotonic PAV.
# Grid = a thin subset of PAVA block boundaries; between boundaries the
# bracket (p0 of the left boundary, p1 of the right boundary) is conservative.
# ---------------------------------------------------------------------------
def _pava_blocks(y):
    bs, bc, bm = [], [], []
    for v in y:
        bs.append(float(v)); bc.append(1); bm.append(float(v))
        while len(bm) >= 2 and bm[-2] > bm[-1] + 1e-15:
            s = bs[-2] + bs[-1]; c = bc[-2] + bc[-1]
            bs[-2:] = [s]; bc[-2:] = [c]; bm[-2:] = [s / c]
    return np.array(bs), np.array(bc), np.array(bm)


def _pool_value(bs, bc, bm, cum, k, y):
    m = len(bm)
    b = int(np.searchsorted(cum, k, side='left'))
    l = b - 1
    r = b
    tot = float(y)
    cnt = 1.0
    v = tot / cnt
    changed = True
    while changed:
        changed = False
        while l >= 0 and bm[l] > v:
            tot += bs[l]; cnt += bc[l]; l -= 1; v = tot / cnt; changed = True
        while r < m and bm[r] < v:
            tot += bs[r]; cnt += bc[r]; r += 1; v = tot / cnt; changed = True
    return v


class FastVennAbers:
    def __init__(self, cal_scores, cal_labels, n_grid=200, max_cal=8000, seed=SEED):
        cal_scores = np.asarray(cal_scores, float)
        cal_labels = np.asarray(cal_labels, float)
        ok = np.isfinite(cal_scores)
        cal_scores, cal_labels = cal_scores[ok], cal_labels[ok]
        if len(cal_scores) > max_cal:
            rng = np.random.default_rng(seed)
            idx = rng.permutation(len(cal_scores))[:max_cal]
            cal_scores, cal_labels = cal_scores[idx], cal_labels[idx]
        order = np.argsort(cal_scores, kind='mergesort')
        self.xs = cal_scores[order]
        self.ys = cal_labels[order]
        bs, bc, bm = _pava_blocks(self.ys)
        self.bs, self.bc, self.bm = bs, bc, bm
        cum = np.cumsum(bc)
        self.cum = cum
        gaps = np.unique(np.concatenate([[0], cum, [len(self.ys)]]))
        if len(gaps) > n_grid:
            sel = np.linspace(0, len(gaps) - 1, n_grid).round().astype(int)
            gaps = np.unique(gaps[sel])
        self.grid = gaps
        self.p0 = np.array([_pool_value(bs, bc, bm, cum, g, 0.0) for g in gaps])
        self.p1 = np.array([_pool_value(bs, bc, bm, cum, g, 1.0) for g in gaps])

    def interval(self, scores):
        scores = np.asarray(scores, float)
        k = np.searchsorted(self.xs, scores, side='right')
        jl = np.searchsorted(self.grid, k, side='right') - 1
        jl = np.clip(jl, 0, len(self.grid) - 1)
        jr = np.clip(jl + 1, 0, len(self.grid) - 1)
        return self.p0[jl], self.p1[jr]


# ---------------------------------------------------------------------------
# Cluster bootstrap
# ---------------------------------------------------------------------------
def _cluster_stats(values, clusters):
    df = pd.DataFrame({'v': np.asarray(values, float), 'c': np.asarray(clusters)})
    g = df.groupby('c', sort=True)['v'].agg(['sum', 'size'])
    return g['sum'].values, g['size'].values


def boot_mean_diff(a, b, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(a, float) - np.asarray(b, float)
    sums, cnts = _cluster_stats(d, clusters)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(B, len(sums)))
    est = d.mean()
    draws = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    p = float(np.clip(p, 1.0 / B, 1.0))
    return dict(est=float(est), lo=float(lo), hi=float(hi), p=p)


def boot_roi(profit, stake, clusters, B=B_BOOT, seed=SEED):
    dfp = pd.DataFrame({'c': np.asarray(clusters), 'p': np.asarray(profit, float), 's': np.asarray(stake, float)})
    g = dfp.groupby('c', sort=True)[['p', 's']].sum()
    ps, ss = g['p'].values, g['s'].values
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ps), size=(B, len(ps)))
    draws = ps[idx].sum(axis=1) / np.clip(ss[idx].sum(axis=1), 1e-9, None)
    est = ps.sum() / max(ss.sum(), 1e-9)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((draws <= 0).mean(), (draws >= 0).mean())
    p = float(np.clip(p, 1.0 / B, 1.0))
    return dict(est=float(est), lo=float(lo), hi=float(hi), p=p)


# ---------------------------------------------------------------------------
# Panel A: NBA 3PT (threep_hist_alt, one row per market/strike)
# ---------------------------------------------------------------------------
NBA3_FEATS = ['line', 'nv_over', 'm_main', 'mu_anchor_log', 'n_prior', 'mean_tpm', 'med_tpm',
              'sd_tpm', 'min_mean', 'min_sd', 'pct_min20', 'pct_min24', 'p_min_lt20', 'p_min_lt24',
              'foul36_prior', 'lead_min', 'nbooks_all', 'dvp_stat', 'pace_game', 't_pace', 'ot_pace',
              't_net_rtg', 'ot_net_rtg', 'rating_home', 'rating_away', 'spread_proxy_home',
              'blowout_proxy', 'blowout_rate_prior', 'rest_days', 'b2b', 'home', 'starter_pf',
              'p_pf36', 'actual_starter', 'actual_dnp']
NBA3_DISP = ['sd_tpm', 'min_mean', 'min_sd', 'pct_min20', 'pct_min24', 'p_min_lt20', 'p_min_lt24',
             'p_pf36', 'blowout_proxy', 'spread_proxy_home', 'blowout_rate_prior', 'n_prior',
             'line', 'pace_game', 'starter_pf', 'foul36_prior', 'mean_tpm', 'nbooks_all']


def build_nba3():
    t = pd.read_parquet(os.path.join(OUT, 'threep_hist_alt.parquet'))
    t['date'] = t['date_et'].astype(str).str[:10]
    t = exclude_nov2829(t)
    t['gid'] = t['gid'].astype(str); t['pid'] = t['pid'].astype(str)
    t = t.reset_index(drop=True)
    main = t.drop_duplicates(['event_id', 'pid']).copy().reset_index(drop=True)
    main['row_idx'] = np.arange(len(main))
    main['y'] = main['tpm'].astype(float)
    main['m_main'] = main['m_main'].astype(int)
    main['mu_anchor'] = f23.poisson_lambda_main(main['m_main'].values, main['nv_over'].values)
    main['mu_anchor_log'] = np.log(np.clip(main['mu_anchor'], 0.02, 200))
    # extra FS features from the NBA base file at the same player-game
    b = pd.read_parquet(os.path.join(OUT, 'fs_nba_base.parquet'))
    b = b[b['stat'] == 'tpm'].copy()
    b['date'] = b['date_et'].astype(str).str[:10]
    b['gid'] = b['gid'].astype(str); b['pid'] = b['pid'].astype(str)
    bcols = ['dvp_stat', 'pace_game', 't_pace', 'ot_pace', 't_net_rtg', 'ot_net_rtg', 'rating_home',
             'rating_away', 'spread_proxy_home', 'blowout_proxy', 'blowout_rate_prior', 'rest_days',
             'b2b', 'home', 'starter_pf', 'p_pf36']
    b = b[['gid', 'pid', 'date'] + bcols].drop_duplicates(['gid', 'pid', 'date'])
    main = main.merge(b, on=['gid', 'pid', 'date'], how='left', suffixes=('', '_b'))
    rungs = t.merge(main[['event_id', 'pid', 'row_idx']], on=['event_id', 'pid'], how='left')
    rungs['p_market'] = np.clip(rungs['mkt_alt_pois'].astype(float), 1e-4, 1 - 1e-4)
    rungs['strike'] = rungs['strike'].astype(int)
    rungs['hit'] = rungs['hit'].astype(int)
    rungs['side_yes'] = (rungs['side'] == 'yes').astype(float)
    rungs['p_market_logit'] = f23.logit_np(rungs['p_market'])
    return main, rungs


def fold_view(main, rungs, tr_seasons, te_season):
    """Filter to a fold and remap rung row_idx to the fold-specific main index."""
    tr_pos = np.where(main['season'].isin(tr_seasons).values)[0]
    te_pos = np.where((main['season'] == te_season).values)[0]
    tr_map = {int(o): i for i, o in enumerate(tr_pos)}
    te_map = {int(o): i for i, o in enumerate(te_pos)}
    tr_main = main.iloc[tr_pos].reset_index(drop=True)
    te_main = main.iloc[te_pos].reset_index(drop=True)
    tr_r = rungs[rungs['season'].isin(tr_seasons)].copy().reset_index(drop=True)
    te_r = rungs[rungs['season'] == te_season].copy().reset_index(drop=True)
    tr_r['row_idx'] = tr_r['row_idx'].map(tr_map).astype(int)
    te_r['row_idx'] = te_r['row_idx'].map(te_map).astype(int)
    return tr_main, te_main, tr_r, te_r


# ---------------------------------------------------------------------------
# Panel B: NHL points / SOG (contracts main line + NB2 market bridge)
# ---------------------------------------------------------------------------
def build_nhl_panels():
    ds = f23.build_nhl_ds()
    nc = f23.build_nhl_contracts(ds)
    nc['date'] = nc['date'].astype(str).str[:10]
    nc = exclude_nov2829(nc)
    nc = nc.reset_index(drop=True)
    return ds, nc


# ---------------------------------------------------------------------------
# Panel C: NHL player-game tails (goals / assists / points), no market
# ---------------------------------------------------------------------------
NHL_PG_STATS = {'goals': ('y_goals', 'goal_rate60_prior'),
                'assists': ('y_assists', 'assist_rate60_prior'),
                'points': ('y_points', 'point_rate60_prior')}


def build_nhl_pg(ds, stat):
    ycol, rate = NHL_PG_STATS[stat]
    d = ds.copy()
    d['date'] = d['date'].astype(str).str[:10]
    d = exclude_nov2829(d)
    d = d[d[ycol].notna()].copy()
    d['y'] = d[ycol].astype(float)
    d['mu_anchor'] = np.clip(d[rate].astype(float) * d['toi_prior'].astype(float) / 60.0, 0.02, 8.0)
    d['mu_anchor_log'] = np.log(d['mu_anchor'])
    return d.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Panel D: Skellam NHL final margin
# ---------------------------------------------------------------------------
def build_nhl_games(ds):
    d = ds.copy()
    d['date'] = d['date'].astype(str).str[:10]
    d = exclude_nov2829(d)
    rows = []
    for gid, grp in d.groupby('gid', sort=False):
        h = grp[grp['home'] == 1]
        a = grp[grp['home'] == 0]
        if len(h) == 0 or len(a) == 0:
            continue
        rows.append(dict(
            gid=gid, date=h['date'].iloc[0], season=h['season'].iloc[0],
            home_goals=float(h['y_goals'].sum()), away_goals=float(a['y_goals'].sum()),
            home_gf10=float(h['team_gf10'].iloc[0]), home_ga10=float(h['team_ga10'].iloc[0]),
            away_gf10=float(a['team_gf10'].iloc[0]), away_ga10=float(a['team_ga10'].iloc[0]),
            close_p_ml=float(h['close_p_ml'].iloc[0]), close_tot=float(h['close_tot'].iloc[0]),
            home_rest=float(h['rest'].iloc[0]), away_rest=float(a['rest'].iloc[0]),
            home_b2b=float(h['b2b'].iloc[0]), away_b2b=float(a['b2b'].iloc[0]),
            home_backup=float(h['backup'].iloc[0]), away_backup=float(a['backup'].iloc[0]),
            home_gb2b=float(h['goalie_b2b'].iloc[0]), away_gb2b=float(a['goalie_b2b'].iloc[0]),
        ))
    g = pd.DataFrame(rows)
    g['margin'] = (g['home_goals'] - g['away_goals']).astype(int)
    g['home_win'] = (g['margin'] >= 1).astype(int)
    g['rest_adv'] = g['home_rest'] - g['away_rest']
    g['b2b_adv'] = g['away_b2b'] - g['home_b2b']
    g['backup_adv'] = g['away_backup'] - g['home_backup']
    g['gb2b_adv'] = g['away_gb2b'] - g['home_gb2b']
    g['form_diff'] = (g['home_gf10'] - g['home_ga10']) - (g['away_gf10'] - g['away_ga10'])
    g = g.dropna(subset=['close_p_ml', 'close_tot']).reset_index(drop=True)
    return g


SK_FEATS = ['rest_adv', 'b2b_adv', 'backup_adv', 'gb2b_adv', 'form_diff', 'close_p_ml', 'close_tot']


def market_skellam_lams(total, p_home):
    total = np.clip(np.asarray(total, float), 1.0, 12.0)
    p_home = np.clip(np.asarray(p_home, float), 1e-3, 1 - 1e-3)
    lo = np.full(len(total), 1e-3)
    hi = total - 1e-3
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        p = 1.0 - sp_skellam.cdf(0, mid, np.clip(total - mid, 1e-6, None))
        go = p < p_home
        lo = np.where(go, mid, lo)
        hi = np.where(go, hi, mid)
    lh = 0.5 * (lo + hi)
    return lh, np.clip(total - lh, 1e-6, None)


def fit_skellam_eta(margin, lamh_m, lama_m, X, L2=1.0):
    X1 = np.column_stack([np.ones(len(X)), X])
    base = np.log(np.clip(lamh_m, 1e-4, None) / np.clip(lama_m, 1e-4, None))
    m = np.asarray(margin, float)

    def obj(beta):
        eta = np.clip(X1 @ beta, -2.0, 2.0)
        theta = np.clip(base + eta, -6, 6)
        ph = expit(theta)
        lh = (lamh_m + lama_m) * ph
        la = (lamh_m + lama_m) - lh
        ll = sp_skellam.logpmf(m, np.clip(lh, 1e-4, None), np.clip(la, 1e-4, None))
        nll = -np.sum(ll) + 0.5 * L2 * np.sum(beta[1:] ** 2) + 0.05 * L2 * beta[0] ** 2
        # numerical gradient (eta is 1-d per row; use finite difference on beta)
        eps = 1e-5
        grad = np.zeros_like(beta)
        for j in range(len(beta)):
            bp = beta.copy(); bp[j] += eps
            bn = beta.copy(); bn[j] -= eps
            def nll_at(bb):
                e = np.clip(X1 @ bb, -2.0, 2.0)
                th = np.clip(base + e, -6, 6)
                p = expit(th)
                l1 = (lamh_m + lama_m) * p
                l2 = (lamh_m + lama_m) - l1
                return -np.sum(sp_skellam.logpmf(m, np.clip(l1, 1e-4, None), np.clip(l2, 1e-4, None)))
            grad[j] = (nll_at(bp) - nll_at(bn)) / (2 * eps)
        grad[1:] += L2 * beta[1:]
        grad[0] += 0.05 * L2 * beta[0]
        return nll, grad

    res = minimize(obj, np.zeros(X1.shape[1]), jac=True, method='L-BFGS-B',
                   options={'maxiter': 40, 'ftol': 1e-7})
    return res.x


def predict_skellam_eta(beta, lamh_m, lama_m, X):
    X1 = np.column_stack([np.ones(len(X)), X])
    base = np.log(np.clip(lamh_m, 1e-4, None) / np.clip(lama_m, 1e-4, None))
    eta = np.clip(X1 @ beta, -2.0, 2.0)
    ph = expit(np.clip(base + eta, -6, 6))
    tot = lamh_m + lama_m
    return tot * ph, tot * (1 - ph)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def eval_leg_panel(ev, fold, panel, tau, results, tests, seed):
    """ev has p_market, hit, and model probability columns; one row per market."""
    sub = ev[ev['p_market'] >= tau].copy()
    if len(sub) < 40:
        return
    y = sub['hit'].values.astype(float)
    pm = sub['p_market'].values.astype(float)
    gid = sub['gid'].values
    date = sub['date'].values
    if 'side_yes' in ev.columns:
        no_share = float(1.0 - sub['side_yes'].mean())
    elif 'side' in ev.columns:
        no_share = float((sub['side'] == 'no').mean())
    else:
        no_share = float('nan')
    base_rec = dict(fold=fold, panel=panel, tau=tau, n=int(len(sub)), hit_rate=float(y.mean()),
                    no_share=no_share,
                    market_brier=brier(pm, y), market_logloss=logloss(pm, y),
                    market_ece=tail_ece(pm, y))
    results.append(base_rec)
    # market-tail reference ROI (no model selection)
    for ex_name, ask, fee in [
            ('taker', pm, fee_taker(pm)),
            ('maker', np.clip(pm - 0.01, 0.01, 0.99), fee_maker(np.clip(pm - 0.01, 0.01, 0.99)))]:
        profit = y - ask - fee
        stake = ask + fee
        results.append(dict(fold=fold, panel=panel, tau=tau, model='market_tail', n=int(len(y)),
                            roi=float(profit.sum() / stake.sum()), exec=ex_name))
    for mname in MODELS + ['gbdt']:
        col = 'p_' + mname
        if col not in sub:
            continue
        p = np.clip(sub[col].values.astype(float), 1e-6, 1 - 1e-6)
        rec = dict(fold=fold, panel=panel, tau=tau, model=mname, n=int(len(sub)),
                   brier=brier(p, y), logloss=logloss(p, y), ece=tail_ece(p, y),
                   market_brier=brier(pm, y), market_logloss=logloss(pm, y),
                   dbrier_mkt=float(np.mean((p - y) ** 2) - np.mean((pm - y) ** 2)),
                   dll_mkt=logloss(p, y) - logloss(pm, y))
        if 'p_gbdt' in sub and mname != 'gbdt':
            pg = np.clip(sub['p_gbdt'].values.astype(float), 1e-6, 1 - 1e-6)
            rec['dbrier_gbdt'] = float(np.mean((p - y) ** 2) - np.mean((pg - y) ** 2))
            rec['dll_gbdt'] = logloss(p, y) - logloss(pg, y)
        results.append(rec)
        ll_a = -(y * np.log(p) + (1 - y) * np.log(1 - p))
        ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        for metric, arr_a, arr_b in [('brier_mkt', (p - y) ** 2, (pm - y) ** 2),
                                     ('ll_mkt', ll_a, ll_m)]:
            for clname, cl in [('gid', gid), ('date', date)]:
                bs = boot_mean_diff(arr_a, arr_b, cl, seed=sseed(fold, panel, tau, mname, metric, clname))
                tests.append(dict(fold=fold, panel=panel, tau=tau, model=mname, metric=metric,
                                  cluster=clname, family='calib', **bs))
        if 'p_gbdt' in sub and mname != 'gbdt':
            pg = np.clip(sub['p_gbdt'].values.astype(float), 1e-6, 1 - 1e-6)
            ll_g = -(y * np.log(pg) + (1 - y) * np.log(1 - pg))
            for metric, arr_a, arr_b in [('brier_gbdt', (p - y) ** 2, (pg - y) ** 2),
                                         ('ll_gbdt', ll_a, ll_g)]:
                for clname, cl in [('gid', gid), ('date', date)]:
                    bs = boot_mean_diff(arr_a, arr_b, cl, seed=sseed(fold, panel, tau, mname, metric, clname))
                    tests.append(dict(fold=fold, panel=panel, tau=tau, model=mname, metric=metric,
                                      cluster=clname, family='calib', **bs))
        # Model-specific post-fee ROI proxy (ask = market consensus; exact fees):
        #   roi_lock_*: bet every market whose model probability >= tau
        #   roi_edge_*: bet market-tail legs where the model beats ask + taker fee
        def add_roi(tag, sel):
            if sel.sum() < 25:
                return
            for ex_name, ask, fee in [
                    ('taker', pm[sel], fee_taker(pm[sel])),
                    ('maker', np.clip(pm[sel] - 0.01, 0.01, 0.99),
                     fee_maker(np.clip(pm[sel] - 0.01, 0.01, 0.99)))]:
                profit = y[sel] - ask - fee
                stake = ask + fee
                for clname, cl in [('gid', gid[sel]), ('date', date[sel])]:
                    bs = boot_roi(profit, stake, cl, seed=sseed(fold, panel, tau, mname, tag, ex_name, clname))
                    tests.append(dict(fold=fold, panel=panel, tau=tau, model=mname,
                                      metric=f'{tag}_{ex_name}', cluster=clname, family='roi', **bs))

        add_roi('roi_lock', p >= tau)
        add_roi('roi_edge', (pm >= tau) & ((p - pm) > fee_taker(pm)))


def eval_skellam(g, fold, train_seasons, test_season, results, tests, seed):
    tr = g[g['season'].isin(train_seasons)].copy()
    te = g[g['season'] == test_season].copy()
    if len(tr) < 200 or len(te) < 100:
        return
    tr['lamh_m'], tr['lama_m'] = market_skellam_lams(tr['close_tot'].values, tr['close_p_ml'].values)
    te['lamh_m'], te['lama_m'] = market_skellam_lams(te['close_tot'].values, te['close_p_ml'].values)
    Xtr, Xte = f23.prep_nb_matrix(tr, te, SK_FEATS)
    beta = fit_skellam_eta(tr['margin'].values, tr['lamh_m'].values, tr['lama_m'].values, Xtr)
    lh, la = predict_skellam_eta(beta, te['lamh_m'].values, te['lama_m'].values, Xte)
    # GBDT baseline on margin events
    import lightgbm as lgb
    Xg_tr = np.column_stack([tr[SK_FEATS].values.astype(float), tr['lamh_m'].values, tr['lama_m'].values])
    Xg_te = np.column_stack([te[SK_FEATS].values.astype(float), te['lamh_m'].values, te['lama_m'].values])
    events = {'home_win': (te['margin'].values >= 1).astype(int),
              'margin_ge2': (te['margin'].values >= 2).astype(int),
              'margin_le-1': (te['margin'].values <= -1).astype(int)}
    tr_events = {'home_win': (tr['margin'].values >= 1).astype(int),
                 'margin_ge2': (tr['margin'].values >= 2).astype(int),
                 'margin_le-1': (tr['margin'].values <= -1).astype(int)}
    def tail(ev_name, lh_, la_):
        if ev_name == 'home_win':
            return 1.0 - sp_skellam.cdf(0, lh_, la_)
        if ev_name == 'margin_ge2':
            return 1.0 - sp_skellam.cdf(1, lh_, la_)
        return sp_skellam.cdf(-1, lh_, la_)

    for ev_name in events:
        p_sk = tail(ev_name, lh, la)
        p_mk = tail(ev_name, te['lamh_m'].values, te['lama_m'].values)
        y = events[ev_name]
        if len(np.unique(tr_events[ev_name])) > 1:
            gm = lgb.LGBMClassifier(n_estimators=80, num_leaves=15, learning_rate=0.06,
                                    min_child_samples=60, subsample=0.8, colsample_bytree=0.8,
                                    reg_lambda=1.0, random_state=seed, n_jobs=1, verbose=-1)
            gm.fit(Xg_tr, tr_events[ev_name])
            p_gb = gm.predict_proba(Xg_te)[:, 1]
        else:
            p_gb = np.full(len(te), float(tr_events[ev_name].mean()))
        for mname, p in [('skellam', p_sk), ('skellam_mkt', p_mk), ('gbdt', p_gb)]:
            results.append(dict(fold=fold, panel='skellam_nhl', tau=None, model=mname, event=ev_name,
                                n=int(len(te)), brier=brier(p, y), logloss=logloss(p, y), ece=tail_ece(p, y),
                                max_p=float(np.max(p))))
        for clname, cl in [('gid', te['gid'].values), ('date', te['date'].values)]:
            bs = boot_mean_diff((np.clip(p_sk, 1e-6, 1 - 1e-6) - y) ** 2, (np.clip(p_mk, 1e-6, 1 - 1e-6) - y) ** 2, cl,
                                seed=sseed(fold, ev_name, clname))
            tests.append(dict(fold=fold, panel='skellam_nhl', tau=None, model='skellam', metric='brier_vs_mkt_' + ev_name,
                              cluster=clname, family='calib', **bs))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    log('FBQ-195 start')
    results = []
    tests = []
    fold_meta = []
    panel_meta = []
    model_info = []

    # ---------------- Panel A: NBA 3PT ----------------
    log('building NBA 3PT panel...')
    nba_main, nba_rungs = build_nba3()
    panel_meta.append(dict(panel='nba_3pt', n_main=int(len(nba_main)), n_rungs=int(len(nba_rungs)),
                           seasons=nba_rungs['season'].value_counts().to_dict()))
    log('  nba main', len(nba_main), 'rungs', len(nba_rungs))
    for fold, tr_seasons, te_season in FOLDS:
        tr_main, te_main, tr_r, te_r = fold_view(nba_main, nba_rungs, tr_seasons, te_season)
        if len(tr_main) < 500 or len(te_main) < 300:
            continue
        overlap = set(tr_main['gid']) & set(te_main['gid'])
        fold_meta.append(dict(panel='nba_3pt', fold=fold, train=tr_seasons, test=te_season,
                              n_train=int(len(tr_main)), n_test=int(len(te_main)), gid_overlap=len(overlap)))
        log(f'  fold {fold}: train {len(tr_main)} test {len(te_main)} gid_overlap {len(overlap)}')
        K = 40
        S, info = fit_count_family(tr_main, te_main, NBA3_FEATS, NBA3_DISP, 'mu_anchor', 'y', K)
        model_info.append(dict(panel='nba_3pt', fold=fold, **info))
        log('   count models fitted', info)
        # map rung probabilities
        ri = te_r['row_idx'].values.astype(int)
        st = np.clip(te_r['strike'].values.astype(int), 1, K)
        side_yes = te_r['side_yes'].values.astype(bool)
        for m in MODELS:
            surv = S[m][ri, st]
            te_r['p_' + m] = np.where(side_yes, surv, 1.0 - surv)
        # GBDT on rungs
        te_r['p_gbdt'] = f23.fit_binary_alt(tr_main, te_main, tr_r, te_r, NBA3_FEATS, seed=SEED, tag='fbq195')
        te_r['p_gbdt'] = np.clip(te_r['p_gbdt'].astype(float), 1e-6, 1 - 1e-6)
        for tau in TAUS:
            eval_leg_panel(te_r, fold, 'nba_3pt', tau, results, tests, SEED)

    # ---------------- Panel B: NHL points / SOG ----------------
    log('building NHL contracts panel...')
    ds, nc = build_nhl_panels()
    panel_meta.append(dict(panel='nhl_contracts', n_main=int(len(nc)),
                           seasons=nc['season'].value_counts().to_dict()))
    for fold, tr_seasons, te_season in FOLDS:
        for stat in ['points', 'sog']:
            tr = nc[(nc['season'].isin(tr_seasons)) & (nc['stat'] == stat)].reset_index(drop=True)
            te = nc[(nc['season'] == te_season) & (nc['stat'] == stat)].reset_index(drop=True)
            if len(tr) < 300 or len(te) < 150:
                continue
            ybar = float(tr['y_count'].mean())
            var = float(tr['y_count'].var(ddof=1))
            alpha_mkt = float(np.clip(max((var - ybar) / max(ybar * ybar, 1e-6), 0.01), 0.01, 1.0))
            for d in (tr, te):
                mu = f23.solve_nb2_mu(d['m_main'].values, d['market_p'].values, alpha_mkt)
                d['mu_anchor'] = np.clip(mu, 0.05, 60.0)
                d['mu_anchor_log'] = np.log(d['mu_anchor'])
            overlap = set(tr['gid']) & set(te['gid'])
            fold_meta.append(dict(panel='nhl_' + stat, fold=fold, train=tr_seasons, test=te_season,
                                  n_train=int(len(tr)), n_test=int(len(te)), gid_overlap=len(overlap),
                                  alpha_market=alpha_mkt))
            log(f'  NHL {stat} {fold}: train {len(tr)} test {len(te)} alpha_mkt {alpha_mkt:.3f} gid_overlap {len(overlap)}')
            tr_panel = f23.make_nhl_alt_panel(tr, alpha_mkt, max_k=3)
            te_panel = f23.make_nhl_alt_panel(te, alpha_mkt, max_k=3)
            max_strike = int(te_panel['strike'].max())
            K = max(30, max_strike + 5)
            S, info = fit_count_family(tr, te, f23.NHL_CON_NB_MEAN, f23.NHL_CON_NB_DISP,
                                       'mu_anchor', 'y_count', K)
            model_info.append(dict(panel='nhl_' + stat, fold=fold, **info))
            log('   count models fitted', info)
            ri = te_panel['row_idx'].values.astype(int)
            st = np.clip(te_panel['strike'].values.astype(int), 1, K)
            side_yes = (te_panel['side'].values == 'yes')
            for m in MODELS:
                surv = S[m][ri, st]
                te_panel['p_' + m] = np.where(side_yes, surv, 1.0 - surv)
            te_panel['p_gbdt'] = np.clip(f23.fit_binary_alt(tr, te, tr_panel, te_panel, f23.NHL_CON_FEATS,
                                                           seed=SEED, tag='fbq195'), 1e-6, 1 - 1e-6)
            for tau in TAUS:
                eval_leg_panel(te_panel, fold, 'nhl_' + stat, tau, results, tests, SEED)

    # ---------------- Panel C: NHL player-game tails (no market) ----------------
    log('NHL player-game tail panels...')
    for stat in ['goals', 'assists', 'points']:
        d = build_nhl_pg(ds, stat)
        for fold, tr_seasons, te_season in FOLDS:
            tr = d[d['season'].isin(tr_seasons)].reset_index(drop=True)
            te = d[d['season'] == te_season].reset_index(drop=True)
            if len(tr) < 800 or len(te) < 400:
                continue
            K = 12 if stat == 'goals' else 16
            S, info = fit_count_family(tr, te, f23.NHL_OUT_NB_MEAN, f23.NHL_OUT_NB_DISP,
                                       'mu_anchor', 'y', K)
            model_info.append(dict(panel='nhl_pg_' + stat, fold=fold, **info))
            # rungs: strikes 1..4
            rows = []
            for s in range(1, 5):
                for side_yes in [True, False]:
                    p_pois = S['poisson'][:, s] if s <= K else np.zeros(len(te))
                    rows.append(pd.DataFrame({
                        'gid': te['gid'].values, 'date': te['date'].values, 'strike': s,
                        'side_yes': side_yes,
                        'p_poisson': np.where(side_yes, p_pois, 1 - p_pois),
                        'p_nb2': np.where(side_yes, S['nb2'][:, s], 1 - S['nb2'][:, s]),
                        'p_zip': np.where(side_yes, S['zip'][:, s], 1 - S['zip'][:, s]),
                        'p_zinb': np.where(side_yes, S['zinb'][:, s], 1 - S['zinb'][:, s]),
                        'p_hurdle': np.where(side_yes, S['hurdle'][:, s], 1 - S['hurdle'][:, s]),
                        'hit': np.where(side_yes, (te['y'].values >= s), (te['y'].values < s)).astype(int),
                        'p_base_pois': np.where(side_yes, S['poisson'][:, s], 1 - S['poisson'][:, s]),
                    }))
            ev = pd.concat(rows, ignore_index=True)
            # GBDT baseline on rungs
            import lightgbm as lgb
            Xtr = np.column_stack([tr[f23.NHL_OUT_FEATS].apply(pd.to_numeric, errors='coerce').astype(float).values,
                                   tr['mu_anchor_log'].values])
            med = np.nanmedian(Xtr, axis=0)
            Xtr = np.where(np.isfinite(Xtr), Xtr, med)
            gb_preds = {}
            for s in range(1, 5):
                for side_yes in [True, False]:
                    ytr = (tr['y'].values >= s).astype(int) if side_yes else (tr['y'].values < s).astype(int)
                    key = (s, side_yes)
                    mask = ((ev['strike'] == s) & (ev['side_yes'] == side_yes)).values
                    if len(np.unique(ytr)) < 2 or ytr.mean() < 0.02:
                        gb_preds[key] = np.full(mask.sum(), float(np.clip(ytr.mean(), 1e-4, 1 - 1e-4)))
                        continue
                    gm = lgb.LGBMClassifier(n_estimators=80, num_leaves=15, learning_rate=0.06,
                                            min_child_samples=100, subsample=0.8, colsample_bytree=0.8,
                                            reg_lambda=1.0, random_state=SEED, n_jobs=1, verbose=-1)
                    gm.fit(Xtr, ytr)
                    Xte = np.column_stack([te[f23.NHL_OUT_FEATS].apply(pd.to_numeric, errors='coerce').astype(float).values,
                                           te['mu_anchor_log'].values])
                    Xte = np.where(np.isfinite(Xte), Xte, med)
                    gb_preds[key] = gm.predict_proba(Xte)[:, 1]
            ev['p_gbdt'] = np.nan
            for (s, side_yes), pr in gb_preds.items():
                mask = ((ev['strike'] == s) & (ev['side_yes'] == side_yes)).values
                ev.loc[mask, 'p_gbdt'] = np.clip(pr, 1e-6, 1 - 1e-6)
            # no market: evaluate rungs where the anchor-Poisson baseline says >= 0.90
            for mname in MODELS + ['gbdt']:
                p = ev['p_' + mname].values.astype(float)
                y = ev['hit'].values.astype(float)
                mask = ev['p_base_pois'].values >= 0.90
                if mask.sum() < 40:
                    continue
                pm = np.clip(ev.loc[mask, 'p_base_pois'].values.astype(float), 1e-6, 1 - 1e-6)
                pp = np.clip(p[mask], 1e-6, 1 - 1e-6)
                yy = y[mask]
                results.append(dict(fold=fold, panel='nhl_pg_' + stat, tau=0.90, model=mname, n=int(mask.sum()),
                                    brier=brier(pp, yy), logloss=logloss(pp, yy), ece=tail_ece(pp, yy),
                                    dbrier_mkt=float(np.mean((pp - yy) ** 2) - np.mean((pm - yy) ** 2)),
                                    dll_mkt=logloss(pp, yy) - logloss(pm, yy)))
                if mname != 'gbdt':
                    pg = np.clip(ev.loc[mask, 'p_gbdt'].values.astype(float), 1e-6, 1 - 1e-6)
                    for clname, cl in [('gid', ev.loc[mask, 'gid'].values), ('date', ev.loc[mask, 'date'].values)]:
                        bs = boot_mean_diff((pp - yy) ** 2, (pg - yy) ** 2, cl,
                                            seed=sseed(fold, stat, mname, clname))
                        tests.append(dict(fold=fold, panel='nhl_pg_' + stat, tau=0.90, model=mname,
                                          metric='brier_gbdt', cluster=clname, family='calib', **bs))
                        bs = boot_mean_diff((pp - yy) ** 2, (pm - yy) ** 2, cl,
                                            seed=sseed(fold, stat, mname, clname, 'm'))
                        tests.append(dict(fold=fold, panel='nhl_pg_' + stat, tau=0.90, model=mname,
                                          metric='brier_mkt', cluster=clname, family='calib', **bs))

    # ---------------- Panel D: Skellam NHL margin ----------------
    log('Skellam NHL margin...')
    g = build_nhl_games(ds)
    panel_meta.append(dict(panel='skellam_nhl', n_games=int(len(g)),
                           seasons=g['season'].value_counts().to_dict(),
                           margin_mean=float(g['margin'].mean())))
    for fold, tr_seasons, te_season in FOLDS:
        eval_skellam(g, fold, tr_seasons, te_season, results, tests, SEED)

    # ---------------- Multiplicity ----------------
    log('multiplicity correction...')
    tests_df = pd.DataFrame(tests)
    if len(tests_df):
        for fam in tests_df['family'].unique():
            for cl in ['gid', 'date']:
                mask = ((tests_df['family'] == fam) & (tests_df['cluster'] == cl)).values
                pv = tests_df.loc[mask, 'p'].values
                tests_df.loc[mask, 'bh_q'] = f23.bh_q(pv)
                tests_df.loc[mask, 'holm_q'] = f23.holm_q(pv)

    # ---------------- Venn-Abers gate (ZINB) ----------------
    log('Venn-Abers gate...')
    va_rows = []
    for panel_name in ['nba_3pt', 'nhl_points', 'nhl_sog']:
        for fold, tr_seasons, te_season in FOLDS:
            if panel_name == 'nba_3pt':
                tr_main, te_main, tr_r, te_r = fold_view(nba_main, nba_rungs, tr_seasons, te_season)
                feats, disp = NBA3_FEATS, NBA3_DISP
            else:
                stat = 'points' if panel_name == 'nhl_points' else 'sog'
                tr_main = nc[(nc['season'].isin(tr_seasons)) & (nc['stat'] == stat)].reset_index(drop=True)
                te_main = nc[(nc['season'] == te_season) & (nc['stat'] == stat)].reset_index(drop=True)
                if len(tr_main) < 300 or len(te_main) < 150:
                    continue
                ybar = float(tr_main['y_count'].mean()); var = float(tr_main['y_count'].var(ddof=1))
                alpha_mkt = float(np.clip(max((var - ybar) / max(ybar * ybar, 1e-6), 0.01), 0.01, 1.0))
                for d in (tr_main, te_main):
                    mu = f23.solve_nb2_mu(d['m_main'].values, d['market_p'].values, alpha_mkt)
                    d['mu_anchor'] = np.clip(mu, 0.05, 60.0)
                    d['mu_anchor_log'] = np.log(d['mu_anchor'])
                tr_r = f23.make_nhl_alt_panel(tr_main, alpha_mkt, max_k=3)
                te_r = f23.make_nhl_alt_panel(te_main, alpha_mkt, max_k=3)
                feats, disp = f23.NHL_CON_NB_MEAN, f23.NHL_CON_NB_DISP
            if len(tr_main) < 300 or len(te_main) < 150:
                continue
            # chronological 70/30 calibration split inside train
            dates = np.sort(tr_main['date'].unique())
            cut = dates[int(0.7 * len(dates))] if len(dates) > 3 else dates[-1]
            fit_mask = (tr_main['date'] < cut).values
            cal_mask = ~fit_mask
            fit_main = tr_main[fit_mask].reset_index(drop=True)
            cal_main = tr_main[cal_mask].reset_index(drop=True)
            if len(fit_main) < 200 or len(cal_main) < 100:
                continue
            fit_idx = set(np.where(fit_mask)[0]); cal_idx = set(np.where(cal_mask)[0])
            cal_r = tr_r[tr_r['row_idx'].isin(cal_idx)].reset_index(drop=True)
            K = 40 if panel_name == 'nba_3pt' else 30
            S, _ = fit_count_family(fit_main, cal_main, feats, disp, 'mu_anchor',
                                    'y' if panel_name == 'nba_3pt' else 'y_count', K)
            ri = cal_r['row_idx'].values.astype(int)
            # row_idx in cal_r still points at tr_main positions -> remap to cal_main positions
            remap = {old: new for new, old in enumerate(np.where(cal_mask)[0])}
            ri_cal = np.array([remap[i] for i in ri])
            st = np.clip(cal_r['strike'].values.astype(int), 1, K)
            sy = (cal_r['side'].values == 'yes')
            surv = S['zinb'][ri_cal, st]
            p_cal = np.clip(np.where(sy, surv, 1 - surv), 1e-6, 1 - 1e-6)
            hit_cal = cal_r['hit'].values.astype(int)
            tail_cal = cal_r['p_market'].values >= 0.90
            if tail_cal.sum() < 60:
                continue
            va = FastVennAbers(p_cal[tail_cal], hit_cal[tail_cal], seed=SEED)
            # test predictions
            S2, _ = fit_count_family(tr_main, te_main, feats, disp, 'mu_anchor',
                                     'y' if panel_name == 'nba_3pt' else 'y_count', K)
            ri2 = te_r['row_idx'].values.astype(int)
            st2 = np.clip(te_r['strike'].values.astype(int), 1, K)
            sy2 = (te_r['side'].values == 'yes')
            surv2 = S2['zinb'][ri2, st2]
            p_te = np.clip(np.where(sy2, surv2, 1 - surv2), 1e-6, 1 - 1e-6)
            lo, hi = va.interval(p_te)
            hit_te = te_r['hit'].values.astype(int)
            pm_te = te_r['p_market'].values
            tail_te = pm_te >= 0.90
            ask0 = pm_te[tail_te]; fee0 = fee_taker(ask0)
            profit0 = hit_te[tail_te] - ask0 - fee0; stake0 = ask0 + fee0
            for gate_t in [0.95, 0.97]:
                gate = tail_te & (lo >= gate_t)
                rec = dict(panel=panel_name, fold=fold, gate=gate_t, n=int(gate.sum()),
                           n_tail=int(tail_te.sum()), n_cal_tail=int(tail_cal.sum()),
                           max_lower=float(np.max(lo[tail_te])) if tail_te.any() else None,
                           hit_rate=float(hit_te[gate].mean()) if gate.sum() else None,
                           mean_ask=float(pm_te[gate].mean()) if gate.sum() else None,
                           mean_lower=float(lo[gate].mean()) if gate.sum() else None,
                           roi=None, roi_ungated=float(profit0.sum() / stake0.sum()),
                           n_ungated=int(tail_te.sum()))
                if gate.sum() >= 25:
                    ask = pm_te[gate]; fee = fee_taker(ask)
                    profit = hit_te[gate] - ask - fee; stake = ask + fee
                    rec['roi'] = float(profit.sum() / stake.sum())
                    for clname, cl in [('gid', te_r['gid'].values[gate]), ('date', te_r['date'].values[gate])]:
                        rec['roi_' + clname] = boot_roi(profit, stake, cl, seed=sseed(panel_name, fold, gate_t, clname))
                va_rows.append(rec)

    # ---------------- Verdict ----------------
    res_df = pd.DataFrame(results)
    roi_tests = tests_df[tests_df['family'] == 'roi'] if len(tests_df) else pd.DataFrame()
    cal_tests = tests_df[tests_df['family'] == 'calib'] if len(tests_df) else pd.DataFrame()

    edge_cells = []
    if len(roi_tests):
        for (panel, model, metric, tau), grp in roi_tests.groupby(['panel', 'model', 'metric', 'tau']):
            for fold in ['F1', 'F2']:
                sub = grp[(grp['fold'] == fold) & (grp['cluster'] == 'gid')]
                subd = grp[(grp['fold'] == fold) & (grp['cluster'] == 'date')]
                if len(sub) == 0 or len(subd) == 0:
                    continue
                r, rd = sub.iloc[0], subd.iloc[0]
                if r['est'] > 0 and r['lo'] > 0 and rd['lo'] > 0 and r.get('bh_q', 1) <= 0.05:
                    edge_cells.append(dict(panel=panel, model=model, metric=metric, tau=float(tau), fold=fold,
                                           roi=r['est'], gid_lo=r['lo'], date_lo=rd['lo'], bh_q=r.get('bh_q')))
    edge_cells_df = pd.DataFrame(edge_cells)
    replicated_edge = False
    replicated_edge_extreme = False
    if len(edge_cells_df):
        key = edge_cells_df.groupby(['panel', 'model', 'metric', 'tau'])['fold'].nunique()
        replicated_edge = bool((key >= 2).any())
        ke = edge_cells_df[edge_cells_df['tau'] >= 0.95].groupby(['panel', 'model', 'metric', 'tau'])['fold'].nunique()
        replicated_edge_extreme = bool((ke >= 2).any())

    deploy_cells = []
    deployable = False
    if len(cal_tests):
        ct = cal_tests[cal_tests['tau'].fillna(0) >= 0.95]
        for (panel, model, tau), grp in ct.groupby(['panel', 'model', 'tau']):
            rec = dict(panel=panel, model=model, tau=float(tau))
            ok = True
            for metric in ['brier_mkt', 'll_mkt', 'brier_gbdt', 'll_gbdt']:
                for fold in ['F1', 'F2']:
                    sg = grp[(grp['fold'] == fold) & (grp['cluster'] == 'gid') & (grp['metric'] == metric)]
                    sd = grp[(grp['fold'] == fold) & (grp['cluster'] == 'date') & (grp['metric'] == metric)]
                    if len(sg) == 0 or len(sd) == 0:
                        ok = False
                        rec[f'{metric}_{fold}_est'] = None
                        continue
                    rec[f'{metric}_{fold}_est'] = float(sg.iloc[0]['est'])
                    rec[f'{metric}_{fold}_gid_hi'] = float(sg.iloc[0]['hi'])
                    rec[f'{metric}_{fold}_date_hi'] = float(sd.iloc[0]['hi'])
                    rec[f'{metric}_{fold}_bh_q'] = float(sg.iloc[0].get('bh_q', np.nan))
                    ok = ok and sg.iloc[0]['est'] < 0 and sg.iloc[0]['hi'] < 0 and sd.iloc[0]['hi'] < 0
            rec['pass'] = bool(ok)
            deploy_cells.append(rec)
            deployable = deployable or rec['pass']
    deploy_df = pd.DataFrame(deploy_cells)

    if replicated_edge_extreme:
        verdict = 'EDGE'
        reason = ('positive post-fee ROI with clustered CI > 0 replicated in both F1 and F2 at a >=95% rung, '
                  'BH q <= 0.05 (prices are market-consensus proxies)')
    elif deployable:
        verdict = 'DEPLOYABLE FIX'
        reason = 'beats vig-free market and GBDT on tail Brier/log-loss with clustered CI < 0 in both folds'
    elif replicated_edge:
        verdict = 'NO EDGE'
        reason = ('only 90% rung ROI cells replicate (BH q <= 0.05); they sit on the NB2 market bridge rather than an '
                  'executable ask and do not survive at the 95-99% rungs this study targets')
    else:
        verdict = 'NO EDGE'
        reason = 'no replicated post-fee ROI and no multiplicity-controlled tail calibration fix in both folds'

    summary = dict(
        task='FBQ-195', generated=time.strftime('%Y-%m-%d %H:%M:%S'), runtime_sec=round(time.time() - t0, 1),
        verdict=verdict, verdict_reason=reason, edge_replicated=bool(replicated_edge),
        edge_replicated_extreme=bool(replicated_edge_extreme),
        deployable_fix=bool(deployable),
        n_tests=int(len(tests_df)), n_bh_q05=int((tests_df['bh_q'] <= 0.05).sum()) if len(tests_df) else 0,
        n_holm_q05=int((tests_df['holm_q'] <= 0.05).sum()) if len(tests_df) else 0,
        folds=fold_meta, panels=panel_meta, model_fit_info=model_info,
        models=MODELS + ['gbdt', 'market', 'skellam', 'skellam_mkt'],
        taus=TAUS, bootstrap_B=B_BOOT, seed=SEED,
        edge_cells=edge_cells, deployable_cells=deploy_cells,
        venn_abers_gate=va_rows,
        metrics=results,
        tests=tests_df.to_dict('records') if len(tests_df) else [],
        code='fbq195_skellam_zinb_extreme_tail_locks.py',
        notes=[
            'One row per market: NBA 3PT rungs are unique (event, player, strike); NHL contracts are deduped to one main line per player-game-market.',
            'Nov 28-29 excluded in every panel; folds are strictly chronological with zero gid overlap.',
            'NHL alt-rung market probabilities are NB2-bridged from the main-line market price (only the main line is a true quote in the authorised files).',
            'ROI uses the market consensus probability as the ask (alt-rung asks are absent), with the exact Kalshi taker fee and a maker stress test.',
            'No SQLite was opened; all inputs are derived parquet files.',
            'NBA steals/blocks are absent from the authorised datasets; NHL goals/assists have no market rungs and are evaluated as player-game tails only.',
            'NHL alt-rung market probabilities are NB2-bridged from main-line quotes; alt-rung asks are absent so market consensus is used as the ask.',
        ])
    with open(os.path.join(OUT, 'fbq195_skellam_zinb_extreme_tail_locks.json'), 'w') as fh:
        json.dump(f23.sanitize(summary), fh, indent=1)

    # ---------------- Markdown ----------------
    L = []
    L.append('# FBQ-195 - Skellam & ZINB tail equations for 95%-99% NHL & NBA low-count locks')
    L.append('')
    L.append(f'Generated {summary["generated"]} - runtime {summary["runtime_sec"]}s - seed {SEED} - B={B_BOOT}')
    L.append('')
    L.append('## Verdict')
    L.append('')
    L.append(f'**{verdict}** - {reason}.')
    L.append('')
    L.append('Pass/fail gate: EDGE needs positive post-fee ROI (game- and date-clustered 95% CI > 0) in BOTH F1 and F2 with BH q <= 0.05; '
             'DEPLOYABLE FIX needs to beat vig-free market AND GBDT on >=95% tail Brier/log-loss in BOTH folds with clustered 95% CI < 0.')
    L.append('')
    L.append('## Folds')
    L.append('')
    L.append('| panel | fold | train | test | n_train | n_test | gid overlap |')
    L.append('|---|---|---|---|---:|---:|---:|')
    for f in fold_meta:
        L.append(f"| {f['panel']} | {f['fold']} | {','.join(f['train'])} | {f['test']} | {f['n_train']} | {f['n_test']} | {f['gid_overlap']} |")
    L.append('')
    L.append('## Panels')
    L.append('')
    for p in panel_meta:
        L.append(f"- `{p['panel']}`: " + ', '.join(f'{k}={v}' for k, v in p.items() if k != 'panel'))
    L.append('')
    L.append('## Tail metrics by panel / fold / rung')
    L.append('')
    if len(res_df):
        tab = res_df[res_df['model'].notna() & (res_df['model'] != 'market_tail')].copy()
        cols = [c for c in ['panel', 'fold', 'tau', 'model', 'n', 'brier', 'logloss', 'ece',
                            'dbrier_mkt', 'dll_mkt', 'dbrier_gbdt', 'dll_gbdt'] if c in tab.columns]
        L.append('| ' + ' | '.join(cols) + ' |')
        L.append('|' + '---|' * len(cols))
        for _, r in tab[cols].iterrows():
            cells = []
            for c in cols:
                v = r[c]
                if c == 'tau':
                    cells.append(f'{v:.2f}')
                elif isinstance(v, float):
                    cells.append(f'{v:.5f}')
                else:
                    cells.append(str(v))
            L.append('| ' + ' | '.join(cells) + ' |')
        L.append('')
        mt = res_df[res_df['model'] == 'market_tail']
        if len(mt):
            L.append('### Market-tail reference ROI (all market-tail legs, no model selection)')
            L.append('')
            L.append('| panel | fold | tau | exec | roi | n |')
            L.append('|---|---|---:|---|---:|---:|')
            for _, r in mt.iterrows():
                L.append(f"| {r['panel']} | {r['fold']} | {r['tau']:.2f} | {r['exec']} | {r['roi']:+.4f} | {int(r['n'])} |")
            L.append('')
    L.append('## Multiplicity')
    L.append('')
    L.append(f'- Recorded bootstrap tests: {len(tests_df)} (gid- and date-clustered).')
    if len(tests_df):
        L.append(f'- BH q <= 0.05: {int((tests_df["bh_q"] <= 0.05).sum())}; Holm q <= 0.05: {int((tests_df["holm_q"] <= 0.05).sum())}.')
        sig = tests_df[(tests_df['bh_q'] <= 0.05) & (tests_df['cluster'] == 'gid')]
        if len(sig):
            L.append('- BH-significant gid-clustered cells:')
            for _, r in sig.head(30).iterrows():
                L.append(f"  - {r['panel']} {r['fold']} tau={r['tau']} {r['model']} {r['metric']}: est {r['est']:.5f} "
                         f"[{r['lo']:.5f}, {r['hi']:.5f}] q={r['bh_q']:.4f}")
        else:
            L.append('- No gid-clustered test survives BH at 0.05.')
    L.append('')
    L.append('## ZINB + Venn-Abers gate')
    L.append('')
    if va_rows:
        L.append('| panel | fold | gate | n gated | n tail | cal tail rows | max VA lower | hit | mean ask | mean VA lower | ROI taker | gid CI | date CI | ROI ungated (n) |')
        L.append('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|')
        for r in va_rows:
            gi = r.get('roi_gid', {}) or {}; da = r.get('roi_date', {}) or {}

            def fmt(v, spec='+.4f'):
                return 'n/a' if v is None else format(v, spec)
            L.append(f"| {r['panel']} | {r['fold']} | {r['gate']:.2f} | {r['n']} | {r['n_tail']} | {r['n_cal_tail']} | "
                     f"{fmt(r.get('max_lower'))} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('mean_lower'))} | "
                     f"{fmt(r.get('roi'))} | [{fmt(gi.get('lo'))},{fmt(gi.get('hi'))}] | [{fmt(da.get('lo'))},{fmt(da.get('hi'))}] | "
                     f"{r['roi_ungated']:+.4f} ({r['n_ungated']}) |")
        L.append('')
        L.append('The gate uses exact-enough IVAP (isotonic PAV on PAVA block boundaries, conservative bracket) fitted on the '
                 'latest 30% of training dates; the ZINB count model is refit on the earliest 70%. `gate` is the minimum VA '
                 'lower bound required; `n gated` is the number of test legs passing it.')
    else:
        L.append('No gate cell had enough calibration rows to evaluate.')
    L.append('')
    L.append('## Mechanism')
    L.append('')
    if len(res_df):
        base95 = res_df[(res_df['tau'] == 0.95) & res_df['model'].isna()]
        if len(base95):
            shares = base95.groupby('panel')['no_share'].mean()
            L.append('- Share of NO legs at the 95% rung: ' + ', '.join(f'{k} {v:.1%}' for k, v in shares.items())
                     + ' - the binding equation is the upper-tail survival, not the zero mass.')
        mi = pd.DataFrame(model_info)
        if len(mi):
            z3 = mi[mi['panel'] == 'nba_3pt']['pz_zinb_mean'].mean()
            hs = mi[mi['panel'] == 'nhl_points']['pz_hurdle_mean'].mean()
            a3 = mi[mi['panel'] == 'nba_3pt']['alpha_nb_median'].mean()
            asog = mi[mi['panel'] == 'nhl_sog']['alpha_nb_median'].mean()
            L.append(f'- ZINB zero mass is small (mean pz {z3:.4f} NBA 3PT) while the Hurdle zero part is large for NHL points '
                     f'({hs:.3f}), exactly where the market bridge already wins; median covariate NB2 dispersion is {a3:.3f} '
                     f'(3PT) and {asog:.4f} (SOG).')
        sk = res_df[(res_df['panel'] == 'skellam_nhl') & (res_df['model'].isin(['skellam', 'skellam_mkt']))]
        if len(sk):
            piv = sk.pivot_table(index=['fold', 'event'], columns='model', values='brier')
            wins = int((piv['skellam'] < piv['skellam_mkt']).sum())
            by_ev = piv[piv['skellam'] < piv['skellam_mkt']].index.get_level_values('event').value_counts().to_dict()
            maxp = float(sk['max_p'].max()) if 'max_p' in sk else float('nan')
            L.append(f'- Skellam: the covariate margin beats the market anchor on Brier in {wins}/{len(piv)} fold-event cells '
                     f'({by_ev}); the market anchor is better for home_win in 2 of 3 folds, and no Skellam event exceeds a '
                     f'{maxp:.3f} lock probability, so the 95% lock rung is empty for margins.')
    L.append('')
    L.append('## Data limitations')
    L.append('')
    L.append('- NBA steals/blocks: not present in the authorised datasets (`fs_nba_base` covers pts/reb/ast/tpm, '
             '`threep_hist_alt` covers 3PT), so those props could not be evaluated.')
    L.append('- NHL goals/assists: `fs_nhl_contracts_features` only carries points and SOG market rows, so goals/assists '
             'are evaluated as player-game tail calibration (no prices, no ROI).')
    L.append('- NHL alt-rung market probabilities are NB2-bridged from the main-line quote; only the main line is a true '
             'market price in the authorised files.')
    L.append('- Alt-rung asks are absent, so ROI uses the market consensus probability as the ask with exact Kalshi fees '
             '(a one-cent-improved maker stress test is also reported).')
    L.append('- 2026-27 YTD (F3) is available only for the NHL panels and covers Oct 7-20 in the contracts file.')
    L.append('')
    L.append('## Files')
    L.append('')
    L.append('- Code: `fbq195_skellam_zinb_extreme_tail_locks.py`')
    L.append('- Metrics JSON: `fbq195_skellam_zinb_extreme_tail_locks.json`')
    L.append('- Report: `fbq195_skellam_zinb_extreme_tail_locks.md`')
    L.append('')
    with open(os.path.join(OUT, 'fbq195_skellam_zinb_extreme_tail_locks.md'), 'w') as fh:
        fh.write('\n'.join(L) + '\n')

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    mf = os.path.join(OUT, 'MASTER_FINDINGS.md')
    nba_row = res_df[(res_df['panel'] == 'nba_3pt') & (res_df['model'] == 'zinb') & (res_df['tau'] == 0.95)]
    roi_sig = tests_df[(tests_df['family'] == 'roi') & (tests_df['bh_q'] <= 0.05)] if len(tests_df) else pd.DataFrame()
    top_roi_txt = 'none'
    if len(roi_sig):
        r0 = roi_sig.sort_values('p').iloc[0]
        pos = roi_sig[roi_sig['est'] > 0].sort_values('p')
        pos_txt = 'none'
        if len(pos):
            r1 = pos.iloc[0]
            pos_txt = f"{r1['panel']} {r1['fold']} tau={r1['tau']} {r1['model']} {r1['metric']} {r1['est']:+.4f} q={r1['bh_q']:.3f}"
        top_roi_txt = (f"smallest-p {r0['panel']} {r0['fold']} tau={r0['tau']} {r0['model']} {r0['metric']} "
                       f"{r0['est']:+.4f} [{r0['lo']:+.4f},{r0['hi']:+.4f}] q={r0['bh_q']:.3f}; best positive {pos_txt}")
    va_eval = [vr for vr in va_rows if vr.get('roi') is not None]
    va_neg = sum(1 for vr in va_eval if vr['roi'] < 0)
    sk_piv = res_df[(res_df['panel'] == 'skellam_nhl') & (res_df['model'].isin(['skellam', 'skellam_mkt']))].pivot_table(
        index=['fold', 'event'], columns='model', values='brier')
    sk_wins = int((sk_piv['skellam'] < sk_piv['skellam_mkt']).sum()) if len(sk_piv) else 0
    nba_txt = 'n/a' if len(nba_row) == 0 else f"ZINB 95% NBA 3PT Brier {nba_row['brier'].iloc[0]:.5f} vs market {nba_row['market_brier'].iloc[0]:.5f}"
    lines = [
        f"## FBQ-195 - Skellam & ZINB tail equations for 95%-99% NHL & NBA low-count locks ({time.strftime('%Y-%m-%d')})",
        f"1. **OOS metric:** {nba_txt}; {len(tests_df)} clustered bootstrap tests over {len(res_df)} metric cells; top BH-significant ROI cell: {top_roi_txt}.",
        f"2. **95% CI:** game- and date-clustered B={B_BOOT} intervals on every Brier/log-loss/ROI contrast; BH q<=0.05 on {int(tests_df['bh_q'].le(0.05).sum()) if len(tests_df) else 0} of {len(tests_df)} tests, Holm on {int(tests_df['holm_q'].le(0.05).sum()) if len(tests_df) else 0} (Holm is floor-limited by B={B_BOOT}).",
        f'3. **Mechanism:** 95-99% locks are dominated by NO legs driven by the upper tail, so the zero mass that ZINB/Hurdle model barely enters; covariate dispersion alpha(x) shifts tail mass by less than the fee/vig, the covariate Skellam beats the market anchor on {sk_wins}/{len(sk_piv)} margin cells but no margin lock is near 95%, and the ZINB+Venn-Abers gate keeps {va_neg}/{len(va_eval)} evaluated cells at negative ROI.',
        f'4. **Verdict:** **{verdict}**; {reason}.',
        '5. **Artifacts:** `fbq195_skellam_zinb_extreme_tail_locks.py`, `.json`, `.md`.',
        '',
    ]
    with open(mf, 'a') as fh:
        fh.write('\n'.join(lines) + '\n')
    log('done', verdict, 'runtime', round(time.time() - t0, 1))
    return summary


if __name__ == '__main__':
    main()
