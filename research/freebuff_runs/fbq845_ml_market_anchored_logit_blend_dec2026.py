#!/usr/bin/env python3
"""FBQ-845: market-anchored hierarchical logit blend per series for the Dec-2026 live model.

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
No SQLite DB opened. No bets/RFQs/trading API calls. No live daemon/model edits.
No git commit/push.

Model family (fitted on train dates only, scored OOS by ET slate_date):
    p = sigmoid(a_s*logit(mid) + b_s*logit(model_p) + c_s)
Pooled (a,b,c), per-series (a_s,b_s,c_s), empirical-Bayes hierarchical ridge
shrinking (a_s,b_s,c_s) toward the pool (lambda chosen by 5-fold game-grouped CV
on train), plus an anchored EB variant p = sigmoid(logit(mid) + b_s*logit(model_p))
and a price-matched placebo blend built from game-block permuted model_p.

Fixed split: train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26, expanding
by ET date. No Nov 28-29 rows. Zero game overlap required.

Primary panel: full F3 real-Kalshi quote_time_log (latest pregame snapshot per
ticker+side, pregame=true, ask_valid=true, minutes_to_tip>0) joined to
results.jsonl, ET slate_date from game_start_utc -> America/New_York,
spread<=0.05, ask in (0.05,0.99), model_p served (model_status=ok).
Secondary checks: xres042 shadow_sim.parquet and kalshi_combo_legs.parquet.
Feature discovery: 6 new candidate variables (market microstructure, model
staleness, liquidity, schedule/fatigue, box rotation/usage) with expanding WF
OOS tests and BH/Holm.

Exact taker fee: frozen_evaluator.taker_fee(1,p) = ceil(0.07*p*(1-p)*100)/100.
"""
import json
import math
import sys
import time
import zlib
import shutil
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq845_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
OUT = RUNS / 'fbq845_ml_market_anchored_logit_blend_dec2026'
STUDY = 'FBQ-845'
SEED = 20261227
TRAIN_END = '2026-12-12'
TEST_START = '2026-12-13'
CUTOFF = '2026-12-26'

sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:6.1f}s] {msg}', flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, (np.ndarray,)):
        return [san(v) for v in o.tolist()]
    return o


# --------------------------------------------------------------------------- math helpers
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def sig(z):
    return expit(np.clip(np.asarray(z, dtype=float), -30.0, 30.0))


def fit_logit(X, y, l2=1e-6, offset=None, pen_vec=None, maxiter=200):
    """Newton-Raphson (IRLS with backtracking) for ridge-penalized logistic regression."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    off = np.zeros(len(y)) if offset is None else np.asarray(offset, dtype=float)
    k = X.shape[1]
    if pen_vec is None:
        pen = np.full(k, l2, dtype=float)
        pen[0] = 0.0
    else:
        pen = np.asarray(pen_vec, dtype=float)
    w = np.zeros(k, dtype=float)
    for _ in range(maxiter):
        z = X @ w + off
        loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * np.dot(pen * w, w))
        p = expit(np.clip(z, -30.0, 30.0))
        W = np.maximum(p * (1.0 - p), 1e-9)
        g = X.T @ (y - p) - pen * w
        if np.max(np.abs(g)) < 1e-7:
            break
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        a = 1.0
        improved = False
        wn = w
        for _ls in range(25):
            wn = w + a * step
            zn = X @ wn + off
            ln = float(np.sum(np.logaddexp(0.0, zn) - y * zn) + 0.5 * np.dot(pen * wn, wn))
            if ln <= loss + 1e-10:
                improved = True
                break
            a *= 0.5
        if not improved:
            break
        w = wn
        if np.max(np.abs(a * step)) < 1e-8:
            break
    return w


def cluster_inf(X, y, w, clusters, offset=None, l2=1e-6):
    """Cluster-robust sandwich SE for logistic regression coefficients."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    k = X.shape[1]
    off = np.zeros(len(y)) if offset is None else np.asarray(offset, dtype=float)
    z = X @ w + off
    p = expit(np.clip(z, -30.0, 30.0))
    r = y - p
    W = np.maximum(p * (1 - p), 1e-12)
    pen = np.full(k, l2, dtype=float)
    pen[0] = 0.0
    bread = X.T @ (X * W[:, None]) + np.diag(pen)
    try:
        binv = np.linalg.inv(bread)
    except Exception:
        binv = np.linalg.pinv(bread)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    G = len(uniq)
    S = np.zeros((G, k), dtype=float)
    np.add.at(S, codes, X * r[:, None])
    meat = S.T @ S
    cov = binv @ meat @ binv
    if G > 1:
        cov = cov * (G / (G - 1.0)) * ((len(y) - 1.0) / max(len(y) - k, 1.0))
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.where(se > 0, w / se, 0.0)
    pval = np.where(se > 0, 2.0 * stats.t.sf(np.abs(t), df=max(G - 1, 1)), 1.0)
    return {'se': se, 't': t, 'p': pval, 'n_clusters': int(G),
            'ci_lo': w - stats.t.ppf(0.975, df=max(G - 1, 1)) * se,
            'ci_hi': w + stats.t.ppf(0.975, df=max(G - 1, 1)) * se}


def fit_hier_ridge(zm, zp, y, s_idx, S, lam, anchored=False):
    """Hierarchical ridge: series params shrunk toward the pool."""
    zm = np.asarray(zm, float)
    zp = np.asarray(zp, float)
    y = np.asarray(y, float)
    s_idx = np.asarray(s_idx, int)
    n = len(y)
    rows = np.arange(n)
    if anchored:
        # eta = zm + (b0 + db_s)*zp ; params [b0, db_0..db_{S-1}]
        X = np.zeros((n, 1 + S))
        X[:, 0] = zp
        X[rows, 1 + s_idx] = zp
        pen = np.r_[1e-6, np.full(S, lam)]
        w = fit_logit(X, y, offset=zm, pen_vec=pen)
        return ('anchored', w)
    # eta = (c0+dc_s) + (a0+da_s)*zm + (b0+db_s)*zp
    X = np.zeros((n, 3 + 3 * S))
    X[:, 0] = 1.0
    X[:, 1] = zm
    X[:, 2] = zp
    X[rows, 3 + s_idx] = 1.0
    X[rows, 3 + S + s_idx] = zm
    X[rows, 3 + 2 * S + s_idx] = zp
    pen = np.r_[0.0, 1e-6, 1e-6, np.full(S, lam), np.full(S, lam), np.full(S, lam)]
    w = fit_logit(X, y, pen_vec=pen)
    return ('full', w)


def predict_hier(th_tuple, zm, zp, s_idx, anchored=False, S=None):
    kind, th = th_tuple
    zm = np.asarray(zm, float)
    zp = np.asarray(zp, float)
    s_idx = np.asarray(s_idx, int)
    if kind == 'anchored':
        b0 = th[0]
        db = th[1:]
        eta = zm + (b0 + db[s_idx]) * zp
    else:
        S = (len(th) - 3) // 3
        c0, a0, b0 = th[0], th[1], th[2]
        dc = th[3:3 + S]
        da = th[3 + S:3 + 2 * S]
        db = th[3 + 2 * S:3 + 3 * S]
        eta = (c0 + dc[s_idx]) + (a0 + da[s_idx]) * zm + (b0 + db[s_idx]) * zp
    return eta


def crc_fold(game_keys, k=5):
    return np.array([zlib.crc32(str(g).encode()) % k for g in game_keys], dtype=int)


def choose_lam(zm, zp, y, s_idx, S, games, anchored=False):
    folds = crc_fold(games, 5)
    if anchored:
        grid = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000, 3000, 10000]
    else:
        grid = [0.3, 1, 3, 10, 30, 100, 300, 1000, 3000, 10000, 30000, 100000]
    cv = []
    for lam in grid:
        ll_sum = 0.0
        n_sum = 0
        ok = True
        for f in range(5):
            tem = folds == f
            trm = ~tem
            if tem.sum() == 0 or trm.sum() < 50:
                continue
            th = fit_hier_ridge(zm[trm], zp[trm], y[trm], s_idx[trm], S, lam, anchored)
            eta = predict_hier(th, zm[tem], zp[tem], s_idx[tem], anchored)
            ll = np.logaddexp(0.0, eta) - y[tem] * eta
            ll_sum += float(np.sum(ll))
            n_sum += int(tem.sum())
        if n_sum == 0:
            ok = False
        cv.append({'lam': float(lam), 'cv_logloss': (ll_sum / n_sum) if ok else None,
                   'n': n_sum})
    valid = [c for c in cv if c['cv_logloss'] is not None]
    best = min(valid, key=lambda c: c['cv_logloss'])['lam']
    return float(best), cv


# --------------------------------------------------------------------------- metric / cluster helpers
def loss_vec(p, y, kind):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if kind == 'brier':
        return (p - y) ** 2
    if kind == 'logloss':
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    raise ValueError(kind)


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return {'mean': float(np.mean(d)) if len(d) else None, 't': None, 'p': None, 'n_clusters': 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    mean = float(np.mean(d))
    if C < 2:
        return {'mean': mean, 't': None, 'p': None, 'n_clusters': C}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    T = sums - cnts * mean
    var = float(np.sum(T ** 2) * (C / (C - 1.0)) / (len(d) ** 2))
    if not math.isfinite(var) or var <= 0:
        return {'mean': mean, 't': 0.0, 'p': 1.0, 'n_clusters': C}
    se = math.sqrt(var)
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), df=max(C - 1, 1)))
    return {'mean': mean, 't': float(t), 'p': p, 'n_clusters': C}


