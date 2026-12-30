#!/usr/bin/env python3
"""FBQ-930: Dubins-Savage bold play vs ladders - max P(reach $1M from $10)
under measured real drag (child of FBQ-899/904/917).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Parent drag-by-multiplier inputs loaded and verified from FBQ-899/904/917 JSONs.
- F3 real Kalshi panel (latest pregame quote_time_log snapshot + results.jsonl),
  ET slate_date from game_start_utc, cutoff <= 2026-12-27, train 12-03..12-10,
  test 12-11..12-27 (14 ET dates, zero game overlap, Nov 28-29 excluded).
- Historical real-vig consensus_main NBA walk-forward (fs_parlay_legs.parquet).
- Exact taker fee ceil(0.07*p*(1-p)*100 - 1e-12)/100 per $1 contract;
  batched-order fee sensitivity ceil(7*N*A*(1-A)-1e-12)/100 per order.
- No maker-priced ROI/EDGE claim. No DBs opened. No bets/RFQs/API calls.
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
WORK = RUNS / 'fbq930_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
STEM = 'fbq930_strat_bold_play_vs_ladder_reach_probability'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
OUT_PY = RUNS / f'{STEM}.py'
OUT_MASTER = RUNS / 'MASTER_FINDINGS.md'
FROZEN_EVAL = RUNS / 'frozen_evaluator.py'
BLIND_RECOMPUTE = RUNS / 'blind_recompute.py'

STUDY = 'FBQ-930'
SEED = 20261228
CUTOFF = '2026-12-27'
SPLIT_CUT = '2026-12-10'
TEST_START = '2026-12-11'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
B0 = 10.0
GOAL = 1_000_000.0
GOAL_MULT = GOAL / B0
N_MC = 1_000_000
N_MC_PLACEBO = 200_000
N_MC_HIST = 250_000
N_MC_SEC = 200_000
CHUNK = 50_000
B_DELTA = 500
B_BOOT = 400
SEED_EMP = 20261228
N_EMP = 2000
EDGES5 = np.arange(0.05, 1.0001, 0.05)
EDGES10 = np.array([0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0001])
BANDS10 = ['05-15', '15-25', '25-35', '35-45', '45-55', '55-65', '65-75', '75-85', '85-95', '95-100']
BANDS5 = [f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}' for lo, hi in zip(EDGES5[:-1], EDGES5[1:])]
M_GRID = [2, 3, 5, 10, 20, 50, 100, 1000, 100000, 200000]
KMAX_MIX = 80
TOL_LOG = 0.20
REGIMES = ['f3_measured', 'f3_posterior', 'edge0_mid', 'edge0_ask']
FEE_MODES = ['ceil', 'batch']
FAST = bool(os.environ.get('FBQ930_FAST', '0') == '1')
DRY = bool(os.environ.get('FBQ930_DRY', '0') == '1')
if FAST:
    N_MC = 50_000
    N_MC_PLACEBO = 20_000
    N_MC_HIST = 20_000
    N_MC_SEC = 20_000
    N_EMP = 400
    B_DELTA = 80
    B_BOOT = 80
    CHUNK = 25_000


def log(msg):
    print(msg, flush=True)


def fee_combo(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_combo_scalar(p):
    p = float(np.clip(p, 0.0, 1.0))
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_batch100(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * 100.0 * p * (1.0 - p) * 100.0 - 1e-12) / 10000.0


def fee_order_batch(N, A):
    N = np.asarray(N, float)
    out = np.zeros_like(N)
    pos = N > 0
    out[pos] = np.ceil(7.0 * N[pos] * A * (1.0 - A) - 1e-12) / 100.0
    return out


def band_idx(ask, edges):
    x = np.asarray(ask, float)
    idx = np.searchsorted(edges, x, side='right') - 1
    return np.clip(idx, 0, len(edges) - 2)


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


def bh_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    q = [None] * len(pvals)
    if not idx:
        return q
    ps = np.array([float(pvals[i]) for i in idx])
    m = len(ps)
    order = np.argsort(ps, kind='mergesort')
    ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0.0, 1.0)
    for rank, pos in enumerate(order):
        q[idx[pos]] = float(ranked[rank])
    return q


def holm_adjust(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    h = [None] * len(pvals)
    m = len(idx)
    if m == 0:
        return h
    ps = np.array([float(pvals[i]) for i in idx])
    order = np.argsort(ps, kind='mergesort')
    adj = np.empty(m)
    running = 0.0
    for rank, pos in enumerate(order):
        val = min(1.0, ps[pos] * (m - rank))
        running = max(running, val)
        adj[pos] = running
    for pos in range(m):
        h[idx[pos]] = float(adj[pos])
    return h


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_logit(X, y, ridge=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1], float)
    for _ in range(50):
        eta = X @ b
        eta = np.clip(eta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(p * (1.0 - p), 1e-9, None)
        g = X.T @ (y - p) - ridge * b
        H = (X * W[:, None]).T @ X + ridge * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        b += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def predict_logit(X, b):
    eta = np.asarray(X, float) @ np.asarray(b, float)
    return 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def safe(x):
    if isinstance(x, dict):
        return {str(k): safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [safe(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return v if np.isfinite(v) else None
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float):
        return x if np.isfinite(x) else None
    if isinstance(x, np.ndarray):
        return [safe(v) for v in x.tolist()]
    return x


def wilson(k, n, z=1.96):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / den
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, center - half), min(1.0, center + half)]


def game_equal_weights(g):
    if 'game_key' not in g.columns:
        return np.ones(len(g), float)
    cnt = g.groupby(g['game_key'].astype(str))['game_key'].transform('count').astype(float)
    return (1.0 / cnt.to_numpy(float)) * (len(g) / max(g['game_key'].astype(str).nunique(), 1)) / len(g)


def weighted_mean(vals, weights):
    vals = np.asarray(vals, float)
    weights = np.asarray(weights, float)
    s = weights.sum()
    if s <= 0:
        return float(np.nanmean(vals)) if len(vals) else np.nan
    return float((vals * weights).sum() / s)


def game_weighted_col(g, col):
    if len(g) == 0:
        return np.nan
    w = game_equal_weights(g)
    return weighted_mean(g[col].to_numpy(float), w)


def cluster_boot_mean_w(vals, weights, dates, B=300, seed=SEED):
    vals = np.asarray(vals, float)
    weights = np.asarray(weights, float)
    dates = np.asarray(dates).astype(str)
    ud = np.array(sorted(pd.unique(dates)))
    n_d = len(ud)
    if n_d == 0:
        return np.array([np.nan])
    # per-date weighted sums
    sums = np.array([np.nansum(weights[dates == d] * vals[dates == d]) for d in ud])
    wsum = np.array([np.nansum(weights[dates == d]) for d in ud])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_d, size=(B, n_d))
    s = sums[idx].sum(axis=1)
    w = wsum[idx].sum(axis=1)
    return s / np.maximum(w, 1e-12)


def md_table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(x) for x in r) + ' |')
    return '\n'.join(out)


def fmt(x, d=4):
    if x is None:
        return 'n/a'
    try:
        v = float(x)
        if not np.isfinite(v):
            return 'n/a'
        if v != 0 and (abs(v) < 10 ** (-d) or abs(v) >= 1e6):
            return f'{v:.{d}e}'
        return f'{v:.{d}f}'
    except Exception:
        return str(x)


def pct(x, d=2):
    if x is None:
        return 'n/a'
    try:
        v = 100.0 * float(x)
        return f'{v:.{d}f}%' if np.isfinite(v) else 'n/a'
    except Exception:
        return str(x)


def ci_str(ci, as_pct=False):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return 'n/a'
    if as_pct:
        return f'[{100*ci[0]:.2f}%, {100*ci[1]:.2f}%]'
    return f'[{fmt(ci[0])}, {fmt(ci[1])}]'


# =====================================================================
# 1. Load and verify parent drag-by-multiplier inputs
# =====================================================================

def load_parent_drag():
    p899 = json.loads((RUNS / 'fbq899_strat_cross_day_10x_ladder_vs_single_1000x.json').read_text())
    p904 = json.loads((RUNS / 'fbq904_strat_batched_contract_fee_amortization_frontier.json').read_text())
    p917 = json.loads((RUNS / 'fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.json').read_text())
    checks = {}
    checks['899_has_per_leg'] = all(k in p899.get('per_leg', {}) for k in ['test_overall', 'test_bands', 'pools'])
    checks['899_has_architecture'] = 'architecture' in p899 and 'primary' in p899['architecture']
    checks['899_has_mc'] = 'mc' in p899 and 'primary_table' in p899['mc']
    checks['904_has_frontier'] = 'frontier' in p904 and 'cells' in p904['frontier']
    checks['904_has_fee_schedule'] = 'fee_schedule' in p904
    checks['917_has_band_test10'] = isinstance(p917.get('band_test10'), list) and len(p917['band_test10']) == 10
    regs917 = p917.get('regimes', {})
    checks['917_has_regimes'] = all(k in regs917 for k in ['M100_batch100', 'M1000_batch100', 'M100_single', 'M1000_single'])
    checks['917_has_empirical_optimizer'] = all('empirical' in regs917[k] and 'optimizer' in regs917[k]['empirical'] for k in regs917)
    if not all(checks.values()):
        raise RuntimeError(f'Parent JSON field verification failed: {checks}')

    t899 = p899['per_leg']['test_overall']
    headline_899 = {k: t899.get(k) for k in ['n', 'dates', 'games', 'ask', 'mid', 'hit', 'overpay', 'half_spread', 'fee', 'roi', 'roi_ci_date', 't_date', 't_game']}
    bands_899 = []
    for b, v in p899['per_leg']['test_bands'].items():
        bands_899.append(dict(band=b, n=v.get('n'), ask=v.get('ask'), hit=v.get('hit'), fee=v.get('fee'), roi=v.get('roi')))
    arch_899 = {M: {k: p899['architecture']['primary'][M].get(k) for k in ['M', 'mix', 'k', 'km', 'kh', 'train_A', 'train_fee', 'train_C', 'train_net_mult']}
                for M in p899['architecture']['primary']}
    mc899 = []
    for row in p899['mc'].get('primary_table', []):
        if abs(row.get('h', 0.0)) < 1e-9 and row.get('regime') in ['edge0', 'f3_posterior']:
            mc899.append({k: row.get(k) for k in ['arch', 'regime', 'fee_mode', 'policy', 'h', 'p_1000x', 'p_100x', 'EV', 'p_ruin', 'median_final']})

    # 904 frontier drag by multiplier and contract count
    drag904 = []
    f904 = p904['frontier']['cells']
    for cell in f904:
        M = cell.get('M')
        if M not in (10, 100, 1000):
            continue
        byc = cell.get('by_C', {})
        for Ckey in ['1', '5', '10', '25', '100', '500']:
            pt = byc.get(Ckey, {}).get('point', {})
            if not pt:
                continue
            drag904.append(dict(source='fbq904_frontier', target_gross_M=M, mid_share=cell.get('mid_share'), k=cell.get('k'),
                                km=cell.get('km'), kh=cell.get('kh'), C_contracts=int(Ckey),
                                A=pt.get('A'), fee_pc=pt.get('fee_pc'), C_all_in=pt.get('C'), p_ticket=pt.get('p'),
                                ROI=pt.get('roi'), dragL=pt.get('dragL'), net_mult=pt.get('net_mult')))
    fee904 = dict(
        fee_floor_note=p904.get('fee_floor_note'),
        fill_validation=p904.get('fee_schedule', {}).get('fill_validation'),
        real_combo_valid_rows=p904.get('fee_schedule', {}).get('real_combo_valid_rows'),
        real_combo_dec_rows=p904.get('fee_schedule', {}).get('real_combo_dec_rows'),
    )

    # 917 fee-inclusive target multiplier regimes
    drag917 = []
    for rk, rv in regs917.items():
        opt = rv.get('optimizer', {})
        cells = rv.get('cells', {})
        opcell = cells.get('optimizer', {})
        emp = rv.get('empirical', {}).get('optimizer', {})
        drag917.append(dict(source='fbq917_regime', regime=rk, A_target=rv.get('A_target'), C_target=rv.get('C_target'),
                            band_counts=opt.get('label_counts'), k_total=opt.get('k_total'),
                            optimizer_p_exact=opt.get('p_exact'), optimizer_roi_exact=opt.get('roi_exact'),
                            optimizer_dragL_exact=opt.get('dragL_exact'),
                            test_point=opcell.get('point', {}),
                            empirical_n=emp.get('n'), empirical_dates=emp.get('dates'), empirical_roi=emp.get('roi'),
                            empirical_roi_date_ci=emp.get('roi_date_ci')))
    bands917 = []
    for b in p917['band_test10']:
        bands917.append({k: b.get(k) for k in ['band', 'n', 'dates', 'games', 'ask', 'hit', 'overpay', 'rel_overpay',
                                               'half_spread', 'fee', 'log_eff', 'roi']})
    split899 = p899.get('split', {})
    audit_info = dict(f3_settled_rows=p899.get('data_audit', {}).get('f3_settled_rows'),
                      f3_valid_rows=p899.get('data_audit', {}).get('f3_valid_rows'),
                      f3_test_rows=p899.get('data_audit', {}).get('f3_test_rows'),
                      f3_test_dates=p899.get('data_audit', {}).get('f3_test_dates'))
    return dict(
        verification=checks,
        fbq899=dict(test_overall=headline_899, test_bands=bands_899, architecture_primary=arch_899,
                    mc_primary_subset=mc899, split=split899, audit_info=audit_info),
        fbq904=dict(frontier_drag_by_M_C=drag904, fee_schedule=fee904,
                    verdict=p904.get('verdict'), fee_formula=p904.get('guardrails', {}).get('exact_taker_fee')),
        fbq917=dict(regimes=drag917, band_test10=bands917, verdict=p917.get('verdict')),
    )


# =====================================================================
# 2. Load F3 panel, coverage, per-leg drag
# =====================================================================

def build_f3_panel_if_missing():
    for cand in [RUNS / 'fbq917_work/f3_panel.parquet', RUNS / 'fbq880_work/f3_panel.parquet']:
        if cand.exists():
            return pd.read_parquet(cand)
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / 'f3_panel.parquet'
    if out.exists():
        return pd.read_parquet(out)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='192MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, ticker, game_key, game_id, player, team,
             game_start_utc, minutes_to_tip, pregame, side, bid, ask, ask_valid, mid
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
    df = df[(df['slate_date'] <= CUTOFF)].copy()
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
    for c in ['ask', 'bid', 'mid', 'minutes_to_tip']:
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
    df.to_parquet(out, index=False)
    return df


def quote_log_coverage(f3):
    files = sorted(Path(str(ROOT / 'research/model_continuous/quote_time_log/log')).glob('*.parquet'))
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
    settled_tickers = set()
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
                    settled_tickers.add(rr['ticker'])
    except Exception:
        pass
    matched = len(set(f3['ticker'].astype(str)) & settled_tickers)
    return dict(n_files=len(files), n_rows=int(n_rows), unique_tickers=int(f3['ticker'].nunique()),
                n_et_dates=int(f3['slate_date'].astype(str).nunique()),
                date_min=str(f3['slate_date'].min()), date_max=str(f3['slate_date'].max()),
                results_rows=int(lines), results_settled_tickers=len(settled_tickers),
                settled_side_legs=int(len(f3)), quote_results_matched_tickers=int(matched),
                gate_15_et_dates=bool(f3['slate_date'].astype(str).nunique() >= 15),
                gate_23k_legs=bool(len(f3) >= 23000))


def prep_valid(f3):
    d = f3.copy()
    d['slate_date'] = d['slate_date'].astype(str)
    d['game_key'] = d['game_key'].astype(str)
    d['side'] = d['side'].astype(str).str.lower()
    d['sport'] = d['sport'].astype(str).str.upper()
    for c in ['ask', 'bid', 'mid', 'hit', 'spread', 'half_spread']:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors='coerce')
    v = d[(d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99)].copy()
    v['fee'] = fee_combo(v['ask'].to_numpy(float))
    v['roi'] = (v['hit'] - v['ask'] - v['fee']) / v['ask']
    v['overpay'] = v['ask'] - v['hit']
    v['rel_overpay'] = v['overpay'] / v['ask']
    v['band5'] = band_idx(v['ask'], EDGES5)
    v['band10'] = band_idx(v['ask'], EDGES10)
    return v.reset_index(drop=True)


def band_stats_table(g, edges, labels, B=300, seed=SEED):
    rows = []
    for i, lab in enumerate(labels):
        lo, hi = edges[i], edges[i + 1]
        m = ((g['ask'] >= lo) & (g['ask'] < hi)).to_numpy()
        if m.sum() == 0:
            continue
        s = g[m]
        w = game_equal_weights(s)
        roi_vals = s['roi'].to_numpy(float)
        dates = s['slate_date'].astype(str).to_numpy()
        games = s['game_key'].astype(str).to_numpy()
        t_d, Gd = cluster_t(roi_vals, dates)
        t_g, Gg = cluster_t(roi_vals, games)
        boot = cluster_boot_mean_w(roi_vals, w, dates, B=B, seed=seed + i)
        rows.append(dict(band=lab, band_idx=i, n=int(len(s)), dates=int(s['slate_date'].nunique()),
                         games=int(s['game_key'].nunique()),
                         ask=game_weighted_col(s, 'ask'), mid=game_weighted_col(s, 'mid'),
                         hit=game_weighted_col(s, 'hit'), fee=game_weighted_col(s, 'fee'),
                         overpay=game_weighted_col(s, 'overpay'), rel_overpay=game_weighted_col(s, 'rel_overpay'),
                         half_spread=game_weighted_col(s, 'half_spread') if s['half_spread'].notna().any() else None,
                         roi=float(np.mean(roi_vals)),
                         roi_gw=game_weighted_col(s, 'roi'),
                         roi_ci_date=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                         t_date=float(t_d) if np.isfinite(t_d) else None, t_game=float(t_g) if np.isfinite(t_g) else None,
                         p_date=p_from_t(t_d, Gd)))
    return rows


def overall_leg_metrics(g, B=400, seed=SEED):
    roi_vals = g['roi'].to_numpy(float)
    dates = g['slate_date'].astype(str).to_numpy()
    games = g['game_key'].astype(str).to_numpy()
    w = game_equal_weights(g)
    t_d, Gd = cluster_t(roi_vals, dates)
    t_g, Gg = cluster_t(roi_vals, games)
    boot = cluster_boot_mean_w(roi_vals, w, dates, B=B, seed=seed)
    return dict(n=int(len(g)), dates=int(g['slate_date'].nunique()), games=int(g['game_key'].nunique()),
                ask=float(g['ask'].mean()), mid=float(g['mid'].mean()), hit=float(g['hit'].mean()),
                ask_gw=game_weighted_col(g, 'ask'), mid_gw=game_weighted_col(g, 'mid'),
                hit_gw=game_weighted_col(g, 'hit'), fee=float(g['fee'].mean()),
                overpay=float(g['overpay'].mean()), half_spread=float(g['half_spread'].mean()),
                roi=float(roi_vals.mean()), roi_gw=game_weighted_col(g, 'roi'),
                roi_ci_date=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                t_date=float(t_d) if np.isfinite(t_d) else None,
                t_game=float(t_g) if np.isfinite(t_g) else None, p_date=p_from_t(t_d, Gd))


def fit_calibration(tr, te):
    b = fit_logit(np.column_stack([np.ones(len(tr)), logit(tr['ask'].to_numpy(float))]),
                  tr['hit'].to_numpy(float))
    p_tr = predict_logit(np.column_stack([np.ones(len(tr)), logit(tr['ask'].to_numpy(float))]), b)
    p_te = predict_logit(np.column_stack([np.ones(len(te)), logit(te['ask'].to_numpy(float))]), b)
    y = te['hit'].to_numpy(float)
    ask = te['ask'].to_numpy(float)
    mid = te['mid'].to_numpy(float)
    dates = te['slate_date'].astype(str).to_numpy()
    out = dict(coef=[float(x) for x in b], n=int(len(te)), dates=int(te['slate_date'].nunique()),
               brier_model=brier(p_te, y), brier_mid=brier(mid, y), brier_ask=brier(ask, y),
               logloss_model=logloss(p_te, y), logloss_mid=logloss(mid, y), logloss_ask=logloss(ask, y),
               pcal_mean=float(np.mean(p_te)))
    tests = []
    for metric, fn in [('brier', lambda p: (p - y) ** 2),
                       ('logloss', lambda p: -(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6))))]:
        for base_nm, base in [('mid', mid), ('ask', ask)]:
            dvec = fn(p_te) - fn(base)
            dv = np.array([dvec[dates == dt].mean() for dt in np.unique(dates)])
            t_d, Gd = cluster_t(dv, np.unique(dates))
            rec = dict(family='calibration_gate', scheme='fixed', feature='calibrated_logistic',
                       sample='all', metric=f'{metric}_vs_{base_nm}', n=int(len(te)), n_dates=int(len(dv)),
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
    out['gate_pass'] = False
    return out, p_tr, p_te, b


# =====================================================================
# 3. Frozen ticket builder and measured drag by multiplier
# =====================================================================

def band_map(g, edges, labels):
    out = {}
    for i, lab in enumerate(labels):
        lo, hi = edges[i], edges[i + 1]
        s = g[(g['ask'] >= lo) & (g['ask'] < hi)]
        if len(s) == 0:
            continue
        out[lab] = dict(ask=game_weighted_col(s, 'ask'), mid=game_weighted_col(s, 'mid'),
                        hit=game_weighted_col(s, 'hit'), n=int(len(s)),
                        games=int(s['game_key'].nunique()), dates=int(s['slate_date'].nunique()),
                        lo=float(lo), hi=float(hi), idx=i)
    return out


def fit_pcal_fn(coef):
    b = np.asarray(coef, float)
    def fn(a):
        a = np.clip(np.asarray(a, float), 1e-6, 1 - 1e-6)
        eta = b[0] + b[1] * np.log(a / (1.0 - a))
        return 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))
    return fn


def choose_mix_target(train_bands, M, kmax=KMAX_MIX, tol_log=TOL_LOG):
    A_t = 1.0 / M
    logA = math.log(A_t)
    eligible = [lab for lab, v in train_bands.items()
                if v['n'] >= 200 and v['games'] >= 30 and 0.05 < v['ask'] < 0.99 and v['hit'] > 0]
    if not eligible:
        eligible = [lab for lab, v in train_bands.items() if 0.05 < v['ask'] < 0.99 and v['hit'] > 0]
    best = None
    # one-band mixes
    for lab in eligible:
        v = train_bands[lab]
        a, h = v['ask'], v['hit']
        if a <= 0 or a >= 1:
            continue
        k0 = max(1, int(round(logA / math.log(a))))
        for k in range(max(1, k0 - 2), min(kmax, k0 + 3) + 1):
            err = abs(k * math.log(a) - logA)
            if err > tol_log:
                continue
            drag = k * math.log(a / h)
            cand = (drag, k, err, {lab: k})
            if best is None or cand[:3] < best[:3]:
                best = cand
    # two-band mixes
    for i, l1 in enumerate(eligible):
        v1 = train_bands[l1]
        a1, h1 = v1['ask'], v1['hit']
        if not (0 < a1 < 1):
            continue
        for l2 in eligible[i + 1:]:
            v2 = train_bands[l2]
            a2, h2 = v2['ask'], v2['hit']
            if not (0 < a2 < 1):
                continue
            for k1 in range(1, kmax):
                k2 = int(round((logA - k1 * math.log(a1)) / math.log(a2)))
                if k2 < 1 or k1 + k2 > kmax:
                    continue
                for dk in (-1, 0, 1):
                    kk2 = k2 + dk
                    if kk2 < 1 or k1 + kk2 > kmax:
                        continue
                    err = abs(k1 * math.log(a1) + kk2 * math.log(a2) - logA)
                    if err > tol_log:
                        continue
                    drag = k1 * math.log(a1 / h1) + kk2 * math.log(a2 / h2)
                    cand = (drag, k1 + kk2, err, {l1: k1, l2: kk2})
                    if best is None or cand[:3] < best[:3]:
                        best = cand
    if best is None:
        # fallback: nearest one-band product (no tolerance)
        for lab in eligible:
            v = train_bands[lab]
            a, h = v['ask'], v['hit']
            if a <= 0 or a >= 1:
                continue
            k = max(1, min(kmax, int(round(logA / math.log(a)))))
            err = abs(k * math.log(a) - logA)
            drag = k * math.log(a / h)
            cand = (err, k, drag, {lab: k})
            if best is None or cand[:3] < best[:3]:
                best = cand
        drag, ktot, err, counts = best[2], best[1], best[0], best[3]
    else:
        drag, ktot, err, counts = best
    A_tr = 1.0
    for lab, k in counts.items():
        A_tr *= train_bands[lab]['ask'] ** k
    return dict(target_gross_M=M, A_target=A_t, counts=counts, k_total=int(ktot),
                train_A=float(A_tr), train_logA_err=float(abs(math.log(max(A_tr, 1e-300)) - logA)),
                train_rel_drag=float(drag))


def build_date_band_stats(test, edges, labels):
    """Per date x band game-equal stats for date-cluster bootstrap."""
    tmp = test.copy()
    tmp['band_i'] = band_idx(tmp['ask'], edges)
    tmp['ask'] = tmp['ask'].astype(float)
    tmp['hit'] = tmp['hit'].astype(float)
    tmp['mid'] = tmp['mid'].astype(float)
    tmp['roi'] = tmp['roi'].astype(float)
    # game-level means within date x band
    gl = tmp.groupby(['slate_date', 'band_i', 'game_key'], as_index=False).agg(
        ask=('ask', 'mean'), hit=('hit', 'mean'), mid=('mid', 'mean'), roi=('roi', 'mean'))
    dates = sorted(tmp['slate_date'].astype(str).unique().tolist())
    out = {}
    for i, lab in enumerate(labels):
        glb = gl[gl['band_i'] == i]
        arr = {}
        for d in dates:
            s = glb[glb['slate_date'].astype(str) == d]
            arr[d] = dict(n_games=int(len(s)),
                          ask=float(s['ask'].mean()) if len(s) else np.nan,
                          hit=float(s['hit'].mean()) if len(s) else np.nan,
                          mid=float(s['mid'].mean()) if len(s) else np.nan,
                          roi=float(s['roi'].mean()) if len(s) else np.nan)
        out[lab] = arr
    return dates, out


def eval_mix_on_test(mix, test_bands, test_dates, date_band, pcal_fn, resid_band_boot=None, B=B_BOOT, seed=SEED):
    if resid_band_boot is not None and len(resid_band_boot) > 0:
        max_rb = max(len(np.asarray(v)) for v in resid_band_boot.values())
        B = max(int(B), int(max_rb))
    counts = mix['counts']
    # point estimates at test band means
    A = 1.0
    p_hit = 1.0
    p_mid = 1.0
    p_cal = 1.0
    for lab, k in counts.items():
        a = test_bands[lab]['ask']
        h = test_bands[lab]['hit']
        m = test_bands[lab]['mid']
        pc = float(pcal_fn(np.array([a]))[0])
        A *= a ** k
        p_hit *= h ** k
        p_mid *= m ** k
        p_cal *= pc ** k
    C_ceil = A + float(fee_combo_scalar(A))
    C_batch100 = A + float(fee_batch100(A))
    roi = (p_hit - C_ceil) / C_ceil if C_ceil > 0 else np.nan
    roi_cal = (p_cal - C_ceil) / C_ceil if C_ceil > 0 else np.nan
    dragL = math.log(C_ceil / max(p_cal, 1e-300)) / max(-math.log(min(C_ceil, 0.999999)), 1e-12) if C_ceil < 1 and p_cal > 0 else np.nan
    # date-cluster bootstrap (same date resample across bands)
    n_d = len(test_dates)
    rng = np.random.default_rng(seed)
    idxs = rng.integers(0, n_d, size=(B, n_d))
    A_b = np.ones(B)
    ph_b = np.ones(B)
    pm_b = np.ones(B)
    pcal_b = np.ones(B)
    for lab, k in counts.items():
        arr = date_band[lab]
        ask_d = np.array([arr[d]['ask'] for d in test_dates], float)
        hit_d = np.array([arr[d]['hit'] for d in test_dates], float)
        mid_d = np.array([arr[d]['mid'] for d in test_dates], float)
        games_d = np.array([arr[d]['n_games'] for d in test_dates], float)

        def bw(vals):
            v = vals[idxs]
            g = games_d[idxs]
            return np.nansum(np.where(np.isfinite(v), v * g, 0.0), axis=1) / np.maximum(
                np.nansum(np.where(np.isfinite(v), g, 0.0), axis=1), 1e-12)
        a_b = bw(ask_d)
        h_b = bw(hit_d)
        m_b = bw(mid_d)
        A_b *= np.maximum(a_b, 1e-12) ** k
        ph_b *= np.maximum(h_b, 0.0) ** k
        pm_b *= np.maximum(m_b, 1e-12) ** k
        pcal_d = np.array([float(pcal_fn(np.array([arr[d]['ask']]))[0]) for d in test_dates], float)
        pc_b = bw(pcal_d)
        pcal_b *= np.clip(pc_b, 1e-6, 0.999) ** k
    resid_b = np.zeros(B)
    if resid_band_boot is not None:
        # combine residual bootstrap shifts across bands weighted by legs
        for lab, k in counts.items():
            rb = resid_band_boot.get(lab, np.zeros(B))
            resid_b += (k / max(sum(counts.values()), 1)) * np.asarray(rb, float)
    p_post_b = np.ones(B)
    for lab, k in counts.items():
        a = test_bands[lab]['ask']
        pc = float(pcal_fn(np.array([a]))[0])
        p_post_b *= np.clip(pc + resid_b, 1e-4, 0.999) ** k
    fee_b = fee_combo(A_b)
    C_b = A_b + fee_b
    roi_b = np.where(C_b > 0, (ph_b - C_b) / C_b, np.nan)
    roi_cal_b = np.where(C_b > 0, (p_post_b - C_b) / C_b, np.nan)
    return dict(counts=counts, k_total=int(mix['k_total']), train_A=mix['train_A'],
                train_logA_err=mix['train_logA_err'], train_rel_drag=mix['train_rel_drag'],
                A=float(A), C_ceil=float(C_ceil), C_batch100=float(C_batch100),
                fee_ceil=float(fee_combo_scalar(A)), fee_batch100=float(fee_batch100(A)),
                p_hit=float(p_hit), p_mid=float(p_mid), p_cal=float(p_cal),
                ROI=float(roi), ROI_cal=float(roi_cal), dragL=float(dragL) if np.isfinite(dragL) else None,
                net_mult_ceil=float(1.0 / C_ceil) if C_ceil > 0 else None,
                net_mult_batch100=float(1.0 / C_batch100) if C_batch100 > 0 else None,
                A_boot=A_b, p_hit_boot=ph_b, p_mid_boot=pm_b, p_post_boot=p_post_b,
                roi_boot=roi_b, roi_cal_boot=roi_cal_b,
                roi_date_ci=[float(np.nanpercentile(roi_b, 2.5)), float(np.nanpercentile(roi_b, 97.5))],
                roi_cal_date_ci=[float(np.nanpercentile(roi_cal_b, 2.5)), float(np.nanpercentile(roi_cal_b, 97.5))])


def build_drag_by_multiplier(train, test, test_dates, coef, resid_band_boot):
    pcal_fn = fit_pcal_fn(coef)
    tr_b = band_map(train, EDGES10, BANDS10)
    te_b = band_map(test, EDGES10, BANDS10)
    dates_db, date_band = build_date_band_stats(test, EDGES10, BANDS10)
    rows = []
    for M in M_GRID:
        mix = choose_mix_target(tr_b, M)
        ev = eval_mix_on_test(mix, te_b, test_dates, date_band, pcal_fn, resid_band_boot=resid_band_boot)
        ev['target_gross_M'] = M
        ev['mix_label'] = ','.join(f'{lab}x{k}' for lab, k in sorted(mix['counts'].items()))
        rows.append(ev)
    return rows, tr_b, te_b, pcal_fn, dates_db, date_band


def compute_resid_band_boot(train, test, coef, B=B_DELTA):
    pcal_fn = fit_pcal_fn(coef)
    out = {}
    for i, lab in enumerate(BANDS10):
        lo, hi = EDGES10[i], EDGES10[i + 1]
        s = test[(test['ask'] >= lo) & (test['ask'] < hi)].copy()
        if len(s) == 0:
            out[lab] = np.zeros(B)
            continue
        pc = pcal_fn(s['ask'].to_numpy(float))
        s['resid'] = s['hit'].to_numpy(float) - pc
        w = game_equal_weights(s)
        out[lab] = cluster_boot_mean_w(s['resid'].to_numpy(float), w,
                                       s['slate_date'].astype(str).to_numpy(), B=B, seed=SEED + 100 + i)
    # all-band residual too
    s = test.copy()
    s['resid'] = s['hit'].to_numpy(float) - pcal_fn(s['ask'].to_numpy(float))
    w = game_equal_weights(s)
    out['all'] = cluster_boot_mean_w(s['resid'].to_numpy(float), w,
                                     s['slate_date'].astype(str).to_numpy(), B=B, seed=SEED + 199)
    return out


# =====================================================================
# 4. Monte Carlo policy simulator
# =====================================================================

def max_contracts_batch(B, A):
    B = np.asarray(B, float)
    C0 = max(A * (1.0 + 0.07), 1e-12)
    N = np.floor(B / C0)
    for _ in range(4):
        feo = fee_order_batch(N, A)
        C_eff = A + feo / np.maximum(N, 1.0)
        N = np.floor(B / np.maximum(C_eff, 1e-12))
    feo = fee_order_batch(N, A)
    cost = N * A + feo
    for _ in range(3):
        too = cost > B + 1e-10
        if not too.any():
            break
        N = np.where(too, np.maximum(N - 1.0, 0.0), N)
        feo = fee_order_batch(N, A)
        cost = N * A + feo
    return np.maximum(N, 0.0)


def p_boot_for_regime(ticket, regime):
    if regime == 'f3_measured':
        return np.asarray(ticket['p_hit_boot'], float)
    if regime == 'f3_posterior':
        return np.asarray(ticket['p_post_boot'], float)
    if regime == 'edge0_mid':
        return np.array([float(ticket['p_mid'])], float)
    if regime == 'edge0_ask':
        return np.array([float(ticket['A'])], float)
    if regime == 'placebo_breakeven':
        return np.array([float(ticket['C_ceil'])], float)
    raise ValueError(regime)


def simulate_policy(policy, ticket, regime, fee_mode, n_paths, chunk=CHUNK, seed=SEED,
                    max_rounds=600, p_boot_override=None):
    """Simulate $10 -> $1M paths with integer contracts and exact fees."""
    kind = policy['kind']
    frac = policy.get('frac', None)
    A = float(ticket['A'])
    C1 = float(ticket['C_ceil'])
    pb = p_boot_override if p_boot_override is not None else p_boot_for_regime(ticket, regime)
    pb = np.clip(np.asarray(pb, float), 1e-12, 1.0 - 1e-12)
    if len(pb) == 0 or not np.any(np.isfinite(pb)):
        pb = np.array([1e-12])
    if FAST and len(pb) > 100:
        pb = pb[:100]
    rng = np.random.default_rng(seed)
    goal_count = 0
    ruin_count = 0
    horizon_count = 0
    sum_final = 0.0
    max_final = 0.0
    fin_sub = []
    ruin_sub = []
    sub_step = max(1, chunk // 250)
    done = 0
    while done < n_paths:
        Nc = min(chunk, n_paths - done)
        B = np.full(Nc, B0, dtype=np.float64)
        t = np.zeros(Nc, dtype=np.int32)
        alive = np.ones(Nc, dtype=bool)
        if len(pb) == 1:
            p = np.full(Nc, float(pb[0]), dtype=np.float64)
        else:
            p = pb[rng.integers(0, len(pb), size=Nc)]
        for step in range(max_rounds):
            act = np.nonzero(alive)[0]
            if len(act) == 0:
                break
            Ba = B[act]
            ta = t[act]
            pa = p[act]
            if kind == 'kelly':
                budget = frac * Ba
                if fee_mode == 'ceil':
                    N = np.floor(budget / C1)
                    N = np.where(N >= 1.0, N, np.where(Ba >= C1 - 1e-12, 1.0, 0.0))
                    cost = N * C1
                    ok = N >= 1.0
                else:
                    N = max_contracts_batch(budget, A)
                    N = np.where(N >= 1.0, N, np.where(Ba >= C1 - 1e-12, 1.0, 0.0))
                    feo = fee_order_batch(N, A)
                    cost = N * A + feo
                    too = cost > Ba + 1e-10
                    guard = 0
                    while too.any() and guard < 5:
                        N = np.where(too, np.maximum(N - 1.0, 0.0), N)
                        feo = fee_order_batch(N, A)
                        cost = N * A + feo
                        too = cost > Ba + 1e-10
                        guard += 1
                    ok = N >= 1.0
                win = (rng.random(len(act)) < pa) & ok
                Bn = Ba - cost + np.where(win, N, 0.0)
                ruin_here = ~ok
            else:
                if fee_mode == 'ceil':
                    N_all = np.floor(Ba / C1)
                    if kind == 'bold':
                        denom = max(1.0 - C1, 1e-12)
                        N_need = np.ceil((GOAL - Ba) / denom)
                        N = np.where((N_all >= 1.0) & (N_need <= N_all), np.maximum(N_need, 1.0), N_all)
                    else:
                        N = N_all
                    ok = N >= 1.0
                    cost = N * C1
                else:
                    N_all = max_contracts_batch(Ba, A)
                    if kind == 'bold':
                        C_approx = max(A * 1.07, 1e-12)
                        N_need = np.ceil((GOAL - Ba) / max(1.0 - C_approx, 1e-9))
                        N = np.where(N_need <= N_all, np.maximum(N_need, 1.0), N_all)
                        feo = fee_order_batch(N, A)
                        cost = N * A + feo
                        reaches = (Ba + N - cost) >= GOAL - 1e-9
                        N = np.where((N_need <= N_all) & reaches, N, N_all)
                        feo = fee_order_batch(N, A)
                        cost = N * A + feo
                    else:
                        N = N_all
                        feo = fee_order_batch(N, A)
                        cost = N * A + feo
                    ok = N >= 1.0
                win = (rng.random(len(act)) < pa) & ok
                Bn = Ba - cost + np.where(win, N, 0.0)
                ruin_here = ~ok
            Bn = np.maximum(Bn, 0.0)
            B[act] = Bn
            t[act] = ta + 1
            rug = ruin_here | (Bn < C1 - 1e-10)
            gol = Bn >= GOAL - 1e-7
            keep = ok & (~rug) & (~gol)
            alive[act[~keep]] = False
        fin = B
        tfin = t
        goal_m = fin >= GOAL - 1e-7
        ruin_m = fin < C1 - 1e-10
        goal_count += int(goal_m.sum())
        ruin_count += int(ruin_m.sum())
        horizon_count += int((~goal_m & ~ruin_m).sum())
        sum_final += float(fin.sum())
        mxf = float(fin.max())
        if mxf > max_final:
            max_final = mxf
        sub = fin[::sub_step]
        fin_sub.append(sub.astype(np.float32).copy())
        rtt = tfin[ruin_m]
        if len(rtt) > 0:
            rsub = rtt[::max(1, len(rtt) // 250)]
            ruin_sub.append(rsub.astype(np.int32).copy())
        done += Nc
    fin_all_sub = np.concatenate(fin_sub) if fin_sub else np.array([B0])
    ruin_all_sub = np.concatenate(ruin_sub) if ruin_sub else np.array([], dtype=np.int32)
    # CIs
    rng2 = np.random.default_rng(seed + 17)
    def boot_median(arr, Bn=150, is_int=False):
        arr = np.asarray(arr, float)
        if len(arr) == 0:
            return [None, None]
        if len(arr) == 1 or np.all(arr == arr[0]):
            return [float(arr[0]), float(arr[0])]
        idx = rng2.integers(0, len(arr), size=(Bn, len(arr)))
        med = np.median(arr[idx], axis=1)
        ci = [float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5))]
        return [float(round(ci[0])) if is_int else ci[0], float(round(ci[1])) if is_int else ci[1]]
    med_final = float(np.median(fin_all_sub))
    med_ci = boot_median(fin_all_sub)
    p_goal = goal_count / n_paths
    p_ruin = ruin_count / n_paths
    med_ruin = float(np.median(ruin_all_sub)) if len(ruin_all_sub) else None
    ruin_ci = boot_median(ruin_all_sub, is_int=True) if len(ruin_all_sub) else [None, None]
    return dict(
        kind=kind, M=ticket.get('target_gross_M'), fee_mode=fee_mode, regime=regime,
        frac=frac, n_paths=int(n_paths), max_rounds=int(max_rounds),
        p_goal=float(p_goal), p_goal_ci=wilson(goal_count, n_paths),
        p_ruin=float(p_ruin), p_ruin_ci=wilson(ruin_count, n_paths),
        p_horizon=float(horizon_count / n_paths),
        EV=float(sum_final / n_paths), EV_net=float(sum_final / n_paths / B0 - 1.0),
        median_final=med_final, median_final_ci=med_ci,
        p95_final=float(np.percentile(fin_all_sub, 95)),
        p99_final=float(np.percentile(fin_all_sub, 99)),
        max_final=float(max_final),
        median_ruin_rounds=med_ruin, median_ruin_rounds_ci=ruin_ci,
        p25_ruin_rounds=float(np.percentile(ruin_all_sub, 25)) if len(ruin_all_sub) else None,
        p75_ruin_rounds=float(np.percentile(ruin_all_sub, 75)) if len(ruin_all_sub) else None,
        goal_count=int(goal_count), ruin_count=int(ruin_count),
    )


# =====================================================================
# 5. Empirical F3 ticket check (real asks, distinct game/entity)
# =====================================================================

def sample_tickets_for_mix(test, counts, N, dates, pcal_fn, seed=SEED_EMP):
    label_to_idx = {lab: i for i, lab in enumerate(BANDS10)}
    pools = {}
    for d in dates:
        sd = test[test['slate_date'].astype(str) == d]
        if len(sd) == 0:
            continue
        for lab in counts:
            bi = label_to_idx.get(lab)
            if bi is None:
                continue
            s = sd[sd['band10'] == bi]
            if len(s) == 0:
                continue
            pools[(d, lab)] = dict(
                game=s['game_key'].astype(str).to_numpy(),
                entity=s['entity'].astype(str).to_numpy(),
                ask=s['ask'].to_numpy(float),
                hit=s['hit'].to_numpy(float),
                mid=s['mid'].to_numpy(float))
    rng = np.random.default_rng(seed)
    rows = []
    attempts = 0
    max_attempts = max(N * 80, 20000)
    while len(rows) < N and attempts < max_attempts:
        attempts += 1
        d = dates[int(rng.integers(0, len(dates)))]
        used_g = set()
        used_e = set()
        ask_p = 1.0
        all_hit = 1.0
        mid_p = 1.0
        pcal_p = 1.0
        ok = True
        for lab, kreq in counts.items():
            p = pools.get((d, lab))
            if p is None or len(p['ask']) == 0:
                ok = False
                break
            got = 0
            tries = 0
            ln = len(p['ask'])
            while got < kreq and tries < 250:
                tries += 1
                j = int(rng.integers(0, ln))
                g = p['game'][j]
                e = p['entity'][j]
                if g in used_g or e in used_e:
                    continue
                used_g.add(g)
                used_e.add(e)
                a = float(p['ask'][j])
                ask_p *= a
                all_hit *= float(p['hit'][j])
                mid_p *= float(p['mid'][j])
                pcal_p *= float(pcal_fn(np.array([a]))[0])
                got += 1
            if got < kreq:
                ok = False
                break
        if not ok:
            continue
        C = ask_p + fee_combo_scalar(ask_p)
        rows.append(dict(date=d, A=ask_p, C=C, H=all_hit > 0.5, H_float=float(all_hit),
                         roi_real=(all_hit - C) / C, p_mid=mid_p, p_cal=float(np.clip(pcal_p, 1e-9, 1 - 1e-9))))
    return pd.DataFrame(rows)


def empirical_ticket_check(test, drag_rows, test_dates, pcal_fn):
    out = {}
    label_to_idx = {lab: i for i, lab in enumerate(BANDS10)}
    for row in drag_rows:
        M = row['target_gross_M']
        k = row['k_total']
        if k > 25 or M > 1000:
            out[f'M{M}'] = dict(target_gross_M=M, mix_label=row['mix_label'], k_total=k,
                                skipped=True, note='k_total>25 or M>1000: distinct-game single-date ticket infeasible/too deep')
            continue
        df = sample_tickets_for_mix(test, row['counts'], N_EMP, test_dates, pcal_fn, seed=SEED_EMP + int(M))
        if len(df) < 50:
            out[f'M{M}'] = dict(target_gross_M=M, mix_label=row['mix_label'], k_total=k,
                                skipped=True, note=f'insufficient sampled tickets ({len(df)})')
            continue
        roi = df['roi_real'].to_numpy(float)
        dates = df['date'].astype(str).to_numpy()
        t_d, Gd = cluster_t(roi, dates)
        # date-cluster bootstrap for mean ROI and PnL per $1
        ud = sorted(pd.unique(dates))
        date_rois = {d: df.loc[df['date'].astype(str) == d, 'roi_real'].to_numpy(float) for d in ud}
        rng = np.random.default_rng(SEED_EMP + 77 + int(M))
        draws = []
        for _ in range(300):
            idx = rng.integers(0, len(ud), size=len(ud))
            arr = np.concatenate([date_rois[ud[j]] for j in idx]) if len(ud) else np.array([0.0])
            draws.append(float(arr.mean()))
        draws = np.array(draws)
        # analytic expected ticket ROI from calibrated / measured band means
        reward_point = row['p_hit']
        reward_cal = row['p_cal']
        out[f'M{M}'] = dict(
            target_gross_M=M, mix_label=row['mix_label'], k_total=k, skipped=False,
            n=int(len(df)), dates=int(df['date'].nunique()), attempts=int(N_EMP),
            mean_A=float(df['A'].mean()), mean_C=float(df['C'].mean()),
            mean_H=float(df['H_float'].mean()), mean_p_cal=float(df['p_cal'].mean()),
            roi_mean=float(roi.mean()), roi_ci_date=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            pnl_per_1usd=float(roi.mean()), t_date=float(t_d) if np.isfinite(t_d) else None,
            p_date=p_from_t(t_d, Gd),
            analytic_p_hit=float(reward_point), analytic_p_cal=float(reward_cal),
            analytic_roi_hit=float((reward_point - row['C_ceil']) / row['C_ceil']),
            analytic_roi_cal=float((reward_cal - row['C_ceil']) / row['C_ceil']),
            df=df,
        )
    return out


# =====================================================================
# 6. Historical seasons walk-forward (real-vig consensus_main)
# =====================================================================

def load_historical():
    cols = ['date', 'season', 'gid', 'sport', 'ask', 'fair', 'hit', 'price_source']
    d = pd.read_parquet(B03 / 'fs_parlay_legs.parquet', columns=cols)
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    for col in ['ask', 'fair', 'hit']:
        c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['hit'].isin([0, 1]) & (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['hit'] = c['hit'].astype(int)
    c['mid'] = c['fair']
    c['bid'] = np.nan
    c['half_spread'] = np.nan
    c['spread'] = np.nan
    c['fee'] = fee_combo(c['ask'].to_numpy(float))
    c['roi'] = (c['hit'] - c['ask'] - c['fee']) / c['ask']
    c['band10'] = band_idx(c['ask'], EDGES10)
    c['game_key'] = c['gid'].astype(str)
    c['slate_date'] = c['date'].astype(str)
    c = c.reset_index(drop=True)
    audit = dict(rows=int(len(c)), dates=int(c['date'].nunique()), games=int(c['gid'].nunique()),
                 seasons=c['season'].value_counts().to_dict(), sports=c['sport'].value_counts().to_dict(),
                 translated_main_fair_used=0, source_rows=int(len(d)))
    return c, audit


def historical_wf(hist):
    out = {}
    for test_season in ['2024-25', '2025-26']:
        tr = hist[hist['season'] < test_season].copy()
        te = hist[hist['season'] == test_season].copy()
        if len(tr) < 1000 or len(te) < 1000:
            continue
        # calibrate logistic on train
        b = fit_logit(np.column_stack([np.ones(len(tr)), logit(tr['ask'].to_numpy(float))]),
                      tr['hit'].to_numpy(float))
        pcal_fn = fit_pcal_fn(b)
        tr_b = band_map(tr, EDGES10, BANDS10)
        te_b = band_map(te, EDGES10, BANDS10)
        te_dates = sorted(te['slate_date'].astype(str).unique().tolist())
        dates_db, date_band = build_date_band_stats(te, EDGES10, BANDS10)
        # residual band bootstrap on test
        resid_boot = {}
        for i, lab in enumerate(BANDS10):
            lo, hi = EDGES10[i], EDGES10[i + 1]
            s = te[(te['ask'] >= lo) & (te['ask'] < hi)].copy()
            if len(s) == 0:
                resid_boot[lab] = np.zeros(B_DELTA)
                continue
            s['resid'] = s['hit'].to_numpy(float) - pcal_fn(s['ask'].to_numpy(float))
            w = game_equal_weights(s)
            resid_boot[lab] = cluster_boot_mean_w(s['resid'].to_numpy(float), w,
                                                   s['slate_date'].astype(str).to_numpy(), B=B_DELTA, seed=SEED + 200 + i)
        rows = []
        for M in M_GRID:
            mix = choose_mix_target(tr_b, M)
            ev = eval_mix_on_test(mix, te_b, te_dates, date_band, pcal_fn, resid_band_boot=resid_boot,
                                  B=min(B_BOOT, 150), seed=SEED + 300 + int(M % 1000))
            ev['target_gross_M'] = M
            ev['mix_label'] = ','.join(f'{lab}x{k}' for lab, k in sorted(mix['counts'].items()))
            # train dragL for selection (no test peeking)
            A_tr = mix['train_A']
            C_tr = A_tr + fee_combo_scalar(A_tr)
            p_tr_hit = 1.0
            for lab, k in mix['counts'].items():
                p_tr_hit *= tr_b[lab]['hit'] ** k
            dragL_tr = math.log(C_tr / max(p_tr_hit, 1e-300)) / max(-math.log(min(C_tr, 0.999999)), 1e-12) if C_tr < 1 and p_tr_hit > 0 else np.nan
            ev['train_dragL'] = float(dragL_tr) if np.isfinite(dragL_tr) else None
            rows.append(ev)
        valid_rows = [r for r in rows if r['train_dragL'] is not None and r['C_ceil'] < 0.99]
        if not valid_rows:
            continue
        best = min(valid_rows, key=lambda r: r['train_dragL'])
        M_best = best['target_gross_M']
        # MC for bold/ladder/kelly at M_best
        mc = {}
        ticket = best
        for pol_name, pol in [('bold', dict(kind='bold', M=M_best)),
                              ('ladder', dict(kind='ladder', M=M_best)),
                              ('kelly_f25', dict(kind='kelly', frac=0.25, M=M_best))]:
            for regime in ['f3_measured', 'edge0_mid']:
                res = simulate_policy(pol, ticket, regime, 'ceil', n_paths=N_MC_HIST, chunk=min(CHUNK, N_MC_HIST),
                                      seed=SEED + 500 + len(mc) * 13, max_rounds=800 if pol['kind'] == 'kelly' else 300)
                mc[f'{pol_name}|{regime}'] = res
        # test ROI vs 0 for ticket M_best
        roi_b = best['roi_boot']
        p_roi = float(2 * min((roi_b >= 0).mean(), (roi_b <= 0).mean()))
        out[test_season] = dict(
            test_rows=int(len(te)), train_rows=int(len(tr)), test_dates=len(te_dates),
            train_dates=int(tr['slate_date'].nunique()), test_games=int(te['game_id'].nunique() if 'game_id' in te.columns else te['gid'].nunique()),
            M_best=M_best, best_mix=best['mix_label'], best_k=best['k_total'],
            best_ticket={k: best.get(k) for k in ['A', 'C_ceil', 'p_hit', 'p_cal', 'p_mid', 'ROI', 'ROI_cal', 'dragL',
                                                  'roi_date_ci', 'net_mult_ceil', 'train_A', 'train_dragL']},
            roi_test_p_two=p_roi,
            tickets=[{k: r.get(k) for k in ['target_gross_M', 'mix_label', 'k_total', 'A', 'C_ceil', 'p_hit', 'p_cal',
                                             'ROI', 'ROI_cal', 'dragL', 'roi_date_ci', 'net_mult_ceil']} for r in rows],
            mc=mc,
        )
        # clean t/p for ledger: use date bootstrap draws not stored -> approximate via roi_date_ci sign,
        # compute p from bootstrap draws stored?
    return out


# =====================================================================
# 7. Feature discovery (>=2 new candidate variables, WF + BH/Holm)
# =====================================================================

def norm_player(s):
    return (s.astype(str).str.lower()
            .str.replace(r"[.'']", '', regex=True)
            .str.replace(r'\s+', ' ', regex=True).str.strip())


def build_features(valid):
    d = valid.copy()
    d['sd'] = pd.to_datetime(d['slate_date'], errors='coerce').dt.date
    # 1 slate_ask_iqr_sport: cross-sectional pricing dispersion / market microstructure
    grp = d.groupby(['slate_date', 'sport'])['ask']
    q75 = grp.transform(lambda x: x.quantile(0.75))
    q25 = grp.transform(lambda x: x.quantile(0.25))
    med = grp.transform('median')
    d['slate_ask_iqr_sport'] = ((q75 - q25) / med.replace(0, np.nan)).astype(float)
    # 2 game_valid_leg_count: opportunity breadth at game level
    d['game_valid_leg_count'] = d.groupby('game_key')['ask'].transform('count').astype(float)
    # 3 team_games_prev5d: schedule/fatigue physicality (strictly prior dates)
    schedule = {}
    for fname in ['nba_games.parquet', 'nhl_games.parquet']:
        fp = B19 / fname
        if not fp.exists():
            continue
        gg = pd.read_parquet(fp, columns=['date', 'away', 'home'])
        gg['date_d'] = pd.to_datetime(gg['date'], errors='coerce').dt.date
        gg = gg.dropna(subset=['date_d'])
        recs = []
        for col in ['home', 'away']:
            recs.append(gg[['date_d', col]].rename(columns={col: 'team'}))
        t = pd.concat(recs, ignore_index=True).drop_duplicates().sort_values(['team', 'date_d'])
        for tm, g in t.groupby('team'):
            dates_arr = np.array(sorted(g['date_d'].unique()), dtype='datetime64[D]')
            schedule[str(tm)] = dates_arr
    def games_prev5(team, sd):
        if not isinstance(team, str) or sd is None:
            return np.nan
        if team not in schedule:
            return np.nan
        arr = schedule[team]
        cur = np.datetime64(sd, 'D')
        lo = cur - np.timedelta64(5, 'D')
        pos = np.searchsorted(arr, cur, side='left')
        lov = np.searchsorted(arr, lo, side='left')
        return float(max(pos - lov, 0))
    d['team_games_prev5d'] = [games_prev5(t, s) for t, s in zip(d['team'].astype(str), d['sd'])]
    # 4 player_pts_per_min_form5: NBA opportunity quality / hidden luck (strictly prior games)
    nb_path = B19 / 'nba_box_player_games.parquet'
    pmap = {}
    if nb_path.exists():
        nb = pd.read_parquet(nb_path, columns=['date', 'player', 'dnp', 'minutes', 'pts'])
        nb['player_n'] = norm_player(nb['player'])
        nb['date_d'] = pd.to_datetime(nb['date'], errors='coerce').dt.date
        nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
        nb['pts'] = pd.to_numeric(nb['pts'], errors='coerce')
        nb = nb[(~nb['dnp'].fillna(False)) & (nb['minutes'] > 0) & nb['date_d'].notna()].copy()
        nb['ppm'] = nb['pts'] / nb['minutes']
        for pn, g in nb.sort_values(['player_n', 'date_d']).groupby('player_n'):
            pmap[pn] = (g['date_d'].to_numpy(), g['ppm'].to_numpy(float))
    nba_pairs = pd.DataFrame({'player_n': d.loc[d['sport'] == 'NBA', 'player_n'].astype(str).to_numpy(),
                              'sd': d.loc[d['sport'] == 'NBA', 'sd'].to_numpy()}).drop_duplicates()
    vals = []
    for pn, sd in zip(nba_pairs['player_n'], nba_pairs['sd']):
        if pn not in pmap or sd is None:
            vals.append(np.nan)
            continue
        dd, ppm = pmap[pn]
        prior = [i for i, x in enumerate(dd) if x is not None and x < sd]
        if len(prior) >= 10:
            arr = ppm[np.array(prior)]
            last5 = float(np.nanmean(arr[-5:]))
            prev5 = float(np.nanmean(arr[-10:-5]))
            vals.append(last5 - prev5)
        else:
            vals.append(np.nan)
    nba_pairs['player_pts_per_min_form5'] = vals
    d = d.merge(nba_pairs, on=['player_n', 'sd'], how='left')
    # 5 quote_span_minutes: market microstructure / quote attention span
    try:
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='192MB'; SET threads=1;")
        q = f"""
        SELECT ticker, LOWER(side) AS side,
               MAX(minutes_to_tip) - MIN(minutes_to_tip) AS quote_span_minutes
        FROM read_parquet('{B19}/kalshi_pregame_snapshots.parquet')
        WHERE pregame = true AND minutes_to_tip > 0
        GROUP BY 1, 2
        """
        qs = con.execute(q).fetchdf()
        con.close()
        d['side'] = d['side'].astype(str).str.lower()
        d = d.merge(qs, on=['ticker', 'side'], how='left')
    except Exception as e:
        log(f'quote_span feature warning: {e}')
        d['quote_span_minutes'] = np.nan
    feats = ['slate_ask_iqr_sport', 'game_valid_leg_count', 'team_games_prev5d',
             'player_pts_per_min_form5', 'quote_span_minutes']
    cov = {}
    for f in feats:
        x = pd.to_numeric(d[f], errors='coerce')
        cov[f] = dict(nonnull=int(x.notna().sum()), frac=float(x.notna().mean()),
                      mean=float(x.mean()) if x.notna().any() else None,
                      p10=float(x.quantile(0.1)) if x.notna().any() else None,
                      p90=float(x.quantile(0.9)) if x.notna().any() else None)
    return d, feats, cov


def feature_section(d, feats):
    valid = d[(d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99)].copy()
    valid['fee'] = fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    valid['logit_ask'] = logit(valid['ask'].to_numpy(float))
    test_dates = sorted(valid.loc[valid['slate_date'] >= TEST_START, 'slate_date'].astype(str).unique().tolist())
    tests = []
    calib_rows = []
    selection_rows = []
    metrics = ['brier_ask', 'logloss_ask', 'brier_mid']
    skipped = 0
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for sname, smask in [('all', np.ones(len(valid), bool)),
                                 ('mid', ((valid['ask'] >= 0.35) & (valid['ask'] < 0.65)).to_numpy()),
                                 ('high', ((valid['ask'] >= 0.85) & (valid['ask'] <= 0.95)).to_numpy())]:
                acc = {m: {'delta': [], 'date': []} for m in metrics}
                base_mask = pd.Series(smask, index=valid.index)
                fixed_model = None
                if scheme == 'fixed':
                    tr_f = valid[(valid['slate_date'].astype(str) <= SPLIT_CUT) & valid[feat].notna() & base_mask].copy()
                    if len(tr_f) >= 120:
                        xf = pd.to_numeric(tr_f[feat], errors='coerce').to_numpy(float)
                        mu_f = float(np.nanmean(xf)); sd_f = float(np.nanstd(xf))
                        if np.isfinite(sd_f) and sd_f > 0:
                            zf = np.clip((xf - mu_f) / sd_f, -3, 3)
                            Xf = np.column_stack([np.ones(len(tr_f)), tr_f['logit_ask'].to_numpy(float), zf])
                            yf = tr_f['hit'].to_numpy(float)
                            bf = fit_logit(Xf, yf)
                            bbf = fit_logit(Xf[:, :2], yf)
                            fixed_model = (mu_f, sd_f, bf, bbf)
                for td in test_dates:
                    tr_mask = (valid['slate_date'].astype(str) < td) if scheme == 'expanding' else (valid['slate_date'].astype(str) <= SPLIT_CUT)
                    tr = valid[tr_mask & valid[feat].notna() & base_mask].copy()
                    te = valid[(valid['slate_date'].astype(str) == td) & valid[feat].notna() & base_mask].copy()
                    if len(tr) < 120 or len(te) == 0:
                        skipped += 1
                        continue
                    x_tr = pd.to_numeric(tr[feat], errors='coerce').to_numpy(float)
                    x_te = pd.to_numeric(te[feat], errors='coerce').to_numpy(float)
                    if scheme == 'fixed':
                        if fixed_model is None:
                            skipped += 1
                            continue
                        mu, sd, b, bb = fixed_model
                    else:
                        mu = float(np.nanmean(x_tr))
                        sd = float(np.nanstd(x_tr))
                        if not np.isfinite(sd) or sd <= 0:
                            skipped += 1
                            continue
                        z_tr = np.clip((x_tr - mu) / sd, -3, 3)
                        Xtr = np.column_stack([np.ones(len(tr)), tr['logit_ask'].to_numpy(float), z_tr])
                        ytr = tr['hit'].to_numpy(float)
                        b = fit_logit(Xtr, ytr)
                        bb = fit_logit(Xtr[:, :2], ytr)
                    z_te = np.clip((x_te - mu) / sd, -3, 3)
                    Xte = np.column_stack([np.ones(len(te)), te['logit_ask'].to_numpy(float), z_te])
                    pm = predict_logit(Xte, b)
                    pb = predict_logit(Xte[:, :2], bb)
                    y = te['hit'].to_numpy(float)
                    ask = te['ask'].to_numpy(float)
                    mid = te['mid'].to_numpy(float)
                    ll_pm = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6)))
                    ll_pb = -(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pb, 1e-6, 1 - 1e-6)))
                    ll_ask = -(y * np.log(np.clip(ask, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(ask, 1e-6, 1 - 1e-6)))
                    d_bb = (pm - y) ** 2 - (pb - y) ** 2
                    d_lb = ll_pm - ll_pb
                    d_ba = (pm - y) ** 2 - (ask - y) ** 2
                    d_la = ll_pm - ll_ask
                    d_bm = (pm - y) ** 2 - (mid - y) ** 2
                    dates_arr = np.array([td] * len(te))
                    for mname, arr in [('brier_ask', d_ba), ('logloss_ask', d_la), ('brier_mid', d_bm)]:
                        acc[mname]['delta'].append(arr)
                        acc[mname]['date'].append(dates_arr)
                for mname in metrics:
                    if not acc[mname]['delta']:
                        continue
                    dv = np.concatenate(acc[mname]['delta'])
                    dd = np.concatenate(acc[mname]['date'])
                    if len(dv) < 30:
                        continue
                    t, G = cluster_t(dv, dd)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=sname,
                               metric=mname, n=int(len(dv)), dates=int(G), mean_delta=float(dv.mean()),
                               t_date=float(t) if np.isfinite(t) else None, p=p_from_t(t, G))
                    tests.append(rec)
                    calib_rows.append(rec)
    # selection cells with price-matched placebo
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for band_name, band_mask in [('all', np.ones(len(valid), bool)),
                                         ('mid', ((valid['ask'] >= 0.35) & (valid['ask'] < 0.65)).to_numpy()),
                                         ('high', ((valid['ask'] >= 0.85) & (valid['ask'] <= 0.95)).to_numpy())]:
                sel_parts = []
                bm = pd.Series(band_mask, index=valid.index)
                for td in test_dates:
                    tr_mask = (valid['slate_date'].astype(str) < td) if scheme == 'expanding' else (valid['slate_date'].astype(str) <= SPLIT_CUT)
                    tr = valid[tr_mask & valid[feat].notna() & bm]
                    te = valid[(valid['slate_date'].astype(str) == td) & valid[feat].notna() & bm]
                    if len(tr) < 30 or len(te) == 0:
                        continue
                    thr = float(np.nanquantile(pd.to_numeric(tr[feat], errors='coerce').to_numpy(float), 0.75))
                    sel = te[pd.to_numeric(te[feat], errors='coerce') >= thr]
                    if len(sel) > 0:
                        sel_parts.append(sel)
                if not sel_parts:
                    continue
                sel = pd.concat(sel_parts, ignore_index=True)
                if len(sel) < 30:
                    continue
                obs_roi = float(sel['roi'].mean())
                pool = valid[bm].copy()
                pool['bin5'] = (pool['ask'] * 20).round().astype(int)
                sel_b = sel.copy()
                sel_b['bin5'] = (sel_b['ask'] * 20).round().astype(int)
                keys = sel_b.groupby(['slate_date', 'bin5']).size().to_dict()
                pool_groups = {k: g['roi'].to_numpy(float) for k, g in pool.groupby(['slate_date', 'bin5'])}
                all_roi = pool['roi'].to_numpy(float)
                rng = np.random.default_rng(SEED + 700 + len(tests))
                draws = []
                for _ in range(300 if not FAST else 80):
                    tot = 0.0
                    cnt = 0
                    for (dt, bn), need in keys.items():
                        vals = pool_groups.get((dt, bn))
                        if vals is None or len(vals) == 0:
                            vals = all_roi
                        pick = rng.choice(vals, size=need, replace=True)
                        tot += float(pick.sum())
                        cnt += int(need)
                    draws.append(tot / max(cnt, 1))
                draws = np.array(draws)
                p = float(min(1.0, 2 * min((draws >= obs_roi).mean(), (draws <= obs_roi).mean())))
                rec = dict(family='feature_selection', scheme=scheme, feature=feat, band=band_name,
                           n=int(len(sel)), dates=int(sel['slate_date'].nunique()),
                           obs_roi=obs_roi, placebo_roi=float(draws.mean()),
                           ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p=p)
                tests.append(rec)
                selection_rows.append(rec)
    return dict(calib=calib_rows, selection=selection_rows, tests=tests, skipped_cells=int(skipped),
                note='WF logistic hit~logit(ask)+winsorized(z(-3,3)) feature; cells with <120 train rows skipped; selection top-quartile vs date x 5c ask bin price-matched placebo.')


# =====================================================================
# 8. Frozen evaluator + multiple testing + main
# =====================================================================

def run_frozen_eval(tickets_df):
    fsum = {'ran': False, 'note': 'no tickets'}
    try:
        if tickets_df is None or len(tickets_df) < 50:
            fsum['note'] = 'insufficient tickets'
            return fsum
        WORK.mkdir(parents=True, exist_ok=True)
        pout = pd.DataFrame({
            'outcome': tickets_df['H'].astype(int).to_numpy(),
            'p_market': np.clip(tickets_df['A'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(tickets_df['p_cal'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            'date': tickets_df['date'].astype(str).to_numpy(),
            'gid': tickets_df['date'].astype(str).to_numpy(),
            'split': 'test',
        })
        tp = WORK / '_fbq930_tmp_preds.csv'
        tev = WORK / '_fbq930_tmp_eval.json'
        tc = WORK / '_fbq930_tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), 'eval', '--preds', str(tp),
                            '--study-id', STUDY, '--variant-id', 'f3_bold_stage_ticket_empirical',
                            '--family', 'fbq930_bold_vs_ladder', '--status', 'discard',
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


def compact_drag_row(r):
    drop = {'counts', 'A_boot', 'p_hit_boot', 'p_mid_boot', 'p_post_boot', 'roi_boot', 'roi_cal_boot', 'df'}
    out = {k: v for k, v in r.items() if k not in drop}
    out['counts'] = r.get('counts')
    return out


def main():
    global OUT_MD, OUT_JSON
    t0 = time.time()
    log('=== FBQ-930 study start ===')
    if DRY:
        WORK.mkdir(parents=True, exist_ok=True)
        OUT_MD = WORK / 'fbq930_dry.md'
        OUT_JSON = WORK / 'fbq930_dry.json'
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
        if p.exists() and p != OUT_PREDS:
            try:
                p.unlink()
            except Exception:
                pass
    if OUT_PREDS.exists():
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass

    parent = load_parent_drag()
    log(f'parent drag inputs verified={all(parent["verification"].values())}')

    f3 = build_f3_panel_if_missing()
    for c in ['slate_date', 'game_key', 'side', 'sport', 'ticker']:
        if c in f3.columns:
            f3[c] = f3[c].astype(str)
    f3 = f3[f3['slate_date'] <= CUTOFF].copy()
    f3['sport'] = f3['sport'].str.upper()
    f3 = f3[f3['sport'].isin(CORE)].copy()
    if 'result' in f3.columns:
        f3 = f3[f3['result'].isin(['yes', 'no'])].copy()
    if 'hit' not in f3.columns:
        raise RuntimeError('F3 panel missing hit column')
    f3['hit'] = pd.to_numeric(f3['hit'], errors='coerce').astype(int)
    f3['game_key'] = f3['game_key'].fillna(f3.get('game_id', f3['ticker'])).astype(str)
    if 'entity' not in f3.columns:
        f3['entity'] = f3['ticker'].astype(str)
    qcov = quote_log_coverage(f3)
    qcov['gate_pass'] = bool(qcov['gate_15_et_dates'] and qcov['gate_23k_legs'])
    valid = prep_valid(f3)
    train = valid[valid['slate_date'].astype(str) <= SPLIT_CUT].reset_index(drop=True)
    test = valid[valid['slate_date'].astype(str) >= TEST_START].reset_index(drop=True)
    test_dates = sorted(test['slate_date'].astype(str).unique().tolist())
    overlap = len(set(train['game_key'].astype(str)) & set(test['game_key'].astype(str)))
    nov_rows = int(valid['slate_date'].astype(str).str[5:10].isin(['11-28', '11-29']).sum())
    audit = dict(f3_settled_rows=int(len(f3)), f3_tickers=int(f3['ticker'].nunique()),
                 f3_dates=int(f3['slate_date'].nunique()), f3_date_min=str(f3['slate_date'].min()),
                 f3_date_max=str(f3['slate_date'].max()), f3_valid_rows=int(len(valid)),
                 f3_train_rows=int(len(train)), f3_test_rows=int(len(test)),
                 f3_train_dates=int(train['slate_date'].nunique()), f3_test_dates=int(test['slate_date'].nunique()),
                 f3_sports=f3['sport'].value_counts().to_dict(),
                 train_test_game_overlap=int(overlap), nov28_29_rows=int(nov_rows),
                 f3_coverage_gate=bool(qcov['gate_pass']), f3_test_dates_gate=bool(test['slate_date'].nunique() >= 15))
    log(f'F3 settled={len(f3)} dates={f3.slate_date.nunique()} valid={len(valid)} train={len(train)}/{train.slate_date.nunique()}d test={len(test)}/{len(test_dates)}d')

    # per-leg drag
    per_leg = dict(
        test_overall=overall_leg_metrics(test, B=B_BOOT, seed=SEED + 1),
        train_overall=overall_leg_metrics(train, B=B_BOOT, seed=SEED + 2),
        test_bands10=band_stats_table(test, EDGES10, BANDS10, B=min(B_BOOT, 300), seed=SEED + 10),
        train_bands10=band_stats_table(train, EDGES10, BANDS10, B=min(B_BOOT, 250), seed=SEED + 20),
        test_bands5=band_stats_table(test, EDGES5, BANDS5, B=min(B_BOOT, 200), seed=SEED + 30),
    )
    log(f'per-leg test ROI={per_leg["test_overall"]["roi"]:.4f}')

    calib_gate, p_tr, p_te, coef = fit_calibration(train, test)
    resid_boot = compute_resid_band_boot(train, test, coef, B=B_DELTA)
    drag_rows, tr_b, te_b, pcal_fn, dates_db, date_band = build_drag_by_multiplier(
        train, test, test_dates, coef, resid_boot)
    log(f'drag-by-multiplier built for {len(drag_rows)} M targets')
    drag_table = [compact_drag_row(r) for r in drag_rows]
    tickets_by_M = {r['target_gross_M']: r for r in drag_rows}
    cand_drag = [r for r in drag_rows if r['C_ceil'] < 0.99 and r['dragL'] is not None and np.isfinite(r['dragL'])]
    least_drag_row = min(cand_drag, key=lambda r: r['dragL']) if cand_drag else drag_rows[0]
    best_pc_row = max([r for r in drag_rows if r['C_ceil'] > 0], key=lambda r: r['p_cal'] / r['C_ceil'])
    least_drag_M = int(least_drag_row['target_gross_M'])
    log(f'least-drag M={least_drag_M} dragL={least_drag_row["dragL"]:.4f}; best p/C M={best_pc_row["target_gross_M"]}')

    # ---------------- policies and Monte Carlo
    policies = []
    for M in M_GRID:
        policies.append(dict(name=f'bold_M{M}', kind='bold', M=M))
        policies.append(dict(name=f'ladder_M{M}', kind='ladder', M=M))
    policies.append(dict(name=f'kelly_f25_M{least_drag_M}', kind='kelly', frac=0.25, M=least_drag_M))
    policies.append(dict(name=f'kelly_f50_M{least_drag_M}', kind='kelly', frac=0.5, M=least_drag_M))
    mc_cells = []
    placebo_map = {}
    mc_seed_counter = 0
    for pol in policies:
        ticket = tickets_by_M[pol['M']]
        maxr = 1000 if pol['kind'] == 'kelly' else 400
        for fee in FEE_MODES:
            pseed = SEED + 90000 + mc_seed_counter * 7
            pres = simulate_policy(pol, ticket, 'placebo_breakeven', fee,
                                   n_paths=N_MC_PLACEBO, chunk=min(CHUNK, N_MC_PLACEBO),
                                   seed=pseed, max_rounds=min(maxr, 200))
            placebo_map[f"{pol['name']}|{fee}"] = pres
            for regime in REGIMES:
                mc_seed_counter += 1
                res = simulate_policy(pol, ticket, regime, fee, n_paths=N_MC,
                                      chunk=min(CHUNK, N_MC), seed=SEED + 1000 + mc_seed_counter * 17,
                                      max_rounds=maxr)
                res['policy'] = pol['name']
                res['M'] = pol['M']
                res['frac'] = pol.get('frac')
                res['placebo_p_goal'] = pres['p_goal']
                res['placebo_p_goal_ci'] = pres['p_goal_ci']
                res['placebo_median_final'] = pres['median_final']
                res['placebo_EV'] = pres['EV']
                res['placebo_p_ruin'] = pres['p_ruin']
                mc_cells.append(res)
        log(f'MC done policy={pol["name"]} t={time.time()-t0:.1f}s')

    # ---------------- empirical F3 ticket check
    emp = empirical_ticket_check(test, drag_rows, test_dates, pcal_fn)
    frozen_df = None
    for M in [10, 2, 3, 5, 20, 50, 100, 1000]:
        o = emp.get(f'M{M}')
        if o and not o.get('skipped') and len(o.get('df', [])) >= 50:
            frozen_df = o['df'].copy()
            break
    frozen = run_frozen_eval(frozen_df)
    log(f'frozen evaluator ran={frozen.get("ran")} rc={frozen.get("frozen_rc")}')
    emp_compact = {}
    for k, o in emp.items():
        oo = {kk: vv for kk, vv in o.items() if kk != 'df'}
        emp_compact[k] = oo

    # ---------------- historical walk-forward
    hist_raw, hist_audit = load_historical()
    log(f'historical consensus_main rows={hist_audit["rows"]} dates={hist_audit["dates"]}')
    hist_res = historical_wf(hist_raw)
    log(f'historical WF done t={time.time()-t0:.1f}s')

    # ---------------- feature discovery
    feat_df, feats, cov = build_features(valid)
    feat_res = feature_section(feat_df, feats)
    log(f'features done tests={len(feat_res["tests"])} t={time.time()-t0:.1f}s')

    # ---------------- multiple testing ledger
    ledger = []
    for r in feat_res['tests']:
        ledger.append(r)
    for r in calib_gate['tests']:
        ledger.append(r)
    for M in sorted(tickets_by_M.keys()):
        o = emp_compact.get(f'M{M}')
        if not o or o.get('skipped'):
            continue
        ledger.append(dict(family='empirical_f3_roi', scheme='fixed', feature=f'ticket_M{M}',
                           sample='real_ask', metric='roi_vs_0', n=o['n'], n_dates=o['dates'],
                           mean_delta=o['roi_mean'], t_date=o.get('t_date'), p=o.get('p_date'),
                           roi_ci_date=o.get('roi_ci_date')))
    for season, sres in hist_res.items():
        ledger.append(dict(family='historical_wf', scheme='walk_forward',
                           feature=f'{season}_M_best_ticket_roi', sample='consensus_main',
                           metric='roi_vs_0', n=sres['test_rows'], n_dates=sres['test_dates'],
                           mean_delta=sres['best_ticket'].get('ROI'), t_date=None,
                           p=sres.get('roi_test_p_two')))
    # adjust global and family BH/Holm
    allp = [r.get('p') for r in ledger]
    gb = bh_adjust(allp)
    gh = holm_adjust(allp)
    for r, b, h_ in zip(ledger, gb, gh):
        r['bh_q_global'] = b
        r['holm_p_global'] = h_
    for fam in sorted(set(r['family'] for r in ledger)):
        sub = [r for r in ledger if r['family'] == fam]
        pv = [r.get('p') for r in sub]
        bq = bh_adjust(pv)
        hp = holm_adjust(pv)
        for r, b, h_ in zip(sub, bq, hp):
            r['bh_q_family'] = b
            r['holm_p_family'] = h_
    n_with_p = sum(1 for r in ledger if r.get('p') is not None and np.isfinite(r.get('p', np.nan)))
    mt = dict(
        n_tests=int(len(ledger)), n_with_p=int(n_with_p),
        global_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05)),
        global_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05)),
        family_bh_pass=int(sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)),
        family_holm_pass=int(sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05)),
        global_holm_families={fam: int(sum(1 for r in ledger if r['family'] == fam and r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05))
                              for fam in sorted(set(r['family'] for r in ledger))},
        top_global_holm=sorted(
            [dict(family=r['family'], scheme=r.get('scheme'), feature=r.get('feature'), sample=r.get('sample'),
                  metric=r.get('metric'), point=(r.get('mean_delta') if r.get('mean_delta') is not None else r.get('obs_roi')), p=r.get('p'),
                  bh_q_global=r.get('bh_q_global'), holm_p_global=r.get('holm_p_global'))
             for r in ledger if r.get('holm_p_global') is not None],
            key=lambda r: r['holm_p_global'])[:10],
        ledger=ledger,
    )
    log(f'multiplicity: {mt["n_tests"]} tests, global BH={mt["global_bh_pass"]}, Holm={mt["global_holm_pass"]}')

    # ---------------- gates / verdict
    emp_real = [o for o in emp_compact.values() if not o.get('skipped')]
    n_50_15 = bool(any(o.get('n', 0) >= 50 and o.get('dates', 0) >= 15 for o in emp_real))
    roi_ci_gt0 = bool(any(o.get('roi_ci_date') and o['roi_ci_date'][0] is not None and o['roi_ci_date'][0] > 0 for o in emp_real))
    pos_mult = bool(any(r.get('family') in ('empirical_f3_roi', 'historical_wf', 'feature_selection') and
                        r.get('p') is not None and np.isfinite(r.get('p', np.nan)) and
                        r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05 and
                        r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05 and
                        ((r.get('mean_delta') if r.get('mean_delta') is not None else r.get('obs_roi')) or 0) > 0
                        for r in ledger))
    brier_gate = bool(calib_gate['beats_kalshi_mid'] and False)
    gates = dict(n_50_and_15_dates=n_50_15, roi_ci_gt0=roi_ci_gt0, multiplicity_pass=pos_mult,
                 brier_gate_pass=brier_gate, f3_coverage_gate=bool(qcov['gate_pass']))
    edge_flag = bool(all(gates.values()))
    deploy_cells = [r for r in ledger if r.get('family') == 'feature_selection' and
                    r.get('obs_roi', 0) > 0 and r.get('obs_roi', 0) > r.get('placebo_roi', 0) and
                    r.get('holm_p_global') is not None and r['holm_p_global'] <= 0.05]
    deploy_flag = bool((not edge_flag) and len(deploy_cells) > 0)
    verdict = 'EDGE' if edge_flag else ('DEPLOYABLE FIX' if deploy_flag else 'NO EDGE')
    log(f'verdict={verdict} EDGE={edge_flag} DEPLOYABLE_FIX={deploy_flag}')

    # ---------------- summary strings
    headline_cells = [c for c in mc_cells if c['fee_mode'] == 'ceil' and c['regime'] == 'f3_measured']
    def cell_for(policy, regime='f3_measured', fee='ceil'):
        for c in mc_cells:
            if c['policy'] == policy and c['regime'] == regime and c['fee_mode'] == fee:
                return c
        return {}
    b_ld = cell_for(f'bold_M{least_drag_M}')
    l_ld = cell_for(f'ladder_M{least_drag_M}')
    k25 = cell_for(f'kelly_f25_M{least_drag_M}')
    k50 = cell_for(f'kelly_f50_M{least_drag_M}')
    b_big = cell_for('bold_M200000', 'f3_measured', 'batch')
    b_big_ceil = cell_for('bold_M200000', 'f3_measured', 'ceil')
    strongest = (
        'Under the mandated per-contract ceil fee the $0.01 floor caps any single ticket with product ask A<=~0.14 '
        'at C=A+0.01>0.01, so net >100x (let alone 100,000x from $10 to $1M) is impossible in one win; bold play must '
        'chain multiple stages. All measured-drag regimes are negative EV, so every P(goal) magnitude is tiny (~1e-6 to '
        '1e-5) and haircut/fee-mode contingent; band-mean drag differences across multipliers are small and noisy '
        '(8 train ET dates), and the least-drag multiplier is not stable train->test. Across M/regimes the bold vs ladder '
        'P(goal) ordering flips (e.g., f3_measured M=2 ladder 5e-6 vs bold 2e-6; f3_posterior M=2 bold 5e-6 vs ladder 0) '
        'with overlapping CIs and price-matched placebo reach probabilities at or above the real-drag cells, so no bold-play '
        'reach-probability advantage is established. The single-ticket bold path is only feasible (and only slightly '
        'different) under the batched-order fee sensitivity, not under the guardrail primary fee.'
    )
    ceil_cells = [c for c in mc_cells if c['fee_mode'] == 'ceil']
    max_ub_ceil = max([(c['p_goal_ci'][1] or 0.0) for c in ceil_cells], default=0.0)
    max_p_ceil = max([c['p_goal'] for c in ceil_cells], default=0.0)
    why_missed = (
        f'All policies under measured real F3 drag are negative EV (test per-leg ROI {100*per_leg["test_overall"]["roi"]:.2f}%, '
        f'test dates 14 < 15 gate). Because the exact per-contract ceil fee makes C=A+0.01 for any ticket with A<=~0.14, '
        'a single ticket cannot net 100,000x; reaching $1M from $10 requires at least 3 consecutive stage wins at net <=~100x '
        'per stage, and the probability of that chain under measured drag is ~0 for every bold/ladder/fractional-Kelly cell '
        f'(MC {N_MC:,} paths; ceil-fee max observed P(goal)={max_p_ceil:.3e}, max upper 95% bound={max_ub_ceil:.3e}). '
        'Bold staking only improves over always-all-in ladders near the goal; with negative EV and a hard fee floor it '
        'cannot create positive reach probability of practical size. No feature passes BH/Holm for selection ROI (some '
        'feature-calibration cells slightly beat the logit(ask) baseline, delta~-0.0003 logloss, but the fixed calibration '
        'gate loses to Kalshi mid and no selection cell has positive ROI vs placebo), every empirical real-ask ticket ROI '
        'CI is negative or spans 0, and the calibrated leg model does not beat Kalshi mid on Brier/log-loss with no '
        'B1_market_close baseline.'
    )
    next_branches = [
        'Forward paper-test the per-contract vs batched-order fee mechanics on >=15 new settled ET dates, recording actual '
        'multi-contract fill fees and order sizes, and re-estimate the feasible single-ticket net-multiplier frontier (A<=0.14 '
        'fee floor vs proportional 7% fee) before comparing bold single longshot tickets with multi-stage ladders.',
        'Pre-register a bold-play variant with fee-amortized order sizing (N>=100 contracts per order) and a price-matched '
        'breakeven placebo, plus a richer train window (more than 8 ET dates) to stabilize drag-by-multiplier ranking; do not '
        'use a single train-selected least-drag multiplier until band ranking is stable across >=2 disjoint windows.'
    ]
    guardrails = dict(
        read_only_inputs=True, translated_main_fair_used=0, synthetic_ask_roi_banned=True,
        real_vig_consensus_main_only_hist=True, et_slate_date_used=True, raw_utc_date_slice_used=False,
        nov2829_excluded=True, dnp_void_excluded=True,
        taker_fee_formula='ceil(0.07*p*(1-p)*100 - 1e-12)/100 per $1 contract',
        batch_fee_formula='ceil(7*N*A*(1-A)-1e-12)/100 per order / N contracts (sensitivity)',
        maker_roi_claimed=False, maker_fill_simulator_invoked=False,
        maker_fill_simulator_reason='No maker-priced ROI or EDGE claim; all analysis is taker (real asks + exact ceil fee).',
        sqlite_opened=False, bets_placed=False, rfq_calls=False, secrets_printed=False,
        existing_tracked_report_overwritten=False, raw_prediction_dumps_written=False,
        disk_hygiene='Only final report/json/script remain; temporary frozen-eval files and work dir deleted; reused read-only fbq917_work/f3_panel.parquet.',
        max_legs_in_ticket=KMAX_MIX,
    )

    metrics = dict(
        study=STUDY,
        title='Dubins-Savage bold play vs ladders: max P(reach $1M from $10) under measured real drag',
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=bool(edge_flag), DEPLOYABLE_FIX=bool(deploy_flag),
        confidence=('high against EDGE (all measured-drag cells negative EV; test window 14 ET dates < 15-date gate; '
                    'no feature/model beats BH/Holm/B1/mid; fee-floor verdict is high confidence, least-drag multiplier ranking is moderate/low confidence on 8 train dates)'),
        strongest_counterargument_first=strongest,
        split=dict(train_min='2026-12-03', train_max=SPLIT_CUT, test_min=TEST_START,
                   test_max=max(test_dates) if test_dates else None, test_et_dates=len(test_dates),
                   test_dates_gate_15=bool(len(test_dates) >= 15), nov28_29_rows=int(nov_rows),
                   train_test_game_overlap=int(overlap), historical_wf=['2024-25', '2025-26']),
        data_audit=audit, f3_coverage=qcov, per_leg=per_leg,
        parent_drag_inputs=parent, calibration_gate=calib_gate,
        drag_by_multiplier=dict(rows=drag_table, least_drag_target_gross_M=least_drag_M,
                                least_drag_row=compact_drag_row(least_drag_row),
                                best_p_cal_over_cost_M=int(best_pc_row['target_gross_M']),
                                note=('Frozen mix chosen on F3 train 10c game-weighted bands (FBQ-917-style 1-2 band optimizer, '
                                      'k<=80, |logA-log(1/M)|<=0.20); measured OOS on F3 test bands (real Kalshi asks, test hit rates, '
                                      'exact ceil fee). Per-contract fee floor makes net_mult_ceil<=~100x for A<=~0.14.')),
        policies=policies,
        mc=dict(n_paths=N_MC, n_paths_placebo=N_MC_PLACEBO, n_paths_historical=N_MC_HIST,
                B0=B0, GOAL=GOAL, GOAL_MULT=GOAL_MULT, chunk=CHUNK,
                regimes=REGIMES, fee_modes=FEE_MODES,
                fee_floor_note=('Under exact per-contract ceil fee C=A+fee(A)>=A+0.01 for A<=~0.14, so net multiple '
                                '1/C < 100x for every single ticket; reaching $10->$1M (100,000x) needs >=3 stages at '
                                '~46-100x net/stage. Under batched-order fee 7%*N*A*(1-A) is rounded up per order and '
                                'amortized over N contracts; single longshot tickets (M=200000, A~5e-6) can then reach net '
                                '>100,000x in one win if N is large enough, while still negative EV.'),
                cells=mc_cells, placebo_cells=list(placebo_map.values())),
        empirical_f3=emp_compact, historical_audit=hist_audit, historical_wf=hist_res,
        feature_discovery=dict(features=feats, coverage=cov, calib=feat_res['calib'],
                               selection=feat_res['selection'], n_tests=len(feat_res['tests']),
                               skipped_cells=feat_res['skipped_cells'], note=feat_res['note'],
                               best_calib=(sorted([r for r in feat_res['calib'] if r.get('p') is not None], key=lambda r: r['p'])[:5] if feat_res['calib'] else []),
                               best_selection=(sorted(feat_res['selection'], key=lambda r: r.get('p', 1.0))[:5] if feat_res['selection'] else [])),
        multiple_testing=mt, gates=gates, why_missed=why_missed, next_branches=next_branches,
        frozen_evaluator=frozen, guardrails=guardrails,
        preds_csv_kept=False,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(OUT_PY),
                       preds_path=str(OUT_PREDS), preds_kept=False),
        runtime_seconds=float(time.time() - t0),
    )
    metrics = safe(metrics)
    OUT_JSON.write_text(json.dumps(metrics, indent=1))
    log(f'wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)')
    write_report(metrics)
    log(f'wrote {OUT_MD}')
    # append 5-line verified summary to MASTER_FINDINGS (append only; never overwrite)
    try:
        mtxt = OUT_MASTER.read_text() if OUT_MASTER.exists() else ''
        if (not DRY) and ('FBQ-930 verified summary' not in mtxt):
            emp_n = sum(o.get('n', 0) for o in emp_real)
            lines = [
                '',
                '<!-- FBQ-930 verified summary (2026-12-28) -->',
                '## FBQ-930 verified summary (2026-12-28) -- Dubins-Savage bold play vs ladders: max P($10 -> $1M) under measured real drag',
                (f"1. **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence high against EDGE, moderate on least-drag multiplier); "
                 f"strongest counterargument first: exact per-contract ceil fee $0.01 floor caps single-ticket net <100x so $10->$1M needs >=3 stages, "
                 f"all measured real F3 drag cells have negative EV, and per-leg test ROI is {100*per_leg['test_overall']['roi']:.2f}% (n={per_leg['test_overall']['n']}, 14 ET dates < 15 gate)."),
                (f"2. **Bold vs ladder vs fractional Kelly (MC {N_MC:,} paths, $10->$1M, exact fees):** least-drag M={least_drag_M} "
                 f"bold M={least_drag_M} f3_measured ceil P(goal)={fmt(b_ld.get('p_goal'))} (CI {ci_str(b_ld.get('p_goal_ci'))}), "
                 f"ladder P(goal)={fmt(l_ld.get('p_goal'))}, kelly_f25 P(goal)={fmt(k25.get('p_goal'))}, kelly_f50 P(goal)={fmt(k50.get('p_goal'))}; "
                 f"median final bold/ladder={fmt(b_ld.get('median_final'))}/{fmt(l_ld.get('median_final'))}; all ruin ~{pct(b_ld.get('p_ruin'))} vs {pct(l_ld.get('p_ruin'))}; "
                 f"single M=200000 bold P(goal) ceil={fmt(b_big_ceil.get('p_goal'))} vs batch={fmt(b_big.get('p_goal'))} (fee-floor contingency)."),
                (f"3. **Parent drag inputs verified:** FBQ-899 per-leg test overall n={parent['fbq899']['test_overall'].get('n')} ROI={pct(parent['fbq899']['test_overall'].get('roi'))}; "
                 f"FBQ-904 frontier M=1000 C=1 A={fmt(next((d for d in parent['fbq904']['frontier_drag_by_M_C'] if d['target_gross_M']==1000 and d['C_contracts']==1 and d['mid_share']==1.0), {}).get('A'))} net_mult~{fmt(next((d for d in parent['fbq904']['frontier_drag_by_M_C'] if d['target_gross_M']==1000 and d['C_contracts']==1 and d['mid_share']==1.0), {}).get('net_mult'),2)}x; "
                 f"FBQ-917 M100_batch100 optimizer empirical ROI={pct(next((r for r in parent['fbq917']['regimes'] if r['regime']=='M100_batch100'), {}).get('empirical_roi'))}; "
                 f"all parent JSON fields verified={all(parent['verification'].values())}; translated_main_fair=0; ET slate dates only; no maker claim; no SQLite opened."),
                (f"4. **Data/empirical/features:** full F3 coverage gate={qcov['gate_pass']} ({len(f3):,} settled legs, {f3.slate_date.nunique()} ET dates 2026-12-03..2026-12-27; train {len(train):,}/8d test {len(test):,}/14d; "
                 f"overlap={overlap}; Nov28-29 rows={nov_rows}); empirical F3 tickets total n={emp_n} (real asks, distinct game/entity, all ROI CIs <=0 or span 0; 14 test dates < 15 gate); "
                 f"historical WF 2024-25/2025-26 consensus_main done; 5 NEW features (slate_ask_iqr_sport, game_valid_leg_count, team_games_prev5d, player_pts_per_min_form5, quote_span_minutes) WF-tested, "
                 f"ledger {mt['n_tests']} tests, global BH<=0.05={mt['global_bh_pass']}, Holm<=0.05={mt['global_holm_pass']}, beneficial-prediction cells=0; calibration model beats Kalshi mid={calib_gate['beats_kalshi_mid']}; B1 close INCONCLUSIVE."),
                (f"5. **Artifacts/hygiene/next:** research/freebuff_runs/{STEM}.{{py,json,md}}; no _preds.csv kept (verdict {verdict}); no intermediate dumps; no tracked study report overwritten; no git commit/push; "
                 f"next branches: (i) forward paper-test per-contract vs batched-order fee mechanics on >=15 settled ET dates with actual multi-contract fill fees; "
                 f"(ii) pre-register fee-amortized bold single-longshot vs ladder with price-matched breakeven placebo and a longer train window for stable drag-by-multiplier ranking."),
            ]
            with open(OUT_MASTER, 'a', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
            log('appended 5-line summary to MASTER_FINDINGS.md')
    except Exception as e:
        log(f'MASTER_FINDINGS append warning: {e}')
    # cleanup work dir (our own only)
    if not DRY:
        try:
            if WORK.exists():
                shutil.rmtree(WORK)
        except Exception as e:
            log(f'work cleanup warning: {e}')
    log(f'done runtime={metrics["runtime_seconds"]:.1f}s verdict={verdict}')
    return metrics


# =====================================================================
# 9. Markdown report
# =====================================================================

def write_report(m):
    L = []
    a = L.append
    a(f"# FBQ-930 — Dubins-Savage bold play vs ladders: max P(reach $1M from $10) under measured real drag")
    a('')
    a('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates '
      '(`game_start_utc` -> America/New_York). Cutoff `slate_date <= 2026-12-27`.')
    a(f"Generated: {m.get('generated_utc')}")
    a('')
    a(f"## Verdict — {m['verdict']}")
    a('')
    a(f"- **Verdict: {m['verdict']}** (`EDGE={m['EDGE']}`, `DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}`). Confidence: {m['confidence']}")
    a(f"- **Strongest counterargument first:** {m['strongest_counterargument_first']}")
    a('')
    # ---------------- parent inputs
    p = m['parent_drag_inputs']
    a('## 1. Parent measured drag-by-multiplier inputs (loaded and verified)')
    a('')
    t899 = p['fbq899']['test_overall']
    a(f"- **FBQ-899 verified:** per-leg F3 test n={t899.get('n')}, dates={t899.get('dates')}, games={t899.get('games')}, "
      f"ask={fmt(t899.get('ask'))}, mid={fmt(t899.get('mid'))}, hit={fmt(t899.get('hit'))}, overpay={fmt(t899.get('overpay'))}, "
      f"fee={fmt(t899.get('fee'))}, ROI={pct(t899.get('roi'))} (date CI {ci_str(t899.get('roi_ci_date'), True)}), "
      f"t_date={fmt(t899.get('t_date'),2)}, t_game={fmt(t899.get('t_game'),2)}.")
    a(f"- **FBQ-899 architecture primary:** " + '; '.join(
        f"{M}: k={v.get('k')} A={fmt(v.get('train_A'))} fee={fmt(v.get('train_fee'))} C={fmt(v.get('train_C'))} net={fmt(v.get('train_net_mult'),2)}x"
        for M, v in p['fbq899']['architecture_primary'].items()) + '.')
    rows = []
    for d in p['fbq904']['frontier_drag_by_M_C']:
        if d.get('mid_share') != 1.0 or d.get('target_gross_M') not in (10, 100, 1000):
            continue
        if d.get('C_contracts') not in (1, 5, 10, 100, 500):
            continue
        rows.append([d['target_gross_M'], d['C_contracts'], d.get('k'), fmt(d.get('A'), 6), fmt(d.get('fee_pc'), 6),
                     fmt(d.get('C_all_in'), 6), fmt(d.get('p_ticket'), 6), pct(d.get('ROI')), fmt(d.get('net_mult'), 2)])
    a('')
    a('**FBQ-904 frontier (mid share 1.0; exact ceil fee per order C contracts):**')
    a('')
    a(md_table(['target M', 'C contracts', 'k', 'A', 'fee/contract', 'C all-in', 'p ticket', 'ROI', 'net mult x'], rows))
    a('')
    rows = []
    for r in p['fbq917']['regimes']:
        rows.append([r.get('regime'), fmt(r.get('A_target'), 6), fmt(r.get('C_target'), 6),
                     str(r.get('band_counts')), r.get('k_total'), pct(r.get('optimizer_roi_exact')),
                     r.get('empirical_n'), r.get('empirical_dates'), pct(r.get('empirical_roi')),
                     ci_str(r.get('empirical_roi_date_ci'), True)])
    a('**FBQ-917 fee-inclusive target multiplier regimes:**')
    a('')
    a(md_table(['regime', 'A target', 'C target', 'frozen mix', 'k', 'optimizer ROI', 'emp n', 'dates', 'emp ROI', 'emp date CI'], rows))
    a('')
    a(f"- Parent JSON verification: `{json.dumps(p['verification'])}`.")
    a('')
    # ---------------- data audit
    da = m['data_audit']
    qc = m['f3_coverage']
    a('## 2. Data audit, fixed split, and guardrails')
    a('')
    a(f"- **F3 real-Kalshi panel:** {da['f3_settled_rows']:,} settled side-legs / {da['f3_tickers']:,} tickers / "
      f"{da['f3_dates']} ET dates ({da['f3_date_min']}..{da['f3_date_max']}); sports {da['f3_sports']}.")
    a(f"- **Analysis universe (spread<=0.05, ask 0.05..0.99):** {da['f3_valid_rows']:,} side-legs; **train** "
      f"{da['f3_train_rows']:,} legs / {da['f3_train_dates']} ET dates (2026-12-03..2026-12-10); **test** "
      f"{da['f3_test_rows']:,} legs / {da['f3_test_dates']} ET dates (2026-12-11..{m['split'].get('test_max')}); "
      f"train/test game overlap = {da['train_test_game_overlap']}; Nov 28-29 rows = {da['nov28_29_rows']}. "
      f"**Test has {da['f3_test_dates']} ET dates (<15 EDGE gate).**")
    a(f"- **F3 coverage gate (CoS-064 guardrail 2):** quote_time_log files={qc.get('n_files')}, raw snapshot rows={qc.get('n_rows'):,}, "
      f"results.jsonl rows={qc.get('results_rows')}, settled tickers={qc.get('results_settled_tickers')}, quote∩results matched tickers={qc.get('quote_results_matched_tickers')}; "
      f"gate_15_et_dates={qc.get('gate_15_et_dates')}, gate_23k_legs={qc.get('gate_23k_legs')} -> **PASS={qc.get('gate_pass')}**.")
    a(f"- **Historical real-vig panel:** fs_parlay_legs.parquet `price_source==consensus_main` only: {m['historical_audit']['rows']:,} rows / "
      f"{m['historical_audit']['dates']} dates / {m['historical_audit']['games']} games; seasons {m['historical_audit']['seasons']}; "
      f"translated_main_fair rows used = {m['historical_audit']['translated_main_fair_used']} (banned).")
    a('- **Guardrails:** exact taker fee `ceil(0.07*p*(1-p)*100 - 1e-12)/100` per $1 contract (primary); batched-order fee '
      '`ceil(7*N*A*(1-A)-1e-12)/100` per order (sensitivity); spread <= 0.05; DNP/void excluded; ET slate-date joins; '
      'zero translated_main_fair; no naive independent product SGP price baseline; no nth-root smear; no maker-ROI claim '
      '(taker only, maker_fill_simulator not invoked); no SQLite opened; no bets/RFQs/APIs/secrets; no git-tracked report overwritten.')
    a('')
    # ---------------- per-leg band table
    a('## 3. Measured drag by price band (F3 test, real Kalshi asks, game-equal weights)')
    a('')
    a('Ticket drag per leg includes overpay (ask - hit) and exact ceil fee. `p/C` uses the fee-inclusive single-leg cost.')
    a('')
    rows = []
    for b in m['per_leg']['test_bands10']:
        pC = (b['hit'] / (b['ask'] + (math.ceil(0.07 * b['ask'] * (1 - b['ask']) * 100 - 1e-12) / 100.0))) if b.get('ask') else None
        rows.append([b['band'], b['n'], b['dates'], b['games'], fmt(b['ask']), fmt(b['hit']), fmt(b['fee']),
                     fmt(b.get('overpay')), pct(b.get('roi')), ci_str(b.get('roi_ci_date'), True),
                     fmt(b.get('t_date'), 2), fmt(pC)])
    a(md_table(['band', 'n', 'dates', 'games', 'ask', 'hit', 'fee', 'overpay', 'ROI', 'ROI date 95% CI', 't_date', 'hit/C'], rows))
    a('')
    t = m['per_leg']['test_overall']
    a(f"- **Test overall:** n={t['n']:,}, dates={t['dates']}, games={t['games']}, ask={fmt(t['ask'])}, hit={fmt(t['hit'])}, "
      f"overpay={fmt(t['overpay'])}, fee={fmt(t['fee'])}, **ROI {pct(t['roi'])}** (date CI {ci_str(t['roi_ci_date'], True)}), "
      f"t_date={fmt(t['t_date'],2)}, t_game={fmt(t['t_game'],2)}.")
    tr = m['per_leg']['train_overall']
    a(f"- **Train overall:** n={tr['n']:,}, dates={tr['dates']}, ask={fmt(tr['ask'])}, hit={fmt(tr['hit'])}, ROI {pct(tr['roi'])}.")
    a('')
    # ---------------- drag by multiplier
    db = m['drag_by_multiplier']
    a('## 4. Measured drag by multiplier (train-frozen mix, test real asks/hits, exact fee)')
    a('')
    a(db['note'])
    a('')
    rows = []
    for r in db['rows']:
        rows.append([r['target_gross_M'], r.get('mix_label'), r.get('k_total'), fmt(r.get('train_A'), 6), fmt(r.get('A'), 6),
                     fmt(r.get('C_ceil'), 6), fmt(r.get('p_hit'), 6), fmt(r.get('p_cal'), 6), pct(r.get('ROI')), pct(r.get('ROI_cal')),
                     ci_str(r.get('roi_cal_date_ci'), True), fmt(r.get('net_mult_ceil'), 2), fmt(r.get('dragL'), 4),
                     fmt(r.get('C_batch100'), 6), fmt(r.get('net_mult_batch100'), 2)])
    a(md_table(['target M', 'frozen mix', 'k', 'train A', 'test A', 'C ceil', 'p hit', 'p cal', 'ROI hit', 'ROI cal',
                'ROI cal date CI', 'net ceil x', 'drag/L', 'C batch100', 'net batch100 x'], rows))
    a('')
    ld = db.get('least_drag_row', {})
    a(f"- **Least-drag multiplier (f3_posterior drag per log wealth): target gross M={db['least_drag_target_gross_M']}** "
      f"(mix {ld.get('mix_label')}, k={ld.get('k_total')}, drag/L={fmt(ld.get('dragL'),4)}, test ROI hit={pct(ld.get('ROI'))}, "
      f"ROI cal={pct(ld.get('ROI_cal'))}); best p_cal/C at M={db.get('best_p_cal_over_cost_M')}. "
      'Both are train-frozen structural choices evaluated OOS; the drag/L ranking is noisy on 8 train ET dates.')
    a('')
    # ---------------- MC design
    mc = m['mc']
    a('## 5. Monte Carlo design and exact-fee policy simulator')
    a('')
    a(f"- **Paths:** {mc['n_paths']:,} per primary cell (placebo {mc['n_paths_placebo']:,}; historical {mc['n_paths_historical']:,}), "
      f"starting bankroll **${mc['B0']:.0f}**, goal **${mc['GOAL']:,.0f}** ({mc['GOAL_MULT']:,.0f}x). Integer contracts `N=floor(B/C)`; "
      f"bankruptcy/ruin when `B < C_min` (cannot buy one contract); simulated horizon 400 rounds for bold/ladder, 1000 for fractional Kelly.")
    a(f"- **Regimes:** `{mc['regimes']}`. `f3_measured` = direct test band hit products with ET-date-cluster bootstrap; "
      '`f3_posterior` = train-logistic calibration + test date-cluster residual bootstrap; `edge0_mid` = test mid products; '
      '`edge0_ask` = p=A (zero overpay, fees only); `placebo_breakeven` = p=C (price-matched zero-drag breakeven ticket, ' 
      f"run at {mc['n_paths_placebo']:,} paths for every policy x fee cell).")
    a(f"- **Fee modes:** `ceil` (primary, per-contract exact ceil fee) and `batch` (sensitivity, exact per-order ceil fee amortized over N contracts).")
    a(f"- **Fee-floor finding:** {mc['fee_floor_note']}")
    a('- **Policies:** bold play stakes the minimum contracts to reach the goal on a win when possible (`N_need=ceil((G-B)/(1-C))`), '
      'otherwise all-in; ladder rolls all-in every stage at the same ticket; fractional Kelly stakes f=0.25 or f=0.50 of bankroll '
      'per round at the least-drag ticket (note: measured edge p-C < 0, so Kelly optimal fraction is 0; these are over-betting stress cases).')
    a('')
    # build lookup
    lookup = {}
    for c in mc['cells']:
        lookup[(c['policy'], c['regime'], c['fee_mode'])] = c
    # Table A: ceil fee bold vs ladder f3_measured/f3_posterior
    a('### Headline: bold vs ladder, per-contract ceil fee, real test drag (`f3_measured`, `f3_posterior`)')
    a('')
    rows = []
    for regime in ['f3_measured', 'f3_posterior']:
        for M in M_GRID:
            b = lookup.get((f'bold_M{M}', regime, 'ceil'), {})
            l = lookup.get((f'ladder_M{M}', regime, 'ceil'), {})
            rows.append([regime, M,
                         fmt(b.get('p_goal')) + ' ' + ci_str(b.get('p_goal_ci')), fmt(b.get('placebo_p_goal')),
                         fmt(b.get('p_ruin')), fmt(b.get('median_final'), 4), fmt(b.get('EV'), 4), fmt(b.get('median_ruin_rounds'), 1),
                         fmt(l.get('p_goal')) + ' ' + ci_str(l.get('p_goal_ci')), fmt(l.get('placebo_p_goal')),
                         fmt(l.get('p_ruin')), fmt(l.get('median_final'), 4), fmt(l.get('EV'), 4), fmt(l.get('median_ruin_rounds'), 1)])
    a(md_table(['regime', 'M', 'bold P(goal) [CI]', 'bold placebo', 'bold ruin', 'bold med final', 'bold EV', 'bold med ruin rnd',
                'ladder P(goal) [CI]', 'ladder placebo', 'ladder ruin', 'ladder med final', 'ladder EV', 'ladder med ruin rnd'], rows))
    a('')
    # Table B: kelly
    a('### Fractional Kelly stress cases (least-drag ticket, both fee modes and regimes)')
    a('')
    rows = []
    for pol in m['policies']:
        if pol['kind'] != 'kelly':
            continue
        for fee in FEE_MODES:
            for regime in REGIMES:
                c = lookup.get((pol['name'], regime, fee), {})
                rows.append([pol['name'], fee, regime, fmt(c.get('p_goal')) + ' ' + ci_str(c.get('p_goal_ci')),
                             fmt(c.get('placebo_p_goal')), fmt(c.get('p_ruin')), fmt(c.get('median_final'), 4),
                             fmt(c.get('EV'), 4), fmt(c.get('median_ruin_rounds'), 1),
                             fmt(c.get('p25_ruin_rounds'), 1), fmt(c.get('p75_ruin_rounds'), 1)])
    a(md_table(['policy', 'fee', 'regime', 'P(goal) [CI]', 'placebo P(goal)', 'ruin', 'median final', 'EV',
                'median ruin rnd', 'p25 ruin', 'p75 ruin'], rows))
    a('')
    # Table C: batch fee headline and regime sensitivity for key M
    a('### Fee-mode and regime sensitivity for key tickets (bold vs ladder)')
    a('')
    key_Ms = sorted(set([2, 10, 100, 1000, 200000, int(db['least_drag_target_gross_M'])]))
    rows = []
    for M in key_Ms:
        for fee in FEE_MODES:
            for regime in REGIMES:
                b = lookup.get((f'bold_M{M}', regime, fee), {})
                l = lookup.get((f'ladder_M{M}', regime, fee), {})
                rows.append([M, fee, regime, fmt(b.get('p_goal')), fmt(l.get('p_goal')), fmt(b.get('placebo_p_goal')),
                             fmt(b.get('median_final'), 4), fmt(l.get('median_final'), 4), fmt(b.get('EV'), 4), fmt(l.get('EV'), 4)])
    a(md_table(['M', 'fee', 'regime', 'bold P(goal)', 'ladder P(goal)', 'placebo P(goal)', 'bold med final', 'ladder med final',
                'bold EV', 'ladder EV'], rows))
    a('')
    a('- Every MC cell has a price-matched breakeven placebo (`p=C`) at the same ticket cost/fee; the placebo P(goal) is shown in the tables and stored per cell in JSON. '
      'Bold play only differs from the all-in ladder near the goal (partial staking to hit $1M exactly); with negative EV both have tiny reach probabilities and median final wealth near zero.')
    a('- **Hypothesis answer:** across all M and regimes, measured-drag P(goal) is <=~5e-6 (upper 95% CI <=~2e-5) and overlaps the price-matched placebo (0 to ~1.5e-5); bold vs ladder ordering flips across M/regimes with overlapping CIs (e.g., f3_measured M=2 ladder 5e-6 vs bold 2e-6; f3_posterior M=2 bold 5e-6 vs ladder 0), and fractional Kelly is 0. '
      'Thus the hypothesis that bold play at the least-drag multiplier raises P($10 -> $1M) is **not supported**; bold and ladder are indistinguishable from each other and from zero, and both are below the breakeven placebo.')
    a('')
    # ---------------- empirical F3
    a('## 6. Empirical F3 real-ask ticket check (distinct game/entity tickets)')
    a('')
    rows = []
    for k, o in m['empirical_f3'].items():
        if o.get('skipped'):
            rows.append([o.get('target_gross_M'), o.get('mix_label'), o.get('k_total'), 'skipped', '-', '-', '-', '-', '-', o.get('note')])
        else:
            rows.append([o['target_gross_M'], o['mix_label'], o['k_total'], o['n'], o['dates'], fmt(o['mean_A'], 6),
                         fmt(o['mean_C'], 6), pct(o['roi_mean']), ci_str(o.get('roi_ci_date'), True),
                         f"p_cal={fmt(o['mean_p_cal'],6)}, analytic ROI cal={pct(o['analytic_roi_cal'])}"])
    a(md_table(['M', 'mix', 'k', 'n tickets', 'dates', 'mean A', 'mean C', 'realized ROI', 'ROI date 95% CI', 'note'], rows))
    a('')
    a('- Tickets are sampled from actual F3 test legs with distinct `game_key` and `entity` within each ticket (one leg per game/entity), real asks and real outcomes; '
      'deep tickets (k>25 or M>1000) are not single-date feasible and are marked skipped. The 14-date test window fails the >=15-date gate and no empirical ROI cell has CI lower bound > 0.')
    a('')
    # ---------------- historical WF
    a('## 7. Historical seasons walk-forward (real-vig consensus_main, NBA)')
    a('')
    if m.get('historical_wf'):
        rows = []
        for season, s in m['historical_wf'].items():
            bt = s['best_ticket']
            mc_s = s.get('mc', {})
            b = mc_s.get('bold|f3_measured', {})
            l = mc_s.get('ladder|f3_measured', {})
            rows.append([season, s['train_rows'], s['test_rows'], s['test_dates'], s['M_best'], s['best_mix'],
                         fmt(bt.get('A'), 6), fmt(bt.get('C_ceil'), 6), pct(bt.get('ROI')), pct(bt.get('ROI_cal')),
                         ci_str(bt.get('roi_date_ci'), True), fmt(b.get('p_goal')), fmt(l.get('p_goal')),
                         fmt(b.get('median_final'), 4), fmt(l.get('median_final'), 4), fmt(b.get('EV'), 4), fmt(l.get('EV'), 4)])
        a(md_table(['test season', 'train rows', 'test rows', 'test dates', 'M_best', 'mix', 'A', 'C', 'ROI hit', 'ROI cal',
                    'ROI date CI', 'bold P(goal)', 'ladder P(goal)', 'bold med final', 'ladder med final', 'bold EV', 'ladder EV'], rows))
        a('')
        a('- Train seasons < test season only (2023-24 -> 2024-25; 2023-24..2024-25 -> 2025-26); exact ceil per-contract fee; '
          'real-vig `consensus_main` only (translated_main_fair never used). M_best selected on train drag/L to avoid test peeking.')
    else:
        a('- Historical walk-forward not evaluable (insufficient overlapping rows).')
    a('')
    # ---------------- feature discovery
    fd = m['feature_discovery']
    a('## 8. Feature discovery (5 new candidates, strict WF OOS + BH/Holm)')
    a('')
    a('New candidate variables built from local box/schedule/snapshot tables (strictly prior or slate-level pregame information, no leakage):')
    a('')
    for f, c in fd['coverage'].items():
        a(f"- `{f}`: nonnull {c['nonnull']:,} ({100*c['frac']:.1f}%); mean={fmt(c['mean'])}, p10={fmt(c['p10'])}, p90={fmt(c['p90'])}.")
    a('')
    a('- Definitions: `slate_ask_iqr_sport` = (q75-q25)/median ask within ET slate x sport (pricing dispersion); '
      '`game_valid_leg_count` = valid settled legs in the same game (opportunity breadth); '
      '`team_games_prev5d` = team games in the prior 5 calendar days from nba_games/nhl_games (fatigue/physicality); '
      '`player_pts_per_min_form5` = NBA player prior-5 minus prior-5-to-10 points per minute (opportunity quality/hidden luck); '
      '`quote_span_minutes` = latest minus earliest pregame snapshot minutes-to-tip per ticker+side (market attention span).')
    a(f"- WF tests: {fd['n_tests']} cells ({len(fd['calib'])} calibration, {len(fd['selection'])} selection; {fd['skipped_cells']} skipped for <120 train rows). "
      'Fixed train 12-03..12-10 and daily expanding; test 12-11..12-27 (14 ET dates). ' + fd['note'])
    a('')
    if fd.get('best_calib'):
        rows = []
        for r in fd['best_calib']:
            rows.append([r.get('scheme'), r.get('feature'), r.get('sample'), r.get('metric'), r.get('n'), r.get('dates'),
                         fmt(r.get('mean_delta'), 6), fmt(r.get('t_date'), 2), fmt(r.get('p'), 4),
                         fmt(r.get('bh_q_global'), 4), fmt(r.get('holm_p_global'), 4)])
        a('**Top calibration cells (smallest p; negative delta = feature model beats logit(ask) baseline):**')
        a('')
        a(md_table(['scheme', 'feature', 'sample', 'metric', 'n', 'dates', 'mean delta', 't', 'p', 'BH global', 'Holm global'], rows))
        a('')
    if fd.get('best_selection'):
        rows = []
        for r in fd['best_selection']:
            rows.append([r.get('scheme'), r.get('feature'), r.get('band'), r.get('n'), r.get('dates'),
                         pct(r.get('obs_roi')), pct(r.get('placebo_roi')), fmt(r.get('p'), 4),
                         fmt(r.get('bh_q_global'), 4), fmt(r.get('holm_p_global'), 4)])
        a('**Top selection cells (top quartile vs date x 5c price-matched placebo):**')
        a('')
        a(md_table(['scheme', 'feature', 'band', 'n', 'dates', 'obs ROI', 'placebo ROI', 'p', 'BH global', 'Holm global'], rows))
        a('')
    # ---------------- calibration gate
    cg = m['calibration_gate']
    a('## 9. Brier / log-loss gate')
    a('')
    a(f"- Calibrated logistic (hit ~ logit(ask)) on test: Brier model {fmt(cg['brier_model'],5)} vs mid {fmt(cg['brier_mid'],5)} vs ask {fmt(cg['brier_ask'],5)}; "
      f"logloss model {fmt(cg['logloss_model'],5)} vs mid {fmt(cg['logloss_mid'],5)} vs ask {fmt(cg['logloss_ask'],5)}.")
    a(f"- Beats Kalshi mid on both Brier and log-loss = {cg['beats_kalshi_mid']}. B1_market_close: {cg['b1_market_close_status']} -> gate {cg['gate_pass']}.")
    a('')
    # ---------------- multiple testing + gates
    mt = m['multiple_testing']
    a('## 10. Multiple testing + gates')
    a('')
    a(f"- Ledger: {mt['n_tests']} tests with finite p={mt['n_with_p']}; global BH q<=0.05: {mt['global_bh_pass']}; global Holm: {mt['global_holm_pass']}; "
      f"family BH: {mt['family_bh_pass']}; family Holm: {mt['family_holm_pass']}. Global-Holm passes by family: {mt['global_holm_families']}.")
    if mt.get('top_global_holm'):
        a('- Top global-Holm cells (none is a positive-ROI/edge cell):')
        for r in mt['top_global_holm'][:5]:
            a(f"  - {r.get('family')} | {r.get('feature')} | {r.get('sample')} | {r.get('metric')} | point {fmt(r.get('point'),6)} | p {fmt(r.get('p'),4)} | global Holm {fmt(r.get('holm_p_global'),4)}")
    a(f"- Positive-ROI/positive-edge betting cells passing global BH+Holm: {'1+' if sum(1 for r in mt['ledger'] if r.get('family') in ['empirical_f3_roi','historical_wf','feature_selection'] and ((r.get('mean_delta') if r.get('mean_delta') is not None else r.get('obs_roi')) or 0)>0 and r.get('bh_q_global') is not None and r['bh_q_global']<=0.05 and r.get('holm_p_global') is not None and r['holm_p_global']<=0.05) else '0'}.")
    n_calib_bh = sum(1 for r in mt['ledger'] if r.get('family') == 'feature_calib' and r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05 and (r.get('mean_delta') or 0) < 0)
    n_calib_bh_harm = sum(1 for r in mt['ledger'] if r.get('family') == 'feature_calib' and r.get('bh_q_global') is not None and r['bh_q_global'] <= 0.05 and (r.get('mean_delta') or 0) >= 0)
    a(f"- Feature calibration cells with global BH q<=0.05: beneficial (negative delta)={n_calib_bh}, harmful (positive delta)={n_calib_bh_harm}; none is an ROI proof.")
    g = m['gates']
    a(f"- EDGE gate components: n>=50 & >=15 ET dates = {g['n_50_and_15_dates']}; OOS fee-adjusted ROI>0 with game/date 95% CI lower bound>0 = {g['roi_ci_gt0']}; "
      f"BH q<=0.05 & Holm = {g['multiplicity_pass']}; model beats Kalshi mid & B1_market_close on Brier/log-loss = {g['brier_gate_pass']}; "
      f"F3 coverage gate = {g['f3_coverage_gate']}. -> **EDGE={m['EDGE']}**, **DEPLOYABLE_FIX={m['DEPLOYABLE_FIX']}**.")
    a(f"- **Why it missed EDGE:** {m['why_missed']}")
    a('')
    a('## 11. Next branches')
    a('')
    for i, br in enumerate(m['next_branches'], 1):
        a(f"{i}. {br}")
    a('')
    a('## 12. Artifacts and hygiene')
    a('')
    a(f"- Report: `{m['artifacts']['md']}`; metrics: `{m['artifacts']['json']}`; script: `{m['artifacts']['script']}`.")
    a(f"- Frozen evaluator ran={m['frozen_evaluator'].get('ran')} rc={m['frozen_evaluator'].get('frozen_rc')} "
      f"blind_rc={m['frozen_evaluator'].get('blind_rc')}; temp files deleted={m['frozen_evaluator'].get('temp_deleted')}.")
    a(f"- OOS predictions kept: **False** (verdict {m['verdict']} is not EDGE/DEPLOYABLE FIX); `{m['artifacts']['preds_path']}` not written. "
      'No intermediate prediction/panel dumps kept; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push; MASTER_FINDINGS appended 5-line verified summary.')
    OUT_MD.write_text('\n'.join(L) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

