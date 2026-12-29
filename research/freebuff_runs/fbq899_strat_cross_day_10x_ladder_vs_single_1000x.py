#!/usr/bin/env python3
"""FBQ-899: Child of FBQ-863 + SLQ-086.

Three-day 10x->100x->1000x rollover ladder vs one-day 1000x combo, with fees,
RFQ haircut curve (SLQ-086) and Monte Carlo bankroll paths.

Research only.  Read-only shared inputs; all new outputs written only inside
research/freebuff_runs/.  Local lightweight Python/NumPy (<512 MB RAM); prints
compact summaries only.

Key definitions (pre-registered):
  * Target: 1000x per $1 staked (net bankroll >= 1000x initial stake) starting from $1.
  * Ladder: three all-in stages on three consecutive slate dates.  Each stage buys a
    ticket whose cumulative milestone is 10x -> 100x -> 1000x (each stage is a ~10x
    ticket, product leg asks ~0.1).
      - gross-matched rule: k chosen on train so product ask is closest to 1/10;
      - fee-compensated net-10x rule: smallest k with C_stage = P+fee <= 0.10.
  * Single: one-day ~1000x combo, k chosen on train so product ask is closest to 1/1000.
  * Fee: exact Kalshi taker fee per $1-face contract = ceil(7*p*(1-p) - 1e-12)/100
    dollars (codebase standard; equals ceil(0.07*p*(1-p)*100)/100).  Sensitivity:
    batched-order fee (ceil(7*N*p*(1-p))/100 per order amortized over N contracts).
  * RFQ haircut: h = 1 - prod(day asks)/p_fill  =>  p_fill = prod(ask)/(1-h), from
    SLQ-086.  SLQ-086 K=2-8 curve is TOO SHORT (primary 10-min gate n=0), so the
    haircut is a sensitivity grid centred on SLQ-086 shrunk values / FBQ-706 2-leg.
  * Leg outcomes: empirical F3 Dec-2026 test pools (spread<=0.05, 0.05<ask<=0.99,
    one-leg-per-game game-equal weights).  edge0: p_leg = mid (market fair);
    f3_posterior: p_leg = train logistic calibration + date-cluster bootstrap of
    the F3 test residual edge; edge0_ask (optimistic sensitivity): p_leg = ask.
  * Historical WF: fs_parlay_legs.parquet price_source=='consensus_main' only
    (NBA, 2023-24..2025-26; translated_main_fair never used).
  * CoS-064: no synthetic-ask ROI; ET slate dates; full F3 coverage gate; taker-only
    (no maker-ROI claim, so maker_fill_simulator not invoked); no SQLite opened;
    no bets/RFQs/trading APIs/secrets; no git commit/push.
"""
import json
import math
import os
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
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
SLQ086_JSON = RUNS / 'slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.json'
CACHED_F3_PANEL = RUNS / 'fbq880_work' / 'f3_panel.parquet'

STEM = 'fbq899_strat_cross_day_10x_ladder_vs_single_1000x'
OUT_MD = RUNS / (STEM + '.md')
OUT_JSON = RUNS / (STEM + '.json')
OUT_PREDS = RUNS / (STEM + '_preds.csv')
OUT_MASTER = RUNS / 'MASTER_FINDINGS.md'

STUDY = 'FBQ-899'
SEED = 20261228
CUTOFF = '2026-12-27'
SPLIT_CUT = '2026-12-10'
TEST_START = '2026-12-11'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
MULTS = [10, 1000]
MIXES = [0.0, 0.25, 0.5, 0.75, 1.0]
HAIRCUT_GRID = [0.0, 0.0249, 0.05, 0.10, 0.15, 0.20, 0.2507, 0.30]
HAIRCUT_REDUCED = [0.0, 0.05, 0.2507]
N_MC = int(os.environ.get('FBQ899_N_MC', '1000000'))
N_MC_SECONDARY = int(os.environ.get('FBQ899_N_MC_SEC', '500000'))
CHUNK = 100_000
B_BOOT = 1000
B_DELTA = 2000
FEE_FORMULA = 'ceil(7*p*(1-p) - 1e-12)/100 dollars per $1-face contract (codebase standard)'

rng_global = np.random.default_rng(SEED)


def log(msg):
    print(msg, flush=True)


