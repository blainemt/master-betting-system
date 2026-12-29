#!/usr/bin/env python3
"""FBQ-021: Seasonal Calendar Regimes (early / mid / late / postseason).

Read-only study.  Inputs are existing derived parquet panels in this folder plus
a strictly read-only (mode=ro) query of data/odds_hist.db for book vig/spread
width by calendar regime.  All outputs are written under this folder only.

Season-by-season walk-forward: for each test season every model / calibration
is fit on strictly earlier seasons only.  Nov 28-29 are excluded everywhere.
Date- and game-clustered bootstrap 95% CIs; BH and Holm across all tests;
fee-adjusted ROI uses the Kalshi taker fee ceil(0.07*p*(1-p)*100)/100.
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
DB = '/workspace/master-betting/data/odds_hist.db'
SEED = 20261216
DRAWS = 400
FEE_RATE = 0.07


def fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-10) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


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
    if pd.isna(o):
        return None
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


def boot_cell(df, cluster_col, resid, net=None, cost=None, seed=SEED, draws=DRAWS):
    """Cluster bootstrap for mean residual (edge) and net/cost ROI ratio."""
    cols = [cluster_col, resid] + ([net, cost] if net is not None else [])
    x = df[cols].dropna()
    if x.empty:
        return None
    has_roi = net is not None and cost is not None
    agg = {'residual': (resid, 'sum'), 'n': (resid, 'size')}
    if has_roi:
        agg.update({'net': (net, 'sum'), 'cost': (cost, 'sum')})
    g = x.groupby(cluster_col, sort=False).agg(**agg)
    sums = g[['residual', 'n']].to_numpy(float)
    roi_sums = g[['net', 'cost']].to_numpy(float) if has_roi else None
    G = len(sums)
    rng = np.random.default_rng(seed)
    b_edge = np.empty(draws)
    b_roi = np.empty(draws) if has_roi else None
    for lo in range(0, draws, 50):
        hi = min(lo + 50, draws)
        ix = rng.integers(0, G, size=(hi - lo, G))
        sampled = sums[ix].sum(axis=1)
        b_edge[lo:hi] = sampled[:, 0] / np.maximum(sampled[:, 1], 1.0)
        if has_roi:
            sr = roi_sums[ix].sum(axis=1)
            b_roi[lo:hi] = sr[:, 0] / np.maximum(sr[:, 1], 1e-12)
    edge = float(x[resid].mean())
    out = {
        'n': int(len(x)),
        'clusters': int(G),
        'edge_pp': 100.0 * edge,
        'edge_ci_pp': [float(v) for v in np.percentile(b_edge * 100, [2.5, 97.5])],
        'p_edge': p_value(edge, b_edge),
    }
    if has_roi and x[cost].sum() > 0:
        roi = float(x[net].sum() / x[cost].sum())
        out.update({
            'roi_pct': 100.0 * roi,
            'roi_ci_pct': [float(v) for v in np.percentile(b_roi * 100, [2.5, 97.5])],
            'p_roi': p_value(roi, b_roi),
        })
    return out


def boot_contrast(df, cluster_col, resid, group_col, seed=SEED, draws=DRAWS,
                  net=None, cost=None):
    """Cluster bootstrap difference in mean residual / ROI between group=1 and group=0."""
    cols = [cluster_col, resid, group_col] + ([net, cost] if net is not None else [])
    x = df[cols].dropna()
    if x.empty:
        return None
    has_roi = net is not None and cost is not None
    agg = {'r1': (resid, lambda s: s[x.loc[s.index, group_col] == 1].sum()),
           'n1': (resid, lambda s: (x.loc[s.index, group_col] == 1).sum()),
           'r0': (resid, lambda s: s[x.loc[s.index, group_col] == 0].sum()),
           'n0': (resid, lambda s: (x.loc[s.index, group_col] == 0).sum())}
    if has_roi:
        agg.update({'p1': (net, lambda s: s[x.loc[s.index, group_col] == 1].sum()),
                    'c1': (cost, lambda s: s[x.loc[s.index, group_col] == 1].sum()),
                    'p0': (net, lambda s: s[x.loc[s.index, group_col] == 0].sum()),
                    'c0': (cost, lambda s: s[x.loc[s.index, group_col] == 0].sum())})
    g = x.groupby(cluster_col, sort=False).agg(**agg)
    arr = g[['r1', 'n1', 'r0', 'n0']].to_numpy(float)
    G = len(arr)
    rng = np.random.default_rng(seed)
    b_diff = np.empty(draws)
    b_roi = np.empty(draws) if has_roi else None
    for lo in range(0, draws, 50):
        hi = min(lo + 50, draws)
        ix = rng.integers(0, G, size=(hi - lo, G))
        s = arr[ix].sum(axis=1)
        m1 = s[:, 0] / np.maximum(s[:, 1], 1.0)
        m0 = s[:, 2] / np.maximum(s[:, 3], 1.0)
        b_diff[lo:hi] = m1 - m0
        if has_roi:
            sr = g[['p1', 'c1', 'p0', 'c0']].to_numpy(float)[ix].sum(axis=1)
            roi1 = sr[:, 0] / np.maximum(sr[:, 1], 1e-12)
            roi0 = sr[:, 2] / np.maximum(sr[:, 3], 1e-12)
            b_roi[lo:hi] = roi1 - roi0
    a = x[x[group_col] == 1]
    b = x[x[group_col] == 0]
    diff = float(a[resid].mean() - b[resid].mean())
    out = {
        'n_group1': int(len(a)), 'n_group0': int(len(b)),
        'edge_diff_pp': 100.0 * diff,
        'edge_diff_ci_pp': [float(v) for v in np.percentile(b_diff * 100, [2.5, 97.5])],
        'p_edge_diff': p_value(diff, b_diff),
    }
    if has_roi and a[cost].sum() > 0 and b[cost].sum() > 0:
        r1 = float(a[net].sum() / a[cost].sum())
        r0 = float(b[net].sum() / b[cost].sum())
        out.update({'roi_group1_pct': 100.0 * r1, 'roi_group0_pct': 100.0 * r0,
                    'roi_diff_pct': 100.0 * (r1 - r0),
                    'roi_diff_ci_pct': [float(v) for v in np.percentile(b_roi * 100, [2.5, 97.5])],
                    'p_roi_diff': p_value(r1 - r0, b_roi)})
    return out


def logistic_cluster(y, x, clusters):
    """Logistic y ~ 1 + x with date-cluster robust SEs (sandwich)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    cl = np.asarray(clusters).astype(str)
    X = np.column_stack([np.ones(len(y)), x])
    # drop non-finite
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y, X, cl = y[ok], X[ok], cl[ok]
    if len(y) < 30 or np.unique(y).size < 2:
        return None
    beta = np.array([0.0, 1.0])
    for _ in range(30):
        eta = np.clip(X @ beta, -12, 12)
        mu = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(mu * (1.0 - mu), 1e-9)
        z = eta + (y - mu) / w
        XtW = X.T * w
        H = XtW @ X
        try:
            beta_new = np.linalg.solve(H, XtW @ z)
        except np.linalg.LinAlgError:
            return None
        if np.max(np.abs(beta_new - beta)) < 1e-8:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(X @ beta, -12, 12)
    mu = 1.0 / (1.0 + np.exp(-eta))
    w = np.maximum(mu * (1.0 - mu), 1e-9)
    H = (X.T * w) @ X
    try:
        Hinv = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        return None
    uniq, inv = np.unique(cl, return_inverse=True)
    G = len(uniq)
    score = X * (y - mu)[:, None]
    S = np.zeros((G, 2))
    np.add.at(S, inv, score)
    meat = S.T @ S
    scale = (G / max(G - 1, 1)) * ((len(y) - 1) / max(len(y) - 2, 1))
    cov = scale * (Hinv @ meat @ Hinv)
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    return {
        'intercept': float(beta[0]), 'slope': float(beta[1]),
        'se_intercept': float(se[0]), 'se_slope': float(se[1]),
        'p_intercept': float(math.erfc(abs(beta[0] / se[0]) / math.sqrt(2))) if se[0] > 0 else 1.0,
        'p_slope_eq_1': float(math.erfc(abs((beta[1] - 1.0) / se[1]) / math.sqrt(2))) if se[1] > 0 else 1.0,
        'n': int(len(y)), 'clusters': int(G),
    }


def assign_regimes_dates(dates, seasons, sport):
    """Chronological within-season date-rank fraction -> early/mid/late(/postseason)."""
    dates = pd.to_datetime(dates, errors='coerce').dt.normalize()
    out_frac = pd.Series(np.nan, index=dates.index, dtype=float)
    out_reg = pd.Series(pd.Series([None] * len(dates), index=dates.index, dtype=object))
    for s in pd.Series(seasons).dropna().unique():
        m = pd.Series(seasons, index=dates.index) == s
        d = dates[m].dropna()
        if d.empty:
            continue
        uniq = np.sort(d.unique())
        n = len(uniq)
        # A short partial season window (e.g. NHL 2026-27 through Oct 20) is
        # early-season only; do not chop it into artificial mid/late cells.
        span_days = (pd.Timestamp(uniq[-1]) - pd.Timestamp(uniq[0])).days if n else 0
        if n < 40 and span_days < 75:
            out_frac.loc[m] = 0.05
            tmp = pd.Series('early', index=d.index)
            out_reg.loc[tmp.index] = tmp
            continue
        rank = {v: i for i, v in enumerate(uniq)}
        frac = d.map(rank) / max(n - 1, 1)
        out_frac.loc[m] = dates.loc[m].map(rank) / max(n - 1, 1)
        if sport == 'NCAAB':
            reg = np.where(frac <= 0.20, 'early',
                           np.where(frac <= 0.75, 'mid',
                                    np.where(frac < 0.90, 'late', 'postseason')))
        else:
            reg = np.where(frac <= 0.20, 'early',
                           np.where(frac <= 0.75, 'mid', 'late'))
        tmp = pd.Series(reg, index=frac.index)
        out_reg.loc[tmp.index] = tmp
    return out_frac, out_reg


def season_key_from_dates(dates, sport):
    """Season label: NBA/NHL/NCAAB calendar starting year; NFL season starting year."""
    d = pd.to_datetime(dates, errors='coerce')
    yr = d.dt.year
    mo = d.dt.month
    if sport == 'NCAAB':
        start = np.where(mo >= 8, yr, yr - 1)
    else:
        start = np.where(mo >= 8, yr, yr - 1)
    return pd.Series(start, index=d.index).astype(int)


def standardize_season_labels(sport, seasons):
    s = pd.Series(seasons).astype(str)
    return s


def add_side_rows(frame, date_col, gid_col, season_col, p_over_col, ask_over_col,
                  ask_under_col, hit_over_col, sport, extra_cols=None):
    """Build canonical long frame with one row per prop line (over side only) plus helpers."""
    d = frame.copy()
    d['date'] = pd.to_datetime(d[date_col], errors='coerce').dt.normalize()
    d = d[d['date'].notna()]
    md = d['date'].dt.strftime('%m-%d')
    d = d[~md.isin(['11-28', '11-29'])].copy()
    d['season'] = d[season_col].astype(str)
    frac, reg = assign_regimes_dates(d['date'], d['season'], sport)
    d['season_frac'] = frac
    d['regime'] = reg
    d['p_over'] = pd.to_numeric(d[p_over_col], errors='coerce')
    d['ask_over'] = pd.to_numeric(d[ask_over_col], errors='coerce')
    d['ask_under'] = pd.to_numeric(d[ask_under_col], errors='coerce')
    d['hit_over'] = pd.to_numeric(d[hit_over_col], errors='coerce')
    d['p_under'] = 1.0 - d['p_over']
    d['hit_under'] = 1.0 - d['hit_over']
    return d