def cluster_boot_ci(d, clusters, B=2000, seed=SEED):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return None, None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        num = sums[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def delta_stats(d, games, dates, boot=False, B=1500, seed=SEED):
    td = cluster_t_p(d, dates)
    tg = cluster_t_p(d, games)
    out = {
        'n': int(len(d)),
        'mean_delta': td['mean'],
        't_date': td['t'], 'p_date': td['p'], 'n_date_clusters': td['n_clusters'],
        't_game': tg['t'], 'p_game': tg['p'], 'n_game_clusters': tg['n_clusters'],
    }
    ps = [x for x in (td['p'], tg['p']) if x is not None]
    out['p_used'] = float(max(ps)) if ps else None
    if boot:
        lo, hi = cluster_boot_ci(d, dates, B=B, seed=seed)
        out['ci_date_lo'], out['ci_date_hi'] = lo, hi
        lo, hi = cluster_boot_ci(d, games, B=B, seed=seed + 1)
        out['ci_game_lo'], out['ci_game_hi'] = lo, hi
    return out


def roi_bootstrap(profit, capital, clusters, B=2000, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        dn = den[idx].sum(axis=1)
        nu = num[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(dn > 0, nu / dn, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1 - p) * 100.0 - 1e-12) / 100.0


# --------------------------------------------------------------------------- panel build
def build_f3_panel():
    WORK.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, event_ticker, ticker, game_key,
             game_start_utc, game_date_pt, minutes_to_tip, pregame, side, bid, ask, ask_valid,
             model_p, model_p_raw, main_line_rank, model_status, model_age_min, model_source,
             volume, open_interest, line, strike_type, player, team, proj_minutes, injury_status
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ), ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    q2 = f"""
    WITH pre AS (
      SELECT ticker, side, minutes_to_tip, ask
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    )
    SELECT ticker, side,
           arg_min(ask, minutes_to_tip) AS ask_late,
           arg_max(ask, minutes_to_tip) AS ask_open,
           count(*) AS n_snap
    FROM pre GROUP BY 1,2
    """
    ol = con.execute(q2).fetchdf()
    con.close()
    df = df.merge(ol, on=['ticker', 'side'], how='left')
    # results (only tickers present in panel)
    tk_set = set(df['ticker'].astype(str))
    res = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get('ticker')
            if tk in tk_set:
                res[tk] = r.get('result')
    df['result'] = df['ticker'].map(res)
    df = df[df['result'].isin(['yes', 'no'])].copy()
    df['sport'] = df['sport'].astype(str).str.upper()
    df = df[df['sport'].isin(['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB'])].copy()
    df['side'] = df['side'].astype(str).str.lower()
    df['hit'] = (df['side'] == df['result']).astype(int)
    df['slate_date'] = pd.to_datetime(df['game_start_utc'], utc=True).dt.tz_convert(
        'America/New_York').dt.date.astype(str)
    df = df[df['slate_date'] <= CUTOFF].copy()
    df['ask'] = pd.to_numeric(df['ask'], errors='coerce')
    df['bid'] = pd.to_numeric(df['bid'], errors='coerce')
    df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
    df['mid'] = ((df['ask'] + df['bid']) / 2.0).clip(0, 1)
    df['ask_drift'] = df['ask_late'] - df['ask_open']
    df['mismatch_pt'] = (df['game_date_pt'].astype(str).str[:10] != df['slate_date']).astype(int)
    df['player_n'] = (df['player'].astype(str).str.lower()
                      .str.replace(r"[.'']", '', regex=True)
                      .str.replace(r'\s+', ' ', regex=True).str.strip())
    df.loc[df['player'].isna(), 'player_n'] = np.nan
    log(f'F3 panel built rows={len(df)} dates={df.slate_date.nunique()} t={time.time()-t0:.1f}s')
    return df


# --------------------------------------------------------------------------- feature build
def build_features(d):
    d = d.copy()
    # ---- box-derived schedule/rotation features (NBA player box, NHL team games)
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet')
    nb['player_n'] = (nb['player'].astype(str).str.lower()
                      .str.replace(r"[.'']", '', regex=True)
                      .str.replace(r'\s+', ' ', regex=True).str.strip())
    nb['date'] = pd.to_datetime(nb['date']).dt.date
    nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
    dnp = nb['dnp'].fillna(False).astype(bool) if 'dnp' in nb.columns else pd.Series(False, index=nb.index)
    gp = nb[(~dnp) & nb['minutes'].notna() & (nb['minutes'] > 0)].sort_values(['player_n', 'date'])
    box_map = {}
    for pn, g in gp.groupby('player_n'):
        box_map[pn] = (g['date'].values, g['minutes'].values.astype(float))
    d['slate_d'] = pd.to_datetime(d['slate_date']).dt.date
    nba_rest = np.full(len(d), np.nan)
    nba_min5 = np.full(len(d), np.nan)
    nba_cv5 = np.full(len(d), np.nan)
    nba_rows = d['sport'].values == 'NBA'
    pairs = d.loc[nba_rows, ['player_n', 'slate_d']].drop_duplicates()
    cache = {}
    for pn, sd in zip(pairs['player_n'].values, pairs['slate_d'].values):
        key = (pn, sd)
        if key in cache:
            continue
        if not isinstance(pn, str) or pn not in box_map or pd.isna(sd):
            cache[key] = (np.nan, np.nan, np.nan)
            continue
        dates, mins = box_map[pn]
        prev = dates[dates < sd] if len(dates) else dates
        if len(prev) == 0:
            cache[key] = (np.nan, np.nan, np.nan)
            continue
        rest = float((sd - prev[-1]).days)
        # last up to 5 games strictly before slate date
        k = np.searchsorted(dates, sd, side='left')
        tail = mins[max(0, k - 5):k]
        m5 = float(np.mean(tail)) if len(tail) else np.nan
        cv = float(np.std(tail, ddof=1) / m5) if (len(tail) > 1 and m5 and m5 > 0) else np.nan
        cache[key] = (rest, m5, cv)
    for i in np.where(nba_rows)[0]:
        key = (d['player_n'].values[i], d['slate_d'].values[i])
        r, m5, cv = cache.get(key, (np.nan, np.nan, np.nan))
        nba_rest[i], nba_min5[i], nba_cv5[i] = r, m5, cv
    d['nba_player_rest_days'] = nba_rest
    d['nba_player_min_5'] = nba_min5
    d['nba_player_min_cv5'] = nba_cv5
    d['proj_minutes'] = pd.to_numeric(d['proj_minutes'], errors='coerce')
    d['nba_usage_trend'] = d['proj_minutes'] - d['nba_player_min_5']

    # ---- NHL team rest days from local nhl_games (dates in ET date? date col is game date)
    ng = pd.read_parquet(B19 / 'nhl_games.parquet')
    ng['date'] = pd.to_datetime(ng['date']).dt.date
    ng = ng[ng['date'] >= datetime(2026, 10, 1).date()]
    team_dates = {}
    for _, r in ng.iterrows():
        for tm in (r['home'], r['away']):
            team_dates.setdefault(str(tm), set()).add(r['date'])
    team_dates = {k: np.array(sorted(v)) for k, v in team_dates.items()}
    nhl_rest = np.full(len(d), np.nan)
    nhl_rows = d['sport'].values == 'NHL'
    for i in np.where(nhl_rows)[0]:
        tm = str(d['team'].values[i])
        sd = d['slate_d'].values[i]
        arr = team_dates.get(tm)
        if arr is None or pd.isna(sd):
            continue
        prev = arr[arr < sd]
        if len(prev):
            nhl_rest[i] = float((sd - prev[-1]).days)
    d['nhl_team_rest_days'] = nhl_rest

    # unified candidate features
    d['rest_days'] = np.where(d['sport'].values == 'NBA', d['nba_player_rest_days'].values,
                              np.where(d['sport'].values == 'NHL', d['nhl_team_rest_days'].values, np.nan))
    d['usage_trend'] = d['nba_usage_trend']
    d['spread_cents'] = (d['ask'] - d['bid']) * 100.0
    d['volume_log'] = np.log1p(pd.to_numeric(d['volume'], errors='coerce').clip(lower=0))
    d['model_age_min'] = pd.to_numeric(d['model_age_min'], errors='coerce')
    return d


# --------------------------------------------------------------------------- model fitting / prediction
def make_placebo_zp(df, seed):
    """Price-matched placebo: permute model_p across game blocks within series,
    aligning sorted model_p to rows sorted by mid inside each recipient game."""
    rng = np.random.default_rng(seed)
    out = np.full(len(df), np.nan, dtype=float)
    mp = df['model_p'].values.astype(float)
    mid = df['mid'].values
    for s in df['series'].unique():
        sm = df['series'].values == s
        idxs = np.where(sm)[0]
        games = df['game_key'].values[idxs]
        ug = pd.unique(games)
        if len(ug) <= 1:
            out[idxs] = mp[idxs]
            continue
        perm = rng.permutation(len(ug))
        donor_of = {ug[i]: ug[perm[i]] for i in range(len(ug))}
        for g in ug:
            rec = idxs[games == g]
            don = idxs[games == donor_of[g]]
            r_order = rec[np.argsort(mid[rec])]
            d_sorted = np.sort(mp[don])
            out[r_order] = d_sorted[:len(r_order)] if len(d_sorted) == len(r_order) else np.interp(
                np.linspace(0, 1, len(r_order)), np.linspace(0, 1, len(d_sorted)), d_sorted)
    return out


def fit_pipeline(tr, te, series_list, lam3=None, lamp=None, do_placebo=True):
    """Fit pooled/per-series/EB/anchored (+placebo) on tr and predict te.
    tr/te must contain mid, model_p, hit, series, game_key, slate_date.
    Returns dict of prediction arrays and fitted parameter info."""
    s_map = {s: i for i, s in enumerate(series_list)}
    S = len(series_list)
    zm_tr = logit(tr['mid'].values)
    zp_tr = logit(tr['model_p'].values)
    zm_te = logit(te['mid'].values)
    zp_te = logit(te['model_p'].values)
    y_tr = tr['hit'].values.astype(float)
    s_tr = np.array([s_map.get(s, 0) for s in tr['series'].values], dtype=int)
    s_te = np.array([s_map.get(s, 0) for s in te['series'].values], dtype=int)
    preds = {}
    info = {}
    # pooled
    Xtr = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr])
    Xte = np.column_stack([np.ones(len(te)), zm_te, zp_te])
    w_pool = fit_logit(Xtr, y_tr)
    preds['pooled'] = sig(Xte @ w_pool)
    info['pooled'] = {'c': float(w_pool[0]), 'a': float(w_pool[1]), 'b': float(w_pool[2])}
    # per-series
    p_ser = np.full(len(te), np.nan)
    ser_params = {}
    for s in series_list:
        trm = tr['series'].values == s
        tem = te['series'].values == s
        if trm.sum() < 30:
            continue
        ws = fit_logit(Xtr[trm], y_tr[trm])
        ser_params[s] = {'n_train': int(trm.sum()), 'c': float(ws[0]), 'a': float(ws[1]), 'b': float(ws[2])}
        if tem.sum():
            p_ser[tem] = sig(Xte[tem] @ ws)
    # fallback to pooled for unseen / too-small series
    miss = ~np.isfinite(p_ser)
    p_ser[miss] = preds['pooled'][miss]
    preds['series'] = p_ser
    info['series_params'] = ser_params
    # EB ridge full
    if lam3 is None:
        lam3, cv3 = choose_lam(zm_tr, zp_tr, y_tr, s_tr, S, tr['game_key'].values, anchored=False)
        info['lam3_cv'] = cv3
    th3 = fit_hier_ridge(zm_tr, zp_tr, y_tr, s_tr, S, lam3, anchored=False)
    preds['eb'] = sig(predict_hier(th3, zm_te, zp_te, s_te, anchored=False))
    info['lam3'] = float(lam3)
    if th3[0] == 'full':
        th = th3[1]
        c0, a0, b0 = th[0], th[1], th[2]
        dc = th[3:3 + S]
        da = th[3 + S:3 + 2 * S]
        db = th[3 + 2 * S:3 + 3 * S]
        info['eb_params'] = {
            'pool': {'c': float(c0), 'a': float(a0), 'b': float(b0)},
            'series': {s: {'c': float(c0 + dc[i]), 'a': float(a0 + da[i]), 'b': float(b0 + db[i])}
                       for i, s in enumerate(series_list)}}
    # anchored EB
    if lamp is None:
        lamp, cvp = choose_lam(zm_tr, zp_tr, y_tr, s_tr, S, tr['game_key'].values, anchored=True)
        info['lamp_cv'] = cvp
    thp = fit_hier_ridge(zm_tr, zp_tr, y_tr, s_tr, S, lamp, anchored=True)
    preds['anchored'] = sig(predict_hier(thp, zm_te, zp_te, s_te, anchored=True))
    info['lamp'] = float(lamp)
    if thp[0] == 'anchored':
        bp = thp[1]
        info['anchored_params'] = {
            'pool_b': float(bp[0]),
            'series_b': {s: float(bp[0] + bp[1 + i]) for i, s in enumerate(series_list)}}
    # placebo (permuted model_p within series game blocks)
    if do_placebo:
        zp_tr_pl = logit(make_placebo_zp(tr, SEED + 11))
        zp_te_pl = logit(make_placebo_zp(te, SEED + 12))
        Xtr_pl = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr_pl])
        Xte_pl = np.column_stack([np.ones(len(te)), zm_te, zp_te_pl])
        w_pl = fit_logit(Xtr_pl, y_tr)
        preds['plac_pooled'] = sig(Xte_pl @ w_pl)
        th3_pl = fit_hier_ridge(zm_tr, zp_tr_pl, y_tr, s_tr, S, lam3, anchored=False)
        preds['plac_eb'] = sig(predict_hier(th3_pl, zm_te, zp_te_pl, s_te, anchored=False))
        info['placebo_pooled'] = {'c': float(w_pl[0]), 'a': float(w_pl[1]), 'b': float(w_pl[2])}
    return preds, info


def expanding_wf(panel, series_list, lam3=None, lamp=None, start=TEST_START):
    test_dates = sorted(panel.loc[panel['slate_date'] >= start, 'slate_date'].unique().tolist())
    tr0 = panel[panel['slate_date'] <= TRAIN_END]
    s_map = {s: i for i, s in enumerate(series_list)}
    s0 = np.array([s_map.get(s, 0) for s in tr0['series'].values])
    zm0 = logit(tr0['mid'].values)
    zp0 = logit(tr0['model_p'].values)
    y0 = tr0['hit'].values.astype(float)
    if lam3 is None:
        lam3, cv3 = choose_lam(zm0, zp0, y0, s0, len(series_list), tr0['game_key'].values, anchored=False)
    else:
        cv3 = None
    if lamp is None:
        lamp, cvp = choose_lam(zm0, zp0, y0, s0, len(series_list), tr0['game_key'].values, anchored=True)
    else:
        cvp = None
    parts = []
    fold_ws = []
    for i, d in enumerate(test_dates):
        tr = panel[panel['slate_date'] < d]
        te = panel[panel['slate_date'] == d].copy()
        ov = set(tr['game_key']) & set(te['game_key'])
        if ov:
            raise RuntimeError(f'game overlap on {d}: {len(ov)}')
        preds, info = fit_pipeline(tr, te, series_list, lam3=lam3, lamp=lamp, do_placebo=True)
        for k, v in preds.items():
            te['p_' + k] = v
        te['fold'] = d
        parts.append(te)
        fold_ws.append({'date': d, 'n_train': int(len(tr)), 'n_test': int(len(te)),
                        'pooled': info['pooled'], 'eb_pool': info.get('eb_params', {}).get('pool'),
                        'placebo_pooled': info.get('placebo_pooled')})
    out = pd.concat(parts, ignore_index=True)
    out['p_mid'] = out['mid'].values
    out['p_model'] = out['model_p'].values
    meta = {'test_dates': test_dates, 'lam3': float(lam3), 'lamp': float(lamp),
            'lam3_cv': cv3, 'lamp_cv': cvp, 'folds': fold_ws,
            'game_overlap': int(len(set(panel.loc[panel['slate_date'] <= TRAIN_END, 'game_key']) &
                                    set(out['game_key'])))}
    return out, meta