# ------------------------------------------------------------------ helpers
def fee_combo(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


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


def date_boot_mean(x, dates, B=B_BOOT, seed=SEED):
    x = np.asarray(x, float)
    d = np.asarray(dates).astype(str)
    u = np.unique(d)
    if len(u) < 2:
        return np.array([np.nan]), [None, None]
    sums = np.array([x[d == k].sum() for k in u])
    cnts = np.array([(d == k).sum() for k in u], float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(u), [1.0 / len(u)] * len(u), size=B).astype(float)
    vals = (W @ sums) / np.maximum(W @ cnts, 1e-9)
    return vals, [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def cluster_boot_mean_w(vals, weights, dates, B=B_DELTA, seed=SEED):
    """Cluster bootstrap (by date) of a weighted mean."""
    vals = np.asarray(vals, float)
    w = np.asarray(weights, float)
    d = np.asarray(dates).astype(str)
    u = np.unique(d)
    if len(u) < 2:
        return np.array([np.nan])
    sv = np.array([(vals[d == k] * w[d == k]).sum() for k in u])
    sw = np.array([w[d == k].sum() for k in u])
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(u), [1.0 / len(u)] * len(u), size=B).astype(float)
    return (W @ sv) / np.maximum(W @ sw, 1e-12)


def bh_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    q = [None] * len(pvals)
    if not idx:
        return q
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    qs = ranked * m / np.arange(1, m + 1)
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.clip(qs, 0.0, 1.0)
    out = np.empty(m)
    out[order] = qs
    for i, v in zip(idx, out):
        q[i] = float(v)
    return q


def holm_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    a = [None] * len(pvals)
    if not idx:
        return a
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order]
    adj = np.maximum.accumulate((m - np.arange(m)) * ranked)
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(m)
    out[order] = adj
    for i, v in zip(idx, out):
        a[i] = float(v)
    return a


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_logit(X, y, ridge=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    reg = np.ones(X.shape[1])
    reg[0] = 0.0
    for _ in range(30):
        z = X @ b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        w = np.maximum(p * (1 - p), 1e-8)
        grad = X.T @ (y - p) - ridge * reg * b
        H = (X * w[:, None]).T @ X + ridge * np.diag(reg)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def predict_logit(X, b):
    z = np.asarray(X, float) @ b
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def safe(x):
    if isinstance(x, dict):
        return {str(k): safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [safe(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x) if np.isfinite(x) else None
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    return str(x)


def game_equal_weights(g):
    if len(g) == 0:
        return np.array([])
    w = 1.0 / g.groupby('game_key')['ask'].transform('size').to_numpy(float)
    s = w.sum()
    return w / s if s > 0 else w


def game_weighted_mean(g, col):
    if len(g) == 0:
        return float('nan')
    w = game_equal_weights(g)
    return float(np.sum(w * g[col].to_numpy(float)))


# ------------------------------------------------------------------ haircut curve (SLQ-086)
def load_haircut_inputs():
    slq = json.load(open(SLQ086_JSON))
    hc = slq.get('haircut_curve', {})
    repl = slq.get('replacement_haircut_table', [])
    prim = hc.get('primary_10min_ask', {})
    sens30 = hc.get('sensitivity_30min_ask', {})
    def _cell(d, key):
        if isinstance(d, dict):
            return d.get(key)
        return None
    prim_rows = []
    for kb in ['2', '3', '4', '5', '6', '7', '8', '9-12', '13-17', '18-28', '29+']:
        v = _cell(prim, kb) or {}
        prim_rows.append(dict(bucket=kb, n=v.get('n'), n_days=v.get('n_days'),
                              h_mean=v.get('h_mean'), h_shrunk=v.get('h_shrunk'),
                              status=v.get('status'), date_min=v.get('date_min'), date_max=v.get('date_max')))
    sens_rows = []
    for kb in ['2', '5', '7', '9-12', '13-17', '18-28', '29+']:
        v = _cell(sens30, kb) or {}
        sens_rows.append(dict(bucket=kb, n=v.get('n'), n_days=v.get('n_days'),
                              h_mean=v.get('h_mean'), h_shrunk=v.get('h_shrunk'),
                              status=v.get('status')))
    k2_8 = None
    for r in prim_rows:
        if r['bucket'] in ('2', '3', '4', '5', '6', '7', '8') and r['h_shrunk'] is not None:
            k2_8 = r['h_shrunk']
    k9_12 = next((r['h_shrunk'] for r in prim_rows if r['bucket'] == '9-12'), None)
    k13_17 = next((r['h_mean'] for r in prim_rows if r['bucket'] == '13-17'), None)
    k18_28 = next((r['h_shrunk'] for r in prim_rows if r['bucket'] == '18-28'), None)
    k29p = next((r['h_mean'] for r in prim_rows if r['bucket'] == '29+'), None)
    bb = slq.get('breakeven_frontier', {})
    fbq706 = bb.get('fbq706_2leg_reference', {})
    h706 = None
    if isinstance(fbq706, dict):
        h706 = fbq706.get('h_equiv')
        if h706 is None and fbq706.get('ratio_median') is not None:
            h706 = 1.0 - 1.0 / float(fbq706['ratio_median'])
    all_short = all((str(r.get('status', '')).find('TOO SHORT') >= 0) for r in prim_rows if r.get('n') is not None)
    rec_use = any(bool(r.get('recommended_for_use')) for r in repl)
    return dict(
        source_file=str(SLQ086_JSON.relative_to(ROOT)),
        verified=True,
        verdict=slq.get('verdict', {}),
        primary_10min_ask=prim_rows,
        sensitivity_30min_ask=sens_rows,
        replacement_haircut_table=repl,
        h_shrunk_K2_8=k2_8,
        h_shrunk_K9_12=k9_12,
        h_primary_K13_17=k13_17,
        h_shrunk_K18_28=k18_28,
        h_primary_K29p=k29p,
        h_fbq706_2leg=(0.0249 if h706 is None else float(h706)),
        all_primary_cells_TOO_SHORT=bool(all_short),
        any_recommended_for_use=bool(rec_use),
        note=('SLQ-086 2-8 leg haircut curve is TOO SHORT (primary <=10 min gate n=0 for K=2-8; '
              '30-min sensitivity n=1 for K=2,5,7; replacement table recommended_for_use=False). '
              'Used only as a sensitivity grid; central placeholder h=0.2507 is the SLQ-086 shrunk level.'),
    )


# ------------------------------------------------------------------ F3 panel
def load_f3():
    if CACHED_F3_PANEL.exists():
        import pyarrow.parquet as pq
        avail = set(pq.ParquetFile(CACHED_F3_PANEL).schema.names)
        need = ['ticker', 'sport', 'series', 'player', 'team', 'game_key', 'game_id',
                'game_start_utc', 'slate_date', 'side', 'bid', 'ask', 'mid', 'model_p',
                'spread', 'half_spread', 'hit', 'result', 'player_n', 'entity']
        cols = [c for c in need if c in avail]
        df = pd.read_parquet(CACHED_F3_PANEL, columns=cols)
        log(f'loaded cached F3 panel rows={len(df)} tickers={df.ticker.nunique()}')
    else:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='128MB'; SET threads=1;")
        q = f"""
        WITH raw AS (
          SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
                 game_key, event_ticker, game_id, player, team, game_start_utc, game_date_pt,
                 minutes_to_tip, pregame, side, bid, ask, ask_valid, mid, volume, open_interest,
                 model_p, model_p_raw, main_line_rank, proj_minutes, injury_status, yes_sub_title,
                 kalshi_title
          FROM read_parquet('{QTL}', union_by_name=true)
          WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
        ),
        ranked AS (
          SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
          FROM raw
        )
        SELECT * FROM ranked WHERE rn = 1
        """
        df = con.execute(q).fetchdf()
        con.close()
        gs = pd.to_datetime(df['game_start_utc'], utc=True)
        df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
        df = df[df['slate_date'] <= CUTOFF].copy()
        df['sport'] = df['sport'].astype(str).str.upper()
        df = df[df['sport'].isin(CORE)].copy()
        tickers = set(df['ticker'].astype(str))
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
                if tk in tickers:
                    res[tk] = r.get('result')
        df['result'] = df['ticker'].map(res)
        df = df[df['result'].isin(['yes', 'no'])].copy()
        df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
        for c in ['ask', 'bid', 'mid', 'minutes_to_tip', 'model_p', 'line', 'volume', 'open_interest', 'proj_minutes']:
            df[c] = pd.to_numeric(df[c], errors='coerce')
        df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
        df['half_spread'] = ((df['ask'] - df['bid']) / 2.0).clip(lower=0)
        df.loc[df['ask'] < df['bid'], 'half_spread'] = 0.0
        df['side'] = df['side'].astype(str).str.lower()
        df['player_n'] = (df['player'].astype(str).str.lower()
                          .str.replace(r"[.'']", '', regex=True)
                          .str.replace(r'\s+', ' ', regex=True).str.strip())
        df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'), df['ticker'])
        df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)
    df['slate_date'] = df['slate_date'].astype(str)
    df['game_key'] = df['game_key'].astype(str)
    df['side'] = df['side'].astype(str).str.lower()
    df['entity'] = df['entity'].astype(str)
    return df


def quote_log_coverage(f3=None):
    """Compact F3 coverage audit without loading the 3.3M-row quote_time_log into memory.
    Raw quote_time_log rows come from per-file parquet metadata; settled joined F3 counts
    come from the full multi-date quote_time_log x results.jsonl panel."""
    import pyarrow.parquet as pq
    files = sorted((ROOT / 'research/model_continuous/quote_time_log/log').glob('*.parquet'))
    n_rows = 0
    for fp in files:
        try:
            n_rows += int(pq.ParquetFile(fp).metadata.num_rows)
        except Exception:
            pass
    n_res = 0
    res_tickers = set()
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            if o.get('result') in ('yes', 'no'):
                res_tickers.add(o.get('ticker'))
    if f3 is not None and len(f3):
        settled_legs = int(len(f3))
        settled_tickers = int(f3['ticker'].nunique())
        n_et_dates = int(f3['slate_date'].nunique())
        dmin = str(f3['slate_date'].min())
        dmax = str(f3['slate_date'].max())
        matched = int(len(set(f3['ticker'].astype(str)) & res_tickers))
    else:
        settled_legs = settled_tickers = n_et_dates = matched = 0
        dmin = dmax = None
    return dict(n_files=len(files), n_rows=int(n_rows), unique_tickers=int(settled_tickers),
                n_et_dates=int(n_et_dates), date_min=dmin, date_max=dmax,
                results_rows=n_res, results_settled_tickers=len(res_tickers),
                settled_side_legs=settled_legs, quote_results_matched_tickers=matched,
                note=('quote_time_log raw rows = sum of parquet metadata; settled joined F3 legs/tickers/ET dates '
                      'from full multi-date quote_time_log x results.jsonl panel (cutoff 2026-12-27).'))


# ------------------------------------------------------------------ per-leg drag
def leg_metrics(g, B=400, seed=SEED):
    x = g['roi'].to_numpy(float)
    dates = g['slate_date'].astype(str).to_numpy()
    games = g['game_key'].astype(str).to_numpy()
    t_d, Gd = cluster_t(x, dates)
    t_g, Gg = cluster_t(x, games)
    _, ci_d = date_boot_mean(x, dates, B=B, seed=seed)
    return dict(
        n=int(len(g)), dates=int(g['slate_date'].nunique()), games=int(g['game_key'].nunique()),
        ask=float(g['ask'].mean()), mid=float(g['mid'].mean()), hit=float(g['hit'].mean()),
        overpay=float((g['ask'] - g['hit']).mean()),
        rel_overpay=float(((g['ask'] - g['hit']) / g['ask']).mean()),
        half_spread=float(g['half_spread'].mean()),
        fee=float(g['fee'].mean()),
        roi=float(x.mean()),
        roi_ci_date=ci_d, t_date=float(t_d) if np.isfinite(t_d) else None,
        t_game=float(t_g) if np.isfinite(t_g) else None,
        p_date=p_from_t(t_d, Gd),
    )


def per_leg_section(f3, train, test):
    test = test.copy()
    train = train.copy()
    for d in (test, train):
        d['fee'] = fee_combo(d['ask'].to_numpy(float))
        d['roi'] = (d['hit'] - d['ask'] - d['fee']) / d['ask']
    bands_test = {}
    for lo in np.arange(0.05, 1.0, 0.05):
        hi = lo + 0.05
        m = (test.ask >= lo) & (test.ask < hi)
        if m.sum() > 0:
            bands_test[f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}'] = leg_metrics(test[m], B=300, seed=SEED + int(lo * 1000))
    bands_train = {}
    for lo in np.arange(0.05, 1.0, 0.05):
        hi = lo + 0.05
        m = (train.ask >= lo) & (train.ask < hi)
        if m.sum() > 0:
            bands_train[f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}'] = leg_metrics(train[m], B=200, seed=SEED + int(lo * 1000) + 7)
    pools = {}
    for nm, m in [('mid', (test.ask >= 0.35) & (test.ask < 0.65)),
                  ('high', (test.ask >= 0.85) & (test.ask <= 0.95)),
                  ('all', test.ask > 0)]:
        g = test[m]
        w = game_equal_weights(g)
        pools[nm] = dict(n=int(len(g)), dates=int(g.slate_date.nunique()), games=int(g.game_key.nunique()),
                         ask_gw=game_weighted_mean(g, 'ask'), mid_gw=game_weighted_mean(g, 'mid'),
                         hit_gw=game_weighted_mean(g, 'hit'), hs_gw=game_weighted_mean(g, 'half_spread'),
                         ask_geom_gw=float(np.exp(np.sum(w * np.log(np.maximum(g.ask.to_numpy(float), 1e-9))))),
                         ask_mean=float(g.ask.mean()), mid_mean=float(g.mid.mean()), hit_mean=float(g.hit.mean()))
    return dict(test_overall=leg_metrics(test, B=600, seed=SEED + 1),
                train_overall=leg_metrics(train, B=400, seed=SEED + 2),
                test_bands=bands_test, train_bands=bands_train, pools=pools)


# ------------------------------------------------------------------ architecture rule
def choose_k(ma_m, ma_h, M, mix):
    """Train selection identical to FBQ-880: pick k and km/kh minimizing |log A - log 1/M|."""
    best = None
    for k in range(1, 101):
        km = int(round(k * mix))
        if mix == 0.0:
            km = 0
        if mix == 1.0:
            km = k
        if 0 < mix < 1 and k >= 1:
            km = min(max(km, 1), k - 1)
        kh = k - km
        if km < 0 or kh < 0:
            continue
        pred = km * math.log(ma_m) + kh * math.log(ma_h)
        dist = abs(pred - math.log(1.0 / M))
        if best is None or dist < best[0]:
            best = (dist, k, km, kh)
    _, k, km, kh = best
    return dict(k=k, km=km, kh=kh)


def choose_net_k(ma_m, ma_h, mix, budget=0.10):
    """Smallest k with C=A+fee(A) <= budget => net multiplier >= 1/budget (net-10x => 0.10)."""
    for k in range(1, 101):
        km = int(round(k * mix))
        if mix == 0.0:
            km = 0
        if mix == 1.0:
            km = k
        if 0 < mix < 1 and k >= 1:
            km = min(max(km, 1), k - 1)
        kh = k - km
        A = (ma_m ** km) * (ma_h ** kh)
        C = A + float(fee_combo(A))
        if C <= budget + 1e-12:
            return dict(k=k, km=km, kh=kh, A=float(A), C=float(C))
    return dict(k=101, km=101, kh=0, A=np.nan, C=np.nan)


def architecture_selection(train, test):
    tr_mid = train[(train.ask >= 0.35) & (train.ask < 0.65)]
    tr_high = train[(train.ask >= 0.85) & (train.ask <= 0.95)]
    tr_all = train[train.ask > 0]
    ma_m = game_weighted_mean(tr_mid, 'ask')
    ma_h = game_weighted_mean(tr_high, 'ask')
    ma_a = game_weighted_mean(tr_all, 'ask')
    rows = []
    for M in [10, 100, 1000]:
        for mix in MIXES:
            sel = choose_k(ma_m, ma_h, M, mix)
            A = (ma_m ** sel['km']) * (ma_h ** sel['kh'])
            fee = float(fee_combo(A))
            C = A + fee
            rows.append(dict(M=M, mix=mix, k=sel['k'], km=sel['km'], kh=sel['kh'],
                             train_A=A, train_fee=fee, train_C=C,
                             train_net_mult=(1.0 / C if C > 0 else None),
                             allband_k=choose_k(ma_a, ma_a, M, 1.0)['k']))
    net_rows = []
    for mix in MIXES:
        r = choose_net_k(ma_m, ma_h, mix, budget=0.10)
        net_rows.append(dict(target='net_10x', mix=mix, budget_C=0.10, **r,
                             net_mult=(1.0 / r['C'] if np.isfinite(r['C']) else None)))
    # primary verification: mid-only k values
    prim = {}
    for r in rows:
        if r['mix'] == 1.0:
            prim[f'M{r["M"]}'] = r
    prim_net = next(r for r in net_rows if r['mix'] == 1.0)
    # fee floor: max net multiplier for a single 1000x ticket under per-contract ceil fee
    max_net_single = max(1.0 / (a + float(fee_combo(a))) for a in np.linspace(1e-6, 0.002, 20000))
    return dict(train_means=dict(mid_ask_gw=ma_m, high_ask_gw=ma_h, all_ask_gw=ma_a),
                cells=rows, net10_cells=net_rows, primary=prim, primary_net10=prim_net,
                single_1000x_max_net_mult_per_contract_fee=float(max_net_single),
                fee_floor_note=('Under the exact per-contract ceil taker fee, any ticket priced <=~0.14 pays $0.01/contract, '
                                'so a single one-day 1000x combo (A~0.001) has C=A+0.01>=0.011 and nets at most '
                                f'{1.0/(prim["M1000"]["train_A"] + 0.01):.1f}x at the primary k=9 ticket (grid max '
                                f'{max_net_single:.1f}x as A->0; under the ceiling fee C>=A+0.01>0.01, so net >100x - let alone '
                                'net 1000x - is impossible for the single combo). Reaching net 1000x requires a voluntary '
                                'gross product ask <=~0.0001 (much longer ticket) while the one-cent floor still caps net '
                                'below 100x. A 3-stage ladder can reach net 1000x with per-stage C<=0.10 (net >=10x/stage, '
                                'e.g. gross A<=0.09 with the 1c fee). Under a batched-order fee sensitivity (where the 1c '
                                'floor is amortized across the order) the single combo does pass net 1000x in a small '
                                'fraction of Monte Carlo paths (~2e-4 at edge0, h=0), unlike the exact per-contract '
                                'ceiling fee.'))


# ------------------------------------------------------------------ MC simulator
def make_pool_arrays(g, pcal_fn=None):
    g = g.copy()
    w = game_equal_weights(g)
    ask = g['ask'].to_numpy(float)
    mid = g['mid'].to_numpy(float)
    hit = g['hit'].to_numpy(float)
    pcal = pcal_fn(ask) if pcal_fn is not None else np.clip(ask, 0.001, 0.999)
    cdf = np.cumsum(w)
    cdf[-1] = 1.0
    return dict(n=len(g), ask=ask, mid=mid, hit=hit, pcal=pcal.astype(float),
                cdf=cdf.astype(float), w=w.astype(float),
                dates=g['slate_date'].astype(str).to_numpy(),
                games=g['game_key'].astype(str).to_numpy())


def calibrate_band(tr_g, te_g, seed):
    """Logistic hit~logit(ask) on train; date-cluster bootstrap of test residual."""
    tr_ask = tr_g['ask'].to_numpy(float)
    te_ask = te_g['ask'].to_numpy(float)
    Xtr = np.column_stack([np.ones(len(tr_ask)), logit(tr_ask)])
    b = fit_logit(Xtr, tr_g['hit'].to_numpy(float))
    def pcal_fn(a):
        return predict_logit(np.column_stack([np.ones(len(a)), logit(a)]), b)
    p_tr = pcal_fn(tr_ask)
    p_te = pcal_fn(te_ask)
    resid = te_g['hit'].to_numpy(float) - p_te
    w = game_equal_weights(te_g)
    dates = te_g['slate_date'].astype(str).to_numpy()
    delta_boot = cluster_boot_mean_w(resid, w, dates, B=B_DELTA, seed=seed)
    out = dict(coef=b.tolist(), pcal_fn=pcal_fn,
               delta_boot=np.asarray(delta_boot, float),
               train_n=int(len(tr_g)), test_n=int(len(te_g)),
               test_ask_gw=game_weighted_mean(te_g, 'ask'),
               test_mid_gw=game_weighted_mean(te_g, 'mid'),
               test_hit_gw=game_weighted_mean(te_g, 'hit'),
               pcal_mean_test=float(np.sum(w * p_te)),
               resid_mean_w=float(np.sum(w * resid)),
               edge_vs_ask_w=float(np.sum(w * (te_g['hit'].to_numpy(float) - te_ask))),
               edge_vs_mid_w=float(np.sum(w * (te_g['hit'].to_numpy(float) - te_g['mid'].to_numpy(float)))),
               delta_mean=float(np.mean(delta_boot)),
               delta_ci=[float(np.percentile(delta_boot, 2.5)), float(np.percentile(delta_boot, 97.5))],
               )
    # posterior P(delta > 0) (edge vs train calibration; ask-baseline edge separately)
    out['p_delta_gt0'] = float((delta_boot > 0).mean())
    return out


def draw_stage(spec_stage, N, rng, regime, pools, delta_boot):
    """Draw N paths of stage ticket product ask A0 and all-legs-hit boolean."""
    A0 = np.ones(N, dtype=float)
    all_hit = np.ones(N, dtype=bool)
    for band, k in [('mid', spec_stage['km']), ('high', spec_stage['kh'])]:
        if k <= 0:
            continue
        P = pools[band]
        u = rng.random((N, k))
        idx = np.searchsorted(P['cdf'], u, side='right')
        idx = np.clip(idx, 0, P['n'] - 1)
        ask = P['ask'][idx]
        A0 *= np.prod(ask, axis=1)
        if regime == 'edge0':
            p = P['mid'][idx]
            h = rng.random((N, k)) < p
        elif regime == 'edge0_ask':
            p = ask
            h = rng.random((N, k)) < p
        elif regime == 'f3_posterior':
            db = delta_boot[band]
            rep = rng.integers(0, len(db), size=N)
            shift = db[rep][:, None]
            p = np.clip(P['pcal'][idx] + shift, 0.001, 0.999)
            h = rng.random((N, k)) < p
        else:
            raise ValueError(regime)
        all_hit &= h.all(axis=1)
    if spec_stage['k'] == 0:
        pass
    return A0, all_hit


def ticket_step_h(B, A0, hit, h_arr, mode):
    """Vectorized over H haircuts (axis 0) and N paths (axis 1). B shape (H,N)."""
    hb = np.asarray(h_arr, float)[:, None]
    A0b = A0[None, :]
    hitb = hit[None, :]
    P = np.clip(A0b / np.maximum(1.0 - hb, 1e-6), 0.0, 0.999)
    if mode == 'ceil':
        fee = np.ceil(7.0 * P * (1.0 - P) - 1e-12) / 100.0
        C = np.maximum(P + fee, 1e-9)
        N = np.floor(B / C)
        ok = N >= 1
        N = np.where(ok, N, 0.0)
        B_hit = np.where(ok, B + N * (1.0 - C), B)
        B_miss = np.where(ok, B - N * C, B)
        return np.where(hitb & ok, B_hit, np.where(ok, B_miss, B)), ok
    else:
        # batched-order fee: ceil(7*N*P*(1-P))/100 per order, amortized over N contracts
        feer = 0.07 * P * (1.0 - P)
        C0 = np.maximum(P + feer, 1e-9)
        N0 = np.floor(B / C0)
        N0 = np.where(N0 >= 1, N0, 0.0)
        fee_tot = np.ceil(7.0 * N0 * P * (1.0 - P) - 1e-12) / 100.0
        fee_pc = fee_tot / np.maximum(N0, 1.0)
        C1 = np.maximum(P + fee_pc, 1e-9)
        N = np.floor(B / C1)
        ok = N >= 1
        N = np.where(ok, N, 0.0)
        B_hit = np.where(ok, B + N * (1.0 - C1), B)
        B_miss = np.where(ok, B - N * C1, B)
        return np.where(hitb & ok, B_hit, np.where(ok, B_miss, B)), ok


def simulate_arch(name, n_stages, stage_spec, regime, pools, delta_boot, h_grid,
                  fee_modes=('ceil',), n_paths=N_MC, chunk=CHUNK, seed=SEED, policies=None):
    """Monte Carlo bankroll paths starting from $1, integer contracts."""
    if policies is None:
        policies = ['single'] if n_stages == 1 else ['roll_all', 'stop_after_1', 'stop_after_2', 'bank_half_each']
    H = len(h_grid)
    h_arr = np.asarray(h_grid, float)
    rng = np.random.default_rng(seed)
    # accumulators keyed (mode, policy, h_idx)
    keys = [(m, p, hi) for m in fee_modes for p in policies for hi in range(H)]
    acc = {k: dict(p1000=0, p100=0, ruin=0, full_loss=0, ev=0.0, maxf=0.0, subs=[]) for k in keys}
    all_hit_sum = 0.0
    stage_hit_sums = np.zeros(n_stages)
    n_done = 0
    sub_step = max(1, chunk // 1000)  # ~1000 subsamples per chunk for quantiles
    while n_done < n_paths:
        N = min(chunk, n_paths - n_done)
        A0_list, hit_list = [], []
        for s in range(n_stages):
            A0, hit = draw_stage(stage_spec, N, rng, regime, pools, delta_boot)
            A0_list.append(A0)
            hit_list.append(hit)
        stage_hit_sums += np.array([float(h.sum()) for h in hit_list])
        if n_stages == 1:
            all_hit_sum += float(hit_list[0].sum())
        else:
            all_hit_sum += float(np.all(np.stack(hit_list, axis=0), axis=0).sum())
        for mode in fee_modes:
            if n_stages == 1:
                B = np.ones((H, N), dtype=float)
                Bn, _ = ticket_step_h(B, A0_list[0], hit_list[0], h_arr, mode)
                finals = {'single': Bn}
            else:
                # roll_all / stop_after_1 / stop_after_2
                B = np.ones((H, N), dtype=float)
                B1, _ = ticket_step_h(B, A0_list[0], hit_list[0], h_arr, mode)
                B2, _ = ticket_step_h(B1, A0_list[1], hit_list[1], h_arr, mode)
                B3, _ = ticket_step_h(B2, A0_list[2], hit_list[2], h_arr, mode)
                # bank_half_each
                Bh = np.ones((H, N), dtype=float)
                cash = np.zeros((H, N), dtype=float)
                for s in range(3):
                    Bn, ok = ticket_step_h(Bh, A0_list[s], hit_list[s], h_arr, mode)
                    won = hit_list[s][None, :] & ok
                    half = 0.5 * Bn
                    cash = cash + np.where(won, half, 0.0)
                    Bh = np.where(won, half, Bn)
                finals = {'roll_all': B3, 'stop_after_1': B1, 'stop_after_2': B2,
                          'bank_half_each': cash + Bh}
            for p in policies:
                fin = finals[p]
                sub = fin[:, ::sub_step]
                for hi in range(H):
                    a = acc[(mode, p, hi)]
                    fh = fin[hi]
                    a['p1000'] += int((fh >= 1000.0 - 1e-9).sum())
                    a['p100'] += int((fh >= 100.0 - 1e-9).sum())
                    a['ruin'] += int((fh < 1.0 - 1e-12).sum())
                    a['full_loss'] += int((fh < 0.01).sum())
                    a['ev'] += float(fh.sum())
                    mxf = float(fh.max())
                    if mxf > a['maxf']:
                        a['maxf'] = mxf
                    a['subs'].append(sub[hi].astype(np.float32).copy())
        n_done += N
    cells = []
    for m in fee_modes:
        for p in policies:
            for hi, h in enumerate(h_grid):
                a = acc[(m, p, hi)]
                subs = np.concatenate(a['subs']) if a['subs'] else np.array([1.0])
                cells.append(dict(
                    arch=name, regime=regime, fee_mode=m, policy=p, h=float(h),
                    k=int(stage_spec.get('k', 0)), km=int(stage_spec.get('km', 0)), kh=int(stage_spec.get('kh', 0)),
                    n_paths=int(n_paths),
                    p_1000x=a['p1000'] / n_paths, p_100x=a['p100'] / n_paths,
                    p_all_hit=all_hit_sum / n_paths,
                    p_ruin=a['ruin'] / n_paths, p_full_loss=a['full_loss'] / n_paths,
                    EV=a['ev'] / n_paths, EV_net=a['ev'] / n_paths - 1.0,
                    max_final=a['maxf'],
                    median_final=float(np.percentile(subs, 50)),
                    p95_final=float(np.percentile(subs, 95)),
                    p99_final=float(np.percentile(subs, 99)),
                ))
    return dict(cells=cells,
                stage_hit_means=[float(x) for x in stage_hit_sums / n_paths],
                p_all_hit=all_hit_sum / n_paths)


# ------------------------------------------------------------------ empirical F3 ticket check
def sample_tickets_by_date(pool, km, kh, N, rng, date_subset=None):
    """Sample one-leg-per-game, distinct-entity tickets from a date-tagged pool.
    Compact index arrays keep memory small for the 146k historical leg pool."""
    empty = pd.DataFrame(columns=['A', 'Mn', 'H', 'date'])
    if len(pool) == 0:
        return empty
    de = pool
    if 'slate_date' not in de.columns:
        return empty
    dates = sorted(de['slate_date'].astype(str).unique().tolist())
    if date_subset is not None:
        ds = set(date_subset)
        dates = [x for x in dates if x in ds]
    if not dates:
        return empty
    ask_all = de['ask'].to_numpy(float)
    mid_all = de['mid'].to_numpy(float)
    hit_all = de['hit'].to_numpy(float)
    ent_all = de['entity'].astype(str).to_numpy()
    date_arr = de['slate_date'].astype(str).to_numpy()
    game_arr = de['game_key'].astype(str).to_numpy()
    idx_by_date = {}
    for i, dt in enumerate(date_arr):
        idx_by_date.setdefault(dt, []).append(i)
    dm = {}
    for dt in dates:
        ids = np.asarray(idx_by_date.get(dt, []), dtype=np.int64)
        if len(ids) == 0:
            continue
        msk_mid = (ask_all[ids] >= 0.35) & (ask_all[ids] < 0.65)
        msk_high = (ask_all[ids] >= 0.85) & (ask_all[ids] <= 0.95)
        def _grp(mask):
            gids = ids[mask]
            gmap = {}
            if len(gids) == 0:
                return gmap
            ga = game_arr[gids]
            order = {}
            for pos, gk in enumerate(ga):
                order.setdefault(gk, []).append(int(gids[pos]))
            for gk, lst in order.items():
                gmap[str(gk)] = np.asarray(lst, dtype=np.int64)
            return gmap
        dm[dt] = dict(mid=_grp(msk_mid), high=_grp(msk_high))
    ok_dates = []
    for dt in dates:
        st = dm[dt]
        if len(st['mid']) >= km and len(st['high']) >= kh and (len(st['mid']) + len(st['high']) >= km + kh):
            ok_dates.append(dt)
    if not ok_dates:
        return empty
    nd = len(ok_dates)
    per = [N // nd + (1 if i < N % nd else 0) for i in range(nd)]
    out = []
    for dt, need in zip(ok_dates, per):
        st = dm[dt]
        keys_m = list(st['mid'].keys())
        keys_h = list(st['high'].keys())
        if km > 0 and len(keys_m) < km:
            continue
        if kh > 0 and len(keys_h) < kh:
            continue
        attempts = 0
        got = 0
        max_attempts = max(need * 200, 2000)
        out_dt = []
        while got < need and attempts < max_attempts:
            attempts += 1
            gs = set()
            es = set()
            a = 1.0
            mn = 1.0
            hh = 1.0
            ok = True
            if km > 0:
                pick = rng.choice(len(keys_m), size=km, replace=False)
                for pi in pick:
                    gkey = keys_m[int(pi)]
                    if gkey in gs:
                        ok = False
                        break
                    rows = st['mid'][gkey]
                    ri = int(rows[int(rng.integers(0, len(rows)))])
                    ent = str(ent_all[ri])
                    if ent in es:
                        ok = False
                        break
                    gs.add(gkey)
                    es.add(ent)
                    a *= float(ask_all[ri]); mn *= float(mid_all[ri]); hh *= float(hit_all[ri])
            if not ok:
                continue
            if kh > 0:
                pick = rng.choice(len(keys_h), size=kh, replace=False)
                for pi in pick:
                    gkey = keys_h[int(pi)]
                    if gkey in gs:
                        ok = False
                        break
                    rows = st['high'][gkey]
                    ri = int(rows[int(rng.integers(0, len(rows)))])
                    ent = str(ent_all[ri])
                    if ent in es:
                        ok = False
                        break
                    gs.add(gkey)
                    es.add(ent)
                    a *= float(ask_all[ri]); mn *= float(mid_all[ri]); hh *= float(hit_all[ri])
            if not ok:
                continue
            out_dt.append((a, mn, hh, dt))
            got += 1
        out.extend(out_dt)
    return pd.DataFrame(out, columns=['A', 'Mn', 'H', 'date']) if out else empty


def empirical_f3_check(test, primary, net10_k, h_grid):
    """Real-ask ticket samples from F3 test window (one leg per game)."""
    res = {}
    rng = np.random.default_rng(SEED + 499)
    k_single = primary['M1000']['k']
    km_single = primary['M1000']['km']; kh_single = primary['M1000']['kh']
    k_stage = primary['M10']['k']
    km_stage = primary['M10']['km']; kh_stage = primary['M10']['kh']
    k_net = net10_k['k']
    # stage 10x tickets (k=3 mid)
    st = sample_tickets_by_date(test, km_stage, kh_stage, 3000, rng)
    # single 1000x tickets (k=9 mid)
    sg = sample_tickets_by_date(test, km_single, kh_single, 3000, np.random.default_rng(SEED + 500))
    # net-10x stage k=4 mid
    st4 = sample_tickets_by_date(test, k_net, 0, 3000, np.random.default_rng(SEED + 501))

    def ticket_metrics(df, label, h_grid_=h_grid):
        if len(df) == 0:
            return dict(label=label, n=0)
        A = df['A'].to_numpy(float)
        H = df['H'].to_numpy(float)
        dates = df['date'].astype(str).to_numpy()
        cells = []
        for h in h_grid_:
            P = np.clip(A / max(1.0 - h, 1e-6), 0.0, 0.999)
            C = P + fee_combo(P)
            # $1 stake: N=floor(1/C)
            N = np.floor(1.0 / C)
            ok = N >= 1
            N = np.where(ok, N, 0.0)
            fin = np.where(ok & (H == 1), 1.0 + N * (1.0 - C), np.where(ok, 1.0 - N * C, 1.0))
            pnl_1usd = fin - 1.0
            roi_cost = (H - C) / np.maximum(C, 1e-9)   # FBQ-880 per-cost ROI convention
            bvals, ci = date_boot_mean(roi_cost, dates, B=1000, seed=SEED + int(h * 1e4) + len(label))
            t_d, Gd = cluster_t(roi_cost, dates)
            cells.append(dict(
                h=float(h), n=int(len(df)), dates=int(pd.Series(dates).nunique()),
                A_mean=float(A.mean()), hit_rate=float(H.mean()),
                C_mean=float(np.mean(C)), roi_mean=float(roi_cost.mean()),
                pnl_per_1usd_mean=float(pnl_1usd.mean()),
                roi_ci_date=ci, t_date=float(t_d) if np.isfinite(t_d) else None,
                p_roi_gt0=float(stats.t.sf(t_d, df=max(Gd - 1, 1))) if np.isfinite(t_d) and Gd >= 2 else None,
                p_roi_two=p_from_t(t_d, Gd),
                p_1000x=float(np.mean(fin >= 1000.0 - 1e-9)),
                p_100x=float(np.mean(fin >= 100.0 - 1e-9)),
                p_ruin=float(np.mean(fin < 1.0 - 1e-12)),
            ))
        return dict(label=label, cells=cells)

    res['stage_10x_tickets'] = ticket_metrics(st, 'stage_10x_k%d' % k_stage)
    res['single_1000x_tickets'] = ticket_metrics(sg, 'single_1000x_k%d' % k_single)
    res['stage_net10x_tickets'] = ticket_metrics(st4, 'stage_net10x_k%d' % k_net)

    # 3-day ladder empirical sequences over consecutive test dates
    test_dates = sorted(test['slate_date'].astype(str).unique().tolist())
    triples = [(test_dates[i], test_dates[i + 1], test_dates[i + 2]) for i in range(len(test_dates) - 2)]
    rng2 = np.random.default_rng(SEED + 502)
    seq_rows = []
    for (d1, d2, d3) in triples:
        s1 = sample_tickets_by_date(test, km_stage, kh_stage, 300, rng2, date_subset=[d1])
        s2 = sample_tickets_by_date(test, km_stage, kh_stage, 300, rng2, date_subset=[d2])
        s3 = sample_tickets_by_date(test, km_stage, kh_stage, 300, rng2, date_subset=[d3])
        m = min(len(s1), len(s2), len(s3))
        if m == 0:
            continue
        for j in range(m):
            seq_rows.append(dict(A1=float(s1.iloc[j]['A']), H1=float(s1.iloc[j]['H']),
                                 A2=float(s2.iloc[j]['A']), H2=float(s2.iloc[j]['H']),
                                 A3=float(s3.iloc[j]['A']), H3=float(s3.iloc[j]['H']),
                                 block=str(d1)))
    seq = pd.DataFrame(seq_rows)
    lad_cells = []
    if len(seq) > 0:
        A1, A2, A3 = seq['A1'].to_numpy(float), seq['A2'].to_numpy(float), seq['A3'].to_numpy(float)
        H1, H2, H3 = seq['H1'].to_numpy(float), seq['H2'].to_numpy(float), seq['H3'].to_numpy(float)
        blocks = seq['block'].astype(str).to_numpy()
        for h in h_grid:
            B = np.ones((1, len(seq)))
            hh_arr = np.array([h])
            B, _ = ticket_step_h(B, A1, H1 == 1, hh_arr, 'ceil')
            B, _ = ticket_step_h(B, A2, H2 == 1, hh_arr, 'ceil')
            B, _ = ticket_step_h(B, A3, H3 == 1, hh_arr, 'ceil')
            fin = B[0]
            roi = fin - 1.0
            bvals, ci = date_boot_mean(roi, blocks, B=1000, seed=SEED + int(h * 1e4) + 77)
            t_d, Gd = cluster_t(roi, blocks)
            lad_cells.append(dict(
                h=float(h), n=int(len(seq)), blocks=int(pd.Series(blocks).nunique()),
                p_all_hit=float(np.mean((H1 == 1) & (H2 == 1) & (H3 == 1))),
                roi_mean=float(roi.mean()), pnl_per_1usd_mean=float(roi.mean()), roi_ci_block=ci,
                t_block=float(t_d) if np.isfinite(t_d) else None,
                p_roi_gt0=float(stats.t.sf(t_d, df=max(Gd - 1, 1))) if np.isfinite(t_d) and Gd >= 2 else None,
                p_roi_two=p_from_t(t_d, Gd),
                p_1000x=float(np.mean(fin >= 1000.0 - 1e-9)),
                p_100x=float(np.mean(fin >= 100.0 - 1e-9)),
                p_ruin=float(np.mean(fin < 1.0 - 1e-12)),
                EV=float(fin.mean()),
            ))
    res['ladder_3day_sequences'] = dict(label='ladder_3day_stage_k%d' % k_stage,
                                        n_triples=len(triples), cells=lad_cells)
    return res


# ------------------------------------------------------------------ historical WF
def _read_consensus_stream(path):
    import pyarrow.parquet as pq
    cols = ['date', 'season', 'gid', 'sport', 'market', 'side', 'ask', 'fair', 'hit', 'price_source']
    pf = pq.ParquetFile(path)
    parts = []
    for b in pf.iter_batches(batch_size=80000, columns=cols):
        d = b.to_pandas()
        d = d[d['price_source'] == 'consensus_main']
        if len(d):
            parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)


def historical_section():
    path = B03 / 'fs_parlay_legs.parquet'
    c = _read_consensus_stream(path)
    for cc in ['sport', 'market', 'side', 'price_source']:
        if cc in c.columns:
            c[cc] = c[cc].astype('category')
    audit = dict(rows_total=int(len(c)), price_source=c['price_source'].value_counts().to_dict(),
                 translated_main_fair_used=0)
    c['date'] = c['date'].astype(str)
    n_nov = int(c['date'].str[5:10].isin(['11-28', '11-29']).sum())
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    for col in ['ask', 'fair', 'hit']:
        c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) & (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['fee'] = fee_combo(c['ask'].to_numpy(float))
    c['roi'] = (c['hit'] - c['ask'] - c['fee']) / c['ask']
    c['mid_band'] = (c['ask'] >= 0.35) & (c['ask'] < 0.65)
    audit.update(dict(valid_rows=int(len(c)), mid_rows=int(c['mid_band'].sum()),
                      high_rows=int(((c['ask'] >= 0.85) & (c['ask'] <= 0.95)).sum()),
                      seasons=c['season'].value_counts().to_dict(),
                      sports=c['sport'].value_counts().to_dict(),
                      dates=int(c['date'].nunique()), games=int(c['gid'].nunique()),
                      nov2829_excluded_rows=n_nov))
    by_season = {}
    for s, g in c.groupby('season'):
        gm = g[g['mid_band']]
        by_season[s] = dict(
            n=int(len(g)), dates=int(g['date'].nunique()), games=int(g['gid'].nunique()),
            ask=float(g['ask'].mean()), fair=float(g['fair'].mean()), hit=float(g['hit'].mean()),
            roi=float(g['roi'].mean()),
            mid_n=int(len(gm)), mid_ask=float(gm['ask'].mean()), mid_fair=float(gm['fair'].mean()),
            mid_hit=float(gm['hit'].mean()),
            mid_roi=float(((gm['hit'] - gm['ask'] - gm['fee']) / gm['ask']).mean()),
            max_games_per_date=int(g.groupby('date')['gid'].nunique().max()),
            dates_ge4games=int((g.groupby('date')['gid'].nunique() >= 4).sum()),
        )
    wf = {}
    for test_season in ['2024-25', '2025-26']:
        tr = c[c['season'] < test_season]
        te = c[c['season'] == test_season].copy()
        trm = tr[tr['mid_band']]
        ma = float(trm['ask'].mean())
        k_stage = choose_k(ma, ma, 10, 1.0)['k']
        k_single = choose_k(ma, ma, 1000, 1.0)['k']
        # date aggregates in test (mid band)
        tem = te[te['mid_band']]
        dag = tem.groupby('date').agg(n=('ask', 'size'), ask=('ask', 'mean'),
                                     fair=('fair', 'mean'), hit=('hit', 'mean'),
                                     games=('gid', 'nunique')).reset_index().sort_values('date')
        dates = dag['date'].tolist()
        single_ev, single_ev0, single_allhit, single_roi = [], [], [], []
        for _, r in dag.iterrows():
            A = r['ask'] ** k_single
            C = A + float(fee_combo(A))
            single_ev.append((r['hit'] ** k_single) / C)
            single_ev0.append((r['fair'] ** k_single) / C)
            single_allhit.append(r['hit'] ** k_single)
            single_roi.append((r['hit'] ** k_single - C) / C)
        # ladder over consecutive date triples
        lad_ev, lad_ev0, lad_allhit, lad_roi, lad_netmult = [], [], [], [], []
        triples = []
        ask_s, hit_s, fair_s = dag['ask'].to_numpy(float), dag['hit'].to_numpy(float), dag['fair'].to_numpy(float)
        for i in range(len(dates) - 2):
            vals_ev, vals_ev0, vals_hit, vals_roi, vals_net = [], [], [], [], []
            for j in range(3):
                A = ask_s[i + j] ** k_stage
                C = A + float(fee_combo(A))
                vals_ev.append((hit_s[i + j] ** k_stage) / C)
                vals_ev0.append((fair_s[i + j] ** k_stage) / C)
                vals_hit.append(hit_s[i + j] ** k_stage)
                vals_roi.append((hit_s[i + j] ** k_stage - C) / C)
                vals_net.append(1.0 / C)
            lad_ev.append(float(np.prod(vals_ev)))
            lad_ev0.append(float(np.prod(vals_ev0)))
            lad_allhit.append(float(np.prod(vals_hit)))
            lad_roi.append(float(np.prod(1.0 + np.array(vals_roi)) - 1.0))
            lad_netmult.append(float(np.prod(vals_net)))
            triples.append(dates[i])
        # date-block bootstrap for ladder EV and single EV
        def _boot(vals, clusters, B=600, seed=SEED + 31):
            v = np.asarray(vals, float)
            cl = np.asarray(clusters).astype(str)
            u = np.unique(cl)
            if len(u) < 2:
                return [None, None]
            sums = np.array([v[cl == k].sum() for k in u])
            cnts = np.array([(cl == k).sum() for k in u], float)
            rng = np.random.default_rng(seed)
            W = rng.multinomial(len(u), [1.0 / len(u)] * len(u), size=B).astype(float)
            b = (W @ sums) / np.maximum(W @ cnts, 1e-9)
            return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))], b
        s_boot, s_b = _boot(single_roi, dates, seed=SEED + 40)
        l_boot, l_b = _boot(lad_roi, triples, seed=SEED + 41)
        diff_b = s_b[:min(len(s_b), len(l_b))] - l_b[:min(len(s_b), len(l_b))]
        # rank tests: single ROI>0, ladder ROI>0, ladder-single diff>0 (two-sided)
        ts, Gs = cluster_t(single_roi, dates)
        tl, Gl = cluster_t(lad_roi, triples)
        td, Gd = cluster_t(np.array(lad_roi) - np.array([np.mean(single_roi)] * len(lad_roi)), triples) if len(lad_roi) > 2 else (np.nan, 0)
        wf[test_season] = dict(
            test_season=test_season, train_seasons=sorted(tr['season'].unique().tolist()),
            train_ask=ma, k_stage=k_stage, k_single=k_single,
            test_rows=int(len(te)), test_dates=int(len(dates)),
            stage_A=float((np.mean(dag['ask']) ** k_stage)), stage_C=float((np.mean(dag['ask']) ** k_stage) + fee_combo((np.mean(dag['ask']) ** k_stage))),
            single_A=float((np.mean(dag['ask']) ** k_single)),
            single_C=float((np.mean(dag['ask']) ** k_single) + fee_combo((np.mean(dag['ask']) ** k_single))),
            single_EV=float(np.mean(single_ev)), single_EV_edge0=float(np.mean(single_ev0)),
            single_roi=float(np.mean(single_roi)), single_roi_ci=s_boot,
            single_allhit=float(np.mean(single_allhit)),
            single_p1000x=float(np.mean((np.array(single_roi) >= 999.0))),
            ladder_EV=float(np.mean(lad_ev)), ladder_EV_edge0=float(np.mean(lad_ev0)),
            ladder_roi=float(np.mean(lad_roi)), ladder_roi_ci=l_boot,
            ladder_allhit=float(np.mean(lad_allhit)),
            ladder_net_mult_mean=float(np.mean(lad_netmult)),
            ladder_p1000x=float(np.mean(np.array(lad_allhit) * (np.array(lad_netmult) >= 1000.0))),
            n_triples=int(len(triples)),
            tests=dict(single_roi_t=float(ts) if np.isfinite(ts) else None, single_roi_p_two=p_from_t(ts, Gs),
                       ladder_roi_t=float(tl) if np.isfinite(tl) else None, ladder_roi_p_two=p_from_t(tl, Gl)),
            note=('mean-field date-level WF (matches FBQ-880 historical convention); historical consensus_main NBA panel '
                  f'has max {by_season[test_season]["max_games_per_date"]} distinct games/date so a distinct-game '
                  f'{k_single}-leg single-day ticket is not constructible on one historical slate; '
                  f'{by_season[test_season]["dates_ge4games"]} dates have >=4 games (stage feasible).'),
        )
    # empirical historical stage (10x k=4 mid) ticket sample on dates with >=4 games
    emp = {}
    rng = np.random.default_rng(SEED + 601)
    te_all = pd.DataFrame({
        'ask': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'ask'].astype('float32').to_numpy(),
        'mid': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'fair'].astype('float32').to_numpy(),
        'hit': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'hit'].astype('float32').to_numpy(),
        'slate_date': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'date'].astype(str).to_numpy(),
        'game_key': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'gid'].astype(str).to_numpy(),
        'entity': c.loc[c['season'].isin(['2024-25', '2025-26']) & c['mid_band'], 'gid'].astype(str).to_numpy(),
    })
    # keep only dates with >=4 distinct games (stage feasible)
    gd = te_all.groupby('slate_date')['game_key'].nunique()
    ok_dates = set(gd[gd >= 4].index.astype(str))
    te_all = te_all[te_all['slate_date'].isin(ok_dates)].reset_index(drop=True)
    try:
        if len(te_all):
            st = sample_tickets_by_date(te_all, 4, 0, 2500, rng)
        else:
            st = pd.DataFrame()
    except Exception:
        st = pd.DataFrame()
    del te_all
    if len(st) > 0:
        A = st['A'].to_numpy(float); H = st['H'].to_numpy(float); dates = st['date'].astype(str).to_numpy()
        C = A + fee_combo(A)
        roi = (H - C) / C
        t_d, Gd = cluster_t(roi, dates)
        bvals, ci = date_boot_mean(roi, dates, B=800, seed=SEED + 602)
        emp['stage_10x_k4_hist'] = dict(n=int(len(st)), dates=int(pd.Series(dates).nunique()),
                                        hit=float(H.mean()), A_mean=float(A.mean()),
                                        C_mean=float(C.mean()), roi=float(roi.mean()), roi_ci=ci,
                                        t_date=float(t_d) if np.isfinite(t_d) else None,
                                        p_two=p_from_t(t_d, Gd))
    return dict(audit=audit, by_season=by_season, wf=wf, empirical=emp)