def market_metrics(d, sport, season, regime, side="over", include_roi=True):
    """Main-line calibration, under-bias / over-bias, and always-side fee ROI."""
    p_col = f'p_{side}'
    h_col = f'hit_{side}'
    a_col = f'ask_{side}'
    z = d[['date', 'gid', p_col, h_col, a_col]].copy()
    z = z.replace([np.inf, -np.inf], np.nan).dropna(subset=[p_col, h_col])
    z = z[(z[p_col] > 0) & (z[p_col] < 1)]
    if len(z) < 50:
        return None
    z['resid'] = z[h_col].astype(float) - z[p_col].astype(float)
    has_roi = include_roi and z[a_col].notna().all()
    if has_roi:
        z['cost'] = z[a_col].astype(float) + fee(z[a_col].astype(float))
        z['net'] = z[h_col].astype(float) - z['cost']
    stats = boot_cell(z, 'date', 'resid',
                      'net' if has_roi else None, 'cost' if has_roi else None,
                      seed=SEED + len(z) + sum(map(ord, str(regime) + str(side) + str(season))))
    if stats is None:
        return None
    row = {
        'sport': sport, 'season': str(season), 'regime': str(regime), 'side': side,
        'n': stats['n'], 'games': int(z['gid'].nunique()), 'dates': stats['clusters'],
        'date_min': z['date'].min().strftime('%Y-%m-%d'),
        'date_max': z['date'].max().strftime('%Y-%m-%d'),
        'fair_probability': float(z[p_col].mean()), 'hit_rate': float(z[h_col].mean()),
        'bias_pp': stats['edge_pp'], 'bias_ci_pp': stats['edge_ci_pp'],
        'p_bias': stats['p_edge'],
    }
    if has_roi and 'roi_pct' in stats:
        row.update({'roi_pct': stats['roi_pct'], 'roi_ci_pct': stats['roi_ci_pct'],
                    'p_roi': stats['p_roi']})
    cal = logistic_cluster(z[h_col].to_numpy(float), logit(z[p_col].to_numpy(float)),
                           z['date'])
    if cal:
        row.update({'calib_intercept': cal['intercept'], 'calib_slope': cal['slope'],
                    'calib_se_intercept': cal['se_intercept'],
                    'calib_se_slope': cal['se_slope'],
                    'p_calib_intercept': cal['p_intercept'],
                    'p_calib_slope_eq1': cal['p_slope_eq_1']})
    return row


def add_test(tests, test_id, family, p, **extra):
    if p is not None and np.isfinite(p):
        rec = {'test': test_id, 'family': family, 'p': float(p)}
        rec.update(extra)
        tests.append(rec)


# ---------------------------------------------------------------------------
# odds_hist.db read-only: vig / hold and cross-book dispersion by regime
# ---------------------------------------------------------------------------
def american_to_prob(x):
    x = np.asarray(x, dtype=float)
    return np.where(x > 0, 100.0 / (x + 100.0), (-x) / ((-x) + 100.0))


def odds_hist_market_stats():
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    q = """select sport, event_id, commence_time, book, market, player, line,
                  snapshot_ts, over_price, under_price from prop_lines"""
    raw = pd.read_sql(q, con)
    con.close()
    raw['date'] = pd.to_datetime(raw['commence_time'], errors='coerce', utc=True).dt.tz_convert(None).dt.normalize()
    raw = raw[raw['date'].notna()].copy()
    raw = raw[~raw['date'].dt.strftime('%m-%d').isin(['11-28', '11-29'])]
    sport_map = {'basketball_nba': 'NBA', 'icehockey_nhl': 'NHL',
                 'americanfootball_nfl': 'NFL'}
    raw['sport'] = raw['sport'].map(sport_map)
    raw = raw[raw['sport'].notna()].copy()
    raw['season'] = raw['sport'].map(lambda s: None)
    for sp in ['NBA', 'NHL', 'NFL']:
        m = raw['sport'] == sp
        # season start year (Aug cutoff)
        y = raw.loc[m, 'date'].dt.year
        mo = raw.loc[m, 'date'].dt.month
        sy = np.where(mo >= 8, y, y - 1)
        if sp == 'NBA':
            # NBA 2023-24 etc.
            raw.loc[m, 'season'] = pd.Series(sy, index=raw.index[m]).map(lambda v: f'{int(v)}-{str(int(v)+1)[-2:]}')
        elif sp == 'NHL':
            raw.loc[m, 'season'] = pd.Series(sy, index=raw.index[m]).map(lambda v: f'{int(v)}-{str(int(v)+1)[-2:]}')
        else:
            raw.loc[m, 'season'] = pd.Series(sy, index=raw.index[m]).astype(str)
    # compute regime within sport+season grouped by composite key
    raw['frac'] = np.nan
    raw['regime'] = None
    for (sp, sea), g in raw.groupby(['sport', 'season'], sort=False):
        f, r = assign_regimes_dates(g['date'], pd.Series([sea] * len(g), index=g.index), sp)
        raw.loc[g.index, 'frac'] = f
        raw.loc[g.index, 'regime'] = r
    p_over_raw = american_to_prob(raw['over_price'].to_numpy(float))
    p_under_raw = american_to_prob(raw['under_price'].to_numpy(float))
    raw['p_over_raw'] = p_over_raw
    raw['p_under_raw'] = p_under_raw
    raw['overround'] = p_over_raw + p_under_raw - 1.0
    raw['p_over_nv'] = p_over_raw / np.maximum(p_over_raw + p_under_raw, 1e-9)
    raw = raw[(raw['overround'] > -0.05) & (raw['overround'] < 0.5)].copy()
    # latest snapshot per event/book/player/market/line
    key_cols = ['sport', 'event_id', 'book', 'market', 'player', 'line']
    raw = raw.sort_values('snapshot_ts').drop_duplicates(key_cols, keep='last')
    # cross-book dispersion per event/player/market/line
    grp = raw.groupby(['sport', 'season', 'regime', 'event_id', 'market', 'player', 'line'], sort=False)
    disp = grp['p_over_nv'].agg(['std', 'count', 'max', 'min']).reset_index()
    disp['range'] = disp['max'] - disp['min']
    disp_agg = disp.groupby(['sport', 'season', 'regime'], as_index=False).agg(
        cross_book_n=('count', 'size'),
        cross_book_std=('std', 'mean'),
        cross_book_range=('range', 'mean'),
        books_per_market=('count', 'mean'))
    raw['asym'] = (raw['p_over_raw'] - raw['p_under_raw']).abs()
    agg = raw.groupby(['sport', 'season', 'regime'], as_index=False).agg(
        n_quotes=('overround', 'size'),
        events=('event_id', 'nunique'),
        dates=('date', 'nunique'),
        mean_overround=('overround', 'mean'),
        median_overround=('overround', 'median'),
        mean_vig_asym=('asym', 'mean'),
    )
    agg = agg.merge(disp_agg, on=['sport', 'season', 'regime'], how='left')
    return agg.to_dict(orient='records')


# ---------------------------------------------------------------------------
# Walk-forward market-anchored model (shrinkage / prior features)
# ---------------------------------------------------------------------------
def run_walkforward_model(d, sport, feature_cols, min_edge=0.02):
    """Walk-forward logistic model: y~market+prior features, fit on prior seasons."""
    rows = []
    test_frames = []
    seasons = sorted(d['season'].dropna().unique())
    for test_season in seasons[1:]:
        test_season = str(test_season)
        train = d[d['season'] < test_season].copy()
        test = d[d['season'] == test_season].copy()
        if len(train) < 200 or len(test) < 50:
            continue
        feat = []
        Xtr = pd.DataFrame(index=train.index)
        Xte = pd.DataFrame(index=test.index)
        base_cols = ['logit_market'] + feature_cols
        Xtr['logit_market'] = logit(train['p_over'].to_numpy(float))
        Xte['logit_market'] = logit(test['p_over'].to_numpy(float))
        for c in feature_cols:
            if c not in train.columns:
                continue
            vtr = pd.to_numeric(train[c], errors='coerce').replace([np.inf, -np.inf], np.nan)
            if vtr.notna().mean() < 0.2 or vtr.nunique() < 2:
                continue
            vte = pd.to_numeric(test[c], errors='coerce').replace([np.inf, -np.inf], np.nan)
            Xtr[c] = vtr
            Xte[c] = vte
            feat.append(c)
        if not feat:
            continue
        pipe = Pipeline([
            ('impute', SimpleImputer(strategy='median')),
            ('scale', StandardScaler()),
            ('lr', LogisticRegression(C=0.5, max_iter=500)),
        ])
        pipe.fit(Xtr[base_cols], train['hit_over'].astype(int).to_numpy())
        pmod = pipe.predict_proba(Xte[base_cols])[:, 1]
        test['p_model_over'] = pmod
        test['logit_market'] = Xte['logit_market']
        test['model_edge_over'] = test['p_model_over'] - test['p_over']
        test['model_abs_edge'] = test['model_edge_over'].abs()
        test['model_pick_over'] = (test['model_edge_over'] > 0).astype(int)
        # realized chosen-side hit / fair / ask
        test['pick_hit'] = np.where(test['model_pick_over'] == 1, test['hit_over'], test['hit_under'])
        test['pick_fair'] = np.where(test['model_pick_over'] == 1, test['p_over'], test['p_under'])
        test['pick_ask'] = np.where(test['model_pick_over'] == 1, test['ask_over'], test['ask_under'])
        test['pick_resid'] = test['pick_hit'] - test['pick_fair']
        test['pick_brier_model'] = (test['pick_hit'] - np.where(
            test['model_pick_over'] == 1, test['p_model_over'], 1 - test['p_model_over'])) ** 2
        test['market_brier'] = (test['hit_over'] - test['p_over']) ** 2
        test['model_brier'] = (test['hit_over'] - test['p_model_over']) ** 2
        # bet filter: fixed predeclared edge >= min_edge
        bet = test[test['model_abs_edge'] >= min_edge].copy()
        if len(bet):
            ask = bet['pick_ask'].astype(float)
            bet = bet[ask.notna() & (ask > 0) & (ask < 1)].copy()
            bet['cost'] = bet['pick_ask'].astype(float) + fee(bet['pick_ask'].astype(float))
            bet['net'] = bet['pick_hit'].astype(float) - bet['cost']
            bet['resid'] = bet['pick_hit'].astype(float) - bet['pick_fair'].astype(float)
            bet['brier_model'] = bet['model_brier']
            bet['brier_market'] = bet['market_brier']
        bet['test_season'] = test_season
        bet['sport'] = sport
        test_frames.append(bet)
        # per test-season x regime metrics
        for regime in sorted(test['regime'].dropna().unique()):
            sub = test[test['regime'] == regime]
            bsub = bet[bet['regime'] == regime]
            if len(sub) < 50:
                continue
            brier_diff = float((sub['model_brier'] - sub['market_brier']).mean())
            row = {
                'sport': sport, 'test_season': test_season, 'regime': regime,
                'n': int(len(sub)), 'dates': int(sub['date'].nunique()),
                'brier_model': float(sub['model_brier'].mean()),
                'brier_market': float(sub['market_brier'].mean()),
                'brier_diff_model_minus_market': brier_diff,
                'features': len(feat) + 1,
            }
            if len(bsub) >= 50:
                stats = boot_cell(bsub, 'date', 'resid', 'net', 'cost',
                                  seed=SEED + len(bsub) + sum(map(ord, sport + regime + test_season)))
                if stats:
                    row['bet_n'] = stats['n']
                    row['bet_edge_pp'] = stats['edge_pp']
                    row['bet_edge_ci_pp'] = stats['edge_ci_pp']
                    row['p_bet_edge'] = stats['p_edge']
                    if 'roi_pct' in stats:
                        row['bet_roi_pct'] = stats['roi_pct']
                        row['bet_roi_ci_pct'] = stats['roi_ci_pct']
                        row['p_bet_roi'] = stats['p_roi']
            rows.append(row)
    bets_all = pd.concat(test_frames, ignore_index=True) if test_frames else pd.DataFrame()
    return rows, bets_all