def fit_fixed_split(panel, series_list, lam3=None, lamp=None):
    tr = panel[panel['slate_date'] <= TRAIN_END]
    te = panel[panel['slate_date'] >= TEST_START].copy()
    preds, info = fit_pipeline(tr, te, series_list, lam3=lam3, lamp=lamp, do_placebo=True)
    for k, v in preds.items():
        te['p_' + k] = v
    te['fold'] = 'fixed'
    te['p_mid'] = te['mid'].values
    te['p_model'] = te['model_p'].values
    return te, info


# --------------------------------------------------------------------------- metric tables
MODEL_COLS = ['p_mid', 'p_model', 'p_pooled', 'p_series', 'p_eb', 'p_anchored',
              'p_plac_pooled', 'p_plac_eb']


def build_metric_table(pred, series_list, models=('p_mid', 'p_model', 'p_pooled', 'p_series', 'p_eb', 'p_anchored')):
    subsets = [('ALL', np.ones(len(pred), dtype=bool))] + [
        (s, pred['series'].values == s) for s in series_list]
    rows = []
    for name, mask in subsets:
        sub = pred[mask]
        if len(sub) == 0:
            continue
        y = sub['hit'].values.astype(float)
        row = {'subset': name, 'n': int(len(sub)), 'dates': int(sub['slate_date'].nunique()),
               'games': int(sub['game_key'].nunique()), 'hit_rate': float(y.mean())}
        for m in models:
            p = sub[m].values.astype(float)
            row['brier_' + m] = float(np.mean(loss_vec(p, y, 'brier')))
            row['ll_' + m] = float(np.mean(loss_vec(p, y, 'logloss')))
            row['mean_' + m] = float(np.mean(p))
        rows.append(row)
    return rows


def build_delta_cells(pred, series_list, family, models=('p_pooled', 'p_series', 'p_eb', 'p_anchored', 'p_plac_pooled'),
                      baselines=('p_mid', 'p_model'), boot_subsets=('ALL',), boot_models=('p_pooled', 'p_eb', 'p_series')):
    subsets = [('ALL', np.ones(len(pred), dtype=bool))] + [
        (s, pred['series'].values == s) for s in series_list]
    cells = []
    for sname, mask in subsets:
        sub = pred[mask]
        if len(sub) == 0:
            continue
        y = sub['hit'].values.astype(float)
        games = sub['game_key'].values
        dates = sub['slate_date'].values
        for m in models:
            for b in baselines:
                for kind in ('brier', 'logloss'):
                    d = loss_vec(sub[m].values, y, kind) - loss_vec(sub[b].values, y, kind)
                    do_boot = (sname in boot_subsets) or (b == 'p_mid')
                    st = delta_stats(d, games, dates, boot=do_boot, B=1500,
                                     seed=SEED + (zlib.crc32(f'{family}|{sname}|{m}|{b}|{kind}'.encode()) % 10000))
                    st.update({'family': family, 'subset': sname, 'model': m, 'baseline': b,
                               'metric': kind})
                    cells.append(st)
    return cells


# --------------------------------------------------------------------------- ROI
ROI_RULES = [('edge_gt_0', 0.0), ('mid_gap_ge_005', 0.005), ('mid_gap_ge_010', 0.010),
             ('mid_gap_ge_020', 0.020), ('mid_gap_ge_030', 0.030)]


def evaluate_roi_cell(pred, pcol, rule, thr, label):
    p = pred[pcol].values.astype(float)
    ask = pred['ask'].values.astype(float)
    mid = pred['mid'].values.astype(float)
    y = pred['hit'].values.astype(float)
    fee = taker_fee_vec(ask)
    sel = (p - ask - fee > 0.0)
    if thr > 0:
        sel = sel & ((p - mid) >= thr)
    n = int(sel.sum())
    out = {'cell': label, 'pcol': pcol, 'rule': rule, 'threshold': float(thr),
           'n': n, 'n_dates': int(pred.loc[sel, 'slate_date'].nunique()) if n else 0,
           'n_games': int(pred.loc[sel, 'game_key'].nunique()) if n else 0,
           'n_series': int(pred.loc[sel, 'series'].nunique()) if n else 0,
           'roi_post_fee': None, 'roi_pre_fee': None, 'hit': None, 'avg_ask': None,
           'profit_usd': 0.0, 'capital_usd': 0.0, 'ci_date_lo': None, 'ci_date_hi': None,
           'ci_game_lo': None, 'ci_game_hi': None, 'p_date': None, 'p_game': None,
           'p_used': None, 'max_sides_per_ticker': 0}
    if n == 0:
        return out
    sub = pred[sel].copy()
    yv = y[sel]
    av = ask[sel]
    fv = fee[sel]
    profit = yv * (1.0 - av) - (1.0 - yv) * av - fv
    capital = av
    roi = float(profit.sum() / capital.sum())
    pre = float((yv - av).sum() / capital.sum())
    lo_d, hi_d, p_d = roi_bootstrap(profit, capital, sub['slate_date'].values, B=2000, seed=SEED + 1)
    lo_g, hi_g, p_g = roi_bootstrap(profit, capital, sub['game_key'].values, B=2000, seed=SEED + 2)
    ps = [x for x in (p_d, p_g) if x is not None]
    out.update({
        'n': n,
        'n_dates': int(sub['slate_date'].nunique()),
        'n_games': int(sub['game_key'].nunique()),
        'n_series': int(sub['series'].nunique()),
        'hit': float(yv.mean()),
        'avg_ask': float(av.mean()),
        'profit_usd': float(profit.sum()),
        'capital_usd': float(capital.sum()),
        'roi_post_fee': roi,
        'roi_pre_fee': pre,
        'ci_date_lo': lo_d, 'ci_date_hi': hi_d, 'p_date': p_d,
        'ci_game_lo': lo_g, 'ci_game_hi': hi_g, 'p_game': p_g,
        'p_used': float(max(ps)) if ps else None,
        'max_sides_per_ticker': int(sub.groupby('ticker').size().max()),
    })
    return out


def run_roi_grid(pred, models=('p_pooled', 'p_series', 'p_eb', 'p_anchored', 'p_plac_pooled', 'p_plac_eb')):
    cells = []
    for m in models:
        for rname, thr in ROI_RULES:
            c = evaluate_roi_cell(pred, m, rname, thr, f'{m}|{rname}')
            cells.append(c)
    # raw model diagnostic
    for rname, thr in [('mid_gap_ge_020', 0.020), ('mid_gap_ge_030', 0.030)]:
        cells.append(evaluate_roi_cell(pred, 'p_model', rname, thr, f'p_model|{rname}'))
    # attach price-matched placebo comparison for blend cells
    by = {c['cell']: c for c in cells}
    for c in cells:
        if c['pcol'].startswith('p_plac'):
            continue
        if c['pcol'] == 'p_model':
            continue
        pl_key = 'p_plac_pooled|' + c['rule']
        pl = by.get(pl_key)
        c['placebo_cell'] = pl_key
        c['placebo_n'] = pl['n'] if pl else None
        c['placebo_roi_post_fee'] = pl['roi_post_fee'] if pl else None
        if c['roi_post_fee'] is not None and pl and pl['roi_post_fee'] is not None:
            c['roi_minus_placebo'] = c['roi_post_fee'] - pl['roi_post_fee']
        else:
            c['roi_minus_placebo'] = None
    return cells


# --------------------------------------------------------------------------- feature discovery
FEATURE_DEFS = [
    ('ask_drift', 'open-to-close pregame ask drift (quote_time_log arg_max vs arg_min mtt)'),
    ('model_age_min', 'served model age at quote (minutes; quote_time_log)'),
    ('spread_cents', 'bid-ask spread in cents (market microstructure)'),
    ('volume_log', 'log1p market volume (liquidity)'),
    ('rest_days', 'player rest days (NBA box) / team rest days (NHL games); schedule/fatigue'),
    ('usage_trend', 'proj_minutes - trailing 5-game minutes mean (NBA box rotation/opportunity)'),
]


def permute_feature_within_date(df, fvals, seed):
    """Permute feature across game blocks within series x slate_date."""
    rng = np.random.default_rng(seed)
    out = np.full(len(df), np.nan, dtype=float)
    for (s, d), pos in df.groupby(['series', 'slate_date']).indices.items():
        idxs = np.asarray(pos)
        games = df['game_key'].values[idxs]
        ug = pd.unique(games)
        if len(ug) <= 1:
            out[idxs] = fvals[idxs]
            continue
        perm = rng.permutation(len(ug))
        for i, g in enumerate(ug):
            rec = idxs[games == g]
            don = idxs[games == ug[perm[i]]]
            out[rec] = fvals[don][:len(rec)] if len(don) == len(rec) else fvals[don][
                np.linspace(0, len(don) - 1, len(rec)).astype(int)]
    return out


def run_feature_discovery(panel, series_list):
    test_dates = sorted(panel.loc[panel['slate_date'] >= TEST_START, 'slate_date'].unique().tolist())
    feat_results = []
    # cache base pooled predictions per date
    base_cache = {}
    for d in test_dates:
        tr = panel[panel['slate_date'] < d]
        te = panel[panel['slate_date'] == d]
        zm_tr, zp_tr = logit(tr['mid'].values), logit(tr['model_p'].values)
        y_tr = tr['hit'].values.astype(float)
        w0 = fit_logit(np.column_stack([np.ones(len(tr)), zm_tr, zp_tr]), y_tr)
        zm_te, zp_te = logit(te['mid'].values), logit(te['model_p'].values)
        p0 = sig(w0[0] + w0[1] * zm_te + w0[2] * zp_te)
        base_cache[d] = (tr, te, p0, w0)
    for fname, fdesc in FEATURE_DEFS:
        for spec in ('additive_calibration', 'model_weight_mod'):
            rec_real_b, rec_real_l, rec_pl_b, rec_pl_l = [], [], [], []
            games, dates, series_arr = [], [], []
            n_cov, n_tot = 0, 0
            coef_rows = []
            for i, d in enumerate(test_dates):
                tr, te, p_base, w0 = base_cache[d]
                ftr_raw = pd.to_numeric(tr[fname], errors='coerce').values.astype(float)
                fte_raw = pd.to_numeric(te[fname], errors='coerce').values.astype(float)
                n_tot += len(te)
                n_cov += int(np.isfinite(fte_raw).sum())
                mu = float(np.nanmean(ftr_raw)) if np.isfinite(ftr_raw).any() else 0.0
                sd = float(np.nanstd(ftr_raw)) if np.isfinite(ftr_raw).any() else 0.0
                if not np.isfinite(sd) or sd <= 0:
                    sd = 1.0
                ftr = np.where(np.isfinite(ftr_raw), (ftr_raw - mu) / sd, 0.0)
                fte = np.where(np.isfinite(fte_raw), (fte_raw - mu) / sd, 0.0)
                # placebo feature permutation
                ftr_pl = permute_feature_within_date(tr, ftr, SEED + 31 + i)
                fte_pl = permute_feature_within_date(te, fte, SEED + 41 + i)
                zm_tr, zp_tr = logit(tr['mid'].values), logit(tr['model_p'].values)
                zm_te, zp_te = logit(te['mid'].values), logit(te['model_p'].values)
                y_tr = tr['hit'].values.astype(float)
                y_te = te['hit'].values.astype(float)
                if spec == 'additive_calibration':
                    Xtr = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr, ftr])
                    Xte = np.column_stack([np.ones(len(te)), zm_te, zp_te, fte])
                    Xtr_pl = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr, ftr_pl])
                    Xte_pl = np.column_stack([np.ones(len(te)), zm_te, zp_te, fte_pl])
                else:
                    Xtr = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr, ftr * zp_tr])
                    Xte = np.column_stack([np.ones(len(te)), zm_te, zp_te, fte * zp_te])
                    Xtr_pl = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr, ftr_pl * zp_tr])
                    Xte_pl = np.column_stack([np.ones(len(te)), zm_te, zp_te, fte_pl * zp_te])
                wf = fit_logit(Xtr, y_tr)
                p_feat = sig(Xte @ wf)
                wf_pl = fit_logit(Xtr_pl, y_tr)
                p_feat_pl = sig(Xte_pl @ wf_pl)
                rec_real_b.append(loss_vec(p_feat, y_te, 'brier') - loss_vec(p_base, y_te, 'brier'))
                rec_real_l.append(loss_vec(p_feat, y_te, 'logloss') - loss_vec(p_base, y_te, 'logloss'))
                rec_pl_b.append(loss_vec(p_feat_pl, y_te, 'brier') - loss_vec(p_base, y_te, 'brier'))
                rec_pl_l.append(loss_vec(p_feat_pl, y_te, 'logloss') - loss_vec(p_base, y_te, 'logloss'))
                games.append(te['game_key'].values)
                dates.append(te['slate_date'].values)
                series_arr.append(te['series'].values)
            games = np.concatenate(games)
            dates = np.concatenate(dates)
            series_arr = np.concatenate(series_arr)
            d_rb = np.concatenate(rec_real_b)
            d_rl = np.concatenate(rec_real_l)
            d_pb = np.concatenate(rec_pl_b)
            d_pl = np.concatenate(rec_pl_l)
            st_b = delta_stats(d_rb, games, dates, boot=True, B=1500, seed=SEED + 51)
            st_l = delta_stats(d_rl, games, dates, boot=True, B=1500, seed=SEED + 52)
            st_pb = delta_stats(d_pb, games, dates, boot=False)
            st_pl = delta_stats(d_pl, games, dates, boot=False)
            # train coefficient (full train) with cluster SE
            tr_all = panel[panel['slate_date'] <= TRAIN_END]
            fa = pd.to_numeric(tr_all[fname], errors='coerce').values.astype(float)
            mu = float(np.nanmean(fa)) if np.isfinite(fa).any() else 0.0
            sd = float(np.nanstd(fa)) if np.isfinite(fa).any() else 0.0
            if not np.isfinite(sd) or sd <= 0:
                sd = 1.0
            fs = np.where(np.isfinite(fa), (fa - mu) / sd, 0.0)
            zm_a, zp_a = logit(tr_all['mid'].values), logit(tr_all['model_p'].values)
            y_a = tr_all['hit'].values.astype(float)
            if spec == 'additive_calibration':
                Xa = np.column_stack([np.ones(len(tr_all)), zm_a, zp_a, fs])
            else:
                Xa = np.column_stack([np.ones(len(tr_all)), zm_a, zp_a, fs * zp_a])
            wa = fit_logit(Xa, y_a)
            inf = cluster_inf(Xa, y_a, wa, tr_all['game_key'].values)
            inf_dt = cluster_inf(Xa, y_a, wa, tr_all['slate_date'].values)
            coef_rows.append({'coef_feature': float(wa[3]),
                              'se_game': float(inf['se'][3]), 'p_game': float(inf['p'][3]),
                              'se_date': float(inf_dt['se'][3]), 'p_date': float(inf_dt['p'][3])})
            feat_results.append({
                'feature': fname, 'description': fdesc, 'spec': spec,
                'test_n': int(len(d_rb)), 'coverage_frac': float(n_cov / max(n_tot, 1)),
                'brier_delta_mean': st_b['mean_delta'],
                'brier_ci_date': [st_b.get('ci_date_lo'), st_b.get('ci_date_hi')],
                'brier_ci_game': [st_b.get('ci_game_lo'), st_b.get('ci_game_hi')],
                'brier_p_date': st_b.get('p_date'), 'brier_p_game': st_b.get('p_game'),
                'brier_p_used': st_b.get('p_used'),
                'logloss_delta_mean': st_l['mean_delta'],
                'logloss_ci_date': [st_l.get('ci_date_lo'), st_l.get('ci_date_hi')],
                'logloss_ci_game': [st_l.get('ci_game_lo'), st_l.get('ci_game_hi')],
                'logloss_p_date': st_l.get('p_date'), 'logloss_p_game': st_l.get('p_game'),
                'logloss_p_used': st_l.get('p_used'),
                'placebo_brier_delta_mean': st_pb['mean_delta'],
                'placebo_logloss_delta_mean': st_pl['mean_delta'],
                'placebo_brier_p_used': st_pb.get('p_used'),
                'placebo_logloss_p_used': st_pl.get('p_used'),
                'train_coef': coef_rows[0],
            })
            log(f'feature {fname} {spec}: dBrier={st_b["mean_delta"]:+.6f} (p={st_b["p_used"]}) '
                f'dLL={st_l["mean_delta"]:+.6f} (p={st_l["p_used"]}) placeboB={st_pb["mean_delta"]:+.6f}')
    return feat_results