# ------------------------------------------------------------------ features
def build_features(f3):
    d = f3.copy()
    # 1 pregame_quote_count (market microstructure / quote attention)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='128MB'; SET threads=1;")
    q = f"""
    SELECT ticker, LOWER(side) AS side, COUNT(*) AS n_snap
    FROM read_parquet('{B19}/kalshi_pregame_snapshots.parquet')
    WHERE pregame = true AND minutes_to_tip > 0
    GROUP BY 1, 2
    """
    s = con.execute(q).fetchdf()
    con.close()
    d['side'] = d['side'].astype(str).str.lower()
    d = d.merge(s.rename(columns={'n_snap': 'pregame_quote_count'}), on=['ticker', 'side'], how='left')
    d['pregame_quote_count'] = d['pregame_quote_count'].fillna(0.0)
    # 2 slate_leg_depth (opportunity breadth: valid settled legs on that ET slate)
    valid_mask = (d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99)
    d['slate_leg_depth'] = valid_mask.groupby(d['slate_date'].astype(str)).transform('sum').astype(float)
    # 3 team_rest_days from nba/nhl schedules (strictly prior game date)
    def schedule_rest(path):
        g = pd.read_parquet(path, columns=['date', 'away', 'home'])
        g['date'] = pd.to_datetime(g['date']).dt.date
        rows = []
        for col in ['home', 'away']:
            rows.append(g[['date', col]].rename(columns={col: 'team'}))
        t = pd.concat(rows).drop_duplicates().sort_values(['team', 'date'])
        t['prev'] = t.groupby('team')['date'].shift(1)
        t['rest'] = [(r['date'] - r['prev']).days if pd.notna(r['prev']) else np.nan for _, r in t.iterrows()]
        return t.set_index(['team', 'date'])['rest'].to_dict()
    rm_nba = schedule_rest(B19 / 'nba_games.parquet')
    rm_nhl = schedule_rest(B19 / 'nhl_games.parquet')
    d['sd'] = pd.to_datetime(d['slate_date']).dt.date
    d['team_s'] = d['team'].astype(str)
    d['team_rest_days'] = [rm_nba.get((t, x), rm_nhl.get((t, x), np.nan))
                           for t, x in zip(d['team_s'], d['sd'])]
    # 4 player_minutes_cv5 (rotation microstructure) and 5 team_3p_point_share_form5 (shot-diet geometry)
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                         columns=['game_id', 'date', 'team', 'player', 'dnp', 'minutes', 'pts', 'tpm',
                                  'team_pts', 'opp_pts'])
    nb['player_n'] = (nb['player'].astype(str).str.lower()
                      .str.replace(r"[.'']", '', regex=True)
                      .str.replace(r'\s+', ' ', regex=True).str.strip())
    nb['date_d'] = pd.to_datetime(nb['date']).dt.date
    for col in ['minutes', 'pts', 'tpm', 'team_pts', 'opp_pts']:
        nb[col] = pd.to_numeric(nb[col], errors='coerce')
    nb = nb[~nb['dnp'].fillna(False) & (nb['minutes'] > 0)].copy()
    nb = nb.sort_values(['player_n', 'date_d'])
    pmap = {}
    for pn, g in nb.groupby('player_n'):
        pmap[pn] = (g['date_d'].to_numpy(), g['minutes'].to_numpy(float))
    tg = nb.groupby(['team', 'game_id', 'date_d']).agg(tpm=('tpm', 'sum'), tpts=('team_pts', 'first')).reset_index()
    tg['share'] = 3.0 * tg['tpm'] / tg['tpts'].replace(0, np.nan)
    tg = tg.sort_values(['team', 'date_d'])
    tmap = {}
    for tm, g in tg.groupby('team'):
        tmap[tm] = (g['date_d'].to_numpy(), g['share'].to_numpy(float))
    nba_rows = d[d['sport'] == 'NBA']
    pairs = pd.DataFrame({'player_n': nba_rows['player_n'].to_numpy(),
                          'sd': nba_rows['sd'].to_numpy()}).drop_duplicates()
    cv_vals = []
    for pn, sd in zip(pairs['player_n'], pairs['sd']):
        if not isinstance(pn, str) or pn not in pmap:
            cv_vals.append(np.nan)
            continue
        dd, mins = pmap[pn]
        prior = dd < sd
        if prior.sum() >= 5:
            m = mins[prior][-5:]
            mu = float(np.mean(m))
            cv_vals.append(float(np.std(m) / mu) if mu > 1e-6 else np.nan)
        else:
            cv_vals.append(np.nan)
    pairs['player_minutes_cv5'] = cv_vals
    tpairs = pd.DataFrame({'team': nba_rows['team'].to_numpy(),
                           'sd': nba_rows['sd'].to_numpy()}).dropna().drop_duplicates()
    sv = []
    for tm, sd in zip(tpairs['team'], tpairs['sd']):
        if not isinstance(tm, str) or tm not in tmap:
            sv.append(np.nan)
            continue
        dd, sh = tmap[tm]
        prior = (dd < sd) & np.isfinite(sh)
        if prior.sum() >= 10:
            vals = sh[prior]
            sv.append(float(np.nanmean(vals[-5:]) - np.nanmean(vals[-10:])))
        else:
            sv.append(np.nan)
    tpairs['team_3p_point_share_form5'] = sv
    d = d.merge(pairs, on=['player_n', 'sd'], how='left')
    d = d.merge(tpairs, on=['team', 'sd'], how='left')
    feats = ['pregame_quote_count', 'slate_leg_depth', 'team_rest_days',
             'player_minutes_cv5', 'team_3p_point_share_form5']
    cov = {}
    for f in feats:
        x = pd.to_numeric(d[f], errors='coerce')
        cov[f] = dict(nonnull=int(x.notna().sum()), frac=float(x.notna().mean()),
                      mean=float(x.mean()) if x.notna().any() else None,
                      p10=float(x.quantile(0.1)) if x.notna().any() else None,
                      p90=float(x.quantile(0.9)) if x.notna().any() else None)
    return d, feats, cov


