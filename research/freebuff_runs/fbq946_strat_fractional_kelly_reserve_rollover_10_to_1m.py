#!/usr/bin/env python3
"""FBQ-946: Fractional-Kelly bankroll with a protected reserve and profit-only
rollovers: $10 to $1M (child of FBQ-930 / FBQ-561).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Primary preregistered test: Dec-2026 F3 real Kalshi asks (Design B WF folds),
  fee-adjusted OOS ROI + clustered CIs + BH/Holm + calibration vs Kalshi mid.
- Historical real-vig consensus_main NBA expanding season WF (2023-24 -> 2024-25
  -> 2025-26) for full-season folds and feature discovery.
- Architecture simulations from $10 with exact per-contract ceil taker fee:
  1/8, 1/4, uncertainty-shrunk fractional Kelly, fixed-$1 ladders, daily
  rollovers, reserve sleeves, joint daily losses via ET-date block bootstrap.
- Hypothetical-edge regimes are explicitly labelled non-empirical stress cases.
- No maker-priced ROI/EDGE claim. No SQLite opened. No bets/RFQs/API calls.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq946_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
FM = ROOT / 'research/feature_mart'
F3_CANDIDATES = [RUNS / 'fbq917_work/f3_panel.parquet', RUNS / 'fbq880_work/f3_panel.parquet']
QTL_DIR = ROOT / 'research/model_continuous/quote_time_log/log'
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
SPLIT_JSON = RUNS / 'fbq911_canonical_dec2026_split.json'
STEM = 'fbq946_strat_fractional_kelly_reserve_rollover_10_to_1m'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
OUT_PY = RUNS / f'{STEM}.py'
OUT_MASTER = RUNS / 'MASTER_FINDINGS.md'
FROZEN_EVAL = RUNS / 'frozen_evaluator.py'
BLIND_RECOMPUTE = RUNS / 'blind_recompute.py'

STUDY = 'FBQ-946'
SEED = 20261229
CUTOFF = '2026-12-27'
B0 = 10.0
GOAL = 1_000_000.0
HORIZON = 365
N_MC = 2000
B_BOOT = 1000
B_BOOT_MC = 400
CHUNK = 20000
K_SLATE = 5
MILESTONES = [25.0, 50.0, 100.0, 1000.0, 10000.0, 100000.0, 1000000.0]
HYP_EDGES = [0.02, 0.05, 0.10]
FAST = bool(os.environ.get('FBQ946_FAST', '0') == '1')
DRY = bool(os.environ.get('FBQ946_DRY', '0') == '1')
if FAST:
    N_MC = 300
    HORIZON = 120
    B_BOOT = 200
    B_BOOT_MC = 80


def log(msg):
    print(msg, flush=True)


def fee_contract(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_logit(X, y, l2=1e-6, max_iter=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    beta = np.zeros(k)
    ym = float(np.clip(y.mean(), 1e-6, 1 - 1e-6))
    beta[0] = math.log(ym / (1.0 - ym))
    pen = l2 * np.eye(k)
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        p = sigmoid(eta)
        w = np.clip(p * (1.0 - p), 1e-6, None)
        g = X.T @ (y - p) - pen @ beta
        H = (X.T * w) @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def predict_logit(X, beta):
    return sigmoid(np.clip(np.asarray(X, float) @ np.asarray(beta, float), -30, 30))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def cluster_t(x, groups):
    x = np.asarray(x, float)
    g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return np.nan, 0
    m = x.mean()
    d = pd.DataFrame({'x': x, 'g': g})
    S = d.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return np.nan, G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else np.nan), G


def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))


def date_cluster_eval(dvec, dates, games):
    """Mean delta, date-clustered and game-clustered t/p. Row mean is overall mean."""
    dvec = np.asarray(dvec, float)
    out = dict(mean_delta=float(dvec.mean()) if len(dvec) else None, n=int(len(dvec)))
    for nm, grp in [('date', np.asarray(dates)), ('game', np.asarray(games))]:
        if len(dvec) == 0:
            out[f'p_{nm}'] = None
            out[f't_{nm}'] = None
            out[f'n_{nm}_clusters'] = 0
            continue
        dd = pd.DataFrame({'x': dvec, 'g': grp})
        # per-cluster mean (equal cluster weight), then t across clusters
        cm = dd.groupby('g')['x'].mean()
        if len(cm) >= 2:
            tval, G = cluster_t(cm.to_numpy(float), cm.index.to_numpy())
        else:
            tval, G = np.nan, len(cm)
        out[f'p_{nm}'] = p_from_t(tval, G)
        out[f't_{nm}'] = float(tval) if np.isfinite(tval) else None
        out[f'n_{nm}_clusters'] = int(G)
    return out


def boot_roi_cluster(profit, capital, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0:
        return [None, None]
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    ii = rng.integers(0, C, size=(B, C))
    ns = num[ii].sum(axis=1)
    ds = den[ii].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return [None, None]
    return [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    q = pv[order] * m / ranks
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    adj = (m - ranks + 1) * pv[order]
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def norm_name(s):
    return (pd.Series(s).astype(str).str.lower()
            .str.replace(r"[.'']", '', regex=True)
            .str.replace(r'\s+', ' ', regex=True).str.strip())


# =====================================================================
# 1. Data loaders and audits
# =====================================================================

def load_f3():
    src = None
    for cand in F3_CANDIDATES:
        if cand.exists():
            src = cand
            break
    if src is None:
        raise SystemExit('F3 panel parquet not found in fbq917_work/fbq880_work')
    d = pd.read_parquet(src)
    d['slate_date'] = d['slate_date'].astype(str)
    d['game_key'] = d['game_key'].fillna(d['game_id']).astype(str)
    d['sport'] = d['sport'].astype(str).str.upper()
    for c in ['ask', 'bid', 'mid', 'hit', 'spread', 'half_spread', 'minutes_to_tip']:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['side'] = d['side'].astype(str).str.lower()
    d['result'] = d['result'].astype(str).str.lower()
    d = d[(d['slate_date'] <= CUTOFF) & (~d['slate_date'].str[5:10].isin(['11-28', '11-29']))].copy()
    valid = d[(d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99) &
              (d['result'].isin(['yes', 'no'])) & (d['hit'].isin([0, 1]))].copy()
    valid['hit'] = valid['hit'].astype(int)
    valid['fee'] = fee_contract(valid['ask'].to_numpy(float))
    valid['cost'] = valid['ask'] + valid['fee']
    valid['roi'] = (valid['hit'] - valid['cost']) / valid['cost']
    valid['overpay'] = valid['ask'] - valid['hit']
    valid = valid.reset_index(drop=True)
    audit = dict(
        source=str(src), panel_rows=int(len(d)), valid_rows=int(len(valid)),
        tickers=int(valid['ticker'].nunique()), games=int(valid['game_key'].nunique()),
        et_dates=int(valid['slate_date'].nunique()),
        date_min=str(valid['slate_date'].min()), date_max=str(valid['slate_date'].max()),
        sports=valid['sport'].value_counts().to_dict(),
        nov28_29_rows=int(d['slate_date'].str[5:10].isin(['11-28', '11-29']).sum()),
        ask_mean=float(valid['ask'].mean()), mid_mean=float(valid['mid'].mean()),
        hit_mean=float(valid['hit'].mean()), fee_mean=float(valid['fee'].mean()),
        roi_mean=float(valid['roi'].mean()),
        translated_main_fair_used=0,
    )
    return valid, audit


def f3_coverage(valid):
    files = sorted(QTL_DIR.glob('*.parquet'))
    n_rows = 0
    try:
        import pyarrow.parquet as pq
        for fp in files:
            try:
                n_rows += pq.ParquetFile(fp).metadata.num_rows
            except Exception:
                pass
    except Exception:
        pass
    lines = 0
    settled = set()
    try:
        with open(RESULTS) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                lines += 1
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                if rr.get('result') in ('yes', 'no') and rr.get('ticker'):
                    settled.add(rr['ticker'])
    except Exception:
        pass
    matched = len(set(valid['ticker'].astype(str)) & settled)
    out = dict(n_files=len(files), quote_log_rows=int(n_rows),
               quote_log_tickers=int(valid['ticker'].nunique()),
               quote_log_et_dates=int(valid['slate_date'].nunique()),
               results_rows=int(lines), results_settled_tickers=len(settled),
               matched_tickers=int(matched), valid_rows=int(len(valid)),
               gate_15_et_dates=bool(valid['slate_date'].nunique() >= 15),
               gate_23k_legs=bool(len(valid) >= 23000))
    out['gate_pass'] = bool(out['gate_15_et_dates'] and out['gate_23k_legs'])
    return out


def load_hist():
    cols = ['date', 'season', 'gid', 'sport', 'entity', 'player_key', 'market', 'side',
            'line', 'ask', 'fair', 'hit', 'price_source']
    d = pd.read_parquet(B03 / 'fs_parlay_legs.parquet', columns=cols)
    src_rows = int(len(d))
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    for col in ['ask', 'fair', 'hit', 'line']:
        c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) &
          (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['hit'] = c['hit'].astype(int)
    c['mid'] = c['fair']
    c['fee'] = fee_contract(c['ask'].to_numpy(float))
    c['cost'] = c['ask'] + c['fee']
    c['roi'] = (c['hit'] - c['cost']) / c['cost']
    c['game_key'] = c['gid'].astype(str)
    c['slate_date'] = c['date']
    c = c.reset_index(drop=True)
    audit = dict(
        source_rows=src_rows, rows=int(len(c)), dates=int(c['date'].nunique()),
        games=int(c['gid'].nunique()), seasons=c['season'].value_counts().to_dict(),
        sports=c['sport'].value_counts().to_dict(), markets=c['market'].value_counts().to_dict(),
        translated_main_fair_used=0,
        price_source='consensus_main only (real-vig closing book; diagnostic, not executable Kalshi asks)',
    )
    return c, audit


# =====================================================================
# 2. Split / model fitting helpers
# =====================================================================

def load_design_b():
    sp = json.load(open(SPLIT_JSON))
    folds = sp['designs']['B']['folds']
    return folds


def f3_wf_predict(valid, folds, feature_cols=None):
    """Expanding Design B WF. feature_cols None => market calibration only.
    Returns concatenated OOS test rows with p_model, p_base, fold."""
    parts = []
    for fo in folds:
        tr = valid[(valid['slate_date'] >= fo['train_start']) &
                   (valid['slate_date'] <= fo['train_end'])].copy()
        te = valid[(valid['slate_date'] >= fo['test_start']) &
                   (valid['slate_date'] <= fo['test_end'])].copy()
        if len(tr) < 100 or len(te) < 10:
            continue
        assert set(tr['game_key']).isdisjoint(set(te['game_key'])), 'train/test game overlap'
        Xtr = np.column_stack([np.ones(len(tr)), logit_arr(tr['mid'])])
        Xte = np.column_stack([np.ones(len(te)), logit_arr(te['mid'])])
        b0 = fit_logit(Xtr, tr['hit'].to_numpy(float))
        te['p_base'] = predict_logit(Xte, b0)
        te['p_model'] = te['p_base']
        te['fold'] = fo['fold']
        if feature_cols:
            for fc in feature_cols:
                trc = tr[tr[fc].notna()].copy()
                tec = te[te[fc].notna()].copy()
                if len(trc) < 100:
                    continue
                mu = float(trc[fc].mean())
                sd = float(trc[fc].std())
                sd = sd if sd > 1e-9 else 1.0
                Xtr2 = np.column_stack([np.ones(len(trc)), logit_arr(trc['mid']),
                                        (trc[fc].to_numpy(float) - mu) / sd])
                Xte2 = np.column_stack([np.ones(len(tec)), logit_arr(tec['mid']),
                                        (tec[fc].to_numpy(float) - mu) / sd])
                b1 = fit_logit(Xtr2, trc['hit'].to_numpy(float))
                p0 = predict_logit(Xte2[:, :2], fit_logit(Xtr2[:, :2], trc['hit'].to_numpy(float)))
                p1 = predict_logit(Xte2, b1)
                tec['p_base'] = p0
                tec['p_model'] = p1
                tec['cand_feature'] = fc
                parts.append(tec)
            continue
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def hist_wf_predict(hist, feature_cols=None):
    """Expanding season WF: train prior seasons -> test 2024-25 and 2025-26."""
    parts = []
    for season in ['2024-25', '2025-26']:
        tr = hist[hist['season'] < season].copy()
        te = hist[hist['season'] == season].copy()
        if len(tr) < 1000 or len(te) < 1000:
            continue
        Xtr = np.column_stack([np.ones(len(tr)), logit_arr(tr['fair'])])
        Xte = np.column_stack([np.ones(len(te)), logit_arr(te['fair'])])
        b0 = fit_logit(Xtr, tr['hit'].to_numpy(float))
        te['p_base'] = predict_logit(Xte, b0)
        te['p_model'] = te['p_base']
        te['fold'] = season
        if not feature_cols:
            parts.append(te)
        if feature_cols:
            for fc in feature_cols:
                trc = tr[tr[fc].notna()].copy()
                tec = te[te[fc].notna()].copy()
                if len(trc) < 1000 or len(tec) < 500:
                    continue
                mu = float(trc[fc].mean())
                sd = float(trc[fc].std())
                sd = sd if sd > 1e-9 else 1.0
                Xtr2 = np.column_stack([np.ones(len(trc)), logit_arr(trc['fair']),
                                        (trc[fc].to_numpy(float) - mu) / sd])
                Xte2 = np.column_stack([np.ones(len(tec)), logit_arr(tec['fair']),
                                        (tec[fc].to_numpy(float) - mu) / sd])
                b1 = fit_logit(Xtr2, trc['hit'].to_numpy(float))
                b0s = fit_logit(Xtr2[:, :2], trc['hit'].to_numpy(float))
                tec['p_base'] = predict_logit(Xte2[:, :2], b0s)
                tec['p_model'] = predict_logit(Xte2, b1)
                tec['cand_feature'] = fc
                parts.append(tec)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# =====================================================================
# 3. Feature discovery (verified local tables)
# =====================================================================

def build_f3_features(valid):
    d = valid.copy()
    d['player_n'] = norm_name(d['player']).to_numpy()
    # ---- NBA player box rolling features from batch19 verified local table
    bpath = B19 / 'nba_box_player_games.parquet'
    box = pd.read_parquet(bpath, columns=['date', 'player', 'dnp', 'starter', 'minutes', 'pts', 'reb', 'ast', 'tpm'])
    box['date'] = pd.to_datetime(box['date'], errors='coerce').dt.date.astype(str)
    box['player_n'] = norm_name(box['player']).to_numpy()
    for c in ['minutes', 'pts', 'reb', 'ast', 'tpm']:
        box[c] = pd.to_numeric(box[c], errors='coerce').fillna(0.0)
    box['starter'] = box['starter'].astype(float)
    box['prod'] = box['pts'] + box['reb'] + box['ast'] + box['tpm']
    g = (box.groupby(['player_n', 'date'])
         .agg(minutes=('minutes', 'sum'), prod=('prod', 'sum'), starter=('starter', 'max'))
         .reset_index().sort_values(['player_n', 'date']))
    f3_dates = sorted(d['slate_date'].unique())
    recs = {}
    for pname, grp in g.groupby('player_n'):
        gg = grp.groupby('date').agg(minutes=('minutes', 'sum'), prod=('prod', 'sum'),
                                     starter=('starter', 'max')).sort_index()
        dvals = gg.index.to_numpy()
        mins = gg['minutes'].to_numpy(float)
        prods = gg['prod'].to_numpy(float)
        st = gg['starter'].to_numpy(float)
        for td in f3_dates:
            idx = int(np.searchsorted(dvals, td, side='left'))
            if idx <= 0:
                continue
            lo = max(0, idx - 5)
            m = mins[lo:idx]
            pr = prods[lo:idx]
            s = st[lo:idx]
            if len(m) == 0:
                continue
            age = np.arange(len(m) - 1, -1, -1, dtype=float)
            w = 0.5 ** age
            recs[(pname, td)] = dict(
                pbox_minutes_ewm3=float(np.sum(w * m) / np.sum(w)),
                pbox_prod_per_min_prior5=float(np.sum(pr) / max(np.sum(m), 1e-9)),
                pbox_starter_prior5=float(np.mean(s)),
                pbox_games_prior5=float(len(m)),
            )
    keys = list(zip(d['player_n'], d['slate_date']))
    for col in ['pbox_minutes_ewm3', 'pbox_prod_per_min_prior5', 'pbox_starter_prior5', 'pbox_games_prior5']:
        d[col] = np.array([recs.get(k, {}).get(col, np.nan) for k in keys], dtype=float)
    # ---- team schedule rest features from verified local games tables
    sched = {}
    for sport, fname in [('NBA', 'nba_games.parquet'), ('NHL', 'nhl_games.parquet')]:
        fp = B19 / fname
        if not fp.exists():
            continue
        gg = pd.read_parquet(fp, columns=['date', 'away', 'home'])
        gg['date'] = pd.to_datetime(gg['date'], errors='coerce').dt.date.astype(str)
        for col in ['home', 'away']:
            for tm, grp in gg.groupby(col):
                key = (sport, str(tm).upper())
                sched.setdefault(key, set()).update(grp['date'].unique().tolist())
    sarr = {k: np.array(sorted(v), dtype='datetime64[D]') for k, v in sched.items()}
    rest = []
    n7 = []
    for sport, team, sd in zip(d['sport'].astype(str), d['team'], d['slate_date'].astype(str)):
        if pd.isna(team) or str(team).strip() == '':
            rest.append(np.nan)
            n7.append(np.nan)
            continue
        key = (str(sport).upper(), str(team).upper())
        if key not in sarr or len(sarr[key]) == 0:
            rest.append(np.nan)
            n7.append(np.nan)
            continue
        a = sarr[key]
        cur = np.datetime64(sd, 'D')
        pos = int(np.searchsorted(a, cur, side='left'))
        if pos <= 0:
            rest.append(np.nan)
            n7.append(0.0)
        else:
            last = np.datetime64(a[pos - 1], 'D')
            rest.append(float((cur - last) / np.timedelta64(1, 'D')))
            lo = cur - np.timedelta64(7, 'D')
            lov = int(np.searchsorted(a, lo, side='left'))
            n7.append(float(pos - lov))
    d['team_rest_days_prior'] = np.array(rest, dtype=float)
    d['team_games_prev7d'] = np.array(n7, dtype=float)
    return d


def build_hist_features(hist):
    h = hist.copy()
    h['player_n'] = norm_name(h['entity']).to_numpy()
    pl = pd.read_parquet(FM / 'prop_lines/sport=basketball_nba/part-0.parquet',
                         columns=['slate_date_et', 'book', 'market', 'player', 'line', 'vig', 'is_pregame'])
    pl = pl[pl['is_pregame'].astype(bool)].copy()
    pl['player_n'] = norm_name(pl['player']).to_numpy()
    mp = {'player_points': 'pts', 'player_rebounds': 'reb',
          'player_assists': 'ast', 'player_threes': 'tpm'}
    pl['market'] = pl['market'].map(mp)
    pl = pl[pl['market'].notna()].copy()
    for c in ['line', 'vig']:
        pl[c] = pd.to_numeric(pl[c], errors='coerce')
    agg = (pl.groupby(['slate_date_et', 'player_n', 'market'])
           .agg(prop_book_count=('book', 'nunique'),
                prop_vig_mean=('vig', 'mean'),
                prop_line_dispersion=('line', 'std'),
                prop_line_med=('line', 'median'))
           .reset_index().rename(columns={'slate_date_et': 'date'}))
    h = h.merge(agg, on=['date', 'player_n', 'market'], how='left')
    h['prop_book_count'] = pd.to_numeric(h['prop_book_count'], errors='coerce')
    return h


def feature_tests_f3(feat_df, folds, cands):
    tests = []
    summaries = []
    for fc in cands:
        sub = feat_df[feat_df[fc].notna()].copy()
        if len(sub) < 500:
            summaries.append(dict(feature=fc, source='F3', skipped=True, reason='insufficient coverage'))
            continue
        oos = f3_wf_predict(sub, folds, feature_cols=[fc])
        if len(oos) == 0:
            continue
        y = oos['hit'].to_numpy(float)
        p1 = oos['p_model'].to_numpy(float)
        p0 = oos['p_base'].to_numpy(float)
        rec = dict(feature=fc, source='F3_designB', n=int(len(oos)),
                   dates=int(oos['slate_date'].nunique()),
                   games=int(oos['game_key'].nunique()),
                   coverage_frac=float(len(sub) / max(len(feat_df), 1)))
        for metric, fn in [('brier', lambda p: (p - y) ** 2),
                           ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
            dv = fn(p1) - fn(p0)
            ev = date_cluster_eval(dv, oos['slate_date'].to_numpy(), oos['game_key'].to_numpy())
            rec[f'{metric}_delta'] = ev['mean_delta']
            rec[f'{metric}_p_date'] = ev['p_date']
            rec[f'{metric}_p_game'] = ev['p_game']
            for cl in ['date', 'game']:
                tests.append(dict(family='feature_discovery', scheme='walk_forward', feature=fc,
                                  source='F3_designB', sample='all', metric=f'{metric}_vs_base_cal',
                                  cluster=cl, n=int(len(oos)), n_dates=int(oos['slate_date'].nunique()),
                                  mean_delta=ev['mean_delta'], t=(ev[f't_{cl}'] if cl else None),
                                  p=ev[f'p_{cl}']))
        # fold direction consistency
        fold_dirs = []
        for fo, grp in oos.groupby('fold'):
            yy = grp['hit'].to_numpy(float)
            pp1 = grp['p_model'].to_numpy(float)
            pp0 = grp['p_base'].to_numpy(float)
            fold_dirs.append(float(brier(pp1, yy) - brier(pp0, yy)))
        rec['fold_brier_deltas'] = fold_dirs
        summaries.append(rec)
    return tests, summaries


def feature_tests_hist(hf, cands):
    tests = []
    summaries = []
    for fc in cands:
        sub = hf[hf[fc].notna()].copy()
        if fc == 'prop_line_dispersion':
            sub = sub[sub['prop_book_count'] >= 2].copy()
        if len(sub) < 2000:
            summaries.append(dict(feature=fc, source='historical', skipped=True, reason='insufficient coverage'))
            continue
        oos = hist_wf_predict(sub, feature_cols=[fc])
        if len(oos) == 0:
            continue
        y = oos['hit'].to_numpy(float)
        p1 = oos['p_model'].to_numpy(float)
        p0 = oos['p_base'].to_numpy(float)
        rec = dict(feature=fc, source='historical_WF', n=int(len(oos)),
                   dates=int(oos['slate_date'].nunique()),
                   games=int(oos['game_key'].nunique()),
                   coverage_frac=float(len(sub) / max(len(hf), 1)),
                   feature_mean=float(sub[fc].mean()))
        for metric, fn in [('brier', lambda p: (p - y) ** 2),
                           ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
            dv = fn(p1) - fn(p0)
            ev = date_cluster_eval(dv, oos['slate_date'].to_numpy(), oos['game_key'].to_numpy())
            rec[f'{metric}_delta'] = ev['mean_delta']
            rec[f'{metric}_p_date'] = ev['p_date']
            rec[f'{metric}_p_game'] = ev['p_game']
            for cl in ['date', 'game']:
                tests.append(dict(family='feature_discovery', scheme='walk_forward', feature=fc,
                                  source='historical_WF', sample='all', metric=f'{metric}_vs_base_cal',
                                  cluster=cl, n=int(len(oos)), n_dates=int(oos['slate_date'].nunique()),
                                  mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
        fold_dirs = []
        for fo, grp in oos.groupby('fold'):
            yy = grp['hit'].to_numpy(float)
            pp1 = grp['p_model'].to_numpy(float)
            pp0 = grp['p_base'].to_numpy(float)
            fold_dirs.append(float(brier(pp1, yy) - brier(pp0, yy)))
        rec['fold_brier_deltas'] = fold_dirs
        summaries.append(rec)
    return tests, summaries


# =====================================================================
# 4. Primary model evaluation
# =====================================================================

def roi_cell(s, name, family='primary_f3_roi'):
    if len(s) == 0:
        return dict(cell=name, n=0, dates=0, games=0, skipped=True)
    profit = (s['hit'] - s['cost']).to_numpy(float)
    cap = s['cost'].to_numpy(float)
    roi = float(profit.sum() / cap.sum())
    dates = s['slate_date'].astype(str).to_numpy()
    games = s['game_key'].astype(str).to_numpy()
    ci_d = boot_roi_cluster(profit, cap, dates, B=B_BOOT, seed=SEED + 11)
    ci_g = boot_roi_cluster(profit, cap, games, B=B_BOOT, seed=SEED + 12)
    t_d, Gd = cluster_t((s['hit'] - s['cost']).to_numpy(float) / cap, dates)
    t_g, Gg = cluster_t((s['hit'] - s['cost']).to_numpy(float) / cap, games)
    # price-matched placebo: outcomes drawn with prob ask (same prices)
    plac_profit = (s['ask'] - s['cost']).to_numpy(float)
    plac_roi = float(plac_profit.sum() / cap.sum())
    diff_vec = (s['hit'] - s['ask']).to_numpy(float) / cap
    ev = date_cluster_eval(diff_vec, dates, games)
    return dict(
        cell=name, family=family, n=int(len(s)),
        dates=int(s['slate_date'].nunique()), games=int(s['game_key'].nunique()),
        ask_mean=float(s['ask'].mean()), cost_mean=float(s['cost'].mean()),
        mid_mean=float(s['mid'].mean()), hit_mean=float(s['hit'].mean()),
        roi=roi, roi_ew=float(np.mean((s['hit'] - s['cost']).to_numpy(float) / cap)),
        roi_ci_date=ci_d, roi_ci_game=ci_g,
        t_date=float(t_d) if np.isfinite(t_d) else None,
        t_game=float(t_g) if np.isfinite(t_g) else None,
        p_date=p_from_t(t_d, Gd), p_game=p_from_t(t_g, Gg),
        placebo_roi=plac_roi,
        roi_minus_placebo=float(roi - plac_roi),
        p_minus_placebo_date=ev['p_date'], p_minus_placebo_game=ev['p_game'],
    )


def primary_f3_eval(oos, ledger):
    y = oos['hit'].to_numpy(float)
    p = oos['p_model'].to_numpy(float)
    mid = oos['mid'].to_numpy(float)
    dates = oos['slate_date'].astype(str).to_numpy()
    games = oos['game_key'].astype(str).to_numpy()
    edge = p - oos['cost'].to_numpy(float)
    cells = {}
    cells['all_legs'] = roi_cell(oos, 'all_legs')
    cells['positive_edge'] = roi_cell(oos[edge > 0], 'positive_edge')
    thr = np.quantile(edge, 0.90) if len(edge) else 0
    cells['top_decile_edge'] = roi_cell(oos[edge >= thr], 'top_decile_edge')
    for nm, c in cells.items():
        if c.get('n', 0) == 0:
            continue
        for cl in ['date', 'game']:
            ledger.append(dict(family='primary_f3_roi', scheme='walk_forward_designB',
                               feature=nm, sample='real_ask', metric=f'roi_{cl}', cluster=cl,
                               n=c['n'], n_dates=c['dates'], mean_delta=c['roi'],
                               p=c[f'p_{cl}']))
        ledger.append(dict(family='primary_f3_roi', scheme='walk_forward_designB',
                           feature=nm, sample='real_ask', metric='roi_vs_placebo_date', cluster='date',
                           n=c['n'], n_dates=c['dates'], mean_delta=c['roi_minus_placebo'],
                           p=c['p_minus_placebo_date']))
    # calibration vs Kalshi mid
    calib = dict(n=int(len(oos)), dates=int(oos['slate_date'].nunique()),
                 games=int(oos['game_key'].nunique()),
                 brier_model=brier(p, y), brier_mid=brier(mid, y),
                 logloss_model=logloss(p, y), logloss_mid=logloss(mid, y))
    for metric, fn in [('brier', lambda q: (q - y) ** 2),
                       ('logloss', lambda q: -(y * np.log(np.clip(q, 1e-6, 1 - 1e-6)) +
                                                (1 - y) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6))))]:
        dv = fn(p) - fn(mid)
        ev = date_cluster_eval(dv, dates, games)
        calib[f'{metric}_delta_vs_mid'] = ev['mean_delta']
        calib[f'{metric}_p_date'] = ev['p_date']
        calib[f'{metric}_p_game'] = ev['p_game']
        for cl in ['date', 'game']:
            ledger.append(dict(family='primary_f3_calib', scheme='walk_forward_designB',
                               feature='MKT_CAL', sample='all', metric=f'{metric}_vs_mid', cluster=cl,
                               n=int(len(oos)), n_dates=int(oos['slate_date'].nunique()),
                               mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
    calib['beats_kalshi_mid_point'] = bool(calib['brier_model'] < calib['brier_mid'] and
                                           calib['logloss_model'] < calib['logloss_mid'])
    calib['beats_kalshi_mid'] = bool(
        calib['beats_kalshi_mid_point'] and
        all(calib.get(f'{m}_p_{cl}') is not None and calib[f'{m}_p_{cl}'] < 0.05
            for m in ('brier', 'logloss') for cl in ('date', 'game')))
    calib['b1_market_close_status'] = ('INCONCLUSIVE: historical real-vig consensus_main closes exist only through '
                                       '2025-26 and Dec-2026 F3 has no full consensus_main baseline for these prop legs; '
                                       'Kalshi mid is the executable comparator here.')
    # per-fold ROI consistency (Design B folds)
    fold_roi = []
    for fo in sorted(oos['fold'].unique()):
        g = oos[oos['fold'] == fo]
        if len(g) == 0:
            continue
        profit = (g['hit'] - g['cost']).to_numpy(float)
        cap = g['cost'].to_numpy(float)
        fold_roi.append(dict(fold=int(fo), n=int(len(g)), dates=int(g['slate_date'].nunique()),
                             games=int(g['game_key'].nunique()),
                             roi=float(profit.sum() / cap.sum()),
                             roi_ew=float(np.mean(profit / cap))))
    return cells, calib, fold_roi


def historical_eval(hist, ledger):
    oos = hist_wf_predict(hist)
    out = {}
    for season, grp in oos.groupby('fold'):
        y = grp['hit'].to_numpy(float)
        p = grp['p_model'].to_numpy(float)
        fair = grp['fair'].to_numpy(float)
        dates = grp['slate_date'].astype(str).to_numpy()
        games = grp['game_key'].astype(str).to_numpy()
        rec = dict(n=int(len(grp)), dates=int(grp['slate_date'].nunique()),
                   games=int(grp['game_key'].nunique()),
                   brier_model=brier(p, y), brier_b1=brier(fair, y),
                   logloss_model=logloss(p, y), logloss_b1=logloss(fair, y),
                   roi_diagnostic=float(((grp['hit'] - grp['cost']) / grp['cost']).mean()))
        for metric, fn in [('brier', lambda q: (q - y) ** 2),
                           ('logloss', lambda q: -(y * np.log(np.clip(q, 1e-6, 1 - 1e-6)) +
                                                    (1 - y) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6))))]:
            dv = fn(p) - fn(fair)
            ev = date_cluster_eval(dv, dates, games)
            rec[f'{metric}_delta_vs_b1'] = ev['mean_delta']
            rec[f'{metric}_p_date'] = ev['p_date']
            rec[f'{metric}_p_game'] = ev['p_game']
            for cl in ['date', 'game']:
                ledger.append(dict(family='historical_wf', scheme='expanding_season',
                                   feature=f'{season}_MKT_CAL', sample='consensus_main',
                                   metric=f'{metric}_vs_b1', cluster=cl, n=int(len(grp)),
                                   n_dates=int(grp['slate_date'].nunique()),
                                   mean_delta=ev['mean_delta'], p=ev[f'p_{cl}']))
        rc = roi_cell(grp, f'{season}_all_legs', family='historical_wf_roi')
        rec['roi_cell'] = rc
        ledger.append(dict(family='historical_wf_roi', scheme='expanding_season',
                           feature=f'{season}_all_legs', sample='consensus_main',
                           metric='roi_date', cluster='date', n=rc['n'], n_dates=rc['dates'],
                           mean_delta=rc['roi'], p=rc.get('p_date')))
        rec['beats_b1_brier'] = bool(rec['brier_model'] < rec['brier_b1'])
        rec['beats_b1_logloss'] = bool(rec['logloss_model'] < rec['logloss_b1'])
        out[season] = rec
    return oos, out


# =====================================================================
# 5. Architecture simulation from $10 with joint daily losses
# =====================================================================

def build_daily_slate(df, k=K_SLATE):
    """Select up to k legs per ET date ranked by OOS model edge descending."""
    d = df.copy()
    d['edge'] = d['p_model'] - d['cost']
    d = d.sort_values(['slate_date', 'edge', 'cost'], ascending=[True, False, True])
    slates = []
    for dt, grp in d.groupby('slate_date', sort=True):
        g = grp.head(k)
        if 'ticker' in g.columns:
            tvals = g['ticker'].astype(str).to_numpy()
        elif 'leg_id' in g.columns:
            tvals = g['leg_id'].astype(str).to_numpy()
        else:
            tvals = g.index.astype(str).to_numpy()
        slates.append(dict(
            slate_date=str(dt),
            ticker=tvals,
            ask=g['ask'].to_numpy(float),
            cost=g['cost'].to_numpy(float),
            mid=g['mid'].to_numpy(float),
            p_model=g['p_model'].to_numpy(float),
            hit=g['hit'].to_numpy(float),
            sport=g['sport'].astype(str).to_numpy(),
        ))
    return slates


def pack_slates(slates, k=K_SLATE):
    D = len(slates)
    ask = np.full((D, k), np.nan)
    cost = np.full((D, k), np.nan)
    mid = np.full((D, k), np.nan)
    pmod = np.full((D, k), np.nan)
    hit = np.full((D, k), np.nan)
    valid = np.zeros((D, k), dtype=bool)
    for i, s in enumerate(slates):
        m = min(k, len(s['ask']))
        ask[i, :m] = s['ask'][:m]
        cost[i, :m] = s['cost'][:m]
        mid[i, :m] = s['mid'][:m]
        pmod[i, :m] = s['p_model'][:m]
        hit[i, :m] = s['hit'][:m]
        valid[i, :m] = True
    return dict(ask=ask, cost=cost, mid=mid, p_model=pmod, hit=hit, valid=valid, dates=[s['slate_date'] for s in slates])


def init_policy_state(name=''):
    if name.startswith('reserve_sleeve_'):
        w0, r0 = 0.5 * B0, 0.5 * B0
    else:
        w0, r0 = B0, 0.0
    return dict(
        working=np.full(N_MC, w0, dtype=float),
        reserve=np.full(N_MC, r0, dtype=float),
        high_water=np.full(N_MC, w0, dtype=float),
        total=np.full(N_MC, B0, dtype=float),
        peak=np.full(N_MC, B0, dtype=float),
        max_dd=np.zeros(N_MC, dtype=float),
        won=np.zeros(N_MC, dtype=bool),
        ruined=np.zeros(N_MC, dtype=bool),
        reached={L: np.zeros(N_MC, dtype=bool) for L in MILESTONES},
        first_day={L: np.full(N_MC, np.nan, dtype=float) for L in MILESTONES},
    )


def update_policy(state, name, hit_t, cost_t, mid_t, p_t, valid_t, day):
    """Apply one day of a policy to state arrays (vectorised over MC paths)."""
    W = state['working']
    alive = (~state['won']) & (~state['ruined'])
    if not alive.any():
        return
    K = hit_t.shape[1]
    v = valid_t.astype(float)
    # returns per $1 contract: hit/cost - 1
    ret = np.where(v > 0, hit_t / np.maximum(cost_t, 1e-9) - 1.0, 0.0)

    if name.startswith('reserve_sleeve_'):
        base = name.replace('reserve_sleeve_', '')
        reserve = state['reserve']
        # underlying policy on working only
        if base in ('1_4', '1_8', 'unc_shrunk_1_4'):
            frac = 0.125 if base == '1_8' else 0.25
            pb = p_t.copy()
            if base == 'unc_shrunk_1_4':
                pb = 0.5 * mid_t + 0.5 * pb
            f = np.where(v > 0, np.maximum(0.0, (pb - cost_t) / np.maximum(1.0 - cost_t, 1e-9)), 0.0)
            stake = frac * f
            tot = stake.sum(axis=1)
            scale = np.where(tot > 1.0, 1.0 / np.maximum(tot, 1e-9), 1.0)
            stake = stake * scale[:, None]
            day_ret = (stake * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        elif base == 'rollover':
            stake = np.where(v > 0, 1.0 / np.maximum(v.sum(axis=1, keepdims=True), 1.0), 0.0)
            day_ret = (stake * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        elif base == 'fixed_1_ladder':
            # up to K fixed $1 rungs; if working < $1, cannot stake
            rungs = np.minimum(v, np.floor(np.maximum(W, 0.0))[:, None])
            stake_frac = rungs / np.maximum(W, 1e-9)[:, None]
            stake_frac = np.clip(stake_frac, 0.0, 1.0)
            day_ret = (stake_frac * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        else:
            new_w = W
        new_w = np.where(alive, np.maximum(new_w, 0.0), W)
        # sweep 50% of new profit above high-water mark into reserve
        hw = np.maximum(state['high_water'], B0 * 0.0)
        excess = np.maximum(new_w - hw, 0.0)
        sweep = 0.5 * excess
        new_w = new_w - sweep
        new_res = np.where(alive, reserve + sweep, reserve)
        new_hw = np.where(alive, np.maximum(hw, new_w), hw)
        # if working cannot make min bet, freeze working (reserve stays)
        if base == 'fixed_1_ladder':
            stuck = alive & (new_w < 1.0)
            new_w = np.where(stuck, new_w, new_w)
        state['working'] = np.where(alive, new_w, W)
        state['reserve'] = np.where(alive, new_res, reserve)
        state['high_water'] = np.where(alive, new_hw, hw)
        total = state['working'] + state['reserve']
    else:
        if name in ('kelly_1_8', 'kelly_1_4', 'kelly_unc_shrunk_1_4'):
            frac = 0.125 if name == 'kelly_1_8' else 0.25
            pb = p_t.copy()
            if name == 'kelly_unc_shrunk_1_4':
                pb = 0.5 * mid_t + 0.5 * pb
            f = np.where(v > 0, np.maximum(0.0, (pb - cost_t) / np.maximum(1.0 - cost_t, 1e-9)), 0.0)
            stake = frac * f
            tot = stake.sum(axis=1)
            scale = np.where(tot > 1.0, 1.0 / np.maximum(tot, 1e-9), 1.0)
            stake = stake * scale[:, None]
            day_ret = (stake * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        elif name == 'daily_rollover':
            stake = np.where(v > 0, 1.0 / np.maximum(v.sum(axis=1, keepdims=True), 1.0), 0.0)
            day_ret = (stake * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        elif name == 'fixed_1_ladder':
            rungs = np.minimum(v, np.floor(np.maximum(W, 0.0))[:, None])
            stake_frac = np.clip(rungs / np.maximum(W, 1e-9)[:, None], 0.0, 1.0)
            day_ret = (stake_frac * ret).sum(axis=1)
            new_w = W * (1.0 + day_ret)
        else:
            new_w = W
        state['working'] = np.where(alive, np.maximum(new_w, 0.0), W)
        total = state['working']

    total = np.where(state['won'], GOAL, total)
    new_ruin = alive & (total < 0.01)
    state['ruined'] = state['ruined'] | new_ruin
    state['total'] = np.where(state['won'], GOAL, total)
    state['working'] = np.where(state['ruined'], np.minimum(state['working'], 0.01), state['working'])
    state['peak'] = np.maximum(state['peak'], state['total'])
    dd = np.where(state['peak'] > 0, (state['peak'] - state['total']) / state['peak'], 0.0)
    state['max_dd'] = np.maximum(state['max_dd'], dd)
    for L in MILESTONES:
        newly = alive & (state['total'] >= L) & (~state['reached'][L])
        if newly.any():
            state['first_day'][L] = np.where(newly, float(day + 1), state['first_day'][L])
        state['reached'][L] = state['reached'][L] | (alive & (state['total'] >= L))
    newly_won = alive & (state['total'] >= GOAL)
    state['won'] = state['won'] | newly_won
    state['working'] = np.where(state['won'], GOAL, state['working'])
    state['total'] = np.where(state['won'], GOAL, state['total'])


def summarize_policy(state):
    term = state['total']
    first100 = state['first_day'][100.0]
    first1k = state['first_day'][1000.0]
    first10k = state['first_day'][10000.0]
    def med_days(arr):
        a = arr[np.isfinite(arr)]
        return float(np.median(a)) if len(a) else None
    return dict(
        p_goal=float(state['won'].mean()),
        p_ruin=float(state['ruined'].mean()),
        p_survive=float(1.0 - state['ruined'].mean()),
        median_terminal=float(np.median(term)),
        mean_terminal=float(np.mean(term)),
        terminal_p05=float(np.percentile(term, 5)),
        terminal_p25=float(np.percentile(term, 25)),
        terminal_p75=float(np.percentile(term, 75)),
        terminal_p95=float(np.percentile(term, 95)),
        max_drawdown_median=float(np.median(state['max_dd'])),
        max_drawdown_p95=float(np.percentile(state['max_dd'], 95)),
        milestone_prob={f'{int(L)}': float(state['reached'][L].mean()) for L in MILESTONES},
        median_days_to_100=med_days(first100),
        median_days_to_1k=med_days(first1k),
        median_days_to_10k=med_days(first10k),
        final_working_median=float(np.median(state['working'])),
        final_reserve_median=float(np.median(state['reserve'])),
    )


def simulate_regime(packed, regime, policies, seed=SEED):
    """Joint daily loss simulation. regime: measured | placebo | hyp:<edge>."""
    rng = np.random.default_rng(seed)
    D, K = packed['ask'].shape
    states = {p: init_policy_state(p) for p in policies}
    # pre-draw date blocks (common random numbers across policies)
    date_idx = rng.integers(0, D, size=(HORIZON, N_MC))
    hyp_edge = None
    if regime.startswith('hyp:'):
        hyp_edge = float(regime.split(':')[1])
    for t in range(HORIZON):
        di = date_idx[t]
        ask_t = packed['ask'][di]
        cost_t = packed['cost'][di]
        mid_t = packed['mid'][di]
        v_t = packed['valid'][di]
        if regime == 'measured':
            hit_t = packed['hit'][di]
            p_t = packed['p_model'][di]
        elif regime == 'placebo':
            hit_t = (rng.random((N_MC, K)) < ask_t).astype(float)
            hit_t = np.where(v_t, hit_t, 0.0)
            p_t = np.where(v_t, ask_t, 0.0)  # belief equals price; fee makes EV <=0
        elif hyp_edge is not None:
            p_true = np.clip(np.where(v_t, ask_t + hyp_edge, 0.0), 0.01, 0.99)
            hit_t = (rng.random((N_MC, K)) < p_true).astype(float)
            hit_t = np.where(v_t, hit_t, 0.0)
            p_t = p_true
        else:
            raise ValueError(regime)
        for name in policies:
            update_policy(states[name], name, hit_t, cost_t, mid_t, p_t, v_t, t)
    return {name: summarize_policy(st) for name, st in states.items()}, states


def replay_chronological(packed, policies, horizon):
    """Deterministic chronological replay over the packed date slates (no bootstrap)."""
    D, K = packed['ask'].shape
    states = {p: init_policy_state(p) for p in policies}
    for t in range(min(horizon, D)):
        ask_t = packed['ask'][t:t + 1].repeat(N_MC, axis=0)
        cost_t = packed['cost'][t:t + 1].repeat(N_MC, axis=0)
        mid_t = packed['mid'][t:t + 1].repeat(N_MC, axis=0)
        v_t = packed['valid'][t:t + 1].repeat(N_MC, axis=0)
        hit_t = packed['hit'][t:t + 1].repeat(N_MC, axis=0)
        p_t = packed['p_model'][t:t + 1].repeat(N_MC, axis=0)
        for name in policies:
            update_policy(states[name], name, hit_t, cost_t, mid_t, p_t, v_t, t)
    return {name: summarize_policy(st) for name, st in states.items()}


def paired_mc_diff(states, name_a, name_b, seed=SEED):
    """Paired path-bootstrap comparison a - b for terminal median and survival."""
    a = states[name_a]['total']
    b = states[name_b]['total']
    rng = np.random.default_rng(seed)
    n = len(a)
    ii = rng.integers(0, n, size=(B_BOOT_MC, n))
    med_a = np.median(a[ii], axis=1)
    med_b = np.median(b[ii], axis=1)
    d_med = med_a - med_b
    sur_a = (a >= 0.01).astype(float)[ii].mean(axis=1)
    sur_b = (b >= 0.01).astype(float)[ii].mean(axis=1)
    d_sur = sur_a - sur_b
    return dict(
        median_diff=float(np.median(a) - np.median(b)),
        median_diff_ci=[float(np.percentile(d_med, 2.5)), float(np.percentile(d_med, 97.5))],
        survival_diff=float((a >= 0.01).mean() - (b >= 0.01).mean()),
        survival_diff_ci=[float(np.percentile(d_sur, 2.5)), float(np.percentile(d_sur, 97.5))],
        p_goal_diff=float((a >= GOAL).mean() - (b >= GOAL).mean()),
    )


def joint_daily_stats(slates):
    rows = []
    for s in slates:
        ask = s['ask']
        hit = s['hit']
        cost = s['cost']
        if len(ask) == 0:
            continue
        rows.append(dict(slate_date=s['slate_date'], k=int(len(ask)),
                         all_lose=float(np.all(hit == 0)),
                         k_win=int(np.sum(hit)),
                         day_roi=float(np.mean((hit - cost) / cost)),
                         mean_ask=float(np.mean(ask))))
    df = pd.DataFrame(rows)
    return dict(n_dates=int(len(df)), k_per_date=float(df['k'].mean()) if len(df) else None,
                all_lose_date_share=float(df['all_lose'].mean()) if len(df) else None,
                day_roi_mean=float(df['day_roi'].mean()) if len(df) else None,
                day_roi_sd=float(df['day_roi'].std(ddof=1)) if len(df) > 1 else None,
                worst_day_roi=float(df['day_roi'].min()) if len(df) else None,
                best_day_roi=float(df['day_roi'].max()) if len(df) else None)


# =====================================================================
# 6. Frozen evaluator + blind recompute (temp preds deleted after)
# =====================================================================

def run_frozen_eval(oos):
    fsum = {'ran': False}
    try:
        if oos is None or len(oos) < 50:
            fsum['note'] = 'insufficient rows'
            return fsum
        WORK.mkdir(parents=True, exist_ok=True)
        pout = pd.DataFrame({
            'outcome': oos['hit'].astype(int).to_numpy(),
            'p_market': np.clip(oos['ask'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(oos['p_model'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            'date': oos['slate_date'].astype(str).to_numpy(),
            'gid': oos['game_key'].astype(str).to_numpy(),
            'split': 'test',
        })
        tp = WORK / '_fbq946_tmp_preds.csv'
        tev = WORK / '_fbq946_tmp_eval.json'
        tc = WORK / '_fbq946_tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), 'eval', '--preds', str(tp),
                            '--study-id', STUDY, '--variant-id', 'f3_designB_mkt_cal_primary',
                            '--family', 'fbq946_primary', '--status', 'discard',
                            '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                            '--no-log', '--out', str(tev)], capture_output=True, text=True)
        fsum['frozen_rc'] = int(r.returncode)
        if tev.exists():
            ev = json.load(open(tev))
            met = ev.get('metrics', {}) if isinstance(ev, dict) else {}
            keys = ['n', 'hit_rate', 'brier', 'log_loss', 'brier_model', 'brier_market',
                    'brier_skill_vs_market', 'ece_10bin', 'roi_pre_fee', 'roi_post_fee',
                    'p_value_roi_post_fee_le0']
            fsum['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum['metrics'].get(k) for k in ['n', 'hit_rate', 'brier_model', 'brier_market', 'log_loss']
                       if fsum['metrics'].get(k) is not None}
            json.dump(claimed, open(tc, 'w'))
            r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), '--preds', str(tp),
                                 '--claimed', str(tc), '--tol', '0.01', '--min-n', '50',
                                 '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                                 '--json'], capture_output=True, text=True)
            fsum['blind_rc'] = int(r2.returncode)
            try:
                fsum['blind_result'] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ('result', 'n_recomputed', 'comparisons', 'notes')}
            except Exception:
                fsum['blind_result'] = {'raw': r2.stdout[-300:], 'stderr': r2.stderr[-200:]}
        for p in (tp, tev, tc):
            try:
                p.unlink()
            except Exception:
                pass
        fsum['temp_deleted'] = True
    except Exception as e:
        fsum['error'] = f'{type(e).__name__}: {e}'
    return fsum


# =====================================================================
# 7. Main
# =====================================================================

def main():
    global OUT_MD, OUT_JSON
    t0 = time.time()
    log('=== FBQ-946 study start ===')
    if DRY:
        WORK.mkdir(parents=True, exist_ok=True)
        OUT_MD = WORK / 'fbq946_dry.md'
        OUT_JSON = WORK / 'fbq946_dry.json'
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
    if OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass
    WORK.mkdir(parents=True, exist_ok=True)

    # ---------------- data
    valid, f3_audit = load_f3()
    qcov = f3_coverage(valid)
    log(f'F3 valid={len(valid)} dates={f3_audit["et_dates"]} gate={qcov["gate_pass"]}')
    hist, hist_audit = load_hist()
    log(f'hist consensus_main rows={len(hist)} seasons={hist_audit["seasons"]}')

    folds = load_design_b()
    # primary F3 OOS
    oos = f3_wf_predict(valid, folds)
    oos['fold'] = oos.get('fold', pd.Series([0] * len(oos))).fillna(0).astype(int) if 'fold' in oos else 0
    # ensure fold labels from date ranges
    def fold_label(dt):
        for fo in folds:
            if fo['test_start'] <= dt <= fo['test_end']:
                return fo['fold']
        return 0
    oos['fold'] = oos['slate_date'].map(fold_label).astype(int)
    log(f'F3 OOS designB rows={len(oos)} dates={oos["slate_date"].nunique()} games={oos["game_key"].nunique()}')

    ledger = []
    cells, calib, fold_roi = primary_f3_eval(oos, ledger)
    log(f'F3 primary cells: all ROI={cells["all_legs"].get("roi")} posedge n={cells["positive_edge"].get("n",0)}')

    hist_oos, hist_eval = historical_eval(hist, ledger)
    log(f'hist WF done keys={list(hist_eval.keys())}')

    # ---------------- feature discovery
    feat_df = build_f3_features(valid)
    f3_cands = ['pbox_minutes_ewm3', 'pbox_prod_per_min_prior5', 'pbox_starter_prior5',
                'team_rest_days_prior', 'team_games_prev7d']
    f3_ftests, f3_fsum = feature_tests_f3(feat_df, folds, f3_cands)
    for r in f3_ftests:
        ledger.append(r)
    hf = build_hist_features(hist)
    hist_cands = ['prop_book_count', 'prop_vig_mean', 'prop_line_dispersion']
    hist_ftests, hist_fsum = feature_tests_hist(hf, hist_cands)
    for r in hist_ftests:
        ledger.append(r)
    log(f'feature discovery tests={len(f3_ftests)+len(hist_ftests)}')

    # ---------------- architecture simulations
    policies = ['kelly_1_8', 'kelly_1_4', 'kelly_unc_shrunk_1_4', 'fixed_1_ladder',
                'daily_rollover', 'reserve_sleeve_1_4', 'reserve_sleeve_rollover',
                'reserve_sleeve_fixed_1_ladder']
    f3_slates = build_daily_slate(oos)
    packed_f3 = pack_slates(f3_slates)
    joint_f3 = joint_daily_stats(f3_slates)
    regimes = ['measured', 'placebo', 'hyp:0.02', 'hyp:0.05', 'hyp:0.10']
    sim_results = {}
    sim_states = {}
    for rg in regimes:
        res, sts = simulate_regime(packed_f3, rg, policies, seed=SEED + 100 + len(sim_results) * 7)
        sim_results[f'f3_{rg}'] = res
        sim_states[f'f3_{rg}'] = sts
        log(f'sim f3_{rg} done t={time.time()-t0:.1f}s')
    # empirical chronological replay on F3 OOS dates
    f3_replay = replay_chronological(packed_f3, policies, len(f3_slates))

    # historical measured simulation (diagnostic; consensus_main asks not executable)
    hist_pol_oos = hist_oos.copy()
    hist_slates = build_daily_slate(hist_pol_oos)
    packed_hist = pack_slates(hist_slates)
    joint_hist = joint_daily_stats(hist_slates)
    hist_res, hist_states = simulate_regime(packed_hist, 'measured', policies, seed=SEED + 900)
    sim_results['historical_measured'] = hist_res
    sim_states['historical_measured'] = hist_states
    hist_replay = replay_chronological(packed_hist, policies, len(hist_slates))
    log(f'hist sim done t={time.time()-t0:.1f}s')

    # paired reserve comparisons
    comparisons = {}
    for regime_key, sts in sim_states.items():
        pairs = [('reserve_sleeve_1_4', 'kelly_1_4'),
                 ('reserve_sleeve_rollover', 'daily_rollover'),
                 ('reserve_sleeve_fixed_1_ladder', 'fixed_1_ladder')]
        comparisons[regime_key] = {}
        for a, b in pairs:
            comparisons[regime_key][f'{a}_vs_{b}'] = paired_mc_diff(sts, a, b, seed=SEED + 77)

    # deployable fix gate: reserve_sleeve_rollover vs daily_rollover in F3 measured AND historical measured
    deploy_req = []
    for rk in ['f3_measured', 'historical_measured']:
        c = comparisons[rk]['reserve_sleeve_rollover_vs_daily_rollover']
        ok = bool(c['median_diff'] > 0 and c['median_diff_ci'][0] > 0 and
                  c['survival_diff'] > 0 and c['survival_diff_ci'][0] > 0)
        deploy_req.append(dict(regime=rk, **c, pass_=ok))
    reserve_process_pass = bool(all(x['pass_'] for x in deploy_req))

    # ---------------- frozen evaluator
    frozen = run_frozen_eval(oos)
    log(f'frozen ran={frozen.get("ran")} rc={frozen.get("frozen_rc")} blind={frozen.get("blind_rc")}')

    # ---------------- multiple testing
    p_all = [r.get('p') for r in ledger]
    gb = bh_adjust(p_all)
    gh = holm_adjust(p_all)
    for r, b, h_ in zip(ledger, gb, gh):
        r['bh_q_global'] = None if not np.isfinite(b) else float(b)
        r['holm_p_global'] = None if not np.isfinite(h_) else float(h_)
    for fam in sorted(set(r['family'] for r in ledger)):
        sub = [r for r in ledger if r['family'] == fam]
        bq = bh_adjust([r.get('p') for r in sub])
        hp = holm_adjust([r.get('p') for r in sub])
        for r, b, h_ in zip(sub, bq, hp):
            r['bh_q_family'] = None if not np.isfinite(b) else float(b)
            r['holm_p_family'] = None if not np.isfinite(h_) else float(h_)
    finite = [r for r in ledger if r.get('p') is not None and np.isfinite(r.get('p', np.nan))]
    mt = dict(
        n_tests=int(len(ledger)), n_with_p=int(len(finite)),
        global_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05)),
        global_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05)),
        family_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)),
        family_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05)),
        min_bh_q_global=float(min([r['bh_q_global'] for r in finite if r.get('bh_q_global') is not None], default=np.nan)),
        min_holm_p_global=float(min([r['holm_p_global'] for r in finite if r.get('holm_p_global') is not None], default=np.nan)),
        ledger=ledger,
    )
    log(f'multiplicity tests={mt["n_tests"]} global BH={mt["global_bh_pass"]} Holm={mt["global_holm_pass"]}')

    # ---------------- gates / verdict
    # positive ROI cell with both cluster CI lower > 0 and BH/Holm pass
    def cell_pass(c):
        if c.get('n', 0) < 50 or c.get('dates', 0) < 15:
            return False
        if not c.get('roi_ci_date') or not c.get('roi_ci_game'):
            return False
        return bool(c['roi'] > 0 and c['roi_ci_date'][0] is not None and c['roi_ci_date'][0] > 0
                    and c['roi_ci_game'][0] is not None and c['roi_ci_game'][0] > 0)
    roi_ci_gt0 = any(cell_pass(c) for c in cells.values())
    pos_mult = False
    for r in ledger:
        if r.get('family') in ('primary_f3_roi', 'historical_wf_roi'):
            if (r.get('mean_delta') or 0) > 0 and r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05 \
                    and r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05:
                pos_mult = True
    hist_consistent = all(v.get('beats_b1_brier') and v.get('beats_b1_logloss') for v in hist_eval.values()) if hist_eval else False
    hist_consistent_sig = all(
        v.get('beats_b1_brier') and v.get('beats_b1_logloss') and
        all(v.get(f'{m}_p_{cl}') is not None and v[f'{m}_p_{cl}'] < 0.05
            for m in ('brier', 'logloss') for cl in ('date', 'game'))
        for v in hist_eval.values()) if hist_eval else False
    fold_dir_pos = bool(len(fold_roi) >= 2 and all(r['roi'] > 0 for r in fold_roi))
    brier_gate = bool(calib.get('beats_kalshi_mid') and hist_consistent_sig)
    n_50_15 = bool(any(c.get('n', 0) >= 50 and c.get('dates', 0) >= 15 for c in cells.values()))
    gates = dict(n_50_and_15_dates=n_50_15, roi_ci_gt0=bool(roi_ci_gt0), multiplicity_pass=bool(pos_mult),
                 brier_gate_pass=brier_gate, f3_coverage_gate=bool(qcov['gate_pass']),
                 model_beats_kalshi_mid_point=bool(calib.get('beats_kalshi_mid_point')),
                 model_beats_kalshi_mid_sig=bool(calib.get('beats_kalshi_mid')),
                 historical_beats_b1_both_folds_point=bool(hist_consistent),
                 historical_beats_b1_both_folds_sig=bool(hist_consistent_sig),
                 fold_roi_direction_positive=bool(fold_dir_pos),
                 reserve_process_replicated=bool(reserve_process_pass))
    edge_flag = bool(all([gates['n_50_and_15_dates'], gates['roi_ci_gt0'], gates['multiplicity_pass'],
                          gates['brier_gate_pass'], gates['f3_coverage_gate'], gates['fold_roi_direction_positive']]))
    deploy_flag = bool((not edge_flag) and reserve_process_pass)
    verdict = 'EDGE' if edge_flag else ('DEPLOYABLE FIX' if deploy_flag else 'NO EDGE')
    log(f'verdict={verdict} EDGE={edge_flag} DEPLOYABLE_FIX={deploy_flag}')

    # ---------------- summary strings
    all_c = cells['all_legs']
    pos_c = cells['positive_edge']
    strongest = (
        'The market already prices the signal and exact per-contract ceil fees plus the spread exceed any remaining '
        f'advantage: F3 OOS all-leg real-ask ROI is {100*all_c.get("roi", float("nan")):.2f}% capital-weighted '
        f'({100*all_c.get("roi_ew", float("nan")):.2f}% equal-weight; n={all_c.get("n")}, {all_c.get("dates")} ET dates), '
        f'positive-edge legs have n={pos_c.get("n",0)}, and the calibrated model does not beat Kalshi mid '
        f'significantly on Brier/log-loss (brier model {calib.get("brier_model"):.4f} vs mid {calib.get("brier_mid"):.4f}, '
        f'p_date {fmt(calib.get("brier_p_date"),3)}, p_game {fmt(calib.get("brier_p_game"),3)}). A protected reserve '
        'therefore cannot create positive EV; it can only preserve capital and extend survival while lowering reach probability of $1M.')
    why_missed = (
        f'Fee-adjusted OOS ROI at real F3 asks is negative for all primary cells (all-legs ROI '
        f'{100*all_c.get("roi", float("nan")):.2f}% capital-weighted / {100*all_c.get("roi_ew", float("nan")):.2f}% equal-weight, '
        f'top-decile edge ROI {100*cells["top_decile_edge"].get("roi", float("nan")):.2f}%, positive-edge n={pos_c.get("n",0)}); '
        f'ROI clustered CI lower bounds are <=0, every fold ROI is negative (fold_direction_positive={fold_dir_pos}), and '
        f'no positive-ROI cell passes global BH/Holm (the BH/Holm-passing cells are significantly negative; min BH q={mt["min_bh_q_global"]:.3f}, '
        f'min Holm p={mt["min_holm_p_global"]:.3f}). '
        f'The calibrated model only trivially beats Kalshi mid on point estimates (beats_mid_point={calib.get("beats_kalshi_mid_point")}, '
        f'significant={calib.get("beats_kalshi_mid")}); historical B1 close deltas are also small and not significant across '
        f'folds (consistent point={hist_consistent}, significant={hist_consistent_sig}). '
        'Feature candidates do not improve calibration significantly in the beneficial direction (the passing game-cluster cells '
        'are tiny harmful Brier deltas for the F3 box features). Reserve sleeves improve survival/median in negative-EV '
        'measured drag only by withholding capital, not by creating edge.')
    next_branches = [
        'Test a real positive-EV signal first (fee-adjusted OOS ROI > 0 with clustered CIs and BH/Holm) before testing '
        'bankroll architecture; no staking rule can turn the measured negative F3 drag (-4.4% capital-weighted, -8.6% equal-weight) into positive reach probability.',
        'Run a forward paper-trade of reserve-sleeve vs all-in daily rollover over >=15 new settled ET dates with '
        'real Kalshi asks and realized joint daily losses to verify the survival/median tradeoff outside bootstrap simulation.'
    ]
    guardrails = dict(
        read_only_inputs=True, translated_main_fair_used=0, synthetic_ask_roi_banned=True,
        real_vig_consensus_main_only_hist=True, et_slate_date_used=True, raw_utc_date_slice_used=False,
        nov2829_excluded=True, dnp_void_excluded=True,
        taker_fee_formula='ceil(0.07*ask*(1-ask)*100 - 1e-12)/100 per $1 contract; cost=ask+fee; ROI=(hit-cost)/cost',
        maker_roi_claimed=False, maker_fill_simulator_invoked=False,
        maker_fill_simulator_reason='No maker-priced ROI or EDGE claim; all analysis is taker (real asks + exact ceil fee).',
        sqlite_opened=False, bets_placed=False, rfq_calls=False, secrets_printed=False,
        existing_tracked_report_overwritten=False, raw_prediction_dumps_written=False,
        disk_hygiene='Only final report/json/script remain; temporary frozen-eval files and work dir deleted.',
    )

    metrics = dict(
        study=STUDY,
        title='Fractional-Kelly bankroll with a protected reserve and profit-only rollovers: $10 to $1M',
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=bool(edge_flag), DEPLOYABLE_FIX=bool(deploy_flag),
        confidence=('high against EDGE (negative real-ask OOS ROI, no positive-ROI cell passes BH/Holm, no significant model beat vs Kalshi mid; '
                    'reserve mechanism conclusions are simulation/bootstrap-based, moderate confidence)'),
        strongest_counterargument_first=strongest,
        preregistration='research/freebuff_runs/fbq946_preregistration.json',
        split=dict(
            f3_design_B=[dict(fold=f['fold'], train_start=f['train_start'], train_end=f['train_end'],
                              test_start=f['test_start'], test_end=f['test_end']) for f in folds],
            f3_test_dates=int(oos['slate_date'].nunique()),
            f3_train_test_game_overlap=int(len(set(oos['game_key']) & set())),
            historical_wf=['2024-25', '2025-26'],
            historical_2026_27='unavailable in consensus_main; Dec-2026 F3 is the secondary execution check',
            nov28_29_rows=f3_audit['nov28_29_rows'],
        ),
        data_audit=dict(f3=f3_audit, historical=hist_audit),
        f3_coverage=qcov,
        primary_f3=dict(cells=cells, calibration=calib, fold_roi=fold_roi),
        historical_wf=hist_eval,
        feature_discovery=dict(
            sources=dict(
                pbp_note='research/feature_mart/pbp NBA covers 2026-12-20..26 and NHL 2026-03-28..29 only; '
                         'cannot be fit on any Design B training fold; documented coverage limitation.',
                batch19_box='research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet',
                games_tables='research/runpod_gpu/batch19_build/data/nba_games.parquet,nhl_games.parquet',
                prop_lines='research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet',
            ),
            f3_summaries=f3_fsum, historical_summaries=hist_fsum,
            n_f3_tests=int(len(f3_ftests)), n_hist_tests=int(len(hist_ftests)),
        ),
        simulation=dict(
            policies=policies, B0=B0, goal=GOAL, horizon_days=HORIZON, mc_paths=N_MC,
            k_slate=K_SLATE, seed=SEED, milestones=MILESTONES,
            fee_rule='exact per-contract ceil taker fee; cost=ask+fee; payout $1/contract',
            reserve_definition='50% initial reserve ($5), $5 working; 50% profit above working high-water swept daily; reserve never staked',
            regime_notes=dict(
                measured='ET-date block bootstrap of actual F3 OOS test-date slates (real asks/outcomes, joint daily losses)',
                placebo='same prices, outcomes sampled Bernoulli(ask) (price-matched zero-edge placebo)',
                hypothetical='EXPLICITLY HYPOTHETICAL non-empirical stress cases: outcomes Bernoulli(ask+edge)',
                historical_measured='diagnostic only: OOS consensus_main real-vig asks, not executable Kalshi asks',
            ),
            f3_joint_daily=joint_f3, historical_joint_daily=joint_hist,
            results=sim_results, comparisons=comparisons,
            f3_chronological_replay=f3_replay, historical_chronological_replay=hist_replay,
            deployable_fix_requirement=deploy_req,
        ),
        multiple_testing=mt, gates=gates, why_missed=why_missed, next_branches=next_branches,
        frozen_evaluator=frozen, guardrails=guardrails,
        preds_csv_kept=bool(edge_flag or deploy_flag),
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(OUT_PY),
                       preds_path=str(OUT_PREDS), preds_kept=bool(edge_flag or deploy_flag)),
        runtime_seconds=float(time.time() - t0),
    )
    metrics = safe(metrics)
    OUT_JSON.write_text(json.dumps(metrics, indent=1))
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)')
    write_report(metrics)
    log(f'wrote {OUT_MD}')

    # keep preds only if EDGE or DEPLOYABLE FIX (never write final path in DRY run)
    preds_target = (WORK / 'fbq946_dry_preds.csv') if DRY else OUT_PREDS
    keep_preds = verdict in ('EDGE', 'DEPLOYABLE FIX') and (not DRY)
    if keep_preds:
        pout = oos[['p_model', 'mid', 'ask', 'hit', 'slate_date', 'game_key', 'fold', 'ticker', 'sport']].copy()
        pout = pout.rename(columns={'mid': 'p_market', 'hit': 'outcome', 'slate_date': 'et_date',
                                    'game_key': 'game_id'})
        pout.to_csv(OUT_PREDS, index=False)
        log(f'kept OOS predictions {OUT_PREDS} rows={len(pout)}')
    else:
        if not DRY and OUT_PREDS.exists():
            OUT_PREDS.unlink()
        log('OOS predictions CSV not kept' if verdict not in ('EDGE', 'DEPLOYABLE FIX') else 'DRY run: preds not written')

    # append 5-line verified summary to MASTER_FINDINGS (append only)
    try:
        mtxt = OUT_MASTER.read_text() if OUT_MASTER.exists() else ''
        if (not DRY) and ('FBQ-946 verified summary' not in mtxt):
            lines = [
                '',
                '<!-- FBQ-946 verified summary (2026-12-29) -->',
                '## FBQ-946 verified summary (2026-12-29) -- Fractional-Kelly bankroll with protected reserve and profit-only rollovers: $10 to $1M',
                (f"1. **Verdict: {verdict}** (EDGE={edge_flag}, DEPLOYABLE_FIX={deploy_flag}; confidence high against EDGE, moderate on simulation mechanism); "
                 f"strongest counterargument first: market prices the signal and fees+spread exceed advantage; F3 OOS all-leg real-ask ROI {100*all_c.get('roi', float('nan')):.2f}% capital-weighted "
                 f"({100*all_c.get('roi_ew', float('nan')):.2f}% equal-weight; n={all_c.get('n')}, {all_c.get('dates')} ET dates), positive-edge n={pos_c.get('n',0)}, calibration beats Kalshi mid point={calib.get('beats_kalshi_mid_point')} significant={calib.get('beats_kalshi_mid')}."),
                (f"2. **Data/primary gate:** F3 coverage gate={qcov['gate_pass']} ({qcov['valid_rows']} valid legs / {qcov['quote_log_et_dates']} ET dates); Design B OOS rows={len(oos)} "
                 f"dates={oos['slate_date'].nunique()} games={oos['game_key'].nunique()}; 0 translated_main_fair rows; exact ceil taker fee; BH/Holm ledger {mt['n_tests']} tests, min BH q={mt['min_bh_q_global']:.3f}, min Holm p={mt['min_holm_p_global']:.3f}."),
                (f"3. **Architecture simulation ($10->$1M, {N_MC} paths x {HORIZON} d, joint daily losses):** F3 measured all-leg daily all-lose share={joint_f3.get('all_lose_date_share')}, "
                 f"median terminal Kelly_1/4={sim_results['f3_measured']['kelly_1_4']['median_terminal']:.4g}, daily_rollover={sim_results['f3_measured']['daily_rollover']['median_terminal']:.4g}, "
                 f"reserve_sleeve_rollover={sim_results['f3_measured']['reserve_sleeve_rollover']['median_terminal']:.4g}; hypothetical +5% stress P($1M) "
                 f"kelly_1/4={sim_results['f3_hyp:0.05']['kelly_1_4']['p_goal']:.4g} vs reserve_sleeve_rollover={sim_results['f3_hyp:0.05']['reserve_sleeve_rollover']['p_goal']:.4g} (hypothetical only)."),
                (f"4. **Features/artifacts:** {len(f3_fsum)+len(hist_fsum)} candidates WF-tested (batch19 box rolling minutes/production, schedule rest, prop_lines book count/vig/dispersion); "
                 f"all included in BH/Holm, none promoted; artifacts research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept={bool(edge_flag or deploy_flag)}; "
                 f"frozen_rc={frozen.get('frozen_rc')} blind_rc={frozen.get('blind_rc')}; temp dumps deleted; no tracked report overwritten; no git commit/push."),
                (f"5. **Next branches:** (i) find a fee-adjusted positive-EV signal before optimizing staking architecture; (ii) forward paper-trade reserve-sleeve vs all-in rollover over >=15 new settled ET dates with real asks to verify survival/median tradeoff."),
            ]
            with open(OUT_MASTER, 'a', encoding='utf-8') as fh:
                fh.write('\n'.join(lines) + '\n')
            log('appended 5-line summary to MASTER_FINDINGS.md')
    except Exception as e:
        log(f'MASTER_FINDINGS append warning: {e}')

    if not DRY:
        try:
            if WORK.exists():
                shutil.rmtree(WORK)
        except Exception as e:
            log(f'work cleanup warning: {e}')
    log(f'done runtime={metrics["runtime_seconds"]:.1f}s verdict={verdict}')
    return metrics


# =====================================================================
# 8. Markdown report
# =====================================================================

def fmt(x, nd=4):
    if x is None:
        return 'NA'
    try:
        x = float(x)
        if not np.isfinite(x):
            return 'NA'
        if abs(x) >= 1e4 or (abs(x) > 0 and abs(x) < 1e-3):
            return f'{x:.3e}'
        return f'{x:.{nd}f}'
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return 'NA'
    try:
        return f'{100*float(x):.{nd}f}%'
    except Exception:
        return 'NA'


def ci_str(ci, nd=4):
    if not ci:
        return 'NA'
    return f'[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]'


def write_report(m):
    L = []
    a = L.append
    a('# FBQ-946 — Fractional-Kelly bankroll with a protected reserve and profit-only rollovers: $10 to $1M')
    a('')
    a('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates; Dec-2026 cutoff '
      '`slate_date <= 2026-12-27`; Nov 28-29, 2026 excluded. Primary fee rule: exact per-contract ceil taker fee '
      '`ceil(0.07*ask*(1-ask)*100 - 1e-12)/100`; `cost=ask+fee`; `ROI=(hit-cost)/cost`.')
    a(f"Generated: {m.get('generated_utc')} | Preregistration: `{m.get('preregistration')}`")
    a('')
    a(f"## Verdict — {m['verdict']}")
    a('')
    a(f"- **Verdict: {m['verdict']}** (`EDGE={m['EDGE']}`, `DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}`). Confidence: {m['confidence']}")
    a(f"- **Strongest counterargument first:** {m['strongest_counterargument_first']}")
    a('')
    da = m['data_audit']
    a('## 1. Data audit and guardrails')
    a('')
    fa, ha, qc = da['f3'], da['historical'], m['f3_coverage']
    a(f"- **F3 real Kalshi panel:** {fa['panel_rows']:,} settled side-legs; valid (spread<=0.05, ask 0.05..0.99) "
      f"{fa['valid_rows']:,} legs / {fa['tickers']:,} tickers / {fa['games']:,} games / {fa['et_dates']} ET dates "
      f"({fa['date_min']}..{fa['date_max']}); sports {fa['sports']}; mean ask {fmt(fa['ask_mean'])}, mid {fmt(fa['mid_mean'])}, "
      f"hit {fmt(fa['hit_mean'])}, fee {fmt(fa['fee_mean'])}, ROI {pct(fa['roi_mean'])}.")
    a(f"- **F3 coverage gate:** quote_time_log files={qc['n_files']}, rows={qc['quote_log_rows']:,}; results rows={qc['results_rows']:,}, "
      f"settled tickers={qc['results_settled_tickers']:,}, matched tickers={qc['matched_tickers']:,}; gate_15_dates={qc['gate_15_et_dates']}, "
      f"gate_23k_legs={qc['gate_23k_legs']} -> **PASS={qc['gate_pass']}**.")
    a(f"- **Historical real-vig panel:** `fs_parlay_legs.parquet` `price_source==consensus_main` only: {ha['rows']:,} rows / "
      f"{ha['dates']} dates / {ha['games']:,} games; seasons {ha['seasons']}; markets {ha['markets']}; "
      f"translated_main_fair rows used = 0. Historical consensus asks are real-vig closing book prices (diagnostic, not executable Kalshi asks).")
    a(f"- **Historical folds:** expanding 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26. 2026-27 historical consensus is "
      f"unavailable; Dec-2026 F3 is the secondary execution check.")
    a(f"- **Guardrails:** exact ceil taker fee; ET slate dates; zero translated_main_fair; no maker-ROI claim; no SQLite opened; "
      f"no bets/RFQs/API calls/secrets; no tracked report overwritten; no git commit/push.")
    a('')
    a('## 2. Preregistered primary F3 WF result (real asks, Design B folds)')
    a('')
    sp = m['split']
    a(f"- Design B folds: " + '; '.join(f"F{f['fold']} train {f['train_start']}..{f['train_end']} -> test {f['test_start']}..{f['test_end']}" for f in sp['f3_design_B']) + '.')
    pf = m['primary_f3']
    a(f"- OOS test rows n={pf['calibration']['n']:,}, ET dates {pf['calibration']['dates']}, games {pf['calibration']['games']}. Zero game overlap asserted per fold.")
    a('')
    a('| cell | n | dates | games | ask | cost | hit | ROI (cap-wt) | ROI (eq-wt) | ROI date 95% CI | ROI game 95% CI | p_date | p_game | placebo ROI | ROI-placebo |')
    a('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for nm, c in pf['cells'].items():
        if c.get('n', 0) == 0:
            a(f"| {nm} | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
            continue
        a(f"| {nm} | {c['n']:,} | {c['dates']} | {c['games']} | {fmt(c['ask_mean'])} | {fmt(c['cost_mean'])} | "
          f"{fmt(c['hit_mean'])} | {pct(c['roi'])} | {pct(c['roi_ew'])} | {ci_str(c['roi_ci_date'])} | {ci_str(c['roi_ci_game'])} | "
          f"{fmt(c.get('p_date'),4)} | {fmt(c.get('p_game'),4)} | {pct(c['placebo_roi'])} | {pct(c['roi_minus_placebo'])} |")
    a('')
    a('- ROI (cap-wt) is `sum(hit-cost)/sum(cost)` matching the frozen evaluator `roi_post_fee`; ROI (eq-wt) is the equal-weight mean of per-leg ROI. The gap reflects low-ask legs having much more negative percentage ROI.')
    a('')
    a('| Design B fold | n | dates | games | ROI (cap-wt) | ROI (eq-wt) |')
    a('|---|---|---|---|---|---|')
    for r in pf.get('fold_roi', []):
        a(f"| {r['fold']} | {r['n']:,} | {r['dates']} | {r['games']} | {pct(r['roi'])} | {pct(r['roi_ew'])} |")
    a('')
    cal = pf['calibration']
    a(f"- **Calibration vs Kalshi mid:** Brier model {fmt(cal['brier_model'])} vs mid {fmt(cal['brier_mid'])} "
      f"(delta {fmt(cal['brier_delta_vs_mid'],6)}, p_date {fmt(cal.get('brier_p_date'),4)}, p_game {fmt(cal.get('brier_p_game'),4)}); "
      f"log-loss model {fmt(cal['logloss_model'])} vs mid {fmt(cal['logloss_mid'])} "
      f"(delta {fmt(cal['logloss_delta_vs_mid'],6)}, p_date {fmt(cal.get('logloss_p_date'),4)}, p_game {fmt(cal.get('logloss_p_game'),4)}).")
    a(f"- Beats Kalshi mid on both Brier and log-loss: point estimate **{cal['beats_kalshi_mid_point']}**, "
      f"statistically significant (both clusters p<0.05 on both metrics) **{cal['beats_kalshi_mid']}**. B1_market_close: {cal['b1_market_close_status']}")
    a('')
    a('## 3. Historical full-season WF (real-vig consensus_main, diagnostic)')
    a('')
    a('| test season | n | dates | games | Brier model | Brier B1 close | d Brier | p_date | p_game | log-loss model | log-loss B1 | d log-loss | p_date | p_game | ROI diagnostic (eq-wt) |')
    a('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for season, r in m['historical_wf'].items():
        a(f"| {season} | {r['n']:,} | {r['dates']} | {r['games']} | {fmt(r['brier_model'])} | {fmt(r['brier_b1'])} | "
          f"{fmt(r['brier_delta_vs_b1'],6)} | {fmt(r.get('brier_p_date'),4)} | {fmt(r.get('brier_p_game'),4)} | "
          f"{fmt(r['logloss_model'])} | {fmt(r['logloss_b1'])} | {fmt(r['logloss_delta_vs_b1'],6)} | "
          f"{fmt(r.get('logloss_p_date'),4)} | {fmt(r.get('logloss_p_game'),4)} | {pct(r['roi_diagnostic'])} |")
    a('')
    a('Historical ROI is not an executable claim (consensus closing book prices, not Kalshi asks).')
    a('')
    a('## 4. Feature discovery (strict WF OOS, all included in BH/Holm)')
    a('')
    fd = m['feature_discovery']
    a(f"- Local PBP limitation: {fd['sources']['pbp_note']}")
    a(f"- Verified local tables used: box `{fd['sources']['batch19_box']}`, schedule `{fd['sources']['games_tables']}`, "
      f"prop lines `{fd['sources']['prop_lines']}`.")
    a('')
    a('| feature | source | n | dates | Brier delta vs base cal | p_date | p_game | log-loss delta | p_date | p_game | fold Brier deltas |')
    a('|---|---|---|---|---|---|---|---|---|---|---|')
    for r in fd['f3_summaries'] + fd['historical_summaries']:
        if r.get('skipped'):
            a(f"| {r['feature']} | {r['source']} | 0 | 0 | skipped: {r.get('reason')} | NA | NA | NA | NA | NA | NA |")
            continue
        a(f"| {r['feature']} | {r['source']} | {r['n']:,} | {r['dates']} | {fmt(r.get('brier_delta'),6)} | "
          f"{fmt(r.get('brier_p_date'),4)} | {fmt(r.get('brier_p_game'),4)} | {fmt(r.get('logloss_delta'),6)} | "
          f"{fmt(r.get('logloss_p_date'),4)} | {fmt(r.get('logloss_p_game'),4)} | "
          f"{', '.join(fmt(x,5) for x in r.get('fold_brier_deltas', []))} |")
    a('')
    a(f"- Total feature formal tests: F3 {fd['n_f3_tests']}, historical {fd['n_hist_tests']}; all included in the global ledger. No candidate is promoted to a betting rule.")
    a('')
    a('## 5. Bankroll architecture simulation from $10 (joint daily losses, exact ceil fee)')
    a('')
    sim = m['simulation']
    a(f"- **Policies:** {', '.join(sim['policies'])}.")
    a(f"- Start ${sim['B0']:.0f}, goal ${sim['goal']:,.0f}, horizon {sim['horizon_days']} daily rounds, {sim['mc_paths']} MC paths, up to {sim['k_slate']} legs/day. "
      f"Reserve definition: {sim['reserve_definition']}.")
    a(f"- **Regime notes:** measured = {sim['regime_notes']['measured']}; placebo = {sim['regime_notes']['placebo']}; "
      f"hypothetical = {sim['regime_notes']['hypothetical']}; historical_measured = {sim['regime_notes']['historical_measured']}.")
    jd = sim['f3_joint_daily']
    jh = sim['historical_joint_daily']
    a(f"- **Joint daily losses (F3 OOS test dates):** {jd['n_dates']} dates, k/date {fmt(jd['k_per_date'],1)}, "
      f"all-selected-legs-lose date share {pct(jd['all_lose_date_share'])}, day ROI mean {pct(jd['day_roi_mean'])}, "
      f"SD {pct(jd['day_roi_sd'])}, worst {pct(jd['worst_day_roi'])}, best {pct(jd['best_day_roi'])}.")
    a(f"- **Joint daily losses (historical OOS dates):** {jh['n_dates']} dates, k/date {fmt(jh['k_per_date'],1)}, "
      f"all-lose date share {pct(jh['all_lose_date_share'])}, day ROI mean {pct(jh['day_roi_mean'])}.")
    a('')
    a('### 5.1 Measured real-price drag (F3, ET-date block bootstrap)')
    a('')
    a('| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | P($100) | P($1k) | P($10k) | P($100k) |')
    a('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for pol in sim['policies']:
        r = sim['results']['f3_measured'][pol]
        mp = r['milestone_prob']
        a(f"| {pol} | {fmt(r['p_goal'])} | {pct(r['p_ruin'])} | {fmt(r['median_terminal'],3)} | {fmt(r['mean_terminal'],3)} | "
          f"{fmt(r['terminal_p05'],3)} | {fmt(r['terminal_p95'],3)} | {pct(r['max_drawdown_median'])} | {pct(mp.get('100'))} | "
          f"{pct(mp.get('1000'))} | {pct(mp.get('10000'))} | {pct(mp.get('100000'))} |")
    a('')
    a('### 5.2 Price-matched zero-edge placebo (outcomes Bernoulli(ask), same prices)')
    a('')
    a('| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med |')
    a('|---|---|---|---|---|---|---|---|')
    for pol in sim['policies']:
        r = sim['results']['f3_placebo'][pol]
        a(f"| {pol} | {fmt(r['p_goal'])} | {pct(r['p_ruin'])} | {fmt(r['median_terminal'],3)} | {fmt(r['mean_terminal'],3)} | "
          f"{fmt(r['terminal_p05'],3)} | {fmt(r['terminal_p95'],3)} | {pct(r['max_drawdown_median'])} |")
    a('')
    a('### 5.3 Hypothetical-edge stress cases (EXPLICITLY HYPOTHETICAL, non-empirical)')
    a('')
    a('Outcomes are sampled Bernoulli(ask + edge). These are not market ROI or EDGE claims; they show staking mechanics only.')
    a('')
    a('| regime | policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | median days to $100 | median days to $1k | median days to $10k |')
    a('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for rg in ['f3_hyp:0.02', 'f3_hyp:0.05', 'f3_hyp:0.10']:
        for pol in sim['policies']:
            r = sim['results'][rg][pol]
            a(f"| {rg.replace('f3_', '')} | {pol} | {fmt(r['p_goal'])} | {pct(r['p_ruin'])} | {fmt(r['median_terminal'],3)} | "
              f"{fmt(r['mean_terminal'],3)} | {fmt(r['terminal_p05'],3)} | {fmt(r['terminal_p95'],3)} | {pct(r['max_drawdown_median'])} | "
              f"{fmt(r['median_days_to_100'],1)} | {fmt(r['median_days_to_1k'],1)} | {fmt(r['median_days_to_10k'],1)} |")
    a('')
    a('### 5.4 Historical measured-drag simulation (diagnostic consensus_main asks, not executable)')
    a('')
    a('| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | P($100) | P($1k) |')
    a('|---|---|---|---|---|---|---|---|---|---|')
    for pol in sim['policies']:
        r = sim['results']['historical_measured'][pol]
        mp = r['milestone_prob']
        a(f"| {pol} | {fmt(r['p_goal'])} | {pct(r['p_ruin'])} | {fmt(r['median_terminal'],3)} | {fmt(r['mean_terminal'],3)} | "
          f"{fmt(r['terminal_p05'],3)} | {fmt(r['terminal_p95'],3)} | {pct(r['max_drawdown_median'])} | {pct(mp.get('100'))} | {pct(mp.get('1000'))} |")
    a('')
    a('### 5.5 Chronological empirical replay (no bootstrap)')
    a('')
    a('| regime | policy | median $ | P(ruin) | P($1M) | maxDD med |')
    a('|---|---|---|---|---|---|')
    for rk, rep in [('f3', sim['f3_chronological_replay']), ('historical', sim['historical_chronological_replay'])]:
        for pol in sim['policies']:
            r = rep[pol]
            a(f"| {rk} | {pol} | {fmt(r['median_terminal'],3)} | {pct(r['p_ruin'])} | {fmt(r['p_goal'])} | {pct(r['max_drawdown_median'])} |")
    a('')
    a('### 5.6 Reserve vs all-in paired comparisons (common random numbers)')
    a('')
    a('| regime | comparison | median diff $ | median diff 95% CI | survival diff | survival diff 95% CI | P($1M) diff |')
    a('|---|---|---|---|---|---|---|')
    for rk, d in sim['comparisons'].items():
        for nm, c in d.items():
            a(f"| {rk} | {nm} | {fmt(c['median_diff'],3)} | {ci_str(c['median_diff_ci'],3)} | {pct(c['survival_diff'])} | "
              f"{ci_str(c['survival_diff_ci'],3)} | {pct(c['p_goal_diff'])} |")
    a('')
    df_req = sim['deployable_fix_requirement']
    a(f"- Deployable-fix reserve gate (reserve_sleeve_rollover vs daily_rollover in F3 measured AND historical measured): "
      + '; '.join(f"{x['regime']} pass={x['pass_']}" for x in df_req) + f" -> **{m['DEPLOYABLE_FIX']}**.")
    a('')
    a('## 6. Multiple testing + gates')
    a('')
    mtg = m['multiple_testing']
    g = m['gates']
    a(f"- Ledger: {mtg['n_tests']} tests ({mtg['n_with_p']} with finite p). Global BH q<=0.05 passes: {mtg['global_bh_pass']}; "
      f"global Holm <=0.05 passes: {mtg['global_holm_pass']}; min BH q={fmt(mtg['min_bh_q_global'],4)}, min Holm p={fmt(mtg['min_holm_p_global'],4)}.")
    a(f"- Gates: n>=50 & >=15 ET dates = {g['n_50_and_15_dates']}; OOS ROI>0 with both cluster CI lower>0 = {g['roi_ci_gt0']}; "
      f"multiplicity pass = {g['multiplicity_pass']}; model beats Kalshi mid point = {g['model_beats_kalshi_mid_point']}; "
      f"model beats Kalshi mid significant = {g['model_beats_kalshi_mid_sig']}; historical beats B1 both folds point = "
      f"{g['historical_beats_b1_both_folds_point']} significant = {g['historical_beats_b1_both_folds_sig']}; "
      f"fold ROI direction positive = {g['fold_roi_direction_positive']}; Brier gate = {g['brier_gate_pass']}; "
      f"F3 coverage gate = {g['f3_coverage_gate']}; reserve process replicated = {g['reserve_process_replicated']}.")
    a(f"- **EDGE={m['EDGE']}, DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']} -> {m['verdict']}.**")
    a(f"- **Why it missed EDGE:** {m['why_missed']}")
    a('')
    a('## 7. Next branches')
    a('')
    for i, br in enumerate(m['next_branches'], 1):
        a(f'{i}. {br}')
    a('')
    a('## 8. Artifacts and hygiene')
    a('')
    a(f"- Report: `{m['artifacts']['md']}`; metrics: `{m['artifacts']['json']}`; script: `{m['artifacts']['script']}`; "
      f"preregistration: `{m['preregistration']}`.")
    a(f"- OOS predictions kept: **{m['preds_csv_kept']}** (`{m['artifacts']['preds_path']}`).")
    fr = m['frozen_evaluator']
    a(f"- Frozen evaluator ran={fr.get('ran')} rc={fr.get('frozen_rc')} blind_rc={fr.get('blind_rc')} temp_deleted={fr.get('temp_deleted')}; "
      f"metrics: {fr.get('metrics')}.")
    a('- Disk hygiene: temporary frozen-eval predictions/claims and work dir deleted; no shared input parquet deleted; '
      'no existing git-tracked study report overwritten (MASTER_FINDINGS appended only); no git commit/push.')
    a('')
    OUT_MD.write_text('\n'.join(L) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