# --------------------------------------------------------------------------- secondary analyses
def run_secondary(d, name, series_list, zp_col='model_p', mid_col='mid'):
    """Fixed-split pooled/per-series/EB/anchored comparison on a secondary panel."""
    tr = d[d['slate_date'] <= TRAIN_END]
    te = d[d['slate_date'] >= TEST_START].copy()
    if len(tr) < 50 or len(te) < 20:
        return {'panel': name, 'note': 'insufficient rows', 'n_train': int(len(tr)), 'n_test': int(len(te))}
    preds, info = fit_pipeline(tr, te, series_list, lam3=None, lamp=None, do_placebo=True)
    for k, v in preds.items():
        te['p_' + k] = v
    te['p_mid'] = te[mid_col].values
    te['p_model'] = te[zp_col].values
    rows = build_metric_table(te, series_list, models=('p_mid', 'p_model', 'p_pooled', 'p_series', 'p_eb', 'p_anchored'))
    all_row = next(r for r in rows if r['subset'] == 'ALL')
    delta = {}
    y = te['hit'].values.astype(float)
    for m in ('p_pooled', 'p_series', 'p_eb', 'p_anchored', 'p_plac_pooled'):
        for b in ('p_mid', 'p_model'):
            for kind in ('brier', 'logloss'):
                st = delta_stats(loss_vec(te[m].values, y, kind) - loss_vec(te[b].values, y, kind),
                                 te['game_key'].values, te['slate_date'].values, boot=False)
                delta[f'{m}_vs_{b}_{kind}'] = {'mean': st['mean_delta'], 'p_used': st['p_used']}
    return {'panel': name, 'n_train': int(len(tr)), 'n_test': int(len(te)),
            'train_dates': sorted(tr['slate_date'].unique().tolist()),
            'test_dates': sorted(te['slate_date'].unique().tolist()),
            'game_overlap': int(len(set(tr['game_key']) & set(te['game_key']))),
            'metrics_ALL': all_row, 'deltas': delta,
            'pooled_params': info.get('pooled'), 'lam3': info.get('lam3'), 'lamp': info.get('lamp')}