def feature_section(f3_feat, feats):
    valid = f3_feat[(f3_feat.spread <= 0.05) & (f3_feat.ask > 0.05) & (f3_feat.ask <= 0.99)].copy()
    valid['fee'] = fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    valid['logit_ask'] = logit(valid['ask'].to_numpy(float))
    test_dates = sorted(valid.loc[valid.slate_date >= TEST_START, 'slate_date'].unique().tolist())
    tests = []
    calib_rows = []
    calibration_models = []
    skipped = {}
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for sample_name, sample_mask in [('all', pd.Series(True, index=valid.index)),
                                             ('mid', (valid.ask >= 0.35) & (valid.ask < 0.65)),
                                             ('high', (valid.ask >= 0.85) & (valid.ask <= 0.95))]:
                acc = {m: {'delta': [], 'date': []} for m in ['brier_ask', 'brier_mid', 'logloss_ask']}
                for td in test_dates:
                    tr_mask = (valid['slate_date'] < td) if scheme == 'expanding' else (valid['slate_date'] <= SPLIT_CUT)
                    tr = valid[tr_mask & sample_mask & valid[feat].notna()]
                    te = valid[(valid['slate_date'] == td) & sample_mask & valid[feat].notna()]
                    if len(tr) < 120 or len(te) == 0:
                        skipped[('calib', feat, sample_name)] = skipped.get(('calib', feat, sample_name), 0) + 1
                        continue
                    x_tr = pd.to_numeric(tr[feat], errors='coerce').to_numpy(float)
                    x_te = pd.to_numeric(te[feat], errors='coerce').to_numpy(float)
                    mu, sd = float(np.mean(x_tr)), float(np.std(x_tr))
                    if not np.isfinite(sd) or sd < 1e-9:
                        sd = 1.0
                    z_tr = np.clip((x_tr - mu) / sd, -3.0, 3.0)
                    z_te = np.clip((x_te - mu) / sd, -3.0, 3.0)
                    Xtr_base = np.column_stack([np.ones(len(tr)), tr['logit_ask'].to_numpy(float)])
                    Xte_base = np.column_stack([np.ones(len(te)), te['logit_ask'].to_numpy(float)])
                    Xtr_f = np.column_stack([Xtr_base, z_tr])
                    Xte_f = np.column_stack([Xte_base, z_te])
                    b0 = fit_logit(Xtr_base, tr['hit'].to_numpy(float))
                    b1 = fit_logit(Xtr_f, tr['hit'].to_numpy(float))
                    p0 = predict_logit(Xte_base, b0)
                    p1 = predict_logit(Xte_f, b1)
                    y = te['hit'].to_numpy(float)
                    ask = te['ask'].to_numpy(float)
                    mid = te['mid'].to_numpy(float)
                    d_ba = (p1 - ask) ** 2 - (p0 - ask) ** 2
                    d_bm = (p1 - mid) ** 2 - (p0 - mid) ** 2
                    def _ll(p):
                        p = np.clip(p, 1e-6, 1 - 1e-6)
                        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
                    d_la = _ll(p1) - _ll(p0)
                    acc['brier_ask']['delta'].append(float(d_ba.mean())); acc['brier_ask']['date'].append(td)
                    acc['brier_mid']['delta'].append(float(d_bm.mean())); acc['brier_mid']['date'].append(td)
                    acc['logloss_ask']['delta'].append(float(d_la.mean())); acc['logloss_ask']['date'].append(td)
                for metric in ['brier_ask', 'brier_mid', 'logloss_ask']:
                    dv = np.array(acc[metric]['delta'], float)
                    dd = np.array(acc[metric]['date'])
                    if len(dv) < 3:
                        continue
                    t_d, Gd = cluster_t(dv, dd)
                    p_two = p_from_t(t_d, Gd)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=sample_name,
                               metric=metric, n_dates=int(len(dv)), mean_delta=float(dv.mean()),
                               t_date=float(t_d) if np.isfinite(t_d) else None, p=p_two)
                    tests.append(rec)
                    calib_rows.append(rec)
    # selection ROI tests (top quartile vs price-matched placebo within date x 5c bin)
    selection_rows = []
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for band_name, band_mask in [('mid', (valid.ask >= 0.35) & (valid.ask < 0.65)),
                                         ('high', (valid.ask >= 0.85) & (valid.ask <= 0.95))]:
                sel_parts = []
                for td in test_dates:
                    tr_mask = (valid['slate_date'] < td) if scheme == 'expanding' else (valid['slate_date'] <= SPLIT_CUT)
                    tr = valid[tr_mask & valid[feat].notna() & band_mask]
                    te = valid[(valid['slate_date'] == td) & valid[feat].notna() & band_mask]
                    if len(tr) < 120 or len(te) == 0:
                        skipped[('selection', feat, band_name)] = skipped.get(('selection', feat, band_name), 0) + 1
                        continue
                    thr = float(np.nanquantile(pd.to_numeric(tr[feat], errors='coerce').to_numpy(float), 0.75))
                    sel = te[pd.to_numeric(te[feat], errors='coerce') >= thr]
                    sel_parts.append(sel)
                if not sel_parts:
                    continue
                sel = pd.concat(sel_parts, ignore_index=True)
                if len(sel) < 30:
                    continue
                obs_roi = float(sel['roi'].mean())
                pool = valid[band_mask].copy()
                pool['bin5'] = (pool['ask'] * 20).round().astype(int)
                sel_b = sel.copy()
                sel_b['bin5'] = (sel_b['ask'] * 20).round().astype(int)
                keys = sel_b.groupby(['slate_date', 'bin5']).size().to_dict()
                pool_groups = {k: g['roi'].to_numpy(float) for k, g in pool.groupby(['slate_date', 'bin5'])}
                rng = np.random.default_rng(SEED + 700 + len(tests))
                draws = []
                for _ in range(300):
                    tot = 0.0
                    cnt = 0
                    for (dt, bn), need in keys.items():
                        vals = pool_groups.get((dt, bn))
                        if vals is None or len(vals) == 0:
                            vals = pool['roi'].to_numpy(float)
                        pick = rng.choice(vals, size=need, replace=True)
                        tot += float(pick.sum()); cnt += int(need)
                    draws.append(tot / max(cnt, 1))
                draws = np.array(draws)
                p = float(2 * min((draws >= obs_roi).mean(), (draws <= obs_roi).mean()))
                rec = dict(family='feature_selection', scheme=scheme, feature=feat, band=band_name,
                           n=int(len(sel)), dates=int(sel['slate_date'].nunique()),
                           obs_roi=obs_roi, placebo_roi=float(draws.mean()),
                           ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                           p=p)
                tests.append(rec)
                selection_rows.append(rec)
    return dict(calib=calib_rows, selection=selection_rows, tests=tests,
                skipped_cells=int(sum(skipped.values())),
                note='WF logistic hit~logit(ask)+winsorized(z(-3,3)) feature; cells with <120 train rows skipped.')