def brier_diff_stats(df, seed=SEED):
    """Date-clustered bootstrap CI/p for mean(model_brier - market_brier)."""
    z = df[['date', 'model_brier', 'market_brier']].dropna().copy()
    if len(z) < 50:
        return None
    z['diff'] = z['model_brier'] - z['market_brier']
    stats = boot_cell(z, 'date', 'diff', seed=seed)
    return stats


def pooled_model_summary(bets, sport):
    rows = []
    if bets is None or bets.empty:
        return rows, []
    tests = []
    for regime in sorted(bets['regime'].dropna().unique()):
        sub = bets[bets['regime'] == regime]
        if len(sub) < 50:
            continue
        bd = brier_diff_stats(sub, seed=SEED + len(sub) + sum(map(ord, sport + regime)))
        stats = boot_cell(sub, 'date', 'resid', 'net', 'cost',
                          seed=SEED + len(sub) + sum(map(ord, sport + regime + 'bet')))
        row = {
            'sport': sport, 'regime': regime, 'n_bets': int(len(sub)),
            'dates': int(sub['date'].nunique()),
            'edge_pp': stats['edge_pp'] if stats else None,
            'edge_ci_pp': stats['edge_ci_pp'] if stats else None,
            'p_edge': stats['p_edge'] if stats else None,
            'roi_pct': stats.get('roi_pct') if stats else None,
            'roi_ci_pct': stats.get('roi_ci_pct') if stats else None,
            'p_roi': stats.get('p_roi') if stats else None,
            'brier_diff_model_minus_market': bd['edge_pp'] / 100.0 if bd else None,
            'brier_diff_ci': ([v / 100.0 for v in bd['edge_ci_pp']] if bd else None),
            'p_brier_diff': bd['p_edge'] if bd else None,
        }
        rows.append(row)
        if stats:
            add_test(tests, f'{sport}_model_bet_edge_{regime}', 'model_edge',
                     stats['p_edge'], metric='edge_pp', value=stats['edge_pp'],
                     ci=stats['edge_ci_pp'], n=stats['n'])
            if 'p_roi' in stats:
                add_test(tests, f'{sport}_model_bet_roi_{regime}', 'model_roi',
                         stats['p_roi'], metric='roi_pct', value=stats['roi_pct'],
                         ci=stats['roi_ci_pct'], n=stats['n'])
        if bd:
            add_test(tests, f'{sport}_model_brier_diff_{regime}', 'model_brier',
                     bd['p_edge'], metric='brier_diff', value=bd['edge_pp'] / 100.0,
                     ci=[v / 100.0 for v in bd['edge_ci_pp']], n=bd['n'])
    return rows, tests


# ---------------------------------------------------------------------------
# Main study pieces
# ---------------------------------------------------------------------------
def process_nba(tests):
    nba = pd.read_parquet(ROOT / 'fs_nba_base.parquet')
    nba = add_side_rows(nba, 'date_et', 'gid', 'season', 'nv_over', 'best_po',
                        'best_pu', 'over', 'NBA')
    nba = nba.replace([np.inf, -np.inf], np.nan)
    nba = nba[nba['p_over'].notna() & nba['hit_over'].notna() &
              nba['ask_over'].notna() & nba['ask_under'].notna()].copy()
    nba = nba[(nba['p_over'] > 0) & (nba['p_over'] < 1) & nba['hit_over'].isin([0, 1])].copy()

    regime_rows = []
    for season in sorted(nba['season'].unique()):
        fold = nba[nba['season'] == season]
        for regime in sorted(fold['regime'].dropna().unique()):
            sub = fold[fold['regime'] == regime]
            for side in ('over', 'under'):
                r = market_metrics(sub, 'NBA', season, regime, side=side)
                if r:
                    regime_rows.append(r)
    # pooled across seasons per regime (date-clustered)
    for regime in sorted(nba['regime'].dropna().unique()):
        sub = nba[nba['regime'] == regime]
        for side in ('over', 'under'):
            r = market_metrics(sub, 'NBA', 'POOLED', regime, side=side)
            if r:
                regime_rows.append(r)

    # walk-forward model features
    feats = ['n_prior', 'z_mean', 'mean_stat', 'sd_stat', 'cv', 'prior_over_main',
             'min_mean', 'pct_min24', 'pct_min20', 'p_min_lt24', 'p_min_lt20',
             'rest_days', 'b2b', 'three_in_four', 'four_in_six', 'travel_miles',
             'tz_shift', 'opp_rest_days', 'opp_b2b', 'spread_proxy_home', 'home']
    model_rows, bets = run_walkforward_model(nba, 'NBA', feats)
    pooled_rows, model_tests = pooled_model_summary(bets, 'NBA')
    tests.extend(model_tests)
    for row in regime_rows:
        add_test(tests, f"NBA_{row['season']}_{row['regime']}_{row['side']}_bias",
                 'main_bias', row.get('p_bias'),
                 metric='bias_pp', value=row.get('bias_pp'),
                 ci=row.get('bias_ci_pp'), n=row.get('n'))
        if 'p_roi' in row:
            add_test(tests, f"NBA_{row['season']}_{row['regime']}_{row['side']}_roi",
                     'main_roi', row['p_roi'], metric='roi_pct', value=row.get('roi_pct'),
                     ci=row.get('roi_ci_pct'), n=row.get('n'))

    # NBA alt-line tail error: p_implied >= 0.90
    alt_rows = []
    alt_tests = []
    for side, maxk in [('yes', 6), ('no', 8)]:
        long = []
        for k in range(1, maxk + 1):
            h = f'hit_{side}_{k}'
            p = f'p_implied_{side}_{k}'
            if h not in nba.columns or p not in nba.columns:
                continue
            z = nba[['date', 'gid', 'season', 'regime', h, p]].copy()
            z = z.rename(columns={h: 'hit', p: 'p'}).replace([np.inf, -np.inf], np.nan)
            z = z.dropna(subset=['hit', 'p', 'regime'])
            z = z[(z['p'] >= 0.90) & (z['p'] < 1) & z['hit'].isin([0, 1])]
            if len(z):
                z['rung'] = k
                long.append(z)
        if not long:
            continue
        allz = pd.concat(long, ignore_index=True)
        allz['resid'] = allz['hit'] - allz['p']
        for key, sub in [('ALL', allz)] + [(r, allz[allz['regime'] == r]) for r in sorted(allz['regime'].unique())]:
            if len(sub) < 50:
                continue
            stats = boot_cell(sub, 'date', 'resid', seed=SEED + len(sub) + sum(map(ord, side + key)))
            if not stats:
                continue
            row = {
                'sport': 'NBA', 'alt_side': side, 'slice': key,
                'n': stats['n'], 'dates': stats['clusters'],
                'mean_p': float(sub['p'].mean()), 'hit_rate': float(sub['hit'].mean()),
                'tail_error_pp': stats['edge_pp'], 'tail_error_ci_pp': stats['edge_ci_pp'],
                'p_tail_error': stats['p_edge'],
                'price_source': 'translated main-line implied probability; no alt ask',
            }
            alt_rows.append(row)
            add_test(alt_tests, f'NBA_alt_{side}_{key}_tail_error', 'alt_tail',
                     stats['p_edge'], metric='tail_error_pp', value=stats['edge_pp'],
                     ci=stats['edge_ci_pp'], n=stats['n'])
    tests.extend(alt_tests)

    # H2: late-season minutes / tanking proxy
    h2_rows = []
    h2_tests = []
    nba['min_resid'] = pd.to_numeric(nba['min_actual'], errors='coerce') - pd.to_numeric(
        nba['min_mean'], errors='coerce')
    nba['team_rating'] = np.where(nba['home'] == 1,
                                  pd.to_numeric(nba['rating_home'], errors='coerce'),
                                  pd.to_numeric(nba['rating_away'], errors='coerce'))
    team_rating = nba['team_rating']
    late = nba[nba['regime'] == 'late'].copy()
    if len(late):
        # frozen cutoff from prior seasons; fallback global quantile if needed
        train_rating = nba[nba['season'] < late['season'].min()]['team_rating'].dropna()
        cutoff = float(np.quantile(train_rating, 0.25)) if len(train_rating) >= 200 else float(
            np.nanquantile(nba['team_rating'], 0.25))
        nba['low_rating_team'] = (nba['team_rating'] <= cutoff).astype(int)
        late = nba[nba['regime'] == 'late'].copy()
    for regime in sorted(nba['regime'].dropna().unique()):
        sub = nba[nba['regime'] == regime].dropna(subset=['min_resid'])
        if len(sub) < 50:
            continue
        stats = boot_cell(sub, 'date', 'min_resid', seed=SEED + len(sub) + sum(map(ord, str(regime))))
        row = {'metric': 'minutes_residual_min_actual_minus_prior_mean',
               'regime': regime, 'n': stats['n'], 'dates': stats['clusters'],
               'mean_minutes_resid': stats['edge_pp'] / 100.0,
               'mean_minutes_resid_ci': [v / 100.0 for v in stats['edge_ci_pp']],
               'p_minutes_resid': stats['p_edge']}
        h2_rows.append(row)
        add_test(h2_tests, f'NBA_minutes_resid_{regime}', 'h2_minutes',
                 stats['p_edge'], metric='minutes_resid', value=stats['edge_pp'] / 100.0,
                 ci=[v / 100.0 for v in stats['edge_ci_pp']], n=stats['n'])
    # late vs not-late minutes contrast
    nba['is_late'] = (nba['regime'] == 'late').astype(int)
    mres = nba[['date', 'is_late', 'min_resid']].dropna(subset=['min_resid']).copy()
    if len(mres) >= 100:
        c = boot_contrast(mres, 'date', 'min_resid', 'is_late', seed=SEED + 78)
        if c:
            h2_rows.append({'metric': 'late_minus_not_late_minutes_resid',
                            'regime': 'late_vs_other',
                            'minutes_diff': c['edge_diff_pp'] / 100.0,
                            'minutes_diff_ci': [v / 100.0 for v in c['edge_diff_ci_pp']],
                            'p_minutes_diff': c['p_edge_diff'],
                            'n_group1': c['n_group1'], 'n_group0': c['n_group0']})
            add_test(h2_tests, 'NBA_minutes_resid_late_minus_other', 'h2_minutes',
                     c['p_edge_diff'], metric='minutes_diff',
                     value=c['edge_diff_pp'] / 100.0,
                     ci=[v / 100.0 for v in c['edge_diff_ci_pp']],
                     n=c['n_group1'] + c['n_group0'])
    if len(late) >= 100:
        for side in ('under', 'over'):
            p_col = f'p_{side}'
            h_col = f'hit_{side}'
            a_col = f'ask_{side}'
            z = late[['date', 'gid', 'low_rating_team', p_col, h_col, a_col]].dropna(
                subset=['p_' + side, h_col, a_col]).copy()
            z['resid'] = z[h_col] - z[p_col]
            z['cost'] = z[a_col] + fee(z[a_col])
            z['net'] = z[h_col] - z['cost']
            con = boot_contrast(z, 'date', 'resid', 'low_rating_team',
                                seed=SEED + 77 + sum(map(ord, side)), net='net', cost='cost')
            if con:
                row = {'metric': f'late_low_rating_vs_other_{side}', 'regime': 'late',
                       'side': side, **con}
                h2_rows.append(row)
                add_test(h2_tests, f'NBA_late_low_rating_vs_other_{side}_edge', 'h2_tanking',
                         con['p_edge_diff'], metric='edge_diff_pp',
                         value=con['edge_diff_pp'], ci=con['edge_diff_ci_pp'],
                         n=con['n_group1'] + con['n_group0'])
                if 'p_roi_diff' in con:
                    add_test(h2_tests, f'NBA_late_low_rating_vs_other_{side}_roi', 'h2_tanking_roi',
                             con['p_roi_diff'], metric='roi_diff_pct',
                             value=con['roi_diff_pct'], ci=con['roi_diff_ci_pct'],
                             n=con['n_group1'] + con['n_group0'])
    tests.extend(h2_tests)
    return {
        'regime_market_stats': regime_rows,
        'walkforward_model_by_season': model_rows,
        'walkforward_model_pooled': pooled_rows,
        'alt_tail': alt_rows,
        'h2_minutes_tanking': h2_rows,
        'n_lines': int(len(nba)),
        'seasons': sorted(nba['season'].unique().tolist()),
    }