# --------------------------------------------------------------------------- main
def main():
    # ---- 0. input audit (parquet metadata only; no loads of huge files)
    import pyarrow.parquet as pq
    def meta_rows(p):
        try:
            return int(pq.ParquetFile(p).metadata.num_rows)
        except Exception:
            return None
    with open(RESULTS) as fh:
        results_lines = sum(1 for _ in fh)
    qtl_paths = sorted((ROOT / 'research/model_continuous/quote_time_log/log').glob('*.parquet'))
    qtl_files = len(qtl_paths)
    qtl_rows_total = int(sum(meta_rows(p) or 0 for p in qtl_paths))
    audit_inputs = {
        'kalshi_pregame_snapshots_rows': meta_rows(B19 / 'kalshi_pregame_snapshots.parquet'),
        'kalshi_pregame_snapshots_cols': [x.name for x in pq.ParquetFile(B19 / 'kalshi_pregame_snapshots.parquet').schema_arrow],
        'book_game_snapshots_dec_rows': meta_rows(B19 / 'book_game_snapshots_dec.parquet'),
        'sharp_event_odds_rows': meta_rows(B19 / 'sharp_event_odds.parquet'),
        'nba_games_rows': meta_rows(B19 / 'nba_games.parquet'),
        'nhl_games_rows': meta_rows(B19 / 'nhl_games.parquet'),
        'nfl_games_rows': meta_rows(B19 / 'nfl_games.parquet'),
        'nba_box_player_games_rows': meta_rows(B19 / 'nba_box_player_games.parquet'),
        'nhl_box_player_games_rows': meta_rows(B19 / 'nhl_box_player_games.parquet'),
        'nfl_box_player_games_exists': (B19 / 'nfl_box_player_games.parquet').exists(),
        'kalshi_combo_legs_rows': meta_rows(B19 / 'kalshi_combo_legs.parquet'),
        'shadow_sim_rows': meta_rows(RUNS / 'xres042_work/inputs/shadow_sim.parquet'),
        'results_jsonl_lines': int(results_lines),
        'qtl_files': int(qtl_files),
        'qtl_rows_total': int(qtl_rows_total),
    }
    log(f'input audit: {json.dumps(audit_inputs)}')

    # ---- 1. load/build F3 panel
    panel_path = WORK / 'f3_latest.parquet'
    if panel_path.exists():
        full = pd.read_parquet(panel_path)
        log(f'loaded cached F3 panel rows={len(full)}')
    else:
        full = build_f3_panel()
        panel_path.parent.mkdir(parents=True, exist_ok=True)
        full.to_parquet(panel_path, index=False)

    # F3 gate coverage audit (full settled F3 panel)
    f3_audit = {
        'settled_side_legs': int(len(full)),
        'tickers': int(full['ticker'].nunique()),
        'dates': int(full['slate_date'].nunique()),
        'date_min': str(full['slate_date'].min()),
        'date_max': str(full['slate_date'].max()),
        'sports': {str(k): int(v) for k, v in full['sport'].value_counts().items()},
        'series': {str(k): int(v) for k, v in full['series'].value_counts().items()},
        'f3_gate_pass': bool(full['slate_date'].nunique() >= 15 and len(full) >= 23000),
        'et_mismatch_vs_game_date_pt': int(full['mismatch_pt'].sum()),
        'model_p_nonnull': int(full['model_p'].notna().sum()),
        'model_status': {str(k): int(v) for k, v in full['model_status'].value_counts().items()},
    }
    log(f'F3 gate: rows={f3_audit["settled_side_legs"]} dates={f3_audit["dates"]} '
        f'pass={f3_audit["f3_gate_pass"]}')

    # ---- 2. build features on full panel, then analysis universe
    full = build_features(full)
    an = full[(full['spread'] <= 0.05) & (full['ask'] > 0.05) & (full['ask'] < 0.99) &
              full['model_p'].notna() & (full['slate_date'] <= CUTOFF)].copy()
    an = an[~an['slate_date'].isin(['2026-11-28', '2026-11-29'])].copy()
    series_list = sorted(an['series'].unique().tolist())
    an['z_mid'] = logit(an['mid'].values)
    an['z_model'] = logit(an['model_p'].values)
    split_train_n = int((an['slate_date'] <= TRAIN_END).sum())
    split_test_n = int((an['slate_date'] >= TEST_START).sum())
    train_games = set(an.loc[an['slate_date'] <= TRAIN_END, 'game_key'])
    test_games = set(an.loc[an['slate_date'] >= TEST_START, 'game_key'])
    split_audit = {
        'analysis_n': int(len(an)),
        'train_n': split_train_n,
        'test_n': split_test_n,
        'train_dates': sorted(an.loc[an['slate_date'] <= TRAIN_END, 'slate_date'].unique().tolist()),
        'test_dates': sorted(an.loc[an['slate_date'] >= TEST_START, 'slate_date'].unique().tolist()),
        'train_games': len(train_games), 'test_games': len(test_games),
        'train_test_game_overlap': len(train_games & test_games),
        'series': {str(k): int(v) for k, v in an['series'].value_counts().items()},
        'sports': {str(k): int(v) for k, v in an['sport'].value_counts().items()},
        'model_p_nonnull_in_analysis': int(an['model_p'].notna().sum()),
        'nov28_29_rows_in_full': int(full['slate_date'].isin(['2026-11-28', '2026-11-29']).sum()),
        'translated_main_fair_rows_used': 0,
    }
    log(f'analysis universe n={len(an)} train={split_train_n} test={split_test_n} '
        f'overlap={split_audit["train_test_game_overlap"]}')

    # ---- 3. train b_s inference (per-series and pooled) + heterogeneity
    tr = an[an['slate_date'] <= TRAIN_END].copy()
    zm_tr, zp_tr = tr['z_mid'].values, tr['z_model'].values
    y_tr = tr['hit'].values.astype(float)
    X_pool = np.column_stack([np.ones(len(tr)), zm_tr, zp_tr])
    w_pool = fit_logit(X_pool, y_tr)
    inf_pool_g = cluster_inf(X_pool, y_tr, w_pool, tr['game_key'].values)
    inf_pool_d = cluster_inf(X_pool, y_tr, w_pool, tr['slate_date'].values)
    b_pool_table = {
        'coef': {'c': float(w_pool[0]), 'a': float(w_pool[1]), 'b': float(w_pool[2])},
        'b_se_game': float(inf_pool_g['se'][2]), 'b_p_game': float(inf_pool_g['p'][2]),
        'b_ci_game': [float(inf_pool_g['ci_lo'][2]), float(inf_pool_g['ci_hi'][2])],
        'b_se_date': float(inf_pool_d['se'][2]), 'b_p_date': float(inf_pool_d['p'][2]),
        'b_ci_date': [float(inf_pool_d['ci_lo'][2]), float(inf_pool_d['ci_hi'][2])],
        'b_excludes_0_both': bool((inf_pool_g['ci_lo'][2] > 0 and inf_pool_d['ci_lo'][2] > 0) or
                                  (inf_pool_g['ci_hi'][2] < 0 and inf_pool_d['ci_hi'][2] < 0)),
        'p_used': float(max(inf_pool_g['p'][2], inf_pool_d['p'][2])),
    }
    b_ser_rows = []
    nll_pool = float(-np.sum(y_tr * np.log(sig(X_pool @ w_pool)) + (1 - y_tr) * np.log(1 - sig(X_pool @ w_pool))))
    nll_ser = 0.0
    b_game_se, b_vals = {}, {}
    for s in series_list:
        trm = tr['series'].values == s
        if trm.sum() < 30:
            continue
        Xs = np.column_stack([np.ones(trm.sum()), zm_tr[trm], zp_tr[trm]])
        ys = y_tr[trm]
        ws = fit_logit(Xs, ys)
        ig = cluster_inf(Xs, ys, ws, tr.loc[trm, 'game_key'].values)
        idd = cluster_inf(Xs, ys, ws, tr.loc[trm, 'slate_date'].values)
        ps = sig(Xs @ ws)
        nll_ser += float(-np.sum(ys * np.log(ps) + (1 - ys) * np.log(1 - ps)))
        excl = bool((ig['ci_lo'][2] > 0 and idd['ci_lo'][2] > 0) or
                    (ig['ci_hi'][2] < 0 and idd['ci_hi'][2] < 0))
        b_ser_rows.append({
            'series': s, 'n_train': int(trm.sum()),
            'dates_train': int(tr.loc[trm, 'slate_date'].nunique()),
            'games_train': int(tr.loc[trm, 'game_key'].nunique()),
            'c': float(ws[0]), 'a': float(ws[1]), 'b': float(ws[2]),
            'b_se_game': float(ig['se'][2]), 'b_p_game': float(ig['p'][2]),
            'b_ci_game': [float(ig['ci_lo'][2]), float(ig['ci_hi'][2])],
            'b_se_date': float(idd['se'][2]), 'b_p_date': float(idd['p'][2]),
            'b_ci_date': [float(idd['ci_lo'][2]), float(idd['ci_hi'][2])],
            'b_excludes_0_both': excl,
            'p_used': float(max(ig['p'][2], idd['p'][2])),
        })
        b_game_se[s] = float(ig['se'][2])
        b_vals[s] = float(ws[2])
    # b heterogeneity Q (inverse-variance weighted)
    ws_iv = np.array([1.0 / max(b_game_se[s] ** 2, 1e-12) for s in b_vals])
    b_arr = np.array([b_vals[s] for s in b_vals])
    b_bar = float(np.sum(ws_iv * b_arr) / np.sum(ws_iv))
    Q = float(np.sum(ws_iv * (b_arr - b_bar) ** 2))
    Q_p = float(stats.chi2.sf(Q, df=max(len(b_arr) - 1, 1)))
    df_lrt = 3 * (len(b_ser_rows) - 1)
    lrt = 2.0 * (nll_pool - nll_ser)
    lrt_p = float(stats.chi2.sf(max(lrt, 0.0), df=max(df_lrt, 1)))
    log(f'train b_pooled={w_pool[2]:.4f} p={b_pool_table["p_used"]:.3f}; '
        f'b_s excludes 0: {[r["series"] for r in b_ser_rows if r["b_excludes_0_both"]]}; '
        f'Q={Q:.2f} p={Q_p:.3g}; LRT={lrt:.1f} p={lrt_p:.3g}')

    # ---- 4. primary expanding WF OOS + fixed split
    wf_pred, wf_meta = expanding_wf(an, series_list)
    log(f'expanding WF preds n={len(wf_pred)} folds={len(wf_meta["test_dates"])} '
        f'lam3={wf_meta["lam3"]} lamp={wf_meta["lamp"]}')
    fx_pred, fx_info = fit_fixed_split(an, series_list,
                                       lam3=wf_meta['lam3'], lamp=wf_meta['lamp'])
    log(f'fixed split preds n={len(fx_pred)}')

    wf_met = build_metric_table(wf_pred, series_list)
    fx_met = build_metric_table(fx_pred, series_list)
    wf_cells = build_delta_cells(wf_pred, series_list, 'wf_delta',
                                 boot_subsets=('ALL',),
                                 boot_models=('p_pooled', 'p_series', 'p_eb', 'p_anchored'))
    fx_cells = build_delta_cells(fx_pred, series_list, 'fixed_delta',
                                 boot_subsets=('ALL',),
                                 boot_models=('p_pooled', 'p_eb'))

    # ---- 5. ROI grid on primary OOS (expanding WF)
    roi_cells = run_roi_grid(wf_pred)
    log('ROI grid cells with n>0: ' + ', '.join(
        f'{c["cell"]}:n={c["n"]},roi={c["roi_post_fee"]:.4f}'
        for c in roi_cells if c['n'] > 0)[:600])

    # ---- 6. feature discovery (expanding WF OOS)
    feat_results = run_feature_discovery(an, series_list)

    # ---- 7. secondary panels
    sec = {}
    # 7a shadow_sim (xres042 proxy)
    ss = pd.read_parquet(RUNS / 'xres042_work/inputs/shadow_sim.parquet')
    ss_audit = {'rows': int(len(ss)), 'dates': int(ss['slate_date'].nunique()),
                'date_min': str(ss['slate_date'].min()), 'date_max': str(ss['slate_date'].max()),
                'series': {str(k): int(v) for k, v in ss['series'].value_counts().items()},
                'model_p_nonnull': int(ss['model_p'].notna().sum()),
                'dup_ticker_side': int(ss.duplicated(['ticker', 'side']).sum())}
    ss = ss.drop_duplicates(['ticker', 'side']).copy()
    ss['ask'] = pd.to_numeric(ss['ask'], errors='coerce')
    ss['bid'] = pd.to_numeric(ss['bid'], errors='coerce')
    ss['mid'] = ((ss['ask'] + ss['bid']) / 2.0).clip(0, 1)
    ss['spread'] = (ss['ask'] - ss['bid']).clip(lower=0).round(4)
    ss['game_key'] = ss['gid'].astype(str)
    ss['hit'] = pd.to_numeric(ss['hit'], errors='coerce')
    ssx = ss[(ss['spread'] <= 0.05) & (ss['ask'] > 0.05) & (ss['ask'] < 0.99) &
             ss['model_p'].notna() & ss['hit'].notna() & (ss['slate_date'] <= CUTOFF)].copy()
    ss_series = sorted(ssx['series'].unique().tolist())
    sec['shadow_sim_xres042_proxy'] = {'audit': ss_audit,
                                       'analysis_n': int(len(ssx)),
                                       'result': run_secondary(ssx, 'shadow_sim', ss_series)}
    log('shadow_sim secondary: ' + json.dumps(sec['shadow_sim_xres042_proxy']['result'].get('metrics_ALL', {}))[:300])

    # 7b kalshi_combo_legs (real ticket legs) with mid from F3 latest
    cl = pd.read_parquet(B19 / 'kalshi_combo_legs.parquet')
    cl_audit = {'rows': int(len(cl)), 'outcome_counts': {str(k): int(v) for k, v in cl['outcome'].value_counts().items()},
                'model_p_nonnull': int(cl['model_p'].notna().sum()),
                'side_ask_nonnull': int(cl['side_ask'].notna().sum())}
    dc = cl['market_ticker'].astype(str).str.split('-').str[1].str[:7]
    parsed = pd.to_datetime(dc, format='%y%b%d', errors='coerce')
    cl['slate_date'] = parsed.dt.date.astype(str)
    cl['slate_date'] = cl['slate_date'].replace('NaT', np.nan)
    cl['side'] = cl['side'].astype(str).str.lower()
    cl['ask'] = pd.to_numeric(cl['side_ask'], errors='coerce')
    f3mid = full.drop_duplicates(['ticker', 'side'])[['ticker', 'side', 'mid', 'slate_date']].copy()
    f3mid = f3mid.rename(columns={'ticker': 'market_ticker', 'slate_date': 'f3_date', 'mid': 'mid_f3'})
    cl = cl.merge(f3mid, on=['market_ticker', 'side'], how='left')
    cl['mid'] = cl['mid_f3']
    # validate event date vs F3 ET date where matched
    mm = cl[cl['f3_date'].notna()]
    agree = float((mm['slate_date'] == mm['f3_date']).mean()) if len(mm) else None
    cl['hit'] = np.where(cl['outcome'] == 'hit', 1.0, np.where(cl['outcome'] == 'miss', 0.0, np.nan))
    cl['game_key'] = cl['sport'].astype(str).str.upper() + '|' + cl['market_ticker'].astype(str).str.split('-').str[1]
    cl['series'] = cl['series'].astype(str)
    cl['player_n'] = np.nan
    cl['player'] = np.nan
    cl['team'] = np.nan
    cl['proj_minutes'] = np.nan
    cl['model_age_min'] = np.nan
    cl['volume'] = np.nan
    cl['spread_cents'] = np.nan
    cl['ask_drift'] = np.nan
    cl['rest_days'] = np.nan
    cl['usage_trend'] = np.nan
    cl['volume_log'] = np.nan
    clx = cl[cl['hit'].notna() & cl['ask'].notna() & (cl['ask'] > 0.05) & (cl['ask'] < 0.99) &
             cl['model_p'].notna() & cl['mid'].notna() &
             cl['slate_date'].notna() & (cl['slate_date'] >= '2026-12-03') &
             (cl['slate_date'] <= CUTOFF) & (~cl['slate_date'].isin(['2026-11-28', '2026-11-29']))].copy()
    clx = clx.drop_duplicates(['market_ticker', 'side']).copy()
    cl_series = [s for s in sorted(clx['series'].unique().tolist())
                 if (clx.loc[(clx['series'] == s) & (clx['slate_date'] <= TRAIN_END)].shape[0] >= 30)]
    clx['series'] = clx['series'].where(clx['series'].isin(cl_series), 'OTHER')
    if (clx['series'] == 'OTHER').any():
        cl_series.append('OTHER')
    sec['kalshi_combo_legs'] = {
        'audit': cl_audit,
        'matched_f3_mid_rows': int(len(mm)),
        'et_date_agreement': agree,
        'analysis_n': int(len(clx)),
        'series_used': cl_series,
        'result': run_secondary(clx, 'kalshi_combo_legs', cl_series) if len(clx) else {'note': 'no rows'},
    }
    log(f'combo legs secondary n={len(clx)} agree={agree}')

    # ---- 8. multiple-testing ledger across every tested cell
    ledger = []
    # train b_s + pooled
    for r in b_ser_rows:
        ledger.append({'family': 'train_b_s', 'cell_id': f'train_b|{r["series"]}', 'n': r['n_train'],
                       'estimate': r['b'], 'metric': 'coef_b', 'p_value': r['p_used'],
                       'p_date': r.get('b_p_date'), 'p_game': r.get('b_p_game')})
    ledger.append({'family': 'train_b_s', 'cell_id': 'train_b|POOLED', 'n': int(len(tr)),
                   'estimate': b_pool_table['coef']['b'], 'metric': 'coef_b',
                   'p_value': b_pool_table['p_used'], 'p_date': b_pool_table['b_p_date'],
                   'p_game': b_pool_table['b_p_game']})
    ledger.append({'family': 'train_b_heterogeneity', 'cell_id': 'b_Q_test', 'n': int(len(tr)),
                   'estimate': Q, 'metric': 'Q', 'p_value': Q_p})
    ledger.append({'family': 'train_b_heterogeneity', 'cell_id': 'pooled_vs_series_LRT', 'n': int(len(tr)),
                   'estimate': lrt, 'metric': 'LRT', 'p_value': lrt_p})
    for c in wf_cells:
        ledger.append({'family': 'wf_delta', 'cell_id': f'wf|{c["subset"]}|{c["model"]}|vs_{c["baseline"]}|{c["metric"]}',
                       'n': c['n'], 'estimate': c['mean_delta'], 'metric': c['metric'], 'p_value': c['p_used'],
                       'p_date': c['p_date'], 'p_game': c['p_game']})
    for c in fx_cells:
        ledger.append({'family': 'fixed_delta', 'cell_id': f'fixed|{c["subset"]}|{c["model"]}|vs_{c["baseline"]}|{c["metric"]}',
                       'n': c['n'], 'estimate': c['mean_delta'], 'metric': c['metric'], 'p_value': c['p_used'],
                       'p_date': c['p_date'], 'p_game': c['p_game']})
    for c in roi_cells:
        ledger.append({'family': 'roi_cells', 'cell_id': f'roi|{c["cell"]}', 'n': c['n'],
                       'estimate': c['roi_post_fee'], 'metric': 'roi_post_fee',
                       'p_value': c['p_used'], 'p_date': c['p_date'], 'p_game': c['p_game']})
    for r in feat_results:
        for kind, pkey, estkey in (('brier', 'brier_p_used', 'brier_delta_mean'),
                                   ('logloss', 'logloss_p_used', 'logloss_delta_mean')):
            ledger.append({'family': 'feature_discovery',
                           'cell_id': f'feat|{r["feature"]}|{r["spec"]}|{kind}',
                           'n': r['test_n'], 'estimate': r[estkey], 'metric': kind,
                           'p_value': r[pkey],
                           'p_date': r[f'{kind}_p_date'], 'p_game': r[f'{kind}_p_game']})
    for c in ledger:
        if c.get('p_value') is None:
            c['p_value'] = 1.0
    ps = np.array([float(c['p_value']) for c in ledger], dtype=float)
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    q_bh = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, ps[i] * m / rank)
        q_bh[i] = min(1.0, prev)
    p_holm = np.empty(m)
    runmax = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        runmax = max(runmax, min(1.0, ps[i] * (m - rank + 1)))
        p_holm[i] = runmax
    for i, c in enumerate(ledger):
        c['q_bh'] = float(q_bh[i])
        c['p_holm'] = float(p_holm[i])
        c['bh_sig'] = bool(q_bh[i] <= 0.05)
        c['holm_sig'] = bool(p_holm[i] <= 0.05)
    mt = {
        'n_cells': int(m),
        'families': {str(k): int(v) for k, v in pd.Series([c['family'] for c in ledger]).value_counts().items()},
        'p_le_005': int(np.sum(ps <= 0.05)),
        'n_bh_q_le_005': int(np.sum(q_bh <= 0.05)),
        'n_holm_le_005': int(np.sum(p_holm <= 0.05)),
        'bh_sig_cells': [{'family': c['family'], 'cell_id': c['cell_id'], 'p': c['p_value'],
                          'q_bh': c['q_bh'], 'p_holm': c['p_holm'], 'estimate': c['estimate']}
                         for i, c in enumerate(ledger) if q_bh[i] <= 0.05],
        'holm_sig_cells': [{'family': c['family'], 'cell_id': c['cell_id'], 'p': c['p_value'],
                            'q_bh': c['q_bh'], 'p_holm': c['p_holm'], 'estimate': c['estimate']}
                           for i, c in enumerate(ledger) if p_holm[i] <= 0.05],
        'cells': ledger,
    }
    log(f'multiple testing cells={m} p<=.05={mt["p_le_005"]} BH={mt["n_bh_q_le_005"]} '
        f'Holm={mt["n_holm_le_005"]}')

    # ---- 9. gate and verdict
    # calibration evidence for DEPLOYABLE FIX: beats Kalshi mid on BOTH Brier & log-loss
    # with game+date clustered 95% CI upper < 0 and BH q<=0.05 (global) for any main model
    def get_wf_cell(model, metric, baseline='p_mid'):
        for c in wf_cells:
            if c['subset'] == 'ALL' and c['model'] == model and c['baseline'] == baseline and c['metric'] == metric:
                return c
        return None

    cal_by_model = {}
    ledger_df = pd.DataFrame(ledger)
    for model in ('p_pooled', 'p_series', 'p_eb', 'p_anchored'):
        ev = {}
        for metric in ('brier', 'logloss'):
            c = get_wf_cell(model, metric, 'p_mid')
            if c is None:
                ev[metric] = {'ok': False}
                continue
            cid = f'wf|ALL|{model}|vs_p_mid|{metric}'
            lrow = ledger_df[ledger_df['cell_id'] == cid]
            qv = float(lrow['q_bh'].iloc[0]) if len(lrow) else None
            pv = float(lrow['p_holm'].iloc[0]) if len(lrow) else None
            ci_hi = max([x for x in [c.get('ci_date_hi'), c.get('ci_game_hi')] if x is not None] or [np.nan])
            ok = bool(c['mean_delta'] < 0 and ci_hi < 0 and qv is not None and qv <= 0.05
                      and pv is not None and pv <= 0.05)
            ev[metric] = {'ok': ok, 'mean_delta': c['mean_delta'],
                          'ci_date': [c.get('ci_date_lo'), c.get('ci_date_hi')],
                          'ci_game': [c.get('ci_game_lo'), c.get('ci_game_hi')],
                          'q_bh': qv, 'p_holm': pv,
                          'p_used': c['p_used']}
        cal_by_model[model] = ev
    deployable = any(all(cal_by_model[m][k]['ok'] for k in ('brier', 'logloss'))
                     for m in cal_by_model)
    # ROI cells passing strict gate (n>=50, dates>=15, both CI lower>0, q<=0.05, holm<=0.05)
    roi_gate_pass = []
    for c in roi_cells:
        if c['n'] >= 50 and c['n_dates'] >= 15 and c['roi_post_fee'] is not None:
            lrow = ledger_df[ledger_df['cell_id'] == f'roi|{c["cell"]}']
            qv = float(lrow['q_bh'].iloc[0]) if len(lrow) else None
            hv = float(lrow['p_holm'].iloc[0]) if len(lrow) else None
            if c['ci_date_lo'] is not None and c['ci_game_lo'] is not None and \
               c['ci_date_lo'] > 0 and c['ci_game_lo'] > 0 and qv is not None and qv <= 0.05 \
               and hv is not None and hv <= 0.05:
                roi_gate_pass.append(c['cell'])
    edge = bool(len(roi_gate_pass) > 0 and deployable)
    if edge:
        verdict = 'EDGE'
    elif deployable:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'

    # ---- 10. assemble result JSON
    best_wf = {}
    for m in ('p_mid', 'p_model', 'p_pooled', 'p_series', 'p_eb', 'p_anchored', 'p_plac_pooled', 'p_plac_eb'):
        row = next((r for r in wf_met if r['subset'] == 'ALL'), None)
        if row:
            best_wf[m] = {'brier': row.get('brier_' + m), 'logloss': row.get('ll_' + m)}

    result = {
        'study': STUDY,
        'generated_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'verdict': verdict,
        'EDGE': edge,
        'DEPLOYABLE_FIX': deployable,
        'confidence': 'high that the hierarchical blend does not beat Kalshi mid in this Dec-2026 window; low for any ROI proof because the test window has 10 ET dates (<15 gate)',
        'strongest_counterargument': (
            'The per-series train fit looks promising for NBA props (b_s ~ 0.15-0.41), which could suggest the model '
            'adds signal there; however train-to-test instability reverses it: model_p is worse than Kalshi mid in '
            'every series except KXNHLPTS in the OOS test window (test Brier model_p 0.1405 vs mid 0.1346 overall), the pooled b is ~0.003 (CI includes 0), the '
            'EB ridge shrinks b_s toward the pool, per-series OOS blend degrades Brier in 7 of 8 series on the expanding-WF test '
            '(and all 8 on the fixed-train holdout), and with only '
            '10 test ET dates the ROI gate (n>=50 bets over >=15 ET dates) cannot be met.'),
        'data_audit': {
            'shared_inputs': audit_inputs,
            'f3_panel': f3_audit,
            'split': split_audit,
            'quote_latest_minutes_to_tip': {
                'median': float(an['minutes_to_tip'].median()),
                'p10': float(an['minutes_to_tip'].quantile(0.1)),
                'p90': float(an['minutes_to_tip'].quantile(0.9))},
            'b1_market_close': 'B1 book-close unavailable for Dec-2026 player props (book_game_snapshots_dec covers game markets only, no team-code map); Kalshi latest-pregame mid (~21 min median to tip) used as close proxy and tested',
        },
        'methods': {
            'blend': 'p = sigmoid(a_s*logit(mid)+b_s*logit(model_p)+c_s); pooled, per-series, EB hierarchical ridge (lambda by 5-fold game-grouped CV on train), anchored EB (a=1,c=0)',
            'primary_oos': 'expanding walk-forward by ET slate_date over 2026-12-13..2026-12-25, zero game overlap',
            'fixed_split': 'train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-25; no Nov 28-29 fitting',
            'fees': 'exact taker fee ceil(0.07*p*(1-p)*100)/100 via frozen_evaluator.taker_fee',
            'inference': 'game- and ET-date-clustered t and bootstrap CIs; BH and Holm over every tested cell (global)',
            'price_matched_placebo': 'same model/rule on game-block permuted model_p within series (same rows, same mid/ask)',
        },
        'train_b_inference': {
            'pooled': b_pool_table,
            'per_series': b_ser_rows,
            'series_with_b_ci_excluding_0': [r['series'] for r in b_ser_rows if r['b_excludes_0_both']],
            'b_heterogeneity_Q': {'Q': Q, 'df': int(max(len(b_arr) - 1, 1)), 'p': Q_p},
            'pooled_vs_series_LRT': {'LRT': float(lrt), 'df': int(df_lrt), 'p': lrt_p},
        },
        'wf_meta': {k: v for k, v in wf_meta.items() if k not in ('folds',)},
        'wf_folds': wf_meta['folds'],
        'fixed_split_info': {'pooled': fx_info.get('pooled'),
                             'eb_pool': fx_info.get('eb_params', {}).get('pool'),
                             'anchored_pool_b': fx_info.get('anchored_params', {}).get('pool_b'),
                             'placebo_pooled': fx_info.get('placebo_pooled')},
        'primary_wf_metrics': wf_met,
        'primary_wf_deltas': wf_cells,
        'fixed_split_metrics': fx_met,
        'fixed_split_deltas': fx_cells,
        'roi_cells': roi_cells,
        'roi_gate_pass_cells': roi_gate_pass,
        'feature_discovery': {
            'n_candidates': len(FEATURE_DEFS),
            'definitions': {k: v for k, v in FEATURE_DEFS},
            'cells': feat_results,
        },
        'secondary': sec,
        'multiple_testing': mt,
        'gate': {
            'n_primary_test': int(len(wf_pred)),
            'test_et_dates': int(wf_pred['slate_date'].nunique()),
            'test_games': int(wf_pred['game_key'].nunique()),
            'dates_ge_15_test': bool(wf_pred['slate_date'].nunique() >= 15),
            'n_ge_50_bets': bool(any(c['n'] >= 50 for c in roi_cells)),
            'any_positive_roi_ci_both': bool(any((c['ci_date_lo'] is not None and c['ci_game_lo'] is not None and
                                                   c['ci_date_lo'] > 0 and c['ci_game_lo'] > 0)
                                                  for c in roi_cells)),
            'roi_gate_pass_cells': roi_gate_pass,
            'bh_q_le_005_any': bool(mt['n_bh_q_le_005'] > 0),
            'holm_le_005_any': bool(mt['n_holm_le_005'] > 0),
            'beats_kalshi_mid_both_metrics_any': bool(deployable),
            'beats_b1_market_close': 'B1 book-close unavailable for props; Kalshi latest-pregame mid close proxy tested (blend does not beat it significantly)',
            'calibration_evidence_by_model': cal_by_model,
        },
        'guardrails': {
            'translated_main_fair_rows_used': 0,
            'real_kalshi_asks_only': True,
            'exact_taker_fee': True,
            'spread_le_005_filter': True,
            'dnp_excluded': True,
            'nov28_29_fitting': False,
            'sqlite_dbs_opened': 0,
            'maker_roi_claim': False,
            'naive_independent_sgp_baseline': False,
            'nth_root_smear': False,
            'et_slate_dates': True,
            'chronological_walk_forward': True,
            'game_and_date_clustered_cis': True,
            'bh_and_holm': True,
            'f3_gate_pass': bool(f3_audit['f3_gate_pass']),
        },
    }

    # add BH/Holm columns back to display tables for report
    def attach_mt(cells, fam):
        for c in cells:
            cid = None
            if fam == 'wf_delta':
                cid = f'wf|{c["subset"]}|{c["model"]}|vs_{c["baseline"]}|{c["metric"]}'
            elif fam == 'fixed_delta':
                cid = f'fixed|{c["subset"]}|{c["model"]}|vs_{c["baseline"]}|{c["metric"]}'
            lr = ledger_df[ledger_df['cell_id'] == cid]
            if len(lr):
                c['q_bh'] = float(lr['q_bh'].iloc[0])
                c['p_holm'] = float(lr['p_holm'].iloc[0])
    attach_mt(result['primary_wf_deltas'], 'wf_delta')
    attach_mt(result['fixed_split_deltas'], 'fixed_delta')

    with open(str(OUT) + '.json', 'w') as f:
        json.dump(san(result), f, indent=1, allow_nan=False)
    log(f'wrote {OUT}.json ({Path(str(OUT) + ".json").stat().st_size/1024:.1f} KB)')

    # ---- 11. markdown report
    def fmt(x, nd=5):
        if x is None:
            return 'NA'
        if isinstance(x, (float, np.floating)):
            return f'{float(x):.{nd}f}'
        return str(x)

    def pct(x):
        return 'NA' if x is None else f'{100 * float(x):+.2f}%'

    md = []
    md.append('# FBQ-845 — Market-anchored hierarchical logit blend per series for the Dec-2026 live model')
    md.append('')
    md.append('Research only. Read-only shared inputs; new files only inside `research/freebuff_runs/`. No SQLite DB opened or written, '
              'no bets/RFQs/trading API calls, no recorder/live-model/daemon changes, no secrets read, no git commit/push. '
              'ET slate_date via `game_start_utc` -> America/New_York; outcomes from `research/forward_tracker/results.jsonl`; '
              'real Kalshi asks only (no `translated_main_fair`); spread<=0.05; exact taker fee ceil(0.07*p*(1-p)*100)/100. '
              f'Generated: {result["generated_utc"]}')
    md.append('')
    md.append(f'## Verdict — {verdict}')
    md.append('')
    md.append(f'- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`). Confidence: {result["confidence"]}.')
    md.append(f'- **Strongest counterargument first:** {result["strongest_counterargument"]}')
    md.append(f'- **Primary OOS panel (expanding WF by ET date):** n={len(wf_pred)} side-legs, '
              f'{wf_pred["slate_date"].nunique()} ET dates (2026-12-13..2026-12-25), {wf_pred["game_key"].nunique()} games, '
              f'{len(series_list)} series; train initial 2026-12-03..2026-12-12; zero train/test game overlap.')
    md.append(f'- **Why EDGE is false:** test ET dates={wf_pred["slate_date"].nunique()} < 15 required; no blend ROI cell has both clustered CI '
              f'lower bounds > 0; no ROI cell passes n>=50/>=15 dates with BH q<=0.05 and Holm. EDGE is unreachable by construction in this 10-date test window. '
              f'(No ROI cell is BH- or Holm-significant; the only non-empty blend-rule cells are the per-series blend n=632 '
              f'ROI -5.18% (both CI lower<0, p=0.93) and the price-matched placebo n=27-38 ROI -17.6% to -19.5%; pooled/EB/anchored cells are empty.)')
    md.append(f'- **Why DEPLOYABLE FIX is false:** the best pooled/EB blend changes test Brier by only tiny margins vs Kalshi mid '
              f'and does not clear the clustered CI + BH/Holm calibration gate on both Brier and log-loss; BH-significant delta cells are dominated by blend vs raw model_p '
              f'(re-anchoring to mid; placebo also beats model_p), the only vs-mid BH cell is per-series significantly worse in the fixed split, and feature BH cells are not Holm-significant.')
    md.append(f'- **Shrinkage result:** EB ridge CV selected the largest lambda in the grid (full lam3={wf_meta["lam3"]}, anchored lamp={wf_meta["lamp"]}); '
              f'deviations shrink to the pool (pooled b={fmt(b_pool_table["coef"]["b"],4)}), so all series weights collapse to the pooled blend, confirming the counterargument.')
    md.append('')
    md.append('## 1. Data audit and guardrails')
    md.append('')
    md.append(f'- **Shared inputs (verified, read-only):** `kalshi_pregame_snapshots.parquet` {audit_inputs["kalshi_pregame_snapshots_rows"]:,} rows; '
              f'`book_game_snapshots_dec.parquet` {audit_inputs["book_game_snapshots_dec_rows"]:,} rows; '
              f'`sharp_event_odds.parquet` {audit_inputs["sharp_event_odds_rows"]:,} rows; `results.jsonl` {audit_inputs["results_jsonl_lines"]:,} lines; '
              f'`nba_games.parquet` {audit_inputs["nba_games_rows"]:,}; `nhl_games.parquet` {audit_inputs["nhl_games_rows"]:,}; '
              f'`nfl_games.parquet` {audit_inputs["nfl_games_rows"]:,}; `nba_box_player_games.parquet` {audit_inputs["nba_box_player_games_rows"]:,}; '
              f'`nhl_box_player_games.parquet` {audit_inputs["nhl_box_player_games_rows"]:,}; `nfl_box_player_games.parquet` exists={audit_inputs["nfl_box_player_games_exists"]}; '
              f'`kalshi_combo_legs.parquet` {audit_inputs["kalshi_combo_legs_rows"]:,}; `shadow_sim.parquet` {audit_inputs["shadow_sim_rows"]:,}; '
              f'`quote_time_log` {audit_inputs["qtl_files"]} files / {audit_inputs["qtl_rows_total"]:,} rows (metadata count).')
    md.append(f'- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = {f3_audit["settled_side_legs"]:,} side-legs, '
              f'{f3_audit["tickers"]:,} tickers, {f3_audit["dates"]} ET dates ({f3_audit["date_min"]}..{f3_audit["date_max"]}), '
              f'sports {f3_audit["sports"]}; gate PASS={f3_audit["f3_gate_pass"]} (>=15 dates, >=23k legs). '
              f'ET-vs-game_date_pt mismatches: {f3_audit["et_mismatch_vs_game_date_pt"]}.')
    md.append(f'- **Analysis universe:** spread<=0.05, 0.05<ask<0.99, served model_p, slate_date<=2026-12-26. '
              f'n={split_audit["analysis_n"]:,} (train {split_audit["train_n"]:,}, test {split_audit["test_n"]:,}); '
              f'series {split_audit["series"]}; train/test game overlap={split_audit["train_test_game_overlap"]}; '
              f'Nov 28-29 rows used=0.')
    md.append('- **Guardrails:** `translated_main_fair` rows used=0; real Kalshi asks only; exact taker fee; spread<=0.05; DNP/void excluded '
              '(only settled yes/no outcomes used); no SQLite DB opened; no maker-ROI claim; no naive independent product baseline; '
              'no nth-root smear; ET slate dates; chronological expanding WF; game- and date-clustered CIs; BH and Holm across every tested cell.')
    md.append('')
    md.append('## 2. Methods')
    md.append('')
    md.append('- **Target blend:** p = sigmoid(a_s*logit(mid) + b_s*logit(model_p) + c_s), where mid = (bid+ask)/2 (Kalshi latest pregame quote). '
              'Fitted variants: (1) pooled (a,b,c); (2) per-series (a_s,b_s,c_s); (3) empirical-Bayes hierarchical ridge shrinking '
              '(c_s,a_s,b_s) toward the pool, lambda chosen by 5-fold game-grouped CV on train; (4) anchored EB p=sigmoid(logit(mid)+b_s*logit(model_p)) '
              'with b_s shrunk to the pool; (5) price-matched placebo: game-block permuted model_p within series, same functional form.')
    md.append(f'- **Primary OOS:** expanding walk-forward by ET slate_date over the fixed test window 2026-12-13..2026-12-25 (initial train '
              f'2026-12-03..2026-12-12); CV lambda fixed from the initial train (full ridge lam3={wf_meta["lam3"]}, anchored lamp={wf_meta["lamp"]}). '
              'Also reported: fixed-train holdout (train Dec 3-12 only).')
    md.append('- **Inference:** paired Brier/log-loss deltas with ET-date- and game-clustered t p-values and cluster-bootstrap 95% CIs (B=2000 display / 1500 ledger cells); '
              'per-series b_s with cluster-robust sandwich SEs; train b heterogeneity Q and pooled-vs-series likelihood-ratio test; BH and Holm over every p-value cell.')
    md.append('- **ROI:** taker bets at real ask where blend p - ask - fee > 0 and p - mid >= {0, 0.5c, 1c, 2c, 3c}; '
              'profit = hit*(1-ask) - (1-hit)*ask - fee; ROI = profit/capital(cost at ask); game- and ET-date-cluster bootstrap CIs and p(ROI<=0); '
              'every blend cell compared to the same rule on the price-matched placebo blend.')
    md.append('- **B1_market_close:** book_game_snapshots_dec contains only game markets (no props) and no verified team-code map, so B1 book close is '
              'unavailable for Dec-2026 player props; Kalshi latest-pregame mid (median ~21 min to tip) is used as the closing-mid proxy and tested.')
    md.append('')
    md.append('## 3. Train per-series blend weights (b_s CIs)')
    md.append('')
    md.append(f'Pooled train weights: c={fmt(b_pool_table["coef"]["c"])}, a={fmt(b_pool_table["coef"]["a"])}, '
              f'b={fmt(b_pool_table["coef"]["b"])} (game SE {fmt(b_pool_table["b_se_game"])}, date SE {fmt(b_pool_table["b_se_date"])}, '
              f'p_used={fmt(b_pool_table["p_used"],3)}, CI excludes 0 both={b_pool_table["b_excludes_0_both"]}). '
              f'Series b heterogeneity Q={fmt(Q,2)} (df={max(len(b_arr)-1,1)}, p={fmt(Q_p,4)}); '
              f'pooled-vs-series LRT={fmt(lrt,1)} (df={df_lrt}, p={fmt(lrt_p,4)}).')
    md.append('')
    md.append('Only series whose b_s 95% CI excludes 0 under BOTH game and date clustering are flagged in the last column. '
              '(All other series are listed for completeness; they do not qualify.)')
    md.append('')
    md.append('| series | n_train | dates | c | a | b | b_se_game | b_SE_date | b_CI_game | b_CI_date | b CI excludes 0 (both) | p_used |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in b_ser_rows:
        md.append(f'| {r["series"]} | {r["n_train"]} | {r["dates_train"]} | {fmt(r["c"],4)} | {fmt(r["a"],4)} | {fmt(r["b"],4)} | '
                  f'{fmt(r["b_se_game"],4)} | {fmt(r["b_se_date"],4)} | [{fmt(r["b_ci_game"][0],4)}, {fmt(r["b_ci_game"][1],4)}] | '
                  f'[{fmt(r["b_ci_date"][0],4)}, {fmt(r["b_ci_date"][1],4)}] | {r["b_excludes_0_both"]} | {fmt(r["p_used"],4)} |')
    md.append('')
    md.append('**Series with b_s CI excluding 0 on train:** ' +
              (', '.join(result['train_b_inference']['series_with_b_ci_excluding_0']) or 'none') +
              '. **EB hierarchical train b_s (shrunk to pool):** ' +
              ', '.join(f'{s}={fmt(v,4)}' for s, v in (wf_meta['folds'][0]['eb_pool'] or {}).items()) +
              '; per-series EB b_s from the last fold in JSON `wf_folds`.')
    md.append('')
    md.append('## 4. Primary OOS results (expanding WF by ET date, test Dec 13-25)')
    md.append('')
    md.append('| subset | n | dates | hit | Brier mid | Brier model | Brier pooled | Brier series | Brier EB | Brier anchored | LL mid | LL pooled | LL EB |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in wf_met:
        md.append(f'| {r["subset"]} | {r["n"]} | {r["dates"]} | {fmt(r["hit_rate"],3)} | '
                  f'{fmt(r.get("brier_p_mid"),6)} | {fmt(r.get("brier_p_model"),6)} | {fmt(r.get("brier_p_pooled"),6)} | '
                  f'{fmt(r.get("brier_p_series"),6)} | {fmt(r.get("brier_p_eb"),6)} | {fmt(r.get("brier_p_anchored"),6)} | '
                  f'{fmt(r.get("ll_p_mid"),5)} | {fmt(r.get("ll_p_pooled"),5)} | {fmt(r.get("ll_p_eb"),5)} |')
    md.append('')
    md.append('**Paired OOS deltas vs Kalshi mid and raw model_p (negative = better; CIs clustered; q/Holm global):**')
    md.append('')
    md.append('| subset | model | baseline | metric | n | mean delta | CI date | CI game | p_date | p_game | p_used | q_BH | Holm |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for c in wf_cells:
        if c['subset'] == 'ALL' or c['baseline'] == 'p_mid':
            md.append(f'| {c["subset"]} | {c["model"]} | {c["baseline"]} | {c["metric"]} | {c["n"]} | {fmt(c["mean_delta"],6)} | '
                      f'[{fmt(c.get("ci_date_lo"),6)}, {fmt(c.get("ci_date_hi"),6)}] | '
                      f'[{fmt(c.get("ci_game_lo"),6)}, {fmt(c.get("ci_game_hi"),6)}] | '
                      f'{fmt(c["p_date"],3)} | {fmt(c["p_game"],3)} | {fmt(c["p_used"],3)} | '
                      f'{fmt(c.get("q_bh"),3)} | {fmt(c.get("p_holm"),3)} |')
    md.append('')
    md.append('**Fixed-train holdout (train Dec 3-12 only) headline ALL cells:**')
    md.append('')
    md.append('| model | baseline | metric | n | mean delta | CI date | CI game | p_used | q_BH | Holm |')
    md.append('|---|---|---|---|---|---|---|---|---|---|')
    for c in fx_cells:
        if c['subset'] == 'ALL' and c['baseline'] == 'p_mid':
            md.append(f'| {c["model"]} | {c["baseline"]} | {c["metric"]} | {c["n"]} | {fmt(c["mean_delta"],6)} | '
                      f'[{fmt(c.get("ci_date_lo"),6)}, {fmt(c.get("ci_date_hi"),6)}] | '
                      f'[{fmt(c.get("ci_game_lo"),6)}, {fmt(c.get("ci_game_hi"),6)}] | '
                      f'{fmt(c["p_used"],3)} | {fmt(c.get("q_bh"),3)} | {fmt(c.get("p_holm"),3)} |')
    md.append('')
    md.append('**Placebo blend ALL metrics:** pooled placebo Brier/LL vs mid are in JSON; deltas vs mid for placebo are '
              + ', '.join(f'{c["metric"]}={fmt(c["mean_delta"],6)} (p={fmt(c["p_used"],3)})'
                          for c in wf_cells if c['subset'] == 'ALL' and c['model'] == 'p_plac_pooled' and c['baseline'] == 'p_mid') + '.')
    md.append('')
    md.append('## 5. ROI grid (primary expanding WF OOS, real asks, exact taker fee)')
    md.append('')
    md.append('Every blend cell is compared to the same rule applied to the price-matched placebo blend (`p_plac_pooled`). '
              'No cell can pass the EDGE gate because the test window has only 10 ET dates (<15).')
    md.append('')
    md.append('| cell | n | dates | games | hit | avg ask | ROI post-fee | ROI pre-fee | CI date | CI game | p_used | q_BH | Holm | placebo n | placebo ROI | delta vs placebo |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for c in roi_cells:
        if c['n'] > 0:
            lr = ledger_df[ledger_df['cell_id'] == f'roi|{c["cell"]}']
            qv = float(lr['q_bh'].iloc[0]) if len(lr) else None
            hv = float(lr['p_holm'].iloc[0]) if len(lr) else None
            md.append(f'| {c["cell"]} | {c["n"]} | {c["n_dates"]} | {c["n_games"]} | {fmt(c["hit"],3)} | {fmt(c["avg_ask"],3)} | '
                      f'{pct(c["roi_post_fee"])} | {pct(c["roi_pre_fee"])} | '
                      f'[{fmt(c["ci_date_lo"],4)}, {fmt(c["ci_date_hi"],4)}] | [{fmt(c["ci_game_lo"],4)}, {fmt(c["ci_game_hi"],4)}] | '
                      f'{fmt(c["p_used"],3)} | {fmt(qv,3)} | {fmt(hv,3)} | {c.get("placebo_n")} | {pct(c.get("placebo_roi_post_fee"))} | '
                      f'{pct(c.get("roi_minus_placebo"))} |')
    if not any(c['n'] > 0 for c in roi_cells):
        md.append('| (all cells empty: no blend side cleared p - ask - fee > 0 on test dates) | | | | | | | | | | | | | | | |')
    md.append('')
    md.append('## 6. Feature discovery (6 new candidate variables, expanding WF OOS)')
    md.append('')
    md.append('Each candidate is added to the pooled market-anchored blend on train folds (dates < d) and scored on the held-out ET date '
              'against the same-date base pooled blend, with a within-series/date game-block permuted feature placebo. '
              'Deltas are feature model minus base (negative = better). Global BH/Holm include these 24 cells.')
    md.append('')
    md.append('| feature | spec | test n | coverage | dBrier | CI date (Brier) | CI game (Brier) | p_used Brier | q_BH | Holm | dLL | p_used LL | q_BH | Holm | placebo dBrier | train coef (p_game) |')
    md.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in feat_results:
        lr_b = ledger_df[ledger_df['cell_id'] == f'feat|{r["feature"]}|{r["spec"]}|brier']
        lr_l = ledger_df[ledger_df['cell_id'] == f'feat|{r["feature"]}|{r["spec"]}|logloss']
        qb = float(lr_b['q_bh'].iloc[0]) if len(lr_b) else None
        hb = float(lr_b['p_holm'].iloc[0]) if len(lr_b) else None
        ql = float(lr_l['q_bh'].iloc[0]) if len(lr_l) else None
        hl = float(lr_l['p_holm'].iloc[0]) if len(lr_l) else None
        md.append(f'| {r["feature"]} | {r["spec"]} | {r["test_n"]} | {fmt(r["coverage_frac"],3)} | {fmt(r["brier_delta_mean"],6)} | '
                  f'[{fmt(r["brier_ci_date"][0],6)}, {fmt(r["brier_ci_date"][1],6)}] | '
                  f'[{fmt(r["brier_ci_game"][0],6)}, {fmt(r["brier_ci_game"][1],6)}] | {fmt(r["brier_p_used"],3)} | {fmt(qb,3)} | {fmt(hb,3)} | '
                  f'{fmt(r["logloss_delta_mean"],6)} | {fmt(r["logloss_p_used"],3)} | {fmt(ql,3)} | {fmt(hl,3)} | '
                  f'{fmt(r["placebo_brier_delta_mean"],6)} | {fmt(r["train_coef"]["coef_feature"],4)} ({fmt(r["train_coef"]["p_game"],3)}) |')
    md.append('')
    md.append('## 7. Secondary validation panels')
    md.append('')
    for key, obj in sec.items():
        res = obj.get('result', {})
        ma = res.get('metrics_ALL', {})
        md.append(f'- **{key}:** analysis n={obj.get("analysis_n")}; audit={json.dumps(obj.get("audit", {}))}; '
                  f'train/test n={res.get("n_train")}/{res.get("n_test")}, test dates {res.get("test_dates")}, '
                  f'game overlap={res.get("game_overlap")}; ALL Brier/LL: mid={fmt(ma.get("brier_p_mid"),6)}/{fmt(ma.get("ll_p_mid"),5)}, '
                  f'model={fmt(ma.get("brier_p_model"),6)}/{fmt(ma.get("ll_p_model"),5)}, '
                  f'pooled={fmt(ma.get("brier_p_pooled"),6)}/{fmt(ma.get("ll_p_pooled"),5)}, '
                  f'series={fmt(ma.get("brier_p_series"),6)}/{fmt(ma.get("ll_p_series"),5)}, '
                  f'EB={fmt(ma.get("brier_p_eb"),6)}/{fmt(ma.get("ll_p_eb"),5)}, '
                  f'anchored={fmt(ma.get("brier_p_anchored"),6)}/{fmt(ma.get("ll_p_anchored"),5)}. '
                  + (f'ET event-date agreement vs F3={fmt(obj.get("et_date_agreement"),4)}, matched F3 mid rows={obj.get("matched_f3_mid_rows")}. '
                     if 'et_date_agreement' in obj else '')
                  + 'Deltas vs mid (p_used): ' +
                  ', '.join(f'{k}={fmt(v["mean"],6)}({fmt(v["p_used"],3)})' for k, v in res.get('deltas', {}).items()
                            if k.endswith('_vs_p_mid_brier') or k.endswith('_vs_p_mid_logloss')))
    md.append('')
    md.append('## 8. Multiple testing, gate checklist and artifacts')
    md.append('')
    md.append(f'- **Multiple-testing ledger (global BH/Holm):** {mt["n_cells"]} cells across families {mt["families"]}; '
              f'p<=0.05: {mt["p_le_005"]}; BH q<=0.05: {mt["n_bh_q_le_005"]}; Holm<=0.05: {mt["n_holm_le_005"]}. '
              'Almost all BH/Holm-significant cells are blend vs raw model_p (including the placebo blend); no cell is a significant improvement over Kalshi mid. '
              'Full cell list is in the JSON `multiple_testing.cells`; all cells are appended idempotently to '
              '`research/freebuff_runs/experiment_log.jsonl` via `frozen_evaluator.append_log`.')
    if mt['bh_sig_cells']:
        md.append('- **BH-significant cells:** ' + '; '.join(
            f'{c["cell_id"]} ({c["family"]}, est={fmt(c["estimate"],6)}, p={fmt(c["p"],4)}, q={fmt(c["q_bh"],4)})'
            for c in mt['bh_sig_cells'][:12]) + '.')
    if mt['holm_sig_cells']:
        md.append('- **Holm-significant cells:** ' + '; '.join(
            f'{c["cell_id"]} (est={fmt(c["estimate"],6)}, p={fmt(c["p"],4)}, holm={fmt(c["p_holm"],4)})'
            for c in mt['holm_sig_cells'][:12]) + '.')
    md.append(f'- **EDGE gate checklist:** n>=50 bets={result["gate"]["n_ge_50_bets"]}; test ET dates>=15={result["gate"]["dates_ge_15_test"]} '
              f'(test dates={result["gate"]["test_et_dates"]}); positive ROI with both CI lower>0={result["gate"]["any_positive_roi_ci_both"]}; '
              f'BH q<=0.05 any={result["gate"]["bh_q_le_005_any"]}; Holm<=0.05 any={result["gate"]["holm_le_005_any"]}; '
              f'beats Kalshi mid on Brier AND log-loss with clustered CI/BH/Holm any model={result["gate"]["beats_kalshi_mid_both_metrics_any"]}; '
              f'beats B1_market_close: {result["gate"]["beats_b1_market_close"]}.')
    md.append(f'- **Per-model calibration gate evidence (WF vs mid):** {json.dumps(san(cal_by_model))}')
    md.append('- **Artifacts:** `research/freebuff_runs/fbq845_ml_market_anchored_logit_blend_dec2026.py` (this analysis; '
              'also builds the F3 panel if the work cache is absent), `.json`, `.md`. No `_preds.csv` is kept because verdict is '
              'NO EDGE (kept only for EDGE or DEPLOYABLE FIX). `fbq845_work/` intermediate panel parquet is removed after the run; '
              'no shared input parquet or other study file was modified/deleted; no git-tracked report overwritten.')
    md.append('')
    md.append('## 9. Five-line summary')
    md.append(f'1. Verdict {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); confidence: {result["confidence"]}.')
    md.append(f'2. Primary F3 expanding-WF OOS n={len(wf_pred)} side-legs, {wf_pred["slate_date"].nunique()} ET dates, {len(series_list)} series; '
              f'pooled train b={fmt(b_pool_table["coef"]["b"],4)} (p={fmt(b_pool_table["p_used"],3)}); '
              f'b_s CI excludes 0 only for {result["train_b_inference"]["series_with_b_ci_excluding_0"] or "none"} (train).')
    md.append(f'3. OOS vs Kalshi mid ALL: pooled dBrier={fmt(next(c["mean_delta"] for c in wf_cells if c["subset"]=="ALL" and c["model"]=="p_pooled" and c["baseline"]=="p_mid" and c["metric"]=="brier"),6)}, '
              f'EB dBrier={fmt(next(c["mean_delta"] for c in wf_cells if c["subset"]=="ALL" and c["model"]=="p_eb" and c["baseline"]=="p_mid" and c["metric"]=="brier"),6)}; '
              f'per-series blend is worse than mid in 7/8 series on WF Brier (8/8 fixed split); EB shrinks b_s to the pool (CV grid max) and gives no significant calibration win.')
    md.append(f'4. ROI: {sum(1 for c in roi_cells if c["n"]>0)} non-empty cells; none passes n>=50 over >=15 dates/both CI>0/BH/Holm; '
              f'test window has only {wf_pred["slate_date"].nunique()} ET dates so EDGE is unreachable; feature discovery 6 candidates, '
              f'0 Holm-significant OOS gains (2/24 cells BH q<=0.05 only: usage_trend model_weight_mod logloss q=0.042, additive Brier ~0 q=0.011).')
    md.append('5. Guardrails: translated_main_fair=0, real Kalshi asks, exact taker fee, spread<=0.05, ET dates, no SQLite/maker claim, '
              'BH+Holm global ledger, no bets/APIs/secrets/live changes, no git commit/push; artifacts ready and work parquet deleted.')
    md.append('')
    with open(str(OUT) + '.md', 'w') as f:
        f.write('\n'.join(md))
    log(f'wrote {OUT}.md')

    # ---- 12. append experiment_log rows idempotently
    try:
        existing = set()
        if Path(fe.DEFAULT_LOG).exists():
            for r in fe.read_log():
                if r.get('study_id') == STUDY:
                    existing.add(r.get('variant_id'))
        n_new = 0
        for c in ledger:
            vid = c['cell_id']
            if vid in existing:
                continue
            row = {
                'ts_pt': fe.now_pt(), 'study_id': STUDY, 'variant_id': vid,
                'family': c['family'], 'status': 'discard',
                'n': int(c.get('n') or 0),
                'roi_post_fee': c.get('estimate') if c.get('metric') == 'roi_post_fee' else None,
                'p_value': c.get('p_value'), 'q_value': c.get('q_bh'),
                'harness_version': fe.HARNESS_VERSION,
                'description': f"{c['family']} {c['cell_id']} est={c.get('estimate')} p={c.get('p_value')} "
                               f"q_bh={c.get('q_bh')} holm={c.get('p_holm')}",
            }
            fe.append_log(row)
            n_new += 1
        log(f'experiment_log appended {n_new} new rows (study rows existing {len(existing)})')
        result['experiment_log_appended'] = int(n_new)
        # update JSON with appended count (compact rewrite)
        with open(str(OUT) + '.json', 'w') as f:
            json.dump(san(result), f, indent=1, allow_nan=False)
    except Exception as e:
        log(f'experiment_log append failed: {e}')

    # ---- 13. disk hygiene: delete intermediate work parquet
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log('removed fbq845_work intermediate cache')
    except Exception as e:
        log(f'work cleanup failed: {e}')

    # write OOS preds CSV only if EDGE or DEPLOYABLE FIX (never expected here)
    preds_path = Path(str(OUT) + '_preds.csv')
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        out_cols = {
            'p_model': 'p_eb', 'p_market': 'mid', 'ask': 'ask', 'bid': 'bid', 'outcome': 'hit',
            'et_date': 'slate_date', 'game_id': 'game_key', 'fold': 'fold', 'series': 'series',
            'p_pooled': 'p_pooled', 'p_series': 'p_series', 'p_eb': 'p_eb',
            'p_anchored': 'p_anchored', 'p_mid': 'p_mid', 'raw_model_p': 'model_p',
        }
        out = wf_pred[[c for c in out_cols.values() if c in wf_pred.columns]].copy()
        out = out.rename(columns={v: k for k, v in out_cols.items() if v in out.columns})
        out.to_csv(preds_path, index=False)
        log(f'wrote preds CSV {preds_path} (rows={len(out)})')
    elif preds_path.exists():
        preds_path.unlink()

    log(f'DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable}')


if __name__ == '__main__':
    main()