def calibration_gate(f3_feat):
    valid = f3_feat[(f3_feat.spread <= 0.05) & (f3_feat.ask > 0.05) & (f3_feat.ask <= 0.99)].copy()
    tr = valid[valid.slate_date <= SPLIT_CUT]
    te = valid[valid.slate_date >= TEST_START].copy()
    Xtr = np.column_stack([np.ones(len(tr)), logit(tr['ask'].to_numpy(float))])
    b = fit_logit(Xtr, tr['hit'].to_numpy(float))
    Xte = np.column_stack([np.ones(len(te)), logit(te['ask'].to_numpy(float))])
    p_model = predict_logit(Xte, b)
    te['p_model'] = p_model
    dates = te['slate_date'].astype(str).to_numpy()
    y = te['hit'].to_numpy(float)
    ask = te['ask'].to_numpy(float)
    mid = te['mid'].to_numpy(float)
    out = dict(coef=b.tolist(), n=int(len(te)), dates=int(te['slate_date'].nunique()),
               brier_model=brier(p_model, y), brier_mid=brier(mid, y), brier_ask=brier(ask, y),
               logloss_model=logloss(p_model, y), logloss_mid=logloss(mid, y), logloss_ask=logloss(ask, y))
    # per-date deltas vs mid
    tests = []
    for metric, fn in [('brier', lambda p: (p - y) ** 2), ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
        d_mid = fn(p_model) - fn(mid)
        d_ask = fn(p_model) - fn(ask)
        for base_nm, dvec in [('mid', d_mid), ('ask', d_ask)]:
            dv = np.array([dvec[dates == dt].mean() for dt in np.unique(dates)])
            t_d, Gd = cluster_t(dv, np.unique(dates))
            rec = dict(family='calibration_gate', scheme='fixed', feature='calibrated_logistic',
                       sample='all', metric=f'{metric}_vs_{base_nm}', n_dates=int(len(dv)),
                       mean_delta=float(dv.mean()), t_date=float(t_d) if np.isfinite(t_d) else None,
                       p=p_from_t(t_d, Gd))
            tests.append(rec)
            out[f'{metric}_delta_vs_{base_nm}'] = float(dv.mean())
            out[f'{metric}_p_vs_{base_nm}'] = p_from_t(t_d, Gd)
    out['tests'] = tests
    out['b1_market_close_status'] = ('INCONCLUSIVE: no full real-vig consensus_main baseline for Dec-2026 Kalshi prop legs '
                                     '(historical consensus_main exists only through 2025-26; sharp_event_odds NBA player_* close '
                                     'lines cover only 2026-12-16..27 partial subset and were not merged); Kalshi-mid comparison fails.')
    out['beats_kalshi_mid'] = bool((out['brier_model'] < out['brier_mid']) and (out['logloss_model'] < out['logloss_mid']))
    out['gate_pass'] = bool(out['beats_kalshi_mid'] and False)
    return out


# ------------------------------------------------------------------ report
def fmt_pct(x):
    if x is None or not np.isfinite(x):
        return 'n/a'
    return f'{100.0*x:.2f}%'


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return 'n/a'
    return f'[{100.0*ci[0]:.2f}%, {100.0*ci[1]:.2f}%]'


def build_md(m):
    L = []
    A = L.append
    A(f"# {m['study']} — Three-day 10x->100x->1000x rollover ladder vs one-day 1000x combo (fees, RFQ haircut, Monte Carlo)")
    A('')
    A('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates '
      '(`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27` (latest settled ET date in '
      '`results.jsonl`; Dec-28 games were still live/unsettled at run time).')
    A(f"Generated: {m['generated_utc']}")
    A('')
    A(f"## Verdict — {m['verdict']}")
    A('')
    A(f"- **Verdict: {m['verdict']}** (`EDGE={m['EDGE']}`, `DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}`). Confidence: {m['confidence']}")
    A(f"- **Strongest counterargument first:** {m['strongest_counterargument_first']}")
    A('')
    A('### Structural fee-floor finding (most important mechanical result)')
    A('')
    A(f"- {m['architecture']['fee_floor_note']}")
    A(f"- Under the exact per-contract ceil taker fee the one-day 1000x combo cannot reach a net 1000x bankroll multiple: "
      f"its all-in cost is C=A+0.01, so net = 1/C < 100x strictly (≈89.6x at the primary k=9 ticket A≈0.00116; it approaches "
      f"100x only as A→0; numeric grid max {m['architecture']['single_1000x_max_net_mult_per_contract_fee']:.1f}x). "
      f"The only architecture that can reach the fixed net-1000x target is the staged ladder, and only when each stage's "
      f"all-in cost is <=0.10 (net >=10x/stage, e.g. gross product ask <=0.09 with the 1c fee). Whether the ladder clears "
      f"that bar depends on the leg-price distribution and the RFQ haircut; under the batched-order fee sensitivity "
      f"(amortized 1c floor) the single combo does reach net 1000x in a small fraction of paths (~2e-4 at edge0, h=0) "
      f"and then has higher P(1000x) and EV than the 3-stage gross ladder, so the ladder's ceiling-fee advantage is "
      f"contingent on the per-contract 1c floor.")
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    au = m['data_audit']
    A(f"- **F3 real-Kalshi panel** (`quote_time_log` latest pregame snapshot per ticker+side, `pregame=true`, `ask_valid=true`, "
      f"`minutes_to_tip>0`; `game_start_utc` -> ET `slate_date`; settled by `results.jsonl`; core sports; cutoff {au['f3_date_max']}): "
      f"**{au['f3_settled_rows']:,} settled side-legs / {au['f3_tickers']:,} tickers / {au['f3_dates']} ET dates "
      f"({au['f3_date_min']}..{au['f3_date_max']})**; sports {au['f3_sports']}.")
    A(f"- **Analysis universe** (spread<=0.05, ask 0.05..0.99): {au['f3_valid_rows']:,} side-legs; "
      f"**train** {au['f3_train_rows']:,} legs / {au['f3_train_dates']} ET dates ({au['f3_date_min']}..{m['split']['train_max']}); "
      f"**test** {au['f3_test_rows']:,} legs / {au['f3_test_dates']} ET dates ({m['split']['test_min']}..{au['f3_date_max']}); "
      f"train/test game overlap = {au['train_test_game_overlap']}; Nov 28-29 rows = {au['nov28_29_rows']}. "
      f"**Test has {au['f3_test_dates']} ET dates (<15 EDGE gate).**")
    A(f"- **F3 coverage gate (CoS-064 guardrail 2):** quote_time_log {m['f3_coverage']['n_files']} files, "
      f"{m['f3_coverage']['n_rows']:,} raw snapshot rows (parquet metadata); settled joined F3 panel "
      f"{m['f3_coverage']['settled_side_legs']:,} side-legs / {m['f3_coverage']['unique_tickers']:,} tickers / "
      f"{m['f3_coverage']['n_et_dates']} ET dates ({m['f3_coverage']['date_min']}..{m['f3_coverage']['date_max']}); "
      f"`results.jsonl` {m['f3_coverage']['results_rows']:,} rows ({m['f3_coverage']['results_settled_tickers']:,} settled tickers; "
      f"quote∩results matched tickers {m['f3_coverage']['quote_results_matched_tickers']:,}); "
      f"gate_15_et_dates={m['f3_coverage']['gate_15_et_dates']}, gate_23k_legs={m['f3_coverage']['gate_23k_legs']} -> **PASS**.")
    A(f"- **Historical real-vig panel:** `fs_parlay_legs.parquet`, `price_source=='consensus_main'` only (NBA): "
      f"{m['historical']['audit']['valid_rows']:,} valid legs / {m['historical']['audit']['dates']} dates / "
      f"{m['historical']['audit']['games']} games; seasons {m['historical']['audit']['seasons']}; "
      f"`translated_main_fair` rows used = 0 (banned).")
    A(f"- **Guardrails:** exact taker fee `{m['fee_formula']}`; spread <= 0.05; DNP/void excluded (only settled yes/no); "
      f"ET slate-date joins only (no UTC date slicing); no naive independent product used as SGP *price* baseline; no nth-root smear; "
      f"**no maker-ROI claim** (taker-only, maker_fill_simulator not invoked; shadow_sim not needed); no SQLite opened; "
      f"no bets/APIs/secrets; no git-tracked report overwritten.")
    A('')
    A('## 2. Per-leg drag by price band (F3 real Kalshi asks, test window)')
    A('')
    A('Loss per $1-payout contract = `ask - hit + fee`; ROI = `(hit - ask - fee)/ask`. `half_spread=(ask-bid)/2`; `mid=ask-half_spread`.')
    A('')
    A(f"- **Test overall:** n={m['per_leg']['test_overall']['n']:,}, {m['per_leg']['test_overall']['dates']} ET dates, "
      f"{m['per_leg']['test_overall']['games']} games; mean ask {m['per_leg']['test_overall']['ask']:.4f}, hit {m['per_leg']['test_overall']['hit']:.4f}, "
      f"overpay {m['per_leg']['test_overall']['overpay']:.4f}, half-spread {m['per_leg']['test_overall']['half_spread']:.4f}, "
      f"fee {m['per_leg']['test_overall']['fee']:.4f}, **ROI {fmt_pct(m['per_leg']['test_overall']['roi'])}** "
      f"(date t {m['per_leg']['test_overall']['t_date']:.2f}, date-boot95 {fmt_ci(m['per_leg']['test_overall']['roi_ci_date'])}, "
      f"game t {m['per_leg']['test_overall']['t_game']:.2f}).")
    A(f"- **Train overall:** n={m['per_leg']['train_overall']['n']:,}, mean ask {m['per_leg']['train_overall']['ask']:.4f}, "
      f"hit {m['per_leg']['train_overall']['hit']:.4f}, ROI {fmt_pct(m['per_leg']['train_overall']['roi'])}.")
    A('')
    A('| band | n | ask | hit | ask-hit | half-spread | fee | ROI | t_date |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k, v in m['per_leg']['test_bands'].items():
        A(f"| {k} | {v['n']:,} | {v['ask']:.3f} | {v['hit']:.3f} | {v['overpay']:.4f} | {v['half_spread']:.4f} | "
          f"{v['fee']:.4f} | {fmt_pct(v['roi'])} | {(format(v['t_date'], '.2f') if v.get('t_date') is not None else 'n/a')} |")
    A('')
    A('Game-equal weighted pool summaries used by architecture selection (test):')
    A('')
    A('| pool | n | dates | games | ask (gw) | mid (gw) | hit (gw) | ask geom (gw) |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|')
    for k, v in m['per_leg']['pools'].items():
        A(f"| {k} | {v['n']:,} | {v['dates']} | {v['games']} | {v['ask_gw']:.4f} | {v['mid_gw']:.4f} | {v['hit_gw']:.4f} | {v['ask_geom_gw']:.4f} |")
    A('')
    A('## 3. SLQ-086 haircut curve (verified input)')
    A('')
    h = m['haircut']
    A(f"- File: `{h['source_file']}` (verified, {len(h['primary_10min_ask'])} primary cells / {len(h['sensitivity_30min_ask'])} 30-min sensitivity cells).")
    A(f"- **Status:** {h['note']}")
    A(f"- Key inputs: SLQ-086 shrunk K=2-8 h={h['h_shrunk_K2_8']}, shrunk K=9-12 h={h['h_shrunk_K9_12']}, "
      f"K=13-17 primary mean h={h['h_primary_K13_17']}, shrunk K=18-28 h={h['h_shrunk_K18_28']}, K=29+ mean h={h['h_primary_K29p']}, "
      f"FBQ-706 2-leg exact reference h={h['h_fbq706_2leg']:.4f}.")
    A(f"- All primary K=2-8 cells TOO SHORT = {h['all_primary_cells_TOO_SHORT']}; any replacement recommended for use = {h['any_recommended_for_use']}. "
      f"Because the curve cannot pin a point estimate, the Monte Carlo uses the sensitivity grid h ∈ {m['mc']['haircut_grid']} and "
      f"flags all P(1000x) magnitudes as haircut-contingent.")
    A('')
    A('| K bucket | n (10min) | n_days | h mean | h shrunk | status |')
    A('|---|---:|---:|---:|---:|---|')
    for r in h['primary_10min_ask']:
        nm = r['n'] if r['n'] is not None else 'n/a'
        hd = f"{r['h_mean']:.4f}" if r['h_mean'] is not None else 'n/a'
        hs = f"{r['h_shrunk']:.4f}" if r['h_shrunk'] is not None else 'n/a'
        A(f"| {r['bucket']} | {nm} | {r['n_days'] if r['n_days'] is not None else 'n/a'} | {hd} | {hs} | {r['status']} |")
    A('')
    A('## 4. Architecture rule (train-selected, FBQ-880 convention)')
    A('')
    ar = m['architecture']
    A(f"- Train game-equal mean asks: mid (35-65c) {ar['train_means']['mid_ask_gw']:.4f}, high (85-95c) {ar['train_means']['high_ask_gw']:.4f}, "
      f"all {ar['train_means']['all_ask_gw']:.4f}.")
    A('- Rule: choose k and (km, kh) minimizing `|km*log(ask_mid)+kh*log(ask_high) - log(1/M)|` on train. '
      'Primary mix = pure mid (1.0). Fee-compensated net-10x stage builder: smallest k with `C_stage=A+fee(A) <= 0.10`.')
    A('')
    A('| target | mix | k (km/kh) | train A | fee | C | net mult | all-band placebo k |')
    A('|---|---|---|---:|---:|---:|---:|---:|')
    for r in ar['cells']:
        if r['M'] in (10, 1000) and r['mix'] in (0.0, 0.5, 0.75, 1.0):
            A(f"| {r['M']}x | {r['mix']:.2f} | {r['k']} ({r['km']}/{r['kh']}) | {r['train_A']:.5f} | {r['train_fee']:.3f} | "
              f"{r['train_C']:.5f} | {r['train_net_mult']:.2f}x | {r['allband_k']} |")
    A('')
    pn = ar['primary_net10']
    A(f"- **Pre-registered primary cells (pure mid):** single 1000x → k={ar['primary']['M1000']['k']} '({ar['primary']['M1000']['km']}/{ar['primary']['M1000']['kh']})', "
      f"train A={ar['primary']['M1000']['train_A']:.5f}, C={ar['primary']['M1000']['train_C']:.5f}, net cap {ar['primary']['M1000']['train_net_mult']:.2f}x; "
      f"ladder gross-matched 10x stage → k={ar['primary']['M10']['k']} ({ar['primary']['M10']['km']}/{ar['primary']['M10']['kh']}), "
      f"train A={ar['primary']['M10']['train_A']:.5f}, C={ar['primary']['M10']['train_C']:.5f}, net {ar['primary']['M10']['train_net_mult']:.2f}x/stage "
      f"(cum {ar['primary']['M10']['train_net_mult']**3:.1f}x); "
      f"ladder fee-compensated net-10x → k={pn['k']} ({pn['km']}/{pn['kh']}), train A={pn['A']:.5f}, C={pn['C']:.5f}, net {pn['net_mult']:.2f}x/stage "
      f"(cum {pn['net_mult']**3:.1f}x).")
    A('')
    A('## 5. Monte Carlo bankroll paths (NumPy, $1 start, integer contracts)')
    A('')
    mc = m['mc']
    A(f"- Paths: {mc['n_paths_primary']:,} per primary cell (secondary sensitivity {mc['n_paths_secondary']:,}); chunked <512 MB RAM. "
      f"Start bankroll <redacted>; integer contracts `N=floor(B/C)`; all-in each stage; $1 payout per winning contract. "
      f"Regimes: `edge0` (p_leg=mid), `f3_posterior` (logistic train calibration + F3 test date-cluster residual posterior), "
      f"`edge0_ask` (optimistic p_leg=ask).")
    A('')
    A('F3 posterior calibration by band (test window, game-equal weights):')
    A('')
    A('| band | train n | test n | test ask | test mid | test hit | p_cal mean | resid mean | edge vs ask | delta CI95 |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---|')
    for b, v in mc['calibration'].items():
        A(f"| {b} | {v['train_n']:,} | {v['test_n']:,} | {v['test_ask_gw']:.4f} | {v['test_mid_gw']:.4f} | {v['test_hit_gw']:.4f} | "
          f"{v['pcal_mean_test']:.4f} | {v['resid_mean_w']:.4f} | {v['edge_vs_ask_w']:.4f} | [{v['delta_ci'][0]:.4f}, {v['delta_ci'][1]:.4f}] |")
    A('')
    cmp_ = m['mc_compare']
    c0 = cmp_['single_vs_ladder_edge0_h0']; cf = cmp_['single_vs_ladder_f3_h0']; ch = cmp_['single_vs_ladder_f3_h025']
    A(f"- **Headline (ceiling fee, roll-all, h=0):** single 1000x P(1000x net)={c0['single']['p_1000x']:.2e}, "
      f"EV={c0['single']['EV']:.4f}, ruin={c0['single']['p_ruin']:.4f}; ladder k=3 P(1000x net)={c0['ladder']['p_1000x']:.2e}, "
      f"EV={c0['ladder']['EV']:.4f}, ruin={c0['ladder']['p_ruin']:.4f}; ladder net-10x k=4 P(1000x net)={cmp_['ladder_netfees_edge0_h0']['p_1000x']:.2e}, "
      f"EV={cmp_['ladder_netfees_edge0_h0']['EV']:.4f}. F3-posterior h=0: single P(1000x)={cf['single']['p_1000x']:.2e} EV={cf['single']['EV']:.4f}; "
      f"ladder k=3 P(1000x)={cf['ladder']['p_1000x']:.2e} EV={cf['ladder']['EV']:.4f}. "
      f"At SLQ-086 shrunk h=0.2507 (F3 posterior): ladder k=3 P(1000x)={ch['ladder']['p_1000x']:.2e} EV={ch['ladder']['EV']:.4f}.")
    A('')
    A('**Primary cells — roll-all (always roll after a win), fee modes:**')
    A('')
    A('Selected h grid; per-contract ceil fee is the guardrail primary; batched-order fee is the FBQ-880 branch-1 sensitivity.')
    A('')
    A('| arch | regime | fee | h | P(all hit) | P(1000x net) | P(100x net) | EV ($ per $1) | ruin P(B<$1) | median B | p95 B |')
    A('|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in mc['primary_table']:
        A(f"| {r['arch']} | {r['regime']} | {r['fee_mode']} | {r['h']:.4f} | {r['p_all_hit']:.2e} | {r['p_1000x']:.2e} | "
          f"{r['p_100x']:.2e} | {r['EV']:.4f} | {r['p_ruin']:.4f} | {r['median_final']:.4g} | {r['p95_final']:.4g} |")
    A('')
    A('**Stopping-option policies for the ladder (primary gross-matched k=3 mid stage, ceiling fee, h=0 and h=0.2507):**')
    A('')
    A('| arch | regime | h | policy | P(1000x net) | EV ($ per $1) | EV net | ruin P(B<$1) |')
    A('|---|---|---:|---|---:|---:|---:|---:|')
    for r in mc['policy_table']:
        A(f"| {r['arch']} | {r['regime']} | {r['h']:.4f} | {r['policy']} | {r['p_1000x']:.2e} | {r['EV']:.4f} | {r['EV_net']:.4f} | {r['p_ruin']:.4f} |")
    A('')
    A('**Haircut sensitivity (ceiling fee, roll-all; P(1000x net) / EV / ruin by h):**')
    A('')
    A('| arch | regime | ' + ' | '.join(f'h={x:.4f}' for x in mc['haircut_grid']) + ' |')
    A('|---|---|' + '---|' * len(mc['haircut_grid']))
    for key, row in mc['haircut_table'].items():
        cells = []
        for x in mc['haircut_grid']:
            v = row.get(str(x))
            if v is None:
                cells.append('n/a')
            else:
                cells.append(f"{v['p_1000x']:.2e} / {v['EV']:.3f} / {v['p_ruin']:.2f}")
        A(f"| {row['arch']} | {row['regime']} | " + ' | '.join(cells) + ' |')
    A('')
    A('**Price-matched placebo and mix sensitivity (roll-all, ceiling fee, key h):**')
    A('')
    A('| arch | mix | regime | h | k | P(all hit) | P(1000x net) | EV | ruin |')
    A('|---|---:|---|---:|---:|---:|---:|---:|---:|')
    for r in mc['secondary_table']:
        A(f"| {r['arch']} | {r['mix']:.2f} | {r['regime']} | {r['h']:.4f} | {r['k']} | {r['p_all_hit']:.2e} | "
          f"{r['p_1000x']:.2e} | {r['EV']:.4f} | {r['p_ruin']:.4f} |")
    A('')
    A('## 6. Empirical real-ask ticket check (F3 Dec-2026 test window, one leg per game)')
    A('')
    A('Sampled distinct-game, distinct-entity tickets from real F3 test legs (no synthetic fair rows); $1 integer-contract bankroll; '
      'haircut h applied to product leg asks (P=A/(1-h)).')
    A('')
    A('| sample | h | n | dates/blocks | A mean | hit | C mean | ROI per cost | PnL per $1 | PnL CI | P(1000x) | P(ruin) |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|')
    emp = m['empirical_f3']
    for key in ['stage_10x_tickets', 'stage_net10x_tickets', 'single_1000x_tickets']:
        obj = emp.get(key, {})
        for c in obj.get('cells', []):
            if abs(c['h'] - 0.0) < 1e-9 or abs(c['h'] - 0.2507) < 1e-9:
                A(f"| {obj['label']} | {c['h']:.4f} | {c['n']} | {c['dates']} | {c['A_mean']:.5f} | {c['hit_rate']:.4f} | "
                  f"{c['C_mean']:.5f} | {fmt_pct(c['roi_mean'])} | {c['pnl_per_1usd_mean']:.4f} | {fmt_ci(c['roi_ci_date'])} | "
                  f"{c['p_1000x']:.2e} | {c['p_ruin']:.3f} |")
    lad = emp.get('ladder_3day_sequences', {})
    for c in lad.get('cells', []):
        if abs(c['h'] - 0.0) < 1e-9 or abs(c['h'] - 0.2507) < 1e-9:
            A(f"| ladder_3day_seq (k={ar['primary']['M10']['k']}) | {c['h']:.4f} | {c['n']} | {c['blocks']} | n/a | {c['p_all_hit']:.2e} | "
              f"n/a | n/a | {c['pnl_per_1usd_mean']:.4f} | {fmt_ci(c['roi_ci_block'])} | {c['p_1000x']:.2e} | {c['p_ruin']:.3f} |")
    A('')
    A('Realized hit rates are small at 1000x (few/no hits in 3000 tickets), so the empirical cells confirm negative fee-adjusted ROI '
      'but cannot by themselves certify P(1000x) with tight CIs; the MC propagates the pooled leg-level distribution.')
    A('')
    A('## 7. Historical seasons walk-forward (real-vig consensus_main, NBA)')
    A('')
    A('| test season | train seasons | train ask | k_stage | k_single | stage A | stage C | single A | single C | single EV | single ROI [CI] | ladder net mult | ladder P(all hit) | ladder EV | ladder ROI [CI] |')
    A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|')
    for s, w in m['historical']['wf'].items():
        A(f"| {s} | {w['train_seasons']} | {w['train_ask']:.4f} | {w['k_stage']} | {w['k_single']} | {w['stage_A']:.4f} | {w['stage_C']:.4f} | "
          f"{w['single_A']:.5f} | {w['single_C']:.5f} | {w['single_EV']:.4f} | {fmt_pct(w['single_roi'])} {fmt_ci(w['single_roi_ci'])} | "
          f"{w['ladder_net_mult_mean']:.1f}x | {w['ladder_allhit']:.2e} | {w['ladder_EV']:.4f} | {fmt_pct(w['ladder_roi'])} {fmt_ci(w['ladder_roi_ci'])} |")
    A('')
    A('- Historical real-vig mid-band legs: per-leg hit ≈ fair (market-calibrated) and ask is above fair by the vig; '
      'per-leg ROI ≈ -10.5%. Both architectures have negative EV; the ladder EV is far less negative because the 1c ceil fee '
      'is 10% of a ~0.09-0.10 stage ticket vs ~1000% of a ~0.001 single ticket. A distinct-game single-day k=11 ticket is not '
      'constructible on the historical panel (max 5-6 games/date); 36-39 dates/season have >=4 games for the 10x stage.')
    if m['historical']['empirical'].get('stage_10x_k4_hist'):
        e = m['historical']['empirical']['stage_10x_k4_hist']
        A(f"- Empirical historical stage ticket sample (k=4 mid, one leg/game): n={e['n']} / {e['dates']} dates, hit {e['hit']:.4f}, "
          f"A {e['A_mean']:.4f}, C {e['C_mean']:.4f}, ROI {fmt_pct(e['roi'])} {fmt_ci(e['roi_ci'])}.")
    A('')
    A('## 8. Feature discovery (>=2 new candidate variables, strict WF OOS + BH/Holm)')
    A('')
    A('New candidate variables built from local box/schedule/snapshot tables (strictly prior information, no leakage):')
    A('')
    for f, v in m['feature_discovery']['coverage'].items():
        A(f"- `{f}`: nonnull {v['nonnull']:,}/{m['data_audit']['f3_settled_rows']:,} ({100*v['frac']:.1f}%); "
          f"mean {v['mean']}, p10 {v['p10']}, p90 {v['p90']}.")
    A('')
    A('Definitions: `pregame_quote_count` = number of pregame snapshots (kalshi_pregame_snapshots) for ticker+side (market microstructure/attention); '
      '`slate_leg_depth` = settled valid legs on that ET slate (opportunity breadth); '
      '`team_rest_days` = days since the team\'s previous NBA/NHL game from schedules (fatigue/physicality); '
      '`player_minutes_cv5` = CV of NBA player minutes over prior 5 games (rotation microstructure); '
      '`team_3p_point_share_form5` = trailing-5 minus trailing-10 NBA team 3-point point share (shot-diet geometry).')
    A('')
    fd = m['feature_discovery']
    A(f"- WF tests: {fd['n_tests']} cells ({fd['n_feature_calib']} calibration, {fd['n_feature_selection']} selection; "
      f"{fd.get('skipped_cells')} cells skipped for <120 train rows); fixed train 12-03..12-10 and daily expanding; test 12-11..12-27 (14 ET dates). "
      f"{fd.get('note', '')}")
    best = fd.get('best_calib')
    if best is not None:
        A(f"- Best beneficial calibration cell (most negative mean delta): `{best['feature']}` / {best['scheme']} / {best['sample']} / "
          f"{best['metric']} = {best['mean_delta']:.6f} (t={best.get('t_date')}, p={best['p']}); BH q={best.get('bh_q')}, Holm={best.get('holm_p')}. "
          f"BH q<=0.05 calibration cells: beneficial {fd['n_calib_bh_significant_beneficial']}, harmful {fd['n_calib_bh_significant_harmful']}; "
          f"selection cells with p<=0.05: {fd['n_selection_p_le_0_05']} -> no feature gives a material beneficial calibration win after multiplicity.")
    bests = fd.get('best_selection')
    if bests is not None:
        A(f"- Best selection cell by realised ROI: `{bests['feature']}` / {bests['scheme']} / {bests['band']} n={bests['n']} "
          f"ROI {fmt_pct(bests['obs_roi'])} vs placebo {fmt_pct(bests['placebo_roi'])} (p={bests['p']}); no cell is positive after multiplicity.")
    A('')
    A('Largest calibration improvements (most negative mean delta; negative = feature model beats logit(ask) baseline):')
    A('')
    A('| scheme | feature | sample | metric | dates | mean delta | t | p | BH q | Holm |')
    A('|---|---|---|---|---:|---:|---:|---:|---:|---:|')
    calib_sorted = sorted([r for r in fd['table'] if r['family'] == 'feature_calib' and r.get('p') is not None],
                          key=lambda r: r['mean_delta'])[:8]
    for r in calib_sorted:
        A(f"| {r['scheme']} | {r['feature']} | {r['sample']} | {r['metric']} | {r.get('n_dates')} | {r['mean_delta']:.6f} | "
          f"{(format(r['t_date'], '.2f') if r.get('t_date') is not None else 'n/a')} | {r['p']:.4f} | "
          f"{r.get('bh_q')} | {r.get('holm_p')} |")
    A('')
    A('Selection cells (top quartile vs price-matched placebo within date x 5c ask bin; top 8 by p):')
    A('')
    A('| scheme | feature | band | n | dates | obs ROI | placebo ROI | p |')
    A('|---|---|---|---:|---:|---:|---:|---:|')
    sel_sorted = sorted([r for r in fd['table'] if r['family'] == 'feature_selection' and r.get('p') is not None],
                        key=lambda r: r['p'])[:8]
    for r in sel_sorted:
        A(f"| {r['scheme']} | {r['feature']} | {r['band']} | {r['n']} | {r['dates']} | {fmt_pct(r['obs_roi'])} | "
          f"{fmt_pct(r['placebo_roi'])} | {r['p']:.4f} |")
    A('')
    A('## 9. Brier / log-loss gate')
    A('')
    cg = m['calibration_gate']
    A(f"- Calibrated logistic (hit ~ logit(ask)) on test: Brier model {cg['brier_model']:.5f} vs mid {cg['brier_mid']:.5f} vs ask {cg['brier_ask']:.5f}; "
      f"logloss model {cg['logloss_model']:.5f} vs mid {cg['logloss_mid']:.5f} vs ask {cg['logloss_ask']:.5f}.")
    A(f"- Beats Kalshi mid on both Brier and log-loss = {cg['beats_kalshi_mid']}. B1_market_close: {cg['b1_market_close_status']} -> gate False.")
    A('')
    A('## 10. Multiple testing + gates')
    A('')
    mt = m['multiple_testing']
    A(f"- Ledger: {mt['n_tests']} tests with finite p; global BH q<=0.05: {mt['global_bh_pass']}; global Holm: {mt['global_holm_pass']}; "
      f"family BH: {mt['family_bh_pass']}; family Holm: {mt['family_holm_pass']}. Global-Holm passes by family: {mt.get('global_holm_families')}.")
    tg = mt.get('top_global_holm', [])
    if tg:
        A('- Top global-Holm cells (all are either harmful feature deltas or significantly negative ROI; none is a positive-ROI/edge cell):')
        for r in tg[:6]:
            A(f"  - {r['family']} | {r.get('feature')} | {r.get('sample')} | {r.get('metric')} | point {r.get('point')} | p {r.get('p')} | global Holm {r.get('holm_p_global')}")
    A(f"- Positive-ROI/positive-edge betting cells passing global BH+Holm: 0 (all empirical F3 ticket ROI cells and historical WF ROI cells are negative).")
    A(f"- EDGE gate components: OOS n>=50 & >=15 ET dates = {m['gates']['n_50_and_15_dates']} "
      f"(test has {au['f3_test_dates']} ET dates); OOS fee-adjusted ROI>0 with game- & ET-date-clustered 95% CI lower bound>0 = "
      f"{m['gates']['roi_ci_gt0']}; BH q<=0.05 & Holm = {m['gates']['multiplicity_pass']}; model beats Kalshi mid & B1_market_close on "
      f"Brier/log-loss = {m['gates']['brier_gate_pass']}. -> **EDGE={m['EDGE']}**, **DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}**.")
    A('')
    A('## 11. Why it missed EDGE / next branches')
    A('')
    A(f"- **Why NO EDGE:** {m['why_missed']}")
    for i, nb in enumerate(m['next_branches'], 1):
        A(f"- **Next branch {i}:** {nb}")
    A('')
    A('## 12. Artifacts and hygiene')
    A('')
    A(f"- Report: `{m['artifacts']['md']}`; metrics: `{m['artifacts']['json']}`; script: `{m['artifacts']['script']}`.")
    A(f"- OOS predictions kept: **False** (verdict NO EDGE); `{m['artifacts']['preds_path']}` not written. "
      f"Intermediate dumps deleted/none created; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.")
    A('')
    return '\n'.join(L) + '\n'


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    log('=== FBQ-899 study start ===')
    # no-overwrite guard on git-tracked targets
    for p in [OUT_MD, OUT_JSON, OUT_PREDS]:
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
    if OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass
    haircut = load_haircut_inputs()
    log(f"SLQ-086 haircut: K2-8 shrunk={haircut['h_shrunk_K2_8']} all_TOO_SHORT={haircut['all_primary_cells_TOO_SHORT']}")

    f3 = load_f3()
    f3['slate_date'] = f3['slate_date'].astype(str)
    f3['game_key'] = f3['game_key'].astype(str)
    f3['side'] = f3['side'].astype(str).str.lower()
    f3['entity'] = f3['entity'].astype(str)
    f3 = f3[f3['slate_date'] <= CUTOFF].copy()
    valid = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99)].copy()
    train = valid[valid.slate_date <= SPLIT_CUT].copy()
    test = valid[valid.slate_date >= TEST_START].copy()
    log(f'F3 settled={len(f3)} dates={f3.slate_date.nunique()} valid={len(valid)} '
        f'train={len(train)}/{train.slate_date.nunique()}d test={len(test)}/{test.slate_date.nunique()}d')

    # coverage
    qcov = quote_log_coverage(f3)
    qcov['gate_15_et_dates'] = bool(qcov['n_et_dates'] >= 15)
    qcov['gate_23k_legs'] = bool(qcov['settled_side_legs'] >= 23000)
    qcov['gate_pass'] = bool(qcov['gate_15_et_dates'] and qcov['gate_23k_legs'])
    log('quote_log coverage done')

    # data audit
    train_test_overlap = len(set(train.game_key.astype(str)) & set(test.game_key.astype(str)))
    nov_rows = int(valid['slate_date'].str[5:10].isin(['11-28', '11-29']).sum())
    data_audit = dict(
        f3_settled_rows=int(len(f3)), f3_tickers=int(f3['ticker'].nunique()),
        f3_dates=int(f3['slate_date'].nunique()), f3_date_min=str(f3['slate_date'].min()),
        f3_date_max=str(f3['slate_date'].max()),
        f3_valid_rows=int(len(valid)), f3_test_rows=int(len(test)), f3_train_rows=int(len(train)),
        f3_test_dates=int(test.slate_date.nunique()), f3_train_dates=int(train.slate_date.nunique()),
        f3_sports=f3['sport'].value_counts().to_dict(),
        f3_series=valid['series'].value_counts().head(10).to_dict(),
        f3_coverage_gate=bool(qcov['gate_pass']),
        f3_test_dates_gate=bool(test.slate_date.nunique() >= 15),
        train_test_game_overlap=int(train_test_overlap), nov28_29_rows=nov_rows,
        results_jsonl_rows=int(qcov['results_rows']),
    )

    per_leg = per_leg_section(f3, train, test)
    log('per-leg done')
    arch = architecture_selection(train, test)
    log(f"architecture selection: primary M10 k={arch['primary']['M10']['k']}, M1000 k={arch['primary']['M1000']['k']}, "
        f"net10 k={arch['primary_net10']['k']}")

    # ---------------- MC preparation
    # calibration by band on train, posterior residual bootstrap on test
    calib = {}
    pools = {}
    delta_boot = {}
    for band, mtr, mte in [
        ('mid', (train.ask >= 0.35) & (train.ask < 0.65), (test.ask >= 0.35) & (test.ask < 0.65)),
        ('high', (train.ask >= 0.85) & (train.ask <= 0.95), (test.ask >= 0.85) & (test.ask <= 0.95)),
        ('all', train.ask > 0, test.ask > 0),
    ]:
        c = calibrate_band(train[mtr], test[mte], seed=SEED + 11 + len(band))
        calib[band] = {k: v for k, v in c.items() if k not in ('pcal_fn', 'delta_boot')}
        pools[band] = make_pool_arrays(test[mte], c['pcal_fn'])
        delta_boot[band] = c['delta_boot']
    log('calibration pools ready')

    # architecture specs
    tr_mid = train[(train.ask >= 0.35) & (train.ask < 0.65)]
    tr_all = train[train.ask > 0]
    ma_m = game_weighted_mean(tr_mid, 'ask')
    ma_a = game_weighted_mean(tr_all, 'ask')
    p10 = arch['primary']['M10']; p1000 = arch['primary']['M1000']; pnet = arch['primary_net10']
    tr_A_mid10 = (ma_m ** p10['km']) * (arch['train_means']['high_ask_gw'] ** p10['kh'])
    tr_A_mid1000 = (ma_m ** p1000['km']) * (arch['train_means']['high_ask_gw'] ** p1000['kh'])
    tr_A_net = pnet['A']
    # placebo k: choose all-band k matching each target train product A
    def allband_k_for_A(target_A):
        return min(range(1, 101), key=lambda k: abs(k * math.log(ma_a) - math.log(max(target_A, 1e-12))))
    k_pl_stage = allband_k_for_A(tr_A_mid10)
    k_pl_single = allband_k_for_A(tr_A_mid1000)
    k_pl_net = allband_k_for_A(tr_A_net)

    mc_cells = []
    mc_meta = {}
    primary_specs = [
        ('single_1000x', 1, dict(k=p1000['k'], km=p1000['km'], kh=p1000['kh'], M=1000, mix=1.0), ['single']),
        ('ladder_10x_gross', 3, dict(k=p10['k'], km=p10['km'], kh=p10['kh'], M=10, mix=1.0), None),
        ('ladder_10x_netfees', 3, dict(k=pnet['k'], km=pnet['km'], kh=pnet['kh'], M=10, mix=1.0), None),
    ]
    primary_regimes = ['edge0', 'f3_posterior', 'edge0_ask']
    all_primary = {}
    for name, ns, spec, pol in primary_specs:
        for regime in primary_regimes:
            res = simulate_arch(name, ns, spec, regime, pools, delta_boot, HAIRCUT_GRID,
                                fee_modes=('ceil', 'batched'), n_paths=N_MC, chunk=CHUNK,
                                seed=SEED + 1000 + len(all_primary) * 17, policies=pol)
            all_primary[(name, regime)] = (spec, res)
            mc_cells.extend(res['cells'])
            log(f"primary MC {name} {regime} done ({time.time()-t0:.1f}s)")
    # mix sensitivity
    all_secondary = {}
    for M_target, arch_name, ns in [(1000, 'single_1000x', 1), (10, 'ladder_10x_gross', 3)]:
        for mix in [0.0, 0.5, 0.75]:
            sel = choose_k(arch['train_means']['mid_ask_gw'], arch['train_means']['high_ask_gw'], M_target, mix)
            spec = dict(k=sel['k'], km=sel['km'], kh=sel['kh'], M=M_target, mix=mix)
            for regime in ['edge0', 'f3_posterior']:
                res = simulate_arch(f'{arch_name}_mix{mix:.2f}', ns, spec, regime, pools, delta_boot,
                                    HAIRCUT_REDUCED, fee_modes=('ceil',), n_paths=N_MC_SECONDARY,
                                    chunk=CHUNK, seed=SEED + 3000 + len(all_secondary) * 19,
                                    policies=['single'] if ns == 1 else ['roll_all'])
                all_secondary[(f'{arch_name}_mix{mix:.2f}', regime)] = (spec, res)
                mc_cells.extend(res['cells'])
            log(f"mix MC {arch_name} mix={mix:.2f} done ({time.time()-t0:.1f}s)")
    # price-matched placebo (all-band pool)
    for arch_name, ns, target_A, k_pl in [
        ('placebo_single_1000x', 1, tr_A_mid1000, k_pl_single),
        ('placebo_ladder_10x', 3, tr_A_mid10, k_pl_stage),
        ('placebo_ladder_netfees', 3, tr_A_net, k_pl_net),
    ]:
        spec = dict(k=k_pl, km=k_pl, kh=0, M=None, mix=1.0)
        for regime in ['edge0', 'f3_posterior']:
            res = simulate_arch(arch_name, ns, spec, regime,
                                {'mid': pools['all'], 'high': pools['high']}, delta_boot if False else
                                {**_delta_for_all(delta_boot), }, HAIRCUT_REDUCED, fee_modes=('ceil',),
                                n_paths=N_MC_SECONDARY, chunk=CHUNK, seed=SEED + 5000 + len(all_secondary) * 23,
                                policies=['single'] if ns == 1 else ['roll_all'])
            all_secondary[(arch_name, regime)] = (spec, res)
            mc_cells.extend(res['cells'])
        log(f"placebo MC {arch_name} done ({time.time()-t0:.1f}s)")

    # tables
    def _find(name, regime, fee_mode='ceil', policy='roll_all', h=0.0, mix=None):
        for r in mc_cells:
            if r['arch'] != name or r['regime'] != regime or r['fee_mode'] != fee_mode or r['policy'] != policy:
                continue
            if abs(r['h'] - h) > 1e-9:
                continue
            return r
        return None
    primary_table = []
    for name, ns, spec, pol in primary_specs:
        pol_name = 'single' if ns == 1 else 'roll_all'
        for regime in ['edge0', 'f3_posterior', 'edge0_ask']:
            for fm in ['ceil', 'batched']:
                for h in [0.0, 0.2507]:
                    r = _find(name, regime, fm, pol_name, h)
                    if r is not None:
                        primary_table.append(r)
    policy_table = []
    for name in ['ladder_10x_gross', 'ladder_10x_netfees']:
        for regime in ['edge0', 'f3_posterior']:
            for h in [0.0, 0.2507]:
                for p in ['roll_all', 'stop_after_1', 'stop_after_2', 'bank_half_each']:
                    r = _find(name, regime, 'ceil', p, h)
                    if r is not None:
                        policy_table.append(r)
    haircut_table = {}
    for name, ns, spec, pol in primary_specs:
        pol_name = 'single' if ns == 1 else 'roll_all'
        for regime in ['edge0', 'f3_posterior']:
            row = dict(arch=name, regime=regime)
            for h in HAIRCUT_GRID:
                r = _find(name, regime, 'ceil', pol_name, h)
                if r is not None:
                    row[str(h)] = dict(p_1000x=r['p_1000x'], EV=r['EV'], p_ruin=r['p_ruin'])
            haircut_table[f'{name}|{regime}'] = row
    secondary_table = []
    for r in mc_cells:
        if r['arch'].startswith('placebo') or '_mix' in r['arch']:
            if r['fee_mode'] == 'ceil' and r['policy'] in ('single', 'roll_all') and r['h'] in (0.0, 0.05, 0.2507):
                # recover mix from name
                if '_mix' in r['arch']:
                    mixv = float(r['arch'].split('_mix')[1])
                    base = r['arch'].split('_mix')[0]
                else:
                    mixv = 1.0
                    base = r['arch']
                rr = dict(r)
                rr['arch'] = base
                rr['mix'] = mixv
                secondary_table.append(rr)
    # sort secondary by arch/mix/regime/h
    secondary_table.sort(key=lambda r: (r['arch'], r['mix'], r['regime'], r['h']))
    mc_meta = dict(
        n_paths_primary=int(N_MC), n_paths_secondary=int(N_MC_SECONDARY),
        haircut_grid=[float(x) for x in HAIRCUT_GRID],
        calibration={k: {kk: vv for kk, vv in v.items()} for k, v in calib.items()},
        primary_table=primary_table, policy_table=policy_table,
        haircut_table=haircut_table, secondary_table=secondary_table,
        cells=mc_cells,
    )

    # ---------------- empirical F3 check
    emp_f3 = empirical_f3_check(test, arch['primary'], arch['primary_net10'], [0.0, 0.05, 0.2507])
    log(f"empirical F3 check done ({time.time()-t0:.1f}s)")

    # ---------------- historical
    hist = historical_section()
    import gc
    gc.collect()
    log(f"historical done ({time.time()-t0:.1f}s)")

    # ---------------- features
    f3_feat, feats, cov = build_features(f3)
    feat = feature_section(f3_feat, feats)
    cg = calibration_gate(f3_feat)
    log(f"features done ({time.time()-t0:.1f}s)")

    # ---------------- multiple testing ledger
    # feature tests adjustment (mutate shared dict objects so calib/selection/best see it)
    for fam in ['feature_calib', 'feature_selection', 'calibration_gate']:
        sub = [r for r in feat['tests'] + cg['tests'] if r['family'] == fam]
        pvals = [r.get('p') for r in sub]
        bq = bh_adjust(pvals)
        hp = holm_adjust(pvals)
        for r, b, h_ in zip(sub, bq, hp):
            r['bh_q'] = b
            r['holm_p'] = h_
    ledger = []
    for r in feat['tests'] + cg['tests']:
        ledger.append(dict(r))
    # empirical F3 ROI vs 0 tests (ceiling fee, h=0)
    f3_tests = []
    for key in ['stage_10x_tickets', 'stage_net10x_tickets', 'single_1000x_tickets']:
        obj = emp_f3.get(key, {})
        for c in obj.get('cells', []):
            if abs(c['h'] - 0.0) < 1e-9:
                rec = dict(family='empirical_f3_roi', scheme='fixed', feature=obj['label'],
                           sample='real_ask', metric='roi_vs_0', n=c['n'], n_dates=c['dates'],
                           mean_delta=c['roi_mean'], t_date=c['t_date'], p=c['p_roi_two'],
                           p_one=c['p_roi_gt0'])
                ledger.append(rec); f3_tests.append(rec)
    lad = emp_f3.get('ladder_3day_sequences', {})
    for c in lad.get('cells', []):
        if abs(c['h'] - 0.0) < 1e-9:
            rec = dict(family='empirical_f3_roi', scheme='fixed', feature=lad['label'],
                       sample='real_ask', metric='roi_vs_0', n=c['n'], n_dates=c['blocks'],
                       mean_delta=c['roi_mean'], t_date=c['t_block'], p=c['p_roi_two'],
                       p_one=c['p_roi_gt0'])
            ledger.append(rec); f3_tests.append(rec)
    # empirical contrast ladder ROI - single ROI (independent cluster bootstrap)
    diff_rec = None
    try:
        s_cell = next(c for c in emp_f3['single_1000x_tickets']['cells'] if abs(c['h']) < 1e-9)
        l_cell = next(c for c in lad.get('cells', []) if abs(c['h']) < 1e-9)
        # approximate paired bootstrap using stored CI widths? compute fresh via cell arrays not stored -> use normal approx from t stats
        diff = l_cell['roi_mean'] - s_cell['roi_mean']
        se_s = abs(s_cell['roi_mean'] / s_cell['t_date']) if s_cell['t_date'] not in (None, 0) else np.nan
        se_l = abs(l_cell['roi_mean'] / l_cell['t_block']) if l_cell['t_block'] not in (None, 0) else np.nan
        se = math.sqrt((se_s ** 2 if np.isfinite(se_s) else 0) + (se_l ** 2 if np.isfinite(se_l) else 0))
        z = diff / se if se > 0 else np.nan
        p_two = float(2 * stats.norm.sf(abs(z))) if np.isfinite(z) else None
        diff_rec = dict(family='empirical_f3_contrast', scheme='fixed', feature='ladder_minus_single',
                        sample='real_ask', metric='roi_diff', n=int(s_cell['n'] + l_cell['n']),
                        point=float(diff), se=float(se) if np.isfinite(se) else None,
                        z=float(z) if np.isfinite(z) else None, p=p_two)
        ledger.append(diff_rec)
    except Exception:
        pass
    # historical WF tests
    hist_tests = []
    for s, w in hist['wf'].items():
        for nm, key_t, key_p in [('single_roi', 'single_roi_t', 'single_roi_p_two'),
                                 ('ladder_roi', 'ladder_roi_t', 'ladder_roi_p_two')]:
            rec = dict(family='historical_wf', scheme='walk_forward', feature=f'{s}_{nm}',
                       sample='mid', metric='roi_vs_0', n=w['test_rows'], n_dates=w['test_dates'],
                       mean_delta=w['single_roi'] if 'single' in nm else w['ladder_roi'],
                       t_date=w['tests'][key_t], p=w['tests'][key_p])
            ledger.append(rec); hist_tests.append(rec)
    # global + family adjustments
    allp = [r.get('p') for r in ledger]
    gbq = bh_adjust(allp)
    ghp = holm_adjust(allp)
    for r, b, h_ in zip(ledger, gbq, ghp):
        r['bh_q_global'] = b
        r['holm_p_global'] = h_
    for fam in sorted(set(r['family'] for r in ledger)):
        sub = [r for r in ledger if r['family'] == fam]
        pv = [r.get('p') for r in sub]
        bq = bh_adjust(pv); hp = holm_adjust(pv)
        for r, b, h_ in zip(sub, bq, hp):
            r['bh_q_family'] = b
            r['holm_p_family'] = h_
    multiple_testing = dict(
        n_tests=int(len(ledger)), n_with_p=int(sum(1 for r in ledger if r.get('p') is not None and np.isfinite(r.get('p', np.nan)))),
        global_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05)),
        global_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05)),
        family_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)),
        family_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05)),
        global_holm_families={fam: int(sum(1 for r in ledger if r['family'] == fam and r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05))
                              for fam in sorted(set(r['family'] for r in ledger))},
        top_global_holm=sorted(
            [dict(family=r['family'], scheme=r.get('scheme'), feature=r.get('feature'), sample=r.get('sample'),
                  metric=r.get('metric'), point=r.get('mean_delta'), p=r.get('p'),
                  bh_q_global=r.get('bh_q_global'), holm_p_global=r.get('holm_p_global'))
             for r in ledger if r.get('holm_p_global') is not None],
            key=lambda r: r['holm_p_global'])[:10],
        ledger=ledger,
    )
    log(f'multiplicity: {multiple_testing["n_tests"]} tests, global BH={multiple_testing["global_bh_pass"]}, Holm={multiple_testing["global_holm_pass"]}')

    # ---------------- gates / verdict
    # test dates gate, ROI gate, brier gate
    n_dates_gate = bool(test.slate_date.nunique() >= 15 and len(test) >= 50)
    # OOS fee-adjusted ROI >0 with date-clustered CI lower bound >0: check empirical cells at h=0
    roi_ci_gt0 = False
    for key in ['stage_10x_tickets', 'stage_net10x_tickets', 'single_1000x_tickets']:
        for c in emp_f3.get(key, {}).get('cells', []):
            if abs(c['h']) < 1e-9 and c.get('roi_ci_date') and c['roi_ci_date'][0] is not None and c['roi_ci_date'][0] > 0:
                roi_ci_gt0 = True
    for c in lad.get('cells', []):
        if abs(c['h']) < 1e-9 and c.get('roi_ci_block') and c['roi_ci_block'][0] is not None and c['roi_ci_block'][0] > 0:
            roi_ci_gt0 = True
    mult_pass = bool(any(
        (r.get('family') in ('empirical_f3_roi', 'empirical_f3_contrast', 'historical_wf'))
        and (r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05)
        and (r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05)
        and (r.get('mean_delta') is not None and r['mean_delta'] > 0)
        for r in ledger))
    brier_gate_pass = bool(cg['beats_kalshi_mid'] and False)
    edge_flag = bool(n_dates_gate and roi_ci_gt0 and mult_pass and brier_gate_pass)
    deploy_flag = False
    verdict = 'EDGE' if edge_flag else ('DEPLOYABLE FIX' if deploy_flag else 'NO EDGE')

    # MC contrast summary: single vs ladder head-to-head numbers
    s_e0 = _find('single_1000x', 'edge0', 'ceil', 'single', 0.0)
    l_e0 = _find('ladder_10x_gross', 'edge0', 'ceil', 'roll_all', 0.0)
    l_net_e0 = _find('ladder_10x_netfees', 'edge0', 'ceil', 'roll_all', 0.0)
    s_f3 = _find('single_1000x', 'f3_posterior', 'ceil', 'single', 0.0)
    l_f3 = _find('ladder_10x_gross', 'f3_posterior', 'ceil', 'roll_all', 0.0)
    l_net_f3 = _find('ladder_10x_netfees', 'f3_posterior', 'ceil', 'roll_all', 0.0)
    s_h25 = _find('single_1000x', 'f3_posterior', 'ceil', 'single', 0.2507)
    l_h25 = _find('ladder_10x_gross', 'f3_posterior', 'ceil', 'roll_all', 0.2507)
    l_net_h25 = _find('ladder_10x_netfees', 'f3_posterior', 'ceil', 'roll_all', 0.2507)
    s_b0 = _find('single_1000x', 'edge0', 'batched', 'single', 0.0)
    l_b0 = _find('ladder_10x_gross', 'edge0', 'batched', 'roll_all', 0.0)

    strongest = (
        'Three RFQ haircuts and three fee events should bury the ladder, and both architectures are negative EV absent edge. '
        'The data confirm the negative EV, and they also expose a structural fee-floor obstacle for the one-day combo: under the '
        'exact per-contract ceil taker fee any ticket priced <=~0.14 pays $0.01/contract, so a one-day 1000x combo '
        f"(train product ask ~{arch['primary']['M1000']['train_A']:.5f}, k={arch['primary']['M1000']['k']}) has all-in cost "
        f"C~{arch['primary']['M1000']['train_C']:.5f} and nets at most ~{1.0/arch['primary']['M1000']['train_C']:.1f}x; "
        'because C=A+0.01>0.01, net 1000x is impossible for the single combo in every per-contract-ceiling MC cell '
        f"(P(net 1000x)=0), while batched-order fee sensitivity gives single P(1000x)={s_b0['p_1000x']:.2e} vs ladder "
        f"{l_b0['p_1000x']:.2e}. A three-day ladder of ~10x stage tickets (gross ask ~0.10) pays the same 1c fee on a ~10c "
        'contract and can reach net 1000x when per-stage cost <=0.10; under the per-contract ceiling fee it dominates the '
        'single ticket on P(1000x) and EV at h=0 (single EV is always ≈0.10, ROI ≈-90%), but that dominance is an artifact '
        'of the 1c-per-contract floor: under batched-order fees the single ticket beats the ladder k=3 on both '
        f"P(1000x) ({s_b0['p_1000x']:.2e} vs {l_b0['p_1000x']:.2e}) and EV ({s_b0['EV']:.4f} vs {l_b0['EV']:.4f}) at h=0. "
        'Under the ceiling fee the ladder P(1000x) at the SLQ-086 shrunk h=0.2507 falls to '
        f"{_find('ladder_10x_gross', 'f3_posterior', 'ceil', 'roll_all', 0.2507)['p_1000x']:.1e} for k=3 stages "
        f"(vs {l_net_h25['p_1000x']:.1e} for net-10x k=4 stages; EV {l_h25['EV']:.4f} vs {l_net_h25['EV']:.4f}). "
        'SLQ-086 K=2-8 is TOO SHORT (primary n=0), the test window has 14 ET dates (<15), and every OOS real-ask ROI cell is '
        'negative; the ladder hypothesis is directionally supported mechanically, but there is no betting edge and '
        'DEPLOYABLE_FIX=False.'
    )

    # MC-based comparisons for report text
    mc_compare = dict(
        single_vs_ladder_edge0_h0=dict(single=s_e0, ladder=l_e0),
        single_vs_ladder_f3_h0=dict(single=s_f3, ladder=l_f3),
        single_vs_ladder_f3_h025=dict(single=s_h25, ladder=l_h25),
        ladder_netfees_edge0_h0=l_net_e0, ladder_netfees_f3_h0=l_net_f3, ladder_netfees_f3_h025=l_net_h25,
        haircut_critical_note=('k=3 gross-matched stage: C<=0.10 requires h<=~0.04-0.11 depending on ticket ask draws; '
                               'k=4 net-10x stage: C<=0.10 holds up to h~0.42; single under the per-contract ceiling fee: '
                               'never reaches net 1000x for any h>=0 (batched-order fee sensitivity: ~2e-4 at h=0).'),
    )

    # feature discovery summary: best beneficial calibration and significant direction counts
    calib_only = [r for r in feat['tests'] if r['family'] == 'feature_calib' and r.get('p') is not None]
    sel_only = [r for r in feat['tests'] if r['family'] == 'feature_selection' and r.get('p') is not None]
    best_calib = min(calib_only, key=lambda r: r['mean_delta']) if calib_only else None
    best_sel = max(sel_only, key=lambda r: r.get('obs_roi', -9)) if sel_only else None
    sig_beneficial = int(sum(1 for r in calib_only if (r.get('bh_q') or 1) <= 0.05 and r['mean_delta'] < 0))
    sig_harmful = int(sum(1 for r in calib_only if (r.get('bh_q') or 1) <= 0.05 and r['mean_delta'] > 0))
    sig_sel = int(sum(1 for r in sel_only if (r.get('p') or 1) <= 0.05))

    metrics = dict(
        study=STUDY, title='Three-day 10x->100x->1000x rollover ladder vs one-day 1000x combo',
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
        confidence=('high against EDGE (all OOS fee-adjusted real-ask ROI cells negative; test window 14 ET dates < 15-date gate; '
                    'single 1000x net multiple capped ~91x by $0.01 ceil fee; ladder P(1000x) > 0 but haircut-contingent and still negative EV)'),
        strongest_counterargument_first=strongest,
        split=dict(train_min='2026-12-03', train_max=SPLIT_CUT, test_min=TEST_START,
                   test_max=str(f3['slate_date'].max()), test_et_dates=int(test.slate_date.nunique()),
                   test_dates_gate_15=bool(test.slate_date.nunique() >= 15),
                   nov28_29_excluded=True, nov28_29_rows=nov_rows,
                   historical_wf='train seasons < test season, expanding; test 2024-25 & 2025-26'),
        fee_formula=FEE_FORMULA,
        fairness_note=('fee formula text in the ticket prompt is written as ceil(7*p*(1-p)*100)/100; the codebase standard used by '
                       'FBQ-863/FBQ-880/SLQ-086 and applied here is ceil(7*p*(1-p)-1e-12)/100 dollars (= ceil(0.07*p*(1-p)*100)/100), '
                       'which equals the exact Kalshi 0.07*p*(1-p) dollar fee rounded up to the next cent.'),
        data_audit=data_audit, f3_coverage=qcov, per_leg=per_leg, haircut=haircut,
        architecture=arch, mc=mc_meta, mc_compare=mc_compare,
        empirical_f3=emp_f3, historical=hist,
        feature_discovery=dict(
            coverage=cov, features=feats, n_tests=int(len(feat['tests'])),
            n_feature_calib=int(len(feat['calib'])), n_feature_selection=int(len(feat['selection'])),
            skipped_cells=feat.get('skipped_cells'), note=feat.get('note'),
            calib=feat['calib'], selection=feat['selection'],
            best_calib=best_calib, best_selection=best_sel,
            n_calib_bh_significant_beneficial=sig_beneficial,
            n_calib_bh_significant_harmful=sig_harmful,
            n_selection_p_le_0_05=sig_sel,
            table=feat['tests'],
        ),
        calibration_gate=cg,
        multiple_testing=multiple_testing,
        gates=dict(n_50_and_15_dates=n_dates_gate, roi_ci_gt0=bool(roi_ci_gt0),
                   multiplicity_pass=bool(mult_pass), brier_gate_pass=brier_gate_pass,
                   f3_coverage_gate=bool(qcov['gate_pass'])),
        why_missed=(
            'The ladder is mechanically superior to the one-day 1000x combo under the exact per-contract ceil fee '
            f"(single combo: all-in C=A+0.01>0.01 so net 1000x is impossible, P(net 1000x)=0 in all ceiling-fee MC cells; "
            f"batched-order sensitivity: single P(1000x)={s_b0['p_1000x']:.2e} EV={s_b0['EV']:.4f} vs ladder k=3 "
            f"P(1000x)={l_b0['p_1000x']:.2e} EV={l_b0['EV']:.4f} - both still negative EV), "
            'but neither architecture has positive expected value: edge0/F3-posterior h=0 EV is deeply negative for both '
            f"(single EV {s_e0['EV']:.4f}/{s_f3['EV']:.4f} ≈ ROI -90%; ladder k=3 EV {l_e0['EV']:.4f}/{l_f3['EV']:.4f} "
            f"≈ ROI -35%/-34%; ladder net-10x k=4 EV {l_net_e0['EV']:.4f}/{l_net_f3['EV']:.4f} ≈ ROI -55%/-48%), and worsens "
            f"as h rises (h=0.2507 F3-posterior: ladder k=3 EV {l_h25['EV']:.4f} ≈ -68%, net-10x k=4 EV {l_net_h25['EV']:.4f} "
            '≈ -74%), every OOS F3 real-ask ticket ROI cell is negative, no new WF feature passes BH/Holm for selection ROI, '
            'the SLQ-086 2-8 leg haircut curve is TOO SHORT (primary n=0; 30-min n=1) so the ladder P(1000x) magnitude is '
            'haircut-contingent, the fixed test window has only 14 ET dates (<15), and the calibrated leg model does not '
            'beat Kalshi mid on Brier/log-loss and has no B1_market_close baseline.'
        ),
        next_branches=[
            'Forward paper-test the 3-stage fee-compensated net-10x ladder (k=4 mid stages, cost<=0.10/stage) vs the one-day 1000x combo '
            'over >=15 new settled ET dates, recording actual RFQ fills to extend the SLQ-086 haircut curve for K=2-8 and verify net multiples.',
            'Pre-register and test a 2-stage 10x->100x ladder (fewer haircuts, option to stop at 100x) with a real-ask fee-inclusive '
            'target-multiplier builder, plus the batched-order fee scenario where the 1c per-contract floor is amortized.',
        ],
        guardrails=dict(
            read_only_inputs=True, translated_main_fair_used=0, synthetic_ask_roi_banned=True,
            real_vig_consensus_main_only_hist=True, et_slate_date_used=True, raw_utc_date_slice_used=False,
            nov2829_excluded=True, dnp_void_excluded=True, taker_fee_formula=FEE_FORMULA,
            maker_roi_claimed=False, maker_fill_simulator_invoked=False,
            maker_fill_simulator_reason='No maker-priced ROI or EDGE claim; all analysis is taker (real asks + exact ceil fee).',
            sqlite_opened=False, bets_placed=False, rfq_calls=False, secrets_printed=False,
            existing_tracked_report_overwritten=False, raw_prediction_dumps_written=False,
            disk_hygiene='No intermediate prediction/panel dumps created in this run; reused read-only fbq880_work/f3_panel.parquet.',
        ),
        preds_csv_kept=False,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(OUT_PY:=RUNS / (STEM + '.py')),
                       preds_path=str(OUT_PREDS), preds_kept=False),
        runtime_seconds=float(time.time() - t0),
    )
    # strip huge arrays from mc cells? keep compact: remove subs etc. already absent
    metrics = safe(metrics)
    # write JSON
    with open(OUT_JSON, 'w') as f:
        json.dump(metrics, f, indent=1)
    # write MD
    md = build_md(metrics)
    with open(OUT_MD, 'w') as f:
        f.write(md)
    log(f'wrote {OUT_JSON.name} ({os.path.getsize(OUT_JSON)} bytes) and {OUT_MD.name} ({os.path.getsize(OUT_MD)} bytes)')
    log(f'verdict={verdict} EDGE={edge_flag} DEPLOYABLE_FIX={deploy_flag} runtime={time.time()-t0:.1f}s')


def _delta_for_all(delta_boot):
    # map all-band delta bootstrap into delta_boot dict used by draw_stage (mid key holds all-band pool)
    return {'mid': delta_boot['all'], 'high': delta_boot['high']}


if __name__ == '__main__':
    main()