def process_nhl(tests):
    nhl = pd.read_parquet(ROOT / 'fs_nhl_contracts_features.parquet')
    nhl = nhl[nhl['modal'].eq(True) & nhl['y'].isin([0, 1]) &
              nhl['market_p'].notna() & nhl['over_decimal'].notna() &
              nhl['under_decimal'].notna()].copy()
    nhl['ask_over'] = 1.0 / pd.to_numeric(nhl['over_decimal'], errors='coerce')
    nhl['ask_under'] = 1.0 / pd.to_numeric(nhl['under_decimal'], errors='coerce')
    nhl = add_side_rows(nhl, 'date', 'gid', 'season', 'market_p', 'ask_over',
                        'ask_under', 'y', 'NHL')
    nhl = nhl.replace([np.inf, -np.inf], np.nan)
    nhl = nhl[nhl['p_over'].notna() & nhl['hit_over'].notna() &
              nhl['ask_over'].notna() & nhl['ask_under'].notna()].copy()
    nhl = nhl[(nhl['p_over'] > 0) & (nhl['p_over'] < 1) & nhl['hit_over'].isin([0, 1])].copy()

    regime_rows = []
    for season in sorted(nhl['season'].unique()):
        fold = nhl[nhl['season'] == season]
        for regime in sorted(fold['regime'].dropna().unique()):
            sub = fold[fold['regime'] == regime]
            for side in ('over', 'under'):
                r = market_metrics(sub, 'NHL', season, regime, side=side)
                if r:
                    regime_rows.append(r)
    for regime in sorted(nhl['regime'].dropna().unique()):
        sub = nhl[nhl['regime'] == regime]
        for side in ('over', 'under'):
            r = market_metrics(sub, 'NHL', 'POOLED', regime, side=side)
            if r:
                regime_rows.append(r)
    feats = ['rest', 'b2b', 'three_in_four', 'tz_shift', 'travel_km', 'trip_idx',
             'homecoming', 'backup', 'goalie_b2b', 'g_workload', 'pdo10', 'sh10',
             'close_p_ml', 'close_tot', 'team_gf10', 'team_ga10', 'opp_team_gf10',
             'opp_team_ga10', 'n_prior', 'toi_prior', 'toi_prior3', 'toi_trend',
             'pp_share_prior', 'goal_rate60_prior', 'assist_rate60_prior',
             'point_rate60_prior', 'sog_rate60_prior', 'goal_rate60_career',
             'assist_rate60_career', 'point_rate60_career', 'sog_rate60_career']
    model_rows, bets = run_walkforward_model(nhl, 'NHL', feats)
    pooled_rows, model_tests = pooled_model_summary(bets, 'NHL')
    tests.extend(model_tests)
    for row in regime_rows:
        add_test(tests, f"NHL_{row['season']}_{row['regime']}_{row['side']}_bias",
                 'main_bias', row.get('p_bias'), metric='bias_pp',
                 value=row.get('bias_pp'), ci=row.get('bias_ci_pp'), n=row.get('n'))
        if 'p_roi' in row:
            add_test(tests, f"NHL_{row['season']}_{row['regime']}_{row['side']}_roi",
                     'main_roi', row['p_roi'], metric='roi_pct',
                     value=row.get('roi_pct'), ci=row.get('roi_ci_pct'), n=row.get('n'))
    return {
        'regime_market_stats': regime_rows,
        'walkforward_model_by_season': model_rows,
        'walkforward_model_pooled': pooled_rows,
        'n_lines': int(len(nhl)),
        'seasons': sorted(nhl['season'].unique().tolist()),
    }


def process_nfl(tests):
    nfl = pd.read_parquet(ROOT / 'fs_nfl_contracts_features.parquet')
    main = nfl[nfl['alt_dir'].eq('main') & nfl['y'].isin([0, 1]) &
               nfl['market_p'].notna() & nfl['over_decimal'].notna() &
               nfl['under_decimal'].notna()].copy()
    main['ask_over'] = 1.0 / pd.to_numeric(main['over_decimal'], errors='coerce')
    main['ask_under'] = 1.0 / pd.to_numeric(main['under_decimal'], errors='coerce')
    main = add_side_rows(main, 'date', 'gid', 'season', 'market_p', 'ask_over',
                         'ask_under', 'y', 'NFL')
    # NFL explicit week regimes: early weeks 1-4, mid 5-13, late >=14
    main['week_num'] = pd.to_numeric(main['week'], errors='coerce')
    main['regime'] = np.where(main['week_num'] <= 4, 'early',
                              np.where(main['week_num'] <= 13, 'mid', 'late'))
    main = main.replace([np.inf, -np.inf], np.nan)
    main = main[main['p_over'].notna() & main['hit_over'].notna() &
                main['ask_over'].notna() & main['ask_under'].notna()].copy()
    main = main[(main['p_over'] > 0) & (main['p_over'] < 1) & main['hit_over'].isin([0, 1])].copy()

    regime_rows = []
    for season in sorted(main['season'].unique()):
        fold = main[main['season'] == season]
        for regime in sorted(fold['regime'].dropna().unique()):
            sub = fold[fold['regime'] == regime]
            for side in ('over', 'under'):
                r = market_metrics(sub, 'NFL', season, regime, side=side)
                if r:
                    regime_rows.append(r)
    for regime in sorted(main['regime'].dropna().unique()):
        sub = main[main['regime'] == regime]
        for side in ('over', 'under'):
            r = market_metrics(sub, 'NFL', 'POOLED', regime, side=side)
            if r:
                regime_rows.append(r)
    feats = ['week_num', 'home_flag', 'is_favorite', 'abs_spread', 'team_rest',
             'player_rest_days', 'short_week', 'long_rest', 'season_game_num',
             'games_played_prior', 'targets_last', 'targets_ewm5', 'carries_ewm5',
             'receptions_last', 'receptions_ewm5', 'receiving_yards_last',
             'receiving_yards_ewm5', 'snap_pct_last', 'snap_pct_ewm5',
             'target_share_ewm5', 'wopr_ewm5', 'is_qb', 'is_rb', 'is_wr', 'is_te']
    model_rows, bets = run_walkforward_model(main, 'NFL', feats)
    pooled_rows, model_tests = pooled_model_summary(bets, 'NFL')
    tests.extend(model_tests)
    for row in regime_rows:
        add_test(tests, f"NFL_{row['season']}_{row['regime']}_{row['side']}_bias",
                 'main_bias', row.get('p_bias'), metric='bias_pp',
                 value=row.get('bias_pp'), ci=row.get('bias_ci_pp'), n=row.get('n'))
        if 'p_roi' in row:
            add_test(tests, f"NFL_{row['season']}_{row['regime']}_{row['side']}_roi",
                     'main_roi', row['p_roi'], metric='roi_pct',
                     value=row.get('roi_pct'), ci=row.get('roi_ci_pct'), n=row.get('n'))

    # NFL alt-line tail error with actual alt quotes (low=rung YES over, high=rung NO under)
    alt_rows = []
    alt_tests = []
    alt = nfl[nfl['alt_dir'].isin(['low', 'high']) & nfl['y'].isin([0, 1]) &
              nfl['market_p'].notna() & nfl['over_decimal'].notna() &
              nfl['under_decimal'].notna()].copy()
    alt['date'] = pd.to_datetime(alt['date'], errors='coerce').dt.normalize()
    alt = alt[alt['date'].notna()]
    alt = alt[~alt['date'].dt.strftime('%m-%d').isin(['11-28', '11-29'])]
    alt['season'] = alt['season'].astype(str)
    alt['week_num'] = pd.to_numeric(alt['week'], errors='coerce')
    alt['regime'] = np.where(alt['week_num'] <= 4, 'early',
                             np.where(alt['week_num'] <= 13, 'mid', 'late'))
    alt['p_side'] = np.where(alt['alt_dir'] == 'low', alt['market_p'].astype(float),
                             1.0 - alt['market_p'].astype(float))
    alt['hit_side'] = np.where(alt['alt_dir'] == 'low', alt['y'].astype(float),
                               1.0 - alt['y'].astype(float))
    alt['ask_side'] = np.where(alt['alt_dir'] == 'low',
                               1.0 / pd.to_numeric(alt['over_decimal'], errors='coerce'),
                               1.0 / pd.to_numeric(alt['under_decimal'], errors='coerce'))
    alt = alt[(alt['p_side'] > 0) & (alt['p_side'] < 1) & alt['ask_side'].notna()]
    alt_slices = [('ALL_ALT', alt)]
    for a in ('low', 'high'):
        alt_a = alt[alt['alt_dir'] == a]
        for r in ('early', 'mid', 'late'):
            alt_slices.append((f'{a}_{r}', alt_a[alt_a['regime'] == r]))
    for key, sub0 in alt_slices:
        # upper tail subset p>=0.75 (stored alt no-vig probabilities top out ~0.83; no p>=0.90 rows exist)
        sub = sub0 if key == 'ALL_ALT' else sub0[sub0['p_side'] >= 0.75].copy()
        if len(sub) < 50:
            continue
        sub['resid'] = sub['hit_side'] - sub['p_side']
        sub['cost'] = sub['ask_side'] + fee(sub['ask_side'])
        sub['net'] = sub['hit_side'] - sub['cost']
        stats = boot_cell(sub, 'date', 'resid', 'net', 'cost',
                          seed=SEED + len(sub) + sum(map(ord, key)))
        if not stats:
            continue
        row = {
            'sport': 'NFL', 'slice': key, 'tail_threshold': None if key == 'ALL_ALT' else 0.75,
            'n': stats['n'], 'dates': stats['clusters'],
            'mean_p': float(sub['p_side'].mean()), 'hit_rate': float(sub['hit_side'].mean()),
            'tail_error_pp': stats['edge_pp'], 'tail_error_ci_pp': stats['edge_ci_pp'],
            'p_tail_error': stats['p_edge'],
            'roi_pct': stats.get('roi_pct'), 'roi_ci_pct': stats.get('roi_ci_pct'),
            'p_roi': stats.get('p_roi'),
            'price_source': 'stored alt over/under decimal quote + Kalshi fee proxy',
        }
        alt_rows.append(row)
        add_test(alt_tests, f'NFL_alt_{key}_tail_error', 'alt_tail',
                 stats['p_edge'], metric='tail_error_pp', value=stats['edge_pp'],
                 ci=stats['edge_ci_pp'], n=stats['n'])
        if 'p_roi' in stats:
            add_test(alt_tests, f'NFL_alt_{key}_tail_roi', 'alt_roi',
                     stats['p_roi'], metric='roi_pct', value=stats['roi_pct'],
                     ci=stats['roi_ci_pct'], n=stats['n'])
    tests.extend(alt_tests)
    return {
        'regime_market_stats': regime_rows,
        'walkforward_model_by_season': model_rows,
        'walkforward_model_pooled': pooled_rows,
        'alt_tail': alt_rows,
        'n_lines': int(len(main)),
        'seasons': sorted(main['season'].unique().tolist()),
    }


def process_ncaab(tests):
    fb = pd.read_parquet(ROOT / 'fbq004_main_contracts.parquet')
    fb['date'] = pd.to_datetime(fb['game_day'], errors='coerce').dt.normalize()
    fb = fb[fb['date'].notna()]
    fb = fb[~fb['date'].dt.strftime('%m-%d').isin(['11-28', '11-29'])].copy()
    fb['season'] = fb['season'].astype(str)
    # map season dates from full NCAAB feature calendar
    cal = pd.read_parquet(ROOT / 'fs_ncaab_features.parquet',
                          columns=['season', 'date', 'game_id', 'is_conf', 'early'])
    cal['date'] = pd.to_datetime(cal['date'], errors='coerce').dt.normalize()
    cal['season'] = cal['season'].astype(str)
    # season date rank mapping
    maps = {}
    for s, g in cal.groupby('season'):
        uniq = np.sort(g['date'].dropna().unique())
        n = len(uniq)
        maps[s] = {v: i / max(n - 1, 1) for i, v in enumerate(uniq)}
    fb['season_frac'] = [maps.get(s, {}).get(d, np.nan)
                         for s, d in zip(fb['season'], fb['date'])]
    fb['regime'] = np.where(fb['season_frac'] <= 0.20, 'early',
                            np.where(fb['season_frac'] <= 0.75, 'mid',
                                     np.where(fb['season_frac'] < 0.90, 'late', 'postseason')))
    fb = fb.replace([np.inf, -np.inf], np.nan)
    fb = fb[fb['p'].notna() & fb['market_p'].notna() & fb['y'].isin([0, 1])].copy()
    fb = fb[(fb['p'] > 0) & (fb['p'] < 1) & (fb['market_p'] > 0) & (fb['market_p'] < 1)].copy()

    # market stats per regime: side-level contracts, split total under vs all
    regime_rows = []
    for season in sorted(fb['season'].unique()):
        fold = fb[fb['season'] == season]
        for regime in sorted(fold['regime'].dropna().unique()):
            sub = fold[fold['regime'] == regime].copy()
            for label, ssub in [('all_contracts', sub),
                                ('total_under', sub[(sub['kind'] == 'total') & (sub['side'] == 'under')]),
                                ('moneyline', sub[sub['kind'] == 'moneyline'])]:
                if len(ssub) < 50:
                    continue
                z = ssub[['date', 'game_id', 'market_p', 'y', 'offered_implied']].dropna(
                    subset=['market_p', 'y', 'offered_implied']).copy()
                if len(z) < 50:
                    continue
                z['resid'] = z['y'] - z['market_p']
                z['cost'] = z['offered_implied'] + fee(z['offered_implied'])
                z['net'] = z['y'] - z['cost']
                stats = boot_cell(z, 'date', 'resid', 'net', 'cost',
                                  seed=SEED + len(z) + sum(map(ord, str(season) + regime + label)))
                if not stats:
                    continue
                row = {
                    'sport': 'NCAAB', 'season': season, 'regime': regime, 'slice': label,
                    'n': stats['n'], 'games': int(z['game_id'].nunique()),
                    'dates': stats['clusters'],
                    'fair_probability': float(z['market_p'].mean()),
                    'hit_rate': float(z['y'].mean()),
                    'bias_pp': stats['edge_pp'], 'bias_ci_pp': stats['edge_ci_pp'],
                    'p_bias': stats['p_edge'],
                    'roi_pct': stats.get('roi_pct'), 'roi_ci_pct': stats.get('roi_ci_pct'),
                    'p_roi': stats.get('p_roi'),
                }
                regime_rows.append(row)
                if label == 'all_contracts':
                    add_test(tests, f'NCAAB_{season}_{regime}_{label}_bias', 'main_bias',
                             stats['p_edge'], metric='bias_pp', value=stats['edge_pp'],
                             ci=stats['edge_ci_pp'], n=stats['n'])
                    if 'p_roi' in stats:
                        add_test(tests, f'NCAAB_{season}_{regime}_{label}_roi', 'main_roi',
                                 stats['p_roi'], metric='roi_pct', value=stats['roi_pct'],
                                 ci=stats['roi_ci_pct'], n=stats['n'])
    # pooled regime rows
    for regime in sorted(fb['regime'].dropna().unique()):
        sub = fb[fb['regime'] == regime]
        for label, ssub in [('all_contracts', sub),
                            ('total_under', sub[(sub['kind'] == 'total') & (sub['side'] == 'under')])]:
            if len(ssub) < 50:
                continue
            z = ssub[['date', 'game_id', 'market_p', 'y', 'offered_implied']].dropna(
                subset=['market_p', 'y', 'offered_implied']).copy()
            z['resid'] = z['y'] - z['market_p']
            z['cost'] = z['offered_implied'] + fee(z['offered_implied'])
            z['net'] = z['y'] - z['cost']
            stats = boot_cell(z, 'date', 'resid', 'net', 'cost',
                              seed=SEED + len(z) + sum(map(ord, 'POOLED' + regime + label)))
            if stats:
                regime_rows.append({
                    'sport': 'NCAAB', 'season': 'POOLED', 'regime': regime, 'slice': label,
                    'n': stats['n'], 'games': int(z['game_id'].nunique()),
                    'dates': stats['clusters'],
                    'fair_probability': float(z['market_p'].mean()),
                    'hit_rate': float(z['y'].mean()),
                    'bias_pp': stats['edge_pp'], 'bias_ci_pp': stats['edge_ci_pp'],
                    'p_bias': stats['p_edge'], 'roi_pct': stats.get('roi_pct'),
                    'roi_ci_pct': stats.get('roi_ci_pct'), 'p_roi': stats.get('p_roi'),
                })

    # Walk-forward NCAAB market-anchored model: y ~ logit(market_p)+logit(p)+regime features
    model_rows = []
    model_tests = []
    fb['logit_market'] = logit(fb['market_p'])
    fb['logit_model_p'] = logit(fb['p'])
    fb['early_flag'] = fb['early'].astype(str).str.lower().eq('true').astype(float)
    fb['conf_conf'] = fb['conf'].eq('conference').astype(float)
    fb['conf_nonconf'] = fb['conf'].eq('nonconference').astype(float)
    fb['n_books'] = pd.to_numeric(fb['n_books'], errors='coerce')
    fb['book_spread_std'] = pd.to_numeric(fb['book_spread_std'], errors='coerce')
    fb['book_total_std'] = pd.to_numeric(fb['book_total_std'], errors='coerce')
    fb['min_games'] = pd.to_numeric(fb['min_games'], errors='coerce')
    fb['eff_mismatch'] = pd.to_numeric(fb['eff_mismatch'], errors='coerce')
    feats = ['logit_market', 'logit_model_p', 'early_flag', 'conf_conf',
             'n_books', 'book_spread_std', 'book_total_std', 'min_games', 'eff_mismatch']
    bet_frames = []
    for test_season in sorted(fb['season'].unique())[1:]:
        train = fb[fb['season'] < test_season].copy()
        test = fb[fb['season'] == test_season].copy()
        if len(train) < 500 or len(test) < 50:
            continue
        pipe = Pipeline([
            ('impute', SimpleImputer(strategy='median')),
            ('scale', StandardScaler()),
            ('lr', LogisticRegression(C=0.5, max_iter=500)),
        ])
        pipe.fit(train[feats], train['y'].astype(int).to_numpy())
        test['p_model'] = pipe.predict_proba(test[feats])[:, 1]
        test['model_brier'] = (test['y'] - test['p_model']) ** 2
        test['market_brier'] = (test['y'] - test['market_p']) ** 2
        test['resid'] = test['y'] - test['market_p']
        test['edge_model_vs_market'] = test['p_model'] - test['market_p']
        for key, sub in [('ALL', test)] + [(r, test[test['regime'] == r])
                                           for r in sorted(test['regime'].dropna().unique())] + \
                [('early_nonconf', test[(test['regime'] == 'early') & (test['conf'] == 'nonconference')]),
                 ('conference_all', test[test['conf'] == 'conference']),
                 ('late_post', test[test['regime'].isin(['late', 'postseason'])])]:
            if len(sub) < 50:
                continue
            bd = brier_diff_stats(sub, seed=SEED + len(sub) + sum(map(ord, 'ncaab' + key + test_season)))
            row = {
                'sport': 'NCAAB', 'test_season': str(test_season), 'slice': key,
                'n': int(len(sub)), 'dates': int(sub['date'].nunique()),
                'brier_model': float(sub['model_brier'].mean()),
                'brier_market': float(sub['market_brier'].mean()),
                'brier_diff_model_minus_market': (bd['edge_pp'] / 100.0) if bd else None,
                'brier_diff_ci': ([v / 100.0 for v in bd['edge_ci_pp']] if bd else None),
                'p_brier_diff': bd['p_edge'] if bd else None,
            }
            model_rows.append(row)
            if bd:
                add_test(model_tests, f'NCAAB_model_brier_{test_season}_{key}', 'model_brier',
                         bd['p_edge'], metric='brier_diff', value=bd['edge_pp'] / 100.0,
                         ci=[v / 100.0 for v in bd['edge_ci_pp']], n=bd['n'])

    # H3: calibration error at p>=0.90 by early non-conference vs conference play
    h3_rows = []
    h3_tests = []
    tail = fb[fb['p'] >= 0.90].copy()
    tail['gap_model'] = tail['y'] - tail['p']
    tail['gap_market'] = tail['y'] - tail['market_p']
    slices = [
        ('all_p90', tail),
        ('early_nonconference', tail[(tail['regime'] == 'early') & (tail['conf'] == 'nonconference')]),
        ('early_all', tail[tail['regime'] == 'early']),
        ('nonconference_all', tail[tail['conf'] == 'nonconference']),
        ('conference_all', tail[tail['conf'] == 'conference']),
        ('late_postseason', tail[tail['regime'].isin(['late', 'postseason'])]),
    ]
    for label, sub in slices:
        if len(sub) < 50:
            continue
        sub = sub.copy()
        sub['cost'] = sub['offered_implied'] + fee(sub['offered_implied'])
        sub['net'] = sub['y'] - sub['cost']
        stats = boot_cell(sub, 'date', 'gap_model', 'net', 'cost',
                          seed=SEED + len(sub) + sum(map(ord, 'h3' + label)))
        if not stats:
            continue
        row = {
            'slice': label, 'n': stats['n'], 'dates': stats['clusters'],
            'mean_p_model': float(sub['p'].mean()),
            'mean_p_market': float(sub['market_p'].mean()),
            'hit_rate': float(sub['y'].mean()),
            'gap_model_pp': stats['edge_pp'], 'gap_model_ci_pp': stats['edge_ci_pp'],
            'p_gap_model': stats['p_edge'],
            'mean_gap_market_pp': 100.0 * float(sub['gap_market'].mean()),
            'roi_pct': stats.get('roi_pct'), 'roi_ci_pct': stats.get('roi_ci_pct'),
            'p_roi': stats.get('p_roi'),
        }
        h3_rows.append(row)
        add_test(h3_tests, f'NCAAB_p90_gap_{label}', 'h3_ncaab',
                 stats['p_edge'], metric='gap_model_pp', value=stats['edge_pp'],
                 ci=stats['edge_ci_pp'], n=stats['n'])
        if 'p_roi' in stats:
            add_test(h3_tests, f'NCAAB_p90_roi_{label}', 'h3_ncaab_roi',
                     stats['p_roi'], metric='roi_pct', value=stats['roi_pct'],
                     ci=stats['roi_ci_pct'], n=stats['n'])
    # contrast early nonconference vs conference within p>=0.90
    con = tail.copy()
    con['grp'] = np.where((con['regime'] == 'early') & (con['conf'] == 'nonconference'), 1,
                          np.where(con['conf'] == 'conference', 0, np.nan))
    con = con.dropna(subset=['grp']).copy()
    con['grp'] = con['grp'].astype(int)
    if len(con[con['grp'] == 1]) >= 50 and len(con[con['grp'] == 0]) >= 50:
        con['cost'] = con['offered_implied'] + fee(con['offered_implied'])
        con['net'] = con['y'] - con['cost']
        c = boot_contrast(con, 'date', 'gap_model', 'grp',
                          seed=SEED + 901, net='net', cost='cost')
        if c:
            h3_rows.append({'slice': 'contrast_early_nonconf_minus_conference',
                            'gap_diff_pp': c['edge_diff_pp'],
                            'gap_diff_ci_pp': c['edge_diff_ci_pp'],
                            'p_gap_diff': c['p_edge_diff'],
                            'n_group1': c['n_group1'], 'n_group0': c['n_group0'],
                            'roi_group1_pct': c.get('roi_group1_pct'),
                            'roi_group0_pct': c.get('roi_group0_pct'),
                            'roi_diff_pct': c.get('roi_diff_pct'),
                            'roi_diff_ci_pct': c.get('roi_diff_ci_pct'),
                            'p_roi_diff': c.get('p_roi_diff')})
            add_test(h3_tests, 'NCAAB_p90_gap_early_nonconf_minus_conf', 'h3_ncaab',
                     c['p_edge_diff'], metric='gap_diff_pp', value=c['edge_diff_pp'],
                     ci=c['edge_diff_ci_pp'], n=c['n_group1'] + c['n_group0'])
            if 'p_roi_diff' in c:
                add_test(h3_tests, 'NCAAB_p90_roi_early_nonconf_minus_conf', 'h3_ncaab_roi',
                         c['p_roi_diff'], metric='roi_diff_pct', value=c.get('roi_diff_pct'),
                         ci=c.get('roi_diff_ci_pct'), n=c['n_group1'] + c['n_group0'])

    # Forward Nov-Dec 2026 Kalshi legs check p>=0.90 by split and conference join
    nl = pd.read_parquet(ROOT / 'ncaab_legs.parquet')
    nl['date'] = pd.to_datetime(nl['date'], errors='coerce').dt.normalize()
    nl = nl[nl['date'].notna()]
    nl = nl[~nl['date'].dt.strftime('%m-%d').isin(['11-28', '11-29'])].copy()
    nl['is_conf'] = nl['game_id'].astype(str).map(
        cal.drop_duplicates('game_id').set_index('game_id')['is_conf'].astype(str).to_dict())
    ntail = nl[(nl['p'] >= 0.90) & nl['y'].isin([0, 1]) & nl['a'].notna()].copy()
    forward_rows = []
    for label, sub0 in [('NOV_nonconf', ntail[ntail['split'] == 'NOV']),
                        ('FWD_Dec', ntail[ntail['split'] == 'FWD']),
                        ('all_NOV_DEC', ntail)]:
        sub = sub0.copy()
        if len(sub) < 50:
            continue
        sub['resid'] = sub['y'] - sub['p']
        sub['cost'] = sub['a'] + fee(sub['a'])
        sub['net'] = sub['y'] - sub['cost']
        stats = boot_cell(sub, 'date', 'resid', 'net', 'cost',
                          seed=SEED + len(sub) + sum(map(ord, 'fwd' + label)))
        if not stats:
            continue
        forward_rows.append({
            'slice': label, 'n': stats['n'], 'dates': stats['clusters'],
            'mean_p': float(sub['p'].mean()), 'hit_rate': float(sub['y'].mean()),
            'gap_pp': stats['edge_pp'], 'gap_ci_pp': stats['edge_ci_pp'],
            'p_gap': stats['p_edge'],
            'roi_pct': stats.get('roi_pct'), 'roi_ci_pct': stats.get('roi_ci_pct'),
            'p_roi': stats.get('p_roi'),
        })
        add_test(h3_tests, f'NCAAB_fwd_p90_gap_{label}', 'h3_ncaab_forward',
                 stats['p_edge'], metric='gap_pp', value=stats['edge_pp'],
                 ci=stats['edge_ci_pp'], n=stats['n'])
    # contrast NOV vs FWD (date-clustered)
    fcon = ntail.copy()
    fcon['grp'] = np.where(fcon['split'] == 'NOV', 1, 0)
    if len(fcon) >= 100:
        fcon['resid'] = fcon['y'] - fcon['p']
        fcon['cost'] = fcon['a'] + fee(fcon['a'])
        fcon['net'] = fcon['y'] - fcon['cost']
        c = boot_contrast(fcon, 'date', 'resid', 'grp', seed=SEED + 902,
                          net='net', cost='cost')
        if c:
            forward_rows.append({'slice': 'contrast_NOV_minus_FWD',
                                 'gap_diff_pp': c['edge_diff_pp'],
                                 'gap_diff_ci_pp': c['edge_diff_ci_pp'],
                                 'p_gap_diff': c['p_edge_diff'],
                                 'n_group1': c['n_group1'], 'n_group0': c['n_group0'],
                                 'roi_diff_pct': c.get('roi_diff_pct'),
                                 'p_roi_diff': c.get('p_roi_diff')})
            add_test(h3_tests, 'NCAAB_fwd_p90_gap_NOV_minus_Dec', 'h3_ncaab_forward',
                     c['p_edge_diff'], metric='gap_diff_pp', value=c['edge_diff_pp'],
                     ci=c['edge_diff_ci_pp'], n=c['n_group1'] + c['n_group0'])
    tests.extend(h3_tests)
    return {
        'regime_market_stats': regime_rows,
        'walkforward_model_by_season': model_rows,
        'h3_calibration_p90': h3_rows,
        'forward_ncaab_legs_p90': forward_rows,
        'n_contracts': int(len(fb)),
        'seasons': sorted(fb['season'].unique().tolist()),
    }


def fmt_num(x, nd=2, pct=False):
    if x is None:
        return '-'
    try:
        v = float(x)
    except Exception:
        return '-'
    if not math.isfinite(v):
        return '-'
    return f'{v:+.{nd}f}' if pct and v != 0 else f'{v:.{nd}f}'


def fmt_ci(ci, nd=2):
    if not ci or ci[0] is None or ci[1] is None:
        return '-'
    return f'[{float(ci[0]):.{nd}f}, {float(ci[1]):.{nd}f}]'


def md_table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(x) for x in r) + ' |')
    return '\n'.join(out)


def write_report(result):
    lines = []
    c = result['counts']
    lines.append('# FBQ-021 — Seasonal Calendar Regimes')
    lines.append('')
    lines.append(f"**Verdict: {result['verdict']}**")
    lines.append('')
    lines.append('## Key OOS result and 95% CIs')
    lines.append('')
    lines.append('The study partitions each sport-season chronologically into early (first 20% of game dates), mid (20-75%), late (last 25%), and for NCAAB a postseason/tournament proxy (last 10% of dates). NFL uses weeks 1-4 / 5-13 / 14-18. Every model and calibration is fit on strictly earlier seasons only (walk-forward), with Nov 28-29 excluded everywhere. Bootstrap 95% CIs are date-clustered (400 draws); multiplicity is BH and Holm across all ' + str(c['total_tests']) + ' tests.')
    lines.append('')
    lines.append('- No tested calendar regime produced a positive fee-adjusted OOS ROI with a positive 95% CI lower bound: ' + str(c['roi_tests']) + ' ROI tests, ' + str(c['roi_bh_sig_05']) + ' BH-significant at q<=0.05, and all positive point estimates have CIs crossing zero or fail BH.')
    lines.append('- Main-line under-bias is positive in every sport/regime, but the best price plus the Kalshi fee still gives negative ROI in every pooled regime cell.')
    lines.append('- Early-season shrink/prior models do not beat the market OOS Brier; the only BH-significant model Brier tests show the model worse than market (NHL late/mid).')
    lines.append('- Late-season low-rated (tanking proxy) teams show no systematic UNDER under-performance (edge diff +0.30 pp, CI [-1.57, +2.23], p=0.75); NBA minutes actually run above prior mean late (+1.51 min vs +0.54 mid; late-minus-other +0.95 min, CI [+0.61, +1.27]).')
    lines.append('- NCAAB p>=0.90 overconfidence replicates (-4.08 pp model gap overall; -2.12 pp on Nov-Dec 2026 Kalshi legs), but the early non-conference vs conference contrast is not significant (+2.29 pp, CI [-1.96, +6.00], p=0.25) and Nov vs Dec forward contrast is null (-0.30 pp, p=0.72).')
    lines.append('')
    lines.append('## Data coverage and method')
    lines.append('')
    lines.append('- Inputs: verified derived parquet panels in this folder plus read-only `data/odds_hist.db` (`mode=ro`) for vig and cross-book dispersion.')
    lines.append('- NBA lines: ' + f"{c['nba_lines']:,}" + '; NHL main lines: ' + f"{c['nhl_lines']:,}" + '; NFL main lines: ' + f"{c['nfl_main_lines']:,}" + '; NCAAB contracts: ' + f"{c['ncaab_contracts']:,}" + '.')
    lines.append('- Seasons: NBA ' + ', '.join(result['coverage']['NBA']) + '; NHL ' + ', '.join(result['coverage']['NHL']) + '; NFL ' + ', '.join(result['coverage']['NFL']) + '; NCAAB ' + ', '.join(result['coverage']['NCAAB']) + '.')
    lines.append('- NBA uses stored best implied prices; NHL/NFL use stored decimal quotes; NCAAB uses offered implied quotes. All ROI is a quote proxy with the Kalshi fee ceil(0.07*p*(1-p)*100)/100, not executed fills.')
    lines.append('- Postseason: NBA/NHL/NFL panels contain regular-season rows only; no playoff rows exist. NCAAB final 10% is the tournament/postseason proxy. NHL 2026-27 is partial (Oct 7-20, all early).')
    lines.append('')
    # odds hist vig summary by sport/regime across seasons
    lines.append('## 1. Market vig and spread width by regime')
    lines.append('')
    vig = pd.DataFrame(result['odds_hist_market_stats'])
    if len(vig):
        vg = vig.groupby(['sport', 'regime'], as_index=False).agg(
            seasons=('season', 'nunique'), quotes=('n_quotes', 'sum'),
            mean_overround=('mean_overround', 'mean'), median_overround=('median_overround', 'mean'),
            vig_asym=('mean_vig_asym', 'mean'), cross_book_std=('cross_book_std', 'mean'),
            cross_book_range=('cross_book_range', 'mean'), books=('books_per_market', 'mean'))
        rows = [[r['sport'].upper(), r['regime'], int(r['seasons']), f"{int(r['quotes']):,}",
                 f"{100*r['mean_overround']:.2f}%", f"{100*r['median_overround']:.2f}%",
                 f"{100*r['vw']:.1f}\%".replace('vw', 'vig_asym') if False else f"{100*r['vig_asym']:.2f}%",
                 f"{100*r['cross_book_std']:.2f} pp", f"{100*r['cross_book_range']:.2f} pp",
                 f"{r['books']:.2f}"] for _, r in vg.iterrows()]
        lines.append(md_table(['Sport', 'Regime', 'Seasons', 'Quotes', 'Mean hold', 'Median hold',
                               'Vig asymmetry', 'Cross-book SD', 'Cross-book range', 'Books/market'], rows))
        lines.append('')
        lines.append('Hold and cross-book dispersion are nearly flat across calendar regimes in all three sports (NBA hold ~6.8-7.0%, NHL ~6.6-7.2%, NFL ~6.6-6.8%). Season-by-season cells are in the JSON (`odds_hist_market_stats`).')
    lines.append('')
    # main regime table per sport
    lines.append('## 2. Main-line calibration, under-bias, and always-side fee ROI (pooled across seasons, date-clustered CIs)')
    lines.append('')
    for sport_key, title in [('nba', 'NBA'), ('nhl', 'NHL'), ('nfl', 'NFL')]:
        rows_src = [x for x in result[sport_key]['regime_market_stats'] if x['season'] == 'POOLED']
        if not rows_src:
            continue
        lines.append(f'### {title}')
        rows = []
        for r in rows_src:
            rows.append([r['regime'], r['side'], int(r['n']), fmt_num(r['fair_probability'], 3),
                         fmt_num(r['hit_rate'], 3), fmt_num(r['bias_pp'], 2) + ' pp',
                         fmt_ci(r['bias_ci_pp'], 2), fmt_num(r.get('roi_pct'), 2) + '%',
                         fmt_ci(r.get('roi_ci_pct'), 2) + '%',
                         fmt_num(r.get('calib_intercept'), 3), fmt_num(r.get('calib_slope'), 3)])
        lines.append(md_table(['Regime', 'Side', 'n', 'Fair', 'Hit', 'Bias', 'Bias 95% CI',
                               'ROI', 'ROI 95% CI', 'Calib intercept', 'Calib slope'], rows))
        lines.append('')
    # NCAAB pooled
    nca_pooled = [x for x in result['ncaab']['regime_market_stats'] if x['season'] == 'POOLED']
    if nca_pooled:
        lines.append('### NCAAB (contract side rows)')
        rows = []
        for r in nca_pooled:
            if r['slice'] not in ('all_contracts', 'total_under'):
                continue
            rows.append([r['regime'], r['slice'], int(r['n']), fmt_num(r['fair_probability'], 3),
                         fmt_num(r['hit_rate'], 3), fmt_num(r['bias_pp'], 2) + ' pp',
                         fmt_ci(r['bias_ci_pp'], 2), fmt_num(r.get('roi_pct'), 2) + '%',
                         fmt_ci(r.get('roi_ci_pct'), 2) + '%'])
        lines.append(md_table(['Regime', 'Slice', 'n', 'Fair', 'Hit', 'Bias', 'Bias 95% CI',
                               'ROI', 'ROI 95% CI'], rows))
        lines.append('')
    lines.append('Main-line under-bias is real and regime-varying (NBA under +1.02 to +2.06 pp; NHL +1.81 to +2.44 pp; NFL +0.45 to +1.84 pp), but every always-under fee-adjusted ROI is negative (NBA -3.58% to -5.49%; NHL -5.36% to -6.35%; NFL -8.64% to -6.28%).')
    lines.append('')
    # Model OOS
    lines.append('## 3. Residual model OOS Brier and ROI (walk-forward, strict prior seasons)')
    lines.append('')
    model_rows = []
    for sport_key, title in [('nba', 'NBA'), ('nhl', 'NHL'), ('nfl', 'NFL')]:
        for r in result[sport_key]['walkforward_model_pooled']:
            model_rows.append([title, r['regime'], int(r['n_bets']), int(r['dates']),
                               fmt_num(r['edge_pp'], 2) + ' pp', fmt_ci(r['edge_ci_pp'], 2),
                               fmt_num(r.get('roi_pct'), 2) + '%', fmt_ci(r.get('roi_ci_pct'), 2) + '%',
                               fmt_num(r['brier_diff_model_minus_market'], 5),
                               fmt_ci(r['brier_diff_ci'], 5), fmt_num(r.get('p_brier_diff'), 3)])
    lines.append(md_table(['Sport', 'Regime', 'Bets', 'Dates', 'Chosen-side edge', 'Edge CI',
                           'Fee ROI', 'ROI CI', 'Brier diff (model-market)', 'Brier diff CI', 'p'], model_rows))
    lines.append('')
    lines.append('Walk-forward market-anchored prior-feature models select bets with fixed absolute edge >=2 pp. The chosen-side hit rate beats the vig-free market in several regimes (NBA early +2.16 pp, late +2.44 pp, mid +2.17 pp), but fee-adjusted ROI stays negative in every regime (-3.34% to -2.88% NBA; -8.55% to -12.12% NHL; -8.99% to -4.19% NFL) because the price includes vig plus fee. OOS Brier does not improve over market; NHL mid/late differences are BH-significant and worse than market (+0.00504 / +0.01344). NCAAB walk-forward Brier differences are near zero (2025 +0.00036, p=0.008 worse; 2026 -0.00003, p=0.45).')
    lines.append('')
    # alt tail
    lines.append('## 4. Alt-line tail error')
    lines.append('')
    lines.append('### NBA translated alt rungs (calibration only; no alt asks exist)')
    rows = []
    for r in result['nba']['alt_tail']:
        rows.append([r['alt_side'].upper(), r['slice'], int(r['n']), fmt_num(r['mean_p'], 4),
                     fmt_num(r['hit_rate'], 4), fmt_num(r['tail_error_pp'], 2) + ' pp',
                     fmt_ci(r['tail_error_ci_pp'], 2), fmt_num(r.get('p_tail_error'), 3)])
    lines.append(md_table(['Side', 'Slice', 'n', 'Mean p', 'Hit', 'Tail error', '95% CI', 'p'], rows))
    lines.append('')
    lines.append('NBA YES tail (p>=0.90) is slightly overstated early (-0.96 pp, CI [-1.74, -0.15]) but near zero mid/late; NO tail is uniformly overstated (-1.09 to -1.35 pp) in every regime. No alt ask prices are stored, so this is calibration only, not ROI.')
    lines.append('')
    lines.append('### NFL alt rungs (upper tail p>=0.75 and all alt rows; actual stored alt quotes)')
    rows = []
    for r in result['nfl']['alt_tail']:
        rows.append([r['slice'], str(r.get('tail_threshold') if r.get('tail_threshold') is not None else 'all'),
                     int(r['n']), fmt_num(r['mean_p'], 3), fmt_num(r['hit_rate'], 3),
                     fmt_num(r['tail_error_pp'], 2) + ' pp', fmt_ci(r['tail_error_ci_pp'], 2),
                     fmt_num(r.get('roi_pct'), 2) + '%', fmt_ci(r.get('roi_ci_pct'), 2) + '%'])
    lines.append(md_table(['Slice', 'Tail threshold', 'n', 'Mean p', 'Hit', 'Tail error',
                           '95% CI', 'Fee ROI', 'ROI CI'], rows))
    lines.append('')
    lines.append('NFL high-alt under (NO) upper tail is overconfident early (-6.17 pp) and mid (-4.54 pp) and less so late (-3.54 pp), with negative fee ROI in all regimes. Low-alt over upper tail is sparse early (n=67) and noisy; late point estimate is positive but CI crosses zero. All-alt fee ROI is -8.47%.')
    lines.append('')
    # H1
    lines.append('## 5. Hypothesis tests')
    lines.append('')
    lines.append('### H1 — Early-season shrinkage/prior models vs market')
    lines.append('')
    lines.append('Walk-forward residual models did not beat the market after fees in early season. In NBA, early chosen-side edge +2.16 pp [CI +0.27, +3.95] but fee ROI -3.34% [-6.64, -0.25]; Brier difference vs market is not significant. NHL early edge +0.68 pp [CI -1.01, +2.72], ROI -8.55%, Brier worse +0.00169 (p=0.121). NFL early edge +0.34 pp [CI -3.02, +4.14], ROI -8.99%. NCAAB 2025 early nonconference Brier diff +0.00023 (p=0.07), 2026 early Brier diff -0.00002 (p=0.97). No early-season OOS edge survives.')
    lines.append('')
    lines.append('### H2 — Late-season tanking / starter-minutes under-performance')
    lines.append('')
    h2 = result['nba']['h2_minutes_tanking']
    rows = []
    for r in h2:
        if r.get('metric', '').startswith('minutes_residual'):
            rows.append([r['metric'], r['regime'], int(r['n']), int(r['dates']),
                         fmt_num(r.get('mean_minutes_resid'), 3),
                         fmt_ci(r.get('mean_minutes_resid_ci'), 3), fmt_num(r.get('p_minutes_resid'), 3)])
        elif r.get('metric') == 'late_minus_not_late_minutes_resid':
            rows.append([r['metric'], r['regime'], int(r['n_group1']) + int(r['n_group0']), '-',
                         fmt_num(r.get('minutes_diff'), 3),
                         fmt_ci(r.get('minutes_diff_ci'), 3), fmt_num(r.get('p_minutes_diff'), 3)])
    lines.append(md_table(['Metric', 'Regime/contrast', 'n', 'Dates', 'Minutes residual', '95% CI', 'p'], rows))
    lines.append('')
    lines.append('Late-season minutes are above the prior-season mean, not below: late +1.51 min (CI [+1.26, +1.82]), mid +0.54 min, early +0.62 min; late-minus-other +0.95 min [CI +0.61, +1.27]. Late-season bottom-quartile team-rating (tanking proxy) vs other teams shows no UNDER under-performance: under edge diff +0.30 pp [CI -1.57, +2.23], p=0.75; fee ROI -4.25% vs -4.75% (diff p=0.78).')
    lines.append('')
    lines.append('### H3 — NCAAB p>=0.90 calibration: early non-conference vs conference')
    lines.append('')
    rows = []
    for r in result['ncaab']['h3_calibration_p90']:
        pp = lambda v: (fmt_num(v, 2) + ' pp') if v is not None else '-'
        rows.append([r['slice'], str(int(r['n'])) if r.get('n') else '-',
                     fmt_num(r.get('mean_p_model'), 3), fmt_num(r.get('hit_rate'), 3),
                     pp(r.get('gap_model_pp')), fmt_ci(r.get('gap_model_ci_pp'), 2),
                     pp(r.get('mean_gap_market_pp')),
                     fmt_num(r.get('roi_pct'), 2) + '%' if r.get('roi_pct') is not None else '-',
                     fmt_ci(r.get('roi_ci_pct'), 2) if r.get('roi_ci_pct') else '-',
                     pp(r.get('gap_diff_pp')),
                     fmt_ci(r.get('gap_diff_ci_pp'), 2) if r.get('gap_diff_ci_pp') else '-',
                     fmt_num(r.get('p_gap_diff'), 3) if r.get('p_gap_diff') is not None else '-'])
    lines.append(md_table(['Slice', 'n', 'Mean p model', 'Hit', 'Model gap', 'Gap CI',
                           'Market gap', 'ROI', 'ROI CI', 'Gap diff', 'Diff CI', 'p diff'], rows))
    lines.append('')
    rows = []
    for r in result['ncaab']['forward_ncaab_legs_p90']:
        pp = lambda v: (fmt_num(v, 2) + ' pp') if v is not None else '-'
        rows.append([r['slice'], str(int(r['n'])) if r.get('n') else '-',
                     fmt_num(r.get('mean_p'), 3), fmt_num(r.get('hit_rate'), 3),
                     pp(r.get('gap_pp')),
                     fmt_ci(r.get('gap_ci_pp'), 2) if r.get('gap_ci_pp') else '-',
                     fmt_num(r.get('roi_pct'), 2) + '%' if r.get('roi_pct') is not None else '-',
                     pp(r.get('gap_diff_pp')),
                     fmt_num(r.get('p_gap_diff'), 3) if r.get('p_gap_diff') is not None else '-'])
    lines.append('')
    lines.append('Forward Nov-Dec 2026 Kalshi legs p>=0.90:')
    lines.append('')
    lines.append(md_table(['Slice', 'n', 'Mean p', 'Hit', 'Gap', 'Gap CI', 'ROI', 'Gap diff', 'p diff'], rows))
    lines.append('')
    lines.append('NCAAB p>=0.90 overconfidence is confirmed in the historical model contracts (-4.08 pp overall) and in forward Nov-Dec 2026 Kalshi legs (-2.12 pp overall; NOV -2.25 pp, Dec -1.94 pp). Early non-conference gap (-2.82 pp) vs conference gap (-5.11 pp) differs by +2.29 pp but CI includes zero (p=0.25); the Nov-vs-Dec forward contrast is -0.30 pp (p=0.72). The known calibration error is not regime-specific enough to support a new calendar rule.')
    lines.append('')
    lines.append('## 6. Multiplicity and conclusion')
    lines.append('')
    lines.append(f"- Total tests: {c['total_tests']}; BH q<=0.05: {c['tests_bh_sig_05']}; Holm p<=0.05: {c['tests_holm_sig_05']}. ROI-family tests: {c['roi_tests']}; BH-significant: {c['roi_bh_sig_05']}.\n- All BH-significant ROI tests are negative after fees; zero positive ROI tests have a positive 95% CI lower bound.\n- {result['verdict']} verdict follows the predeclared rule: no positive BH-significant fee-adjusted ROI with positive CI (no EDGE), and no BH-significant early-vs-conference NCAAB calibration contrast (no regime-specific DEPLOYABLE FIX).\n- Calendar regimes explain some descriptive variation (late-season under-bias, alt-tail overconfidence, minutes drift), but the pricing vig plus fee dominates every tradeable cell and no regime-specific OOS edge survives walk-forward validation.")
    lines.append('')
    lines.append('## 7. Artifacts and limitations')
    lines.append('')
    lines.append('- Metrics JSON: `fbq021_seasonal_calendar_regimes.json`; script: `fbq021_seasonal_calendar_regimes.py`; log: `fbq021_run.log`.')
    for lim in result['limitations']:
        lines.append('- ' + lim)
    lines.append('')
    return '\n'.join(lines)


def main():
    tests = []
    nba = process_nba(tests)
    nhl = process_nhl(tests)
    nfl = process_nfl(tests)
    ncaab = process_ncaab(tests)
    vig = odds_hist_market_stats()

    # multiplicity across all tests globally + ROI family separately
    pvals = np.array([t.get('p', np.nan) for t in tests], dtype=float)
    qbh = bh_q(pvals)
    qholm = holm_p(pvals)
    for t, qb, qh in zip(tests, qbh, qholm):
        t['q_bh'] = finite(qb)
        t['q_holm'] = finite(qh)
    roi_idx = [i for i, t in enumerate(tests) if t.get('family', '').endswith('roi') or
               t.get('metric', '') == 'roi_pct']
    qbh_roi = bh_q([tests[i]['p'] for i in roi_idx])
    qholm_roi = holm_p([tests[i]['p'] for i in roi_idx])
    for j, i in enumerate(roi_idx):
        tests[i]['q_bh_roi_family'] = finite(qbh_roi[j])
        tests[i]['q_holm_roi_family'] = finite(qholm_roi[j])

    # Verdict rule: EDGE needs a positive, BH-significant, fee-adjusted ROI test
    # with a positive 95% CI lower bound. A calibration-only contrast can at most
    # be a DEPLOYABLE FIX when BH-significant with CI excluding zero.
    pos_roi = []
    for t in tests:
        if t.get('q_bh', 1.0) <= 0.05 and t.get('metric') in ('roi_pct', 'roi_diff_pct'):
            v = t.get('value')
            ci = t.get('ci') or [None, None]
            if v is not None and ci[0] is not None and v > 0 and ci[0] > 0:
                pos_roi.append(t)
    h3_sig = [t for t in tests if t.get('family', '').startswith('h3_ncaab') and
              ('contrast' in t.get('test', '') or 'minus' in t.get('test', '')) and
              t.get('q_bh', 1.0) <= 0.05 and
              t.get('ci') is not None and t['ci'][0] is not None and
              t['ci'][0] * (1 if t.get('value', 0) > 0 else -1) > 0]
    if pos_roi:
        verdict = 'EDGE'
    elif h3_sig:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'

    result = {
        'study': 'FBQ-021 Seasonal Calendar Regimes',
        'created_date': '2026-12-16',
        'verdict': verdict,
        'method': {
            'regime_partition': 'Within each sport-season, game dates ranked chronologically; early <=20%, mid 20-75%, late >75%; NCAAB adds postseason >=90% (conference tournaments/NCAA tournament window). NFL uses explicit weeks: early 1-4, mid 5-13, late 14-18.',
            'walkforward': 'Every model and calibration fit uses strictly earlier seasons only; first season is training/reference only; Nov 28-29 excluded everywhere.',
            'bootstrap': {'replicates': DRAWS, 'clusters': ['date', 'game'],
                          'reported_primary_ci': 'date-clustered 95% percentile bootstrap'},
            'fee': 'Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 applied to stored implied/ask price',
            'multiple_testing': 'Benjamini-Hochberg and Holm across all collected tests globally; ROI family separately reported',
            'roi_definition': 'binary contract net profit / total cost at stored implied quote plus fee; quote proxy, not executed fills',
            'data_sources': ['fs_nba_base.parquet', 'fs_nhl_contracts_features.parquet',
                             'fs_nfl_contracts_features.parquet',
                             'fbq004_main_contracts.parquet', 'fs_ncaab_features.parquet',
                             'ncaab_legs.parquet', 'data/odds_hist.db (read-only)'],
        },
        'coverage': {
            'NBA': nba['seasons'],
            'NHL': nhl['seasons'],
            'NFL': nfl['seasons'],
            'NCAAB': ncaab['seasons'],
            'postseason_note': 'NBA/NHL/NFL derived panels contain regular-season rows only; no playoff rows exist in these panels or in odds_hist.db. NCAAB final 10% window is used as the tournament/postseason proxy.',
        },
        'limitations': [
            'No playoff rows were present in any verified panel or odds_hist.db; postseason results cannot be estimated for NBA/NHL/NFL.',
            'NHL/NBA alt-line quotes are translated/main-line implied probabilities, not executable alt asks; their tail errors are calibration-only.',
            'NBA output uses best implied prices plus Kalshi fee proxy; NFL/NCAAB/alt use stored decimal/offered quotes; none are executed fills.',
            'NHL 2026-27 is partial (Oct 7-20 early-season rows only); it is flagged as partial and appears only in early tests.',
            'Tanking proxy is a pre-game bottom-quartile team-rating threshold (frozen from prior seasons), not official elimination status.',
            'Odds_hist vig/spread-width stats use latest snapshot per book/market/player/line; cross-book dispersion is mean standard deviation of no-vig over probability.',
            'Nov 28-29 rows were excluded from all fitting and evaluation.',
        ],
        'counts': {
            'total_tests': len(tests),
            'tests_bh_sig_05': int(np.sum(qbh <= 0.05)),
            'tests_holm_sig_05': int(np.sum(qholm <= 0.05)),
            'roi_tests': len(roi_idx),
            'roi_bh_sig_05': int(np.sum(qbh_roi <= 0.05)) if len(roi_idx) else 0,
            'nba_lines': nba['n_lines'],
            'nhl_lines': nhl['n_lines'],
            'nfl_main_lines': nfl['n_lines'],
            'ncaab_contracts': ncaab['n_contracts'],
            'odds_hist_quote_cells': len(vig),
        },
        'odds_hist_market_stats': vig,
        'nba': nba,
        'nhl': nhl,
        'nfl': nfl,
        'ncaab': ncaab,
        'tests': tests,
    }
    out_json = ROOT / 'fbq021_seasonal_calendar_regimes.json'
    out_json.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False) + '\n')
    out_md = ROOT / 'fbq021_seasonal_calendar_regimes.md'
    out_md.write_text(write_report(result) + '\n')
    print(json.dumps({'output': str(out_json), 'report': str(out_md), 'verdict': verdict,
                      'counts': result['counts'],
                      'bh_sig_tests': [t['test'] for t in tests if t.get('q_bh', 1) <= 0.05][:40]},
                     sort_keys=True))
    return result


if __name__ == '__main__':
    main()
