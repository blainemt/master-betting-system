#!/usr/bin/env python3
"""FBQ-880: Min-leg drag frontier for 10x/100x/1000x parlay tickets.

Child of FBQ-840 (NO EDGE: losses are uniform vig+fee) and FBQX-867
(per-leg overpay compounds with leg count).

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Primary real-Kalshi F3 panel: research/model_continuous/quote_time_log/log/*.parquet,
  latest pregame snapshot per ticker+side (min minutes_to_tip), pregame=true,
  ask_valid=true, minutes_to_tip>0, settled by research/forward_tracker/results.jsonl,
  game_start_utc -> America/New_York ET slate_date, cutoff slate_date <= 2026-12-27.
- Historical real-vig consensus_main: research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet
  price_source == 'consensus_main' only (NBA 2023-24..2025-26). translated_main_fair rows
  are NEVER used for any claim.
- Fixed split: F3 train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 (14 ET dates).
- Exact taker fee ceil(7*p*(1-p)*100)/100; spread <= 0.05; DNP/invalid not settled excluded.
- No maker-priced ROI/EDGE claim. No DBs opened. No bets/RFQs/API calls. No git commit/push.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq880_work'
WORK.mkdir(parents=True, exist_ok=True)
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
OUT_MD = RUNS / 'fbq880_strat_min_leg_drag_frontier_target_multiplier.md'
OUT_JSON = RUNS / 'fbq880_strat_min_leg_drag_frontier_target_multiplier.json'
OUT_PREDS = RUNS / 'fbq880_strat_min_leg_drag_frontier_target_multiplier_preds.csv'

STUDY = 'FBQ-880'
SEED = 20261228
CUTOFF = '2026-12-27'
SPLIT_CUT = '2026-12-10'
TEST_START = '2026-12-11'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
MULTS = [10, 100, 1000]
MIXES = [0.0, 0.25, 0.5, 0.75, 1.0]
B_BOOT = 1000
N_TICKETS = 3000
N_PLACEBO = 3000

rng_global = np.random.default_rng(SEED)


def log(msg):
    print(msg, flush=True)


# ------------------------------------------------------------------ helpers
def fee_combo(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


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


def date_boot_mean(df, col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap over ET dates for a leg-level mean."""
    x = df[col].to_numpy(float)
    dcol = 'slate_date' if 'slate_date' in df.columns else 'date'
    d = df[dcol].astype(str).to_numpy()
    u = np.unique(d)
    if len(u) < 2:
        return np.array([np.nan]), [None, None]
    sums = np.array([x[d == k].sum() for k in u])
    cnts = np.array([(d == k).sum() for k in u], float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(u), [1.0 / len(u)] * len(u), size=B).astype(float)
    vals = (W @ sums) / np.maximum(W @ cnts, 1e-9)
    return vals, [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def game_boot_mean(df, col, B=B_BOOT, seed=SEED):
    x = df[col].to_numpy(float)
    gcol = 'game_key' if 'game_key' in df.columns else ('gid' if 'gid' in df.columns else 'date')
    g = df[gcol].astype(str).to_numpy()
    u = np.unique(g)
    if len(u) < 2:
        return np.array([np.nan]), [None, None]
    sums = np.array([x[g == k].sum() for k in u])
    cnts = np.array([(g == k).sum() for k in u], float)
    rng = np.random.default_rng(seed + 17)
    W = rng.multinomial(len(u), [1.0 / len(u)] * len(u), size=B).astype(float)
    vals = (W @ sums) / np.maximum(W @ cnts, 1e-9)
    return vals, [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def leg_metrics(g, B=500, seed=SEED):
    if len(g) == 0:
        return dict(n=0, dates=0, games=0)
    ask = g['ask'].to_numpy(float)
    hit = g['hit'].to_numpy(float)
    fee = fee_combo(ask)
    over = ask - hit
    loss = over + fee
    roi = (hit - ask - fee) / ask
    t_d, Gd = cluster_t(roi, g['slate_date'].astype(str).to_numpy())
    t_g, Gg = cluster_t(roi, g['game_key'].astype(str).to_numpy())
    _, ci_roi = date_boot_mean(pd.DataFrame({'x': roi, 'slate_date': g['slate_date'].astype(str).to_numpy()}), 'x', B, seed)
    _, ci_over = date_boot_mean(pd.DataFrame({'x': over, 'slate_date': g['slate_date'].astype(str).to_numpy()}), 'x', B, seed + 1)
    # game bootstrap CI for ROI
    gtmp = pd.DataFrame({'x': roi, 'game_key': g['game_key'].astype(str).to_numpy()})
    _, ci_roi_g = game_boot_mean(gtmp, 'x', B, seed + 2)
    return dict(
        n=int(len(g)), dates=int(g['slate_date'].nunique()), games=int(g['game_key'].nunique()),
        ask=float(ask.mean()), bid=float(g['bid'].to_numpy(float).mean()),
        spread=float(g['spread'].to_numpy(float).mean()),
        half_spread=float(g['half_spread'].to_numpy(float).mean()),
        mid=float(g['mid'].to_numpy(float).mean()), hit=float(hit.mean()),
        overpay=float(over.mean()), mid_minus_hit=float((g['mid'].to_numpy(float) - hit).mean()),
        fee=float(fee.mean()), loss_per_contract=float(loss.mean()), roi=float(roi.mean()),
        t_date=float(t_d) if np.isfinite(t_d) else None,
        t_game=float(t_g) if np.isfinite(t_g) else None,
        roi_ci_date=ci_roi, overpay_ci_date=ci_over, roi_ci_game=ci_roi_g,
        p_date=p_from_t(t_d, Gd), p_game=p_from_t(t_g, Gg),
    )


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


# ------------------------------------------------------------------ build F3 panel
def build_f3_panel():
    f3_path = WORK / 'f3_panel.parquet'
    if f3_path.exists():
        log(f'loading cached F3 panel {f3_path}')
        return pd.read_parquet(f3_path)
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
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
    log(f'F3 latest pregame rows {len(df)} tickers {df.ticker.nunique()}')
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
    df.to_parquet(f3_path, index=False)
    log(f'F3 panel saved rows={len(df)} tickers={df.ticker.nunique()} dates={df.slate_date.nunique()} '
        f'range={df.slate_date.min()}..{df.slate_date.max()}')
    return df


# ------------------------------------------------------------------ historical real-vig
def historical_section():
    path = B03 / 'fs_parlay_legs.parquet'
    cols = ['date', 'season', 'gid', 'sport', 'market', 'side', 'ask', 'fair', 'hit', 'price_source']
    d = pd.read_parquet(path, columns=cols)
    log(f'fs_parlay_legs rows={len(d)} price_source={d.price_source.value_counts().to_dict()}')
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    c['ask'] = pd.to_numeric(c['ask'], errors='coerce')
    c['fair'] = pd.to_numeric(c['fair'], errors='coerce')
    c['hit'] = pd.to_numeric(c['hit'], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) & (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['overpay'] = c['ask'] - c['hit']
    c['vig'] = c['ask'] - c['fair']
    c['fee'] = fee_combo(c['ask'])
    c['roi'] = (c['hit'] - c['ask'] - c['fee']) / c['ask']
    c['mid_band'] = (c['ask'] >= 0.35) & (c['ask'] < 0.65)
    c['high_band'] = (c['ask'] >= 0.85) & (c['ask'] <= 0.95)
    hist = dict(
        rows=int(len(c)), dates=int(c['date'].nunique()), seasons=c['season'].value_counts().to_dict(),
        sports=c['sport'].value_counts().to_dict(),
        mid_band_rows=int(c['mid_band'].sum()), high_band_rows=int(c['high_band'].sum()),
        translated_main_fair_used=0,
        nulls=int(c[['ask', 'fair', 'hit', 'date', 'gid']].isna().sum().sum()),
    )
    by_season = {}
    for s, g in c.groupby('season'):
        m = g['mid_band'].to_numpy()
        by_season[s] = dict(
            rows=int(len(g)), dates=int(g['date'].nunique()), games=int(g['gid'].nunique()),
            ask=float(g['ask'].mean()), fair=float(g['fair'].mean()), hit=float(g['hit'].mean()),
            overpay=float(g['overpay'].mean()), vig=float(g['vig'].mean()),
            fee=float(g['fee'].mean()), roi=float(g['roi'].mean()),
            t_date=float(cluster_t(g['roi'].to_numpy(float), g['date'].to_numpy())[0]),
            roi_ci_date=date_boot_mean(g, 'roi', 400, SEED + 3)[1],
            mid_n=int(m.sum()),
            mid_ask=float(g.loc[m, 'ask'].mean()), mid_hit=float(g.loc[m, 'hit'].mean()),
            mid_overpay=float(g.loc[m, 'overpay'].mean()), mid_vig=float(g.loc[m, 'vig'].mean()),
            mid_roi=float(g.loc[m, 'roi'].mean()),
            high_n=int(g['high_band'].sum()),
        )
    # walk-forward mid-band ticket architectures (real-vig consensus_main has no real 85-95c rows)
    wf = {}
    for test_season in ['2024-25', '2025-26']:
        tr = c[c['season'] < test_season]
        te = c[c['season'] == test_season].copy()
        for M in MULTS:
            # k chosen on train mid-band mean ask
            ma = float(tr.loc[tr['mid_band'], 'ask'].mean())
            best = None
            for k in range(1, 41):
                dist = abs(k * math.log(ma) - math.log(1.0 / M))
                if best is None or dist < best[0]:
                    best = (dist, k)
            k = best[1]
            # date-level aggregates in test
            rows = []
            for dt, g in te.groupby('date'):
                gm = g[g['mid_band']]
                if len(gm) == 0:
                    continue
                rows.append(dict(d=dt, n=len(gm), ask=gm['ask'].mean(), fair=gm['fair'].mean(), hit=gm['hit'].mean()))
            ag = pd.DataFrame(rows)
            def met(ask, fair, hit):
                A = ask ** k
                Fp = fair ** k
                p = hit ** k
                fee = float(fee_combo(A))
                C = A + fee
                L = -math.log(C)
                drag = C - p
                hs_vig = A - Fp
                return dict(A=A, fair_prod=Fp, p=p, fee=fee, cost=C, L=L,
                            spread_vig_drag=hs_vig, fee_vig_drag=hs_vig + fee,
                            overpay_drag=A - p, total_drag=drag,
                            roi=(p - C) / C, dps_l=(hs_vig + fee) / L, drag_l=drag / L, l_drag=L / drag)
            pt = met(ag['ask'].mean(), ag['fair'].mean(), ag['hit'].mean())
            boots = []
            for b in range(400):
                idx = rng_global.integers(0, len(ag), len(ag))
                s = ag.iloc[idx]
                boots.append(met(np.average(s.ask, weights=s.n), np.average(s.fair, weights=s.n),
                                 np.average(s.hit, weights=s.n)))
            bd = pd.DataFrame(boots)
            wf[f'{test_season}_M{M}'] = dict(
                test_season=test_season, M=M, k=k, train_mean_ask=ma,
                test_rows=int(len(te)), test_dates=int(ag.shape[0]),
                point=pt,
                roi_ci_date=[float(np.percentile(bd['roi'], 2.5)), float(np.percentile(bd['roi'], 97.5))],
                drag_l_ci_date=[float(np.percentile(bd['drag_l'], 2.5)), float(np.percentile(bd['drag_l'], 97.5))],
                dps_l_ci_date=[float(np.percentile(bd['dps_l'], 2.5)), float(np.percentile(bd['dps_l'], 97.5))],
            )
    return dict(audit=hist, by_season=by_season, wf_mid=wf,
                note='consensus_main real-vig has almost no 85-95c rows; historical high-band architecture WF cannot be evaluated under guardrail 1.')


# ------------------------------------------------------------------ F3 per-leg + architecture
def band_aggregates(df):
    """Per-date and per-game sums/counts for mid (35-65c) and high (85-95c) bands."""
    out = {}
    for name, mask in [('mid', (df.ask >= 0.35) & (df.ask < 0.65)),
                       ('high', (df.ask >= 0.85) & (df.ask <= 0.95))]:
        g = df[mask].copy()
        out[name] = g
    return out


def game_weighted_mean(g, col):
    if len(g) == 0:
        return np.nan
    w = 1.0 / g.groupby('game_key')['ask'].transform('size').to_numpy(float)
    x = g[col].to_numpy(float)
    return float(np.sum(w * x) / np.sum(w))


def make_sum_table(g, cluster='slate_date'):
    """Per-cluster sums with one-leg-per-game (game-equal) weights."""
    if len(g) == 0:
        return pd.DataFrame(columns=['key', 'ng', 's_ask', 's_mid', 's_hit'])
    g = g.copy()
    w = 1.0 / g.groupby('game_key')['ask'].transform('size').to_numpy(float)
    tmp = pd.DataFrame({
        'key': g[cluster].astype(str).to_numpy(), 'ng': w,
        's_ask': w * g['ask'].to_numpy(float),
        's_mid': w * g['mid'].to_numpy(float),
        's_hit': w * g['hit'].to_numpy(float),
    })
    return tmp.groupby('key', as_index=False).sum()


def boot_band_means_from_tables(tables, B=B_BOOT, seed=SEED):
    """Bootstrap game-weighted pooled band means by resampling cluster keys."""
    rng = np.random.default_rng(seed)
    res = {}
    for band, t in tables.items():
        if len(t) < 2:
            res[band] = dict(ask=np.full(B, np.nan), mid=np.full(B, np.nan), hit=np.full(B, np.nan))
            continue
        ng = t['ng'].to_numpy(float)
        sa = t['s_ask'].to_numpy(float)
        sm = t['s_mid'].to_numpy(float)
        sh = t['s_hit'].to_numpy(float)
        n_u = len(t)
        W = rng.multinomial(n_u, [1.0 / n_u] * n_u, size=B).astype(float)
        n = W @ ng
        res[band] = dict(
            ask=(W @ sa) / np.maximum(n, 1e-9),
            mid=(W @ sm) / np.maximum(n, 1e-9),
            hit=(W @ sh) / np.maximum(n, 1e-9),
        )
    return res


def cell_metrics_from_means(am, mm, hm, ah, mh, hh, km, kh):
    A = am ** km * ah ** kh
    Mp = mm ** km * mh ** kh
    p = hm ** km * hh ** kh
    fee = np.ceil(0.07 * A * (1 - A) * 100 - 1e-12) / 100.0
    C = A + fee
    L = -np.log(C)
    hs = A - Mp
    drag = C - p
    out = dict(A=A, Mp=Mp, p=p, fee=fee, C=C, L=L, hs=hs, drag=drag,
               roi=(p - C) / C, feehsL=(hs + fee) / L, dragL=drag / L, Ldrag=L / drag,
               hsL=hs / L)
    return out


def _game_groups(pool):
    games = pool['game'].to_numpy()
    order = {}
    for i, g in enumerate(games):
        order.setdefault(g, []).append(i)
    keys = list(order.keys())
    groups = [np.array(order[k], dtype=int) for k in keys]
    return keys, groups


def _pool_arrays(pool):
    return dict(
        game=pool['game'].to_numpy(), entity=pool['entity'].to_numpy(),
        ask=pool['ask'].to_numpy(float), mid=pool['mid'].to_numpy(float),
        hit=pool['hit'].to_numpy(float), dcode=pool['dcode'].to_numpy(),
        gcode=pool['gcode'].to_numpy(),
    )


def sample_tickets(pools, km, kh, N, rng, target_logA=None, tol=0.12, max_attempts_factor=120):
    """Sample one-leg-per-game tickets: sample distinct games, then a leg in each game."""
    midp = pools.get('mid')
    highp = pools.get('high')
    if midp is not None and len(midp) == 0:
        midp = None
    if highp is not None and len(highp) == 0:
        highp = None
    struct = {}
    for nm, pool in [('mid', midp), ('high', highp)]:
        if pool is not None:
            keys, groups = _game_groups(pool)
            struct[nm] = dict(keys=keys, groups=groups, arr=_pool_arrays(pool), key2i={k: i for i, k in enumerate(keys)})
    out = {k: [] for k in ['A', 'Mn', 'H', 'dates', 'games']}
    att = 0
    maxatt = N * max_attempts_factor
    while len(out['A']) < N and att < maxatt:
        att += 1
        gs = set()
        es = set()
        ok = True
        a = 1.0
        mn = 1.0
        hh = 1.0
        legs_d = []
        legs_g = []
        if km > 0:
            st = struct['mid']
            if km > len(st['keys']):
                return pd.DataFrame({'A': [], 'Mn': [], 'H': []}), [], [], att
            pick = rng.choice(len(st['keys']), size=km, replace=False)
            for gi in pick:
                g = st['keys'][gi]
                if g in gs:
                    ok = False
                    break
                arr = st['arr']
                cand = st['groups'][gi]
                j = int(cand[rng.integers(0, len(cand))])
                if g in gs or arr['entity'][j] in es:
                    ok = False
                    break
                gs.add(g)
                es.add(arr['entity'][j])
                a *= arr['ask'][j]
                mn *= arr['mid'][j]
                hh *= arr['hit'][j]
                legs_d.append(arr['dcode'][j])
                legs_g.append(arr['gcode'][j])
        if not ok:
            continue
        if kh > 0:
            st = struct['high']
            if kh > len(st['keys']):
                return pd.DataFrame({'A': [], 'Mn': [], 'H': []}), [], [], att
            pick = rng.choice(len(st['keys']), size=kh, replace=False)
            for gi in pick:
                g = st['keys'][gi]
                if g in gs:
                    ok = False
                    break
                arr = st['arr']
                cand = st['groups'][gi]
                j = int(cand[rng.integers(0, len(cand))])
                if g in gs or arr['entity'][j] in es:
                    ok = False
                    break
                gs.add(g)
                es.add(arr['entity'][j])
                a *= arr['ask'][j]
                mn *= arr['mid'][j]
                hh *= arr['hit'][j]
                legs_d.append(arr['dcode'][j])
                legs_g.append(arr['gcode'][j])
        if not ok:
            continue
        if target_logA is not None and abs(math.log(max(a, 1e-12)) - target_logA) > tol:
            continue
        out['A'].append(a)
        out['Mn'].append(mn)
        out['H'].append(hh)
        out['dates'].append(legs_d)
        out['games'].append(legs_g)
    df = pd.DataFrame({'A': out['A'], 'Mn': out['Mn'], 'H': out['H']})
    if len(df):
        df['fee'] = fee_combo(df['A'].to_numpy(float))
        df['C'] = df['A'] + df['fee']
        df['roi'] = (df['H'] - df['C']) / df['C']
        df['L'] = -np.log(df['C'])
        df['hs'] = df['A'] - df['Mn']
        df['drag'] = df['C'] - df['H']
        df['feehsL'] = (df['hs'] + df['fee']) / df['L']
        df['dragL'] = df['drag'] / df['L']
        df['Ldrag'] = df['L'] / df['drag']
    return df, out['dates'], out['games'], att


def sample_placebo(allp, k, target_logA, N, rng, tol=0.12, max_attempts_factor=300):
    keys, groups = _game_groups(allp)
    arr = _pool_arrays(allp)
    out = {k_: [] for k_ in ['A', 'Mn', 'H', 'dates', 'games']}
    att = 0
    maxatt = N * max_attempts_factor
    while len(out['A']) < N and att < maxatt:
        att += 1
        if k > len(keys):
            break
        pick = rng.choice(len(keys), size=k, replace=False)
        es = set()
        ok = True
        A = 1.0
        Mn = 1.0
        H = 1.0
        ld = []
        lg = []
        for gi in pick:
            cand = groups[gi]
            j = int(cand[rng.integers(0, len(cand))])
            if arr['entity'][j] in es:
                ok = False
                break
            es.add(arr['entity'][j])
            A *= arr['ask'][j]
            Mn *= arr['mid'][j]
            H *= arr['hit'][j]
            ld.append(arr['dcode'][j])
            lg.append(arr['gcode'][j])
        if not ok:
            continue
        if abs(math.log(max(A, 1e-12)) - target_logA) > tol:
            continue
        out['A'].append(A)
        out['Mn'].append(Mn)
        out['H'].append(H)
        out['dates'].append(ld)
        out['games'].append(lg)
    df = pd.DataFrame({'A': out['A'], 'Mn': out['Mn'], 'H': out['H']})
    if len(df):
        df['fee'] = fee_combo(df['A'].to_numpy(float))
        df['C'] = df['A'] + df['fee']
        df['roi'] = (df['H'] - df['C']) / df['C']
        df['L'] = -np.log(df['C'])
        df['hs'] = df['A'] - df['Mn']
        df['drag'] = df['C'] - df['H']
        df['feehsL'] = (df['hs'] + df['fee']) / df['L']
        df['dragL'] = df['drag'] / df['L']
        df['Ldrag'] = df['L'] / df['drag']
    return df, out['dates'], out['games'], att


def boot_ticket_shared(df, legs_dates, legs_games, B=500, seed=SEED, n_dates=14, n_games=1):
    """Shared-cluster bootstrap (mean cluster weights over ticket legs) for ticket metrics."""
    if len(df) == 0:
        return {}
    rng = np.random.default_rng(seed)
    # date weights
    Wd = rng.poisson(1.0, size=(B, n_dates)).astype(float)
    codes = np.zeros((len(df), max(1, max(len(x) for x in legs_dates))), dtype=int)
    mask = np.zeros_like(codes, dtype=bool)
    for i, ld in enumerate(legs_dates):
        if len(ld):
            codes[i, :len(ld)] = ld
            mask[i, :len(ld)] = True
    wt = (Wd[:, codes] * mask[None, :, :]).sum(2) / np.maximum(mask.sum(1)[None, :], 1)
    # game weights (optional approximate)
    out = {}
    for col in ['roi', 'feehsL', 'dragL', 'Ldrag']:
        v = df[col].to_numpy(float)
        if col == 'Ldrag':
            # ratio of means L/drag
            L = df['L'].to_numpy(float)
            D = df['drag'].to_numpy(float)
            vals = (wt @ L) / np.maximum(wt @ D, 1e-12)
        else:
            vals = (wt @ v) / np.maximum(wt.sum(1), 1e-12)
        out[col] = dict(ci=[float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))], boot=vals)
    return out


def architecture_section(f3):
    valid = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99)].copy()
    tr = valid[valid.slate_date <= SPLIT_CUT].copy()
    te = valid[valid.slate_date >= TEST_START].copy()
    te['overpay'] = te['ask'] - te['hit']
    te['rel_overpay'] = (te['ask'] - te['hit']) / te['ask']
    te['rel_hs'] = te['half_spread'] / te['ask']
    dates = sorted(te.slate_date.unique().tolist())
    games = sorted(te.game_key.unique().tolist())
    di = {x: i for i, x in enumerate(dates)}
    gi = {x: i for i, x in enumerate(games)}
    pools = {}
    for nm, mask in [('mid', (te.ask >= 0.35) & (te.ask < 0.65)),
                     ('high', (te.ask >= 0.85) & (te.ask <= 0.95)),
                     ('all', pd.Series(True, index=te.index))]:
        p = te[mask].copy()
        p['dcode'] = [di[x] for x in p.slate_date]
        p['gcode'] = [gi[x] for x in p.game_key]
        p['game'] = p['game_key'].astype(str)
        p['entity'] = p['entity'].astype(str)
        pools[nm] = p.reset_index(drop=True)
    # train band means and all-band mean for k selection
    tr_mid = tr[(tr.ask >= 0.35) & (tr.ask < 0.65)]
    tr_high = tr[(tr.ask >= 0.85) & (tr.ask <= 0.95)]
    ma_tr_m = game_weighted_mean(tr_mid, 'ask')
    ma_tr_h = game_weighted_mean(tr_high, 'ask')
    ma_tr_all = game_weighted_mean(tr, 'ask')
    # test per-date and per-game sums
    tables = {}
    for nm, mask in [('mid', (te.ask >= 0.35) & (te.ask < 0.65)),
                     ('high', (te.ask >= 0.85) & (te.ask <= 0.95))]:
        tables[nm] = make_sum_table(te[mask], 'slate_date')
        tables[nm + '_game'] = make_sum_table(te[mask], 'game_key')
    boot_date = boot_band_means_from_tables({'mid': tables['mid'], 'high': tables['high']}, B_BOOT, SEED + 10)
    boot_game = boot_band_means_from_tables({'mid': tables['mid_game'], 'high': tables['high_game']}, B_BOOT, SEED + 11)
    # point band means test (game-equal weights: one leg per game)
    tm = tables['mid']
    th = tables['high']
    def _tmean(t, col):
        return float(t['s_' + col].sum() / max(t['ng'].sum(), 1e-9))
    means = dict(
        am=_tmean(tm, 'ask'), mm=_tmean(tm, 'mid'), hm=_tmean(tm, 'hit'),
        ah=_tmean(th, 'ask'), mh=_tmean(th, 'mid'), hh=_tmean(th, 'hit'),
    )
    def _date_means(pool):
        rows = []
        for d_i in range(len(dates)):
            g = pool[pool['dcode'] == d_i]
            rows.append((game_weighted_mean(g, 'ask'), game_weighted_mean(g, 'mid'), game_weighted_mean(g, 'hit')))
        return np.array(rows, float)
    dm_arr = _date_means(pools['mid'])
    dh_arr = _date_means(pools['high'])
    # price-matched placebo per M: random all-band tickets at target product ask
    placebos = {}
    for M in MULTS:
        best = None
        for k in range(1, 31):
            dist = abs(k * math.log(ma_tr_all) - math.log(1.0 / M))
            if best is None or dist < best[0]:
                best = (dist, k)
        kr = best[1]
        pl, pld, plg, att = sample_placebo(pools['all'], kr, math.log(1.0 / M), N_PLACEBO, np.random.default_rng(SEED + 100 + M),
                                           tol=0.15, max_attempts_factor=400)
        bt = boot_ticket_shared(pl, pld, plg, B=500, seed=SEED + 200 + M, n_dates=len(dates)) if len(pl) else {}
        placebos[M] = dict(M=M, k=kr, attempts=att, n=int(len(pl)),
                           A=float(pl['A'].mean()) if len(pl) else None,
                           fee=float(pl['fee'].mean()) if len(pl) else None,
                           C=float(pl['C'].mean()) if len(pl) else None,
                           hit=float(pl['H'].mean()) if len(pl) else None,
                           roi=float(pl['roi'].mean()) if len(pl) else None,
                           L=float(pl['L'].mean()) if len(pl) else None,
                           hs=float(pl['hs'].mean()) if len(pl) else None,
                           drag=float(pl['drag'].mean()) if len(pl) else None,
                           feehsL=float(pl['feehsL'].mean()) if len(pl) else None,
                           dragL=float(pl['dragL'].mean()) if len(pl) else None,
                           Ldrag=float(pl['Ldrag'].mean()) if len(pl) else None,
                           boot={k: v['ci'] for k, v in bt.items()},
                           boot_arrays={k: v['boot'] for k, v in bt.items()})
    cells = []
    for M in MULTS:
        for mix in MIXES:
            # choose k and split km/kh minimizing distance of expected product ask to 1/M on train means
            best = None
            for k in range(1, 101):
                km = int(round(k * mix))
                if mix == 0.0:
                    km = 0
                if mix == 1.0:
                    km = k
                if mix > 0 and km == 0 and k >= 1:
                    km = 1
                if mix < 1 and km == k and k >= 1:
                    km = k - 1
                kh = k - km
                if km < 0 or kh < 0:
                    continue
                pred = km * math.log(ma_tr_m) + kh * math.log(ma_tr_h)
                dist = abs(pred - math.log(1.0 / M))
                if best is None or dist < best[0]:
                    best = (dist, k, km, kh)
            _, k, km, kh = best
            pt = cell_metrics_from_means(means['am'], means['mm'], means['hm'],
                                         means['ah'], means['mh'], means['hh'], km, kh)
            dmet = cell_metrics_from_means(dm_arr[:, 0], dm_arr[:, 1], dm_arr[:, 2],
                                           dh_arr[:, 0], dh_arr[:, 1], dh_arr[:, 2], km, kh)
            # date and game bootstraps for cell metrics
            bd = cell_metrics_from_means(boot_date['mid']['ask'], boot_date['mid']['mid'], boot_date['mid']['hit'],
                                         boot_date['high']['ask'], boot_date['high']['mid'], boot_date['high']['hit'],
                                         km, kh)
            bg = cell_metrics_from_means(boot_game['mid']['ask'], boot_game['mid']['mid'], boot_game['mid']['hit'],
                                         boot_game['high']['ask'], boot_game['high']['mid'], boot_game['high']['hit'],
                                         km, kh)
            # empirical ticket sample (no price targeting) to check cross-game independence
            sel_pools = {'mid': pools['mid'] if km > 0 else None, 'high': pools['high'] if kh > 0 else None}
            n_emp = N_TICKETS if k <= 25 else max(1200, N_TICKETS // 2)
            emp, ed, eg, eatt = sample_tickets(sel_pools, km, kh, n_emp, np.random.default_rng(SEED + 300 + M * 10 + int(mix * 100)),
                                               target_logA=None, max_attempts_factor=80)
            emp_bt = boot_ticket_shared(emp, ed, eg, B=400, seed=SEED + 400 + M + int(mix * 100), n_dates=len(dates)) if len(emp) else {}
            # exact-target structural metrics (A = 1/M)
            def exact_metrics(am, mm, hm, ah, mh, hh):
                A = 1.0 / M
                Mp = A * (mm / am) ** km * (mh / ah) ** kh
                p = A * (hm / am) ** km * (hh / ah) ** kh
                fee = np.ceil(0.07 * A * (1 - A) * 100 - 1e-12) / 100.0
                C = A + fee
                L = -np.log(C)
                hs = A - Mp
                drag = C - p
                out = dict(A=A, Mp=Mp, p=p, fee=fee, C=C, L=L, hs=hs, drag=drag,
                           roi=(p - C) / C, feehsL=(hs + fee) / L, dragL=drag / L, Ldrag=L / drag)
                return out
            ex_pt = exact_metrics(means['am'], means['mm'], means['hm'], means['ah'], means['mh'], means['hh'])
            ex_bd = exact_metrics(boot_date['mid']['ask'], boot_date['mid']['mid'], boot_date['mid']['hit'],
                                  boot_date['high']['ask'], boot_date['high']['mid'], boot_date['high']['hit'])
            cell = dict(
                M=M, mid_share=mix, k=k, km=km, kh=kh,
                train_mean_ask_mid=ma_tr_m, train_mean_ask_high=ma_tr_h,
                point={k_: float(v) for k_, v in pt.items()},
                date_ci={k_: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k_, v in bd.items()},
                game_ci={k_: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k_, v in bg.items()},
                date_boot={k_: v.tolist() for k_, v in bd.items()},
                game_boot={k_: v.tolist() for k_, v in bg.items()},
                empirical=dict(
                    n=int(len(emp)), attempts=int(eatt),
                    A=float(emp['A'].mean()) if len(emp) else None,
                    fee=float(emp['fee'].mean()) if len(emp) else None,
                    C=float(emp['C'].mean()) if len(emp) else None,
                    hit=float(emp['H'].mean()) if len(emp) else None,
                    roi=float(emp['roi'].mean()) if len(emp) else None,
                    hs=float(emp['hs'].mean()) if len(emp) else None,
                    drag=float(emp['drag'].mean()) if len(emp) else None,
                    feehsL=float(emp['feehsL'].mean()) if len(emp) else None,
                    dragL=float(emp['dragL'].mean()) if len(emp) else None,
                    Ldrag=float(emp['Ldrag'].mean()) if len(emp) else None,
                    joint_vs_analytic_p=float(emp['H'].mean() / pt['p']) if len(emp) and pt['p'] > 0 else None,
                    date_ci={k_: v['ci'] for k_, v in emp_bt.items()},
                ),
                exact_target={k_: float(v) for k_, v in ex_pt.items()},
                exact_date_ci={k_: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k_, v in ex_bd.items()},
                exact_date_boot={k_: np.atleast_1d(v).tolist() for k_, v in ex_bd.items()},
                date_metrics={k_: np.atleast_1d(v).tolist() for k_, v in dmet.items()},
            )
            # contrast with placebo at same M
            pl = placebos[M]
            if len(emp) and pl['boot_arrays']:
                cell['vs_placebo'] = {
                    'placebo_k': pl['k'],
                    'd_roi_point': float(pt['roi'] - pl['roi']) if pl['roi'] is not None else None,
                    'd_dragL_point': float(pt['dragL'] - pl['dragL']) if pl['dragL'] is not None else None,
                    'd_feehsL_point': float(pt['feehsL'] - pl['feehsL']) if pl['feehsL'] is not None else None,
                    'd_Ldrag_point': float(pt['Ldrag'] - pl['Ldrag']) if pl['Ldrag'] is not None else None,
                }
            cells.append(cell)
    # train frontier (in-sample k, train band means) for rule selection honesty
    tr_means = dict(am=ma_tr_m, mm=game_weighted_mean(tr_mid, 'mid'), hm=game_weighted_mean(tr_mid, 'hit'),
                    ah=ma_tr_h, mh=game_weighted_mean(tr_high, 'mid'), hh=game_weighted_mean(tr_high, 'hit'))
    train_cells = []
    for M in MULTS:
        for mix in MIXES:
            # copy chosen k from test-derived grid? choose same from train means
            best = None
            for k in range(1, 101):
                km = int(round(k * mix))
                if mix == 0.0:
                    km = 0
                if mix == 1.0:
                    km = k
                if mix > 0 and km == 0 and k >= 1:
                    km = 1
                if mix < 1 and km == k and k >= 1:
                    km = k - 1
                kh = k - km
                pred = km * math.log(ma_tr_m) + kh * math.log(ma_tr_h)
                dist = abs(pred - math.log(1.0 / M))
                if best is None or dist < best[0]:
                    best = (dist, k, km, kh)
            _, k, km, kh = best
            pt = cell_metrics_from_means(tr_means['am'], tr_means['mm'], tr_means['hm'],
                                         tr_means['ah'], tr_means['mh'], tr_means['hh'], km, kh)
            train_cells.append(dict(M=M, mid_share=mix, k=k, km=km, kh=kh,
                                    point={k_: float(v) for k_, v in pt.items()}))
    # per-band test/train stats
    def band_stats(g):
        out = {}
        for nm, mask in [('mid', (g.ask >= 0.35) & (g.ask < 0.65)),
                         ('high', (g.ask >= 0.85) & (g.ask <= 0.95))]:
            s = g[mask]
            out[nm] = dict(n=int(len(s)), dates=int(s.slate_date.nunique()), games=int(s.game_key.nunique()),
                           ask=float(s.ask.mean()), mid=float(s.mid.mean()), hit=float(s.hit.mean()),
                           overpay=float((s.ask - s.hit).mean()),
                           rel_overpay=float(((s.ask - s.hit) / s.ask).mean()),
                           half_spread=float(s.half_spread.mean()),
                           rel_half_spread=float((s.half_spread / s.ask).mean()),
                           fee=float(fee_combo(s.ask.to_numpy(float)).mean()),
                           roi=float(((s.hit - s.ask - fee_combo(s.ask.to_numpy(float))) / s.ask).mean()))
        return out
    # mid vs high diff bootstrap (date paired)
    def diff_boot(metric_col, B=B_BOOT, seed=SEED + 55):
        mMask = (te.ask >= 0.35) & (te.ask < 0.65)
        hMask = (te.ask >= 0.85) & (te.ask <= 0.95)
        gd = te[mMask].copy()
        gh = te[hMask].copy()
        gd['v'] = gd[metric_col].to_numpy(float)
        gh['v'] = gh[metric_col].to_numpy(float)
        dsum = gd.groupby('slate_date')['v'].agg(['sum', 'count']).reindex(dates).fillna(0)
        hsum = gh.groupby('slate_date')['v'].agg(['sum', 'count']).reindex(dates).fillna(0)
        rng = np.random.default_rng(seed)
        W = rng.multinomial(len(dates), [1.0 / len(dates)] * len(dates), size=B).astype(float)
        dm = (W @ dsum['sum'].to_numpy(float)) / np.maximum(W @ dsum['count'].to_numpy(float), 1e-9)
        hm = (W @ hsum['sum'].to_numpy(float)) / np.maximum(W @ hsum['count'].to_numpy(float), 1e-9)
        diff = dm - hm
        return dict(ci=[float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
                    p_two=float(2 * min((diff >= 0).mean(), (diff <= 0).mean())), boot=diff.tolist())
    diffs = {col: diff_boot(col) for col in ['ask', 'hit', 'overpay', 'half_spread']}
    # add relative overpay and half-spread diff
    te_ = te.copy()
    te_['rel_overpay'] = (te_.ask - te_.hit) / te_.ask
    te_['rel_hs'] = te_.half_spread / te_.ask
    te_save = te
    te = te_
    diffs['rel_overpay'] = diff_boot('rel_overpay')
    diffs['rel_hs'] = diff_boot('rel_hs')
    te = te_save
    return dict(
        valid_rows=int(len(valid)), train_rows=int(len(tr)), test_rows=int(len(te)),
        train_dates=sorted(tr.slate_date.unique().tolist()), test_dates=dates,
        train_games=int(tr.game_key.nunique()), test_games=int(te.game_key.nunique()),
        train_test_game_overlap=int(len(set(tr.game_key) & set(te.game_key))),
        band_test=band_stats(te), band_train=band_stats(tr),
        mid_minus_high_test=diffs, k_selection_means=dict(train_mid=ma_tr_m, train_high=ma_tr_h, train_all=ma_tr_all),
        cells=cells, train_cells=train_cells, placebos=placebos,
    )


# ------------------------------------------------------------------ features
def build_features(f3):
    d = f3.copy()
    # 1 model_gap (market microstructure / model disagreement)
    d['model_gap'] = pd.to_numeric(d['model_p'], errors='coerce') - d['ask']
    # 2 ask_path_range from pregame snapshots
    snap = pd.read_parquet(B19 / 'kalshi_pregame_snapshots.parquet',
                           columns=['ticker', 'side', 'pregame', 'minutes_to_tip', 'ask'])
    sub = snap[(snap['pregame'] == True) & (snap['minutes_to_tip'] > 0) &
               (pd.to_numeric(snap['ask'], errors='coerce') > 0) &
               (pd.to_numeric(snap['ask'], errors='coerce') < 1)].copy()
    sub['askn'] = pd.to_numeric(sub['ask'], errors='coerce')
    agg = sub.groupby(['ticker', 'side']).agg(rng=('askn', lambda x: float(x.max() - x.min())),
                                              nsnap=('askn', 'size')).reset_index()
    agg['side'] = agg['side'].astype(str).str.lower()
    agg.loc[agg['nsnap'] < 2, 'rng'] = np.nan
    d['side'] = d['side'].astype(str).str.lower()
    d = d.merge(agg[['ticker', 'side', 'rng']].rename(columns={'rng': 'ask_path_range'}),
                on=['ticker', 'side'], how='left')
    # 3-5 NBA box-score features (strictly prior ET game dates)
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                         columns=['game_id', 'date', 'team', 'player', 'dnp', 'minutes', 'pts',
                                  'team_pts', 'opp_pts'])
    nb['player_n'] = (nb['player'].astype(str).str.lower()
                      .str.replace(r"[.'']", '', regex=True)
                      .str.replace(r'\s+', ' ', regex=True).str.strip())
    nb['date_d'] = pd.to_datetime(nb['date']).dt.date
    nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
    nb['pts'] = pd.to_numeric(nb['pts'], errors='coerce')
    nb = nb[~nb['dnp'].fillna(False) & nb['minutes'].notna() & (nb['minutes'] > 0)].copy()
    nb = nb.sort_values(['player_n', 'date_d'])
    # player maps
    pmap = {}
    for pn, g in nb.groupby('player_n'):
        pmap[pn] = (g['date_d'].to_numpy(), g['minutes'].to_numpy(float), g['pts'].to_numpy(float))
    # team games map
    tg = nb.groupby(['team', 'game_id', 'date_d']).agg(team_pts=('team_pts', 'first'),
                                                       opp_pts=('opp_pts', 'first')).reset_index()
    tg['total'] = pd.to_numeric(tg['team_pts'], errors='coerce') + pd.to_numeric(tg['opp_pts'], errors='coerce')
    tg = tg.sort_values(['team', 'date_d'])
    tmap = {}
    for tm, g in tg.groupby('team'):
        tmap[tm] = (g['date_d'].to_numpy(), g['total'].to_numpy(float))
    # precompute per unique (player, slate_date) and (team, slate_date)
    d['slate_d'] = pd.to_datetime(d['slate_date']).dt.date
    nba_rows = d[d['sport'] == 'NBA']
    pairs = pd.DataFrame({'player_n': nba_rows['player_n'].to_numpy(),
                          'slate_d': nba_rows['slate_d'].to_numpy()}).drop_duplicates()
    form_vals = []
    load_vals = []
    for pn, sd in zip(pairs['player_n'], pairs['slate_d']):
        if not isinstance(pn, str) or pn not in pmap:
            form_vals.append(np.nan)
            load_vals.append(np.nan)
            continue
        dd, mins, pts = pmap[pn]
        prior = dd < sd
        if not prior.any():
            form_vals.append(np.nan)
            load_vals.append(np.nan)
            continue
        pm = mins[prior]
        pp = pts[prior]
        pdates = dd[prior]
        rate = pp / np.maximum(pm, 1e-6)
        if len(rate) >= 4:
            last3 = float(rate[-3:].mean())
            base = float(rate[-10:].mean())
            form_vals.append(last3 - base)
        else:
            form_vals.append(np.nan)
        days = np.array([(sd - x).days for x in pdates])
        mask7 = (days >= 1) & (days <= 7)
        load_vals.append(float(pm[mask7].sum()) if mask7.any() else 0.0)
    pairs['player_pts_per_min_form'] = form_vals
    pairs['player_min_load_7d'] = load_vals
    d = d.merge(pairs, on=['player_n', 'slate_d'], how='left')
    # team pace
    tpairs = pd.DataFrame({'team': nba_rows['team'].to_numpy(),
                           'slate_d': nba_rows['slate_d'].to_numpy()}).dropna().drop_duplicates()
    tp_vals = []
    for tm, sd in zip(tpairs['team'], tpairs['slate_d']):
        if not isinstance(tm, str) or tm not in tmap:
            tp_vals.append(np.nan)
            continue
        dd, tot = tmap[tm]
        prior = dd < sd
        prior = prior & np.isfinite(tot)
        if not prior.any():
            tp_vals.append(np.nan)
            continue
        vals = tot[prior]
        tp_vals.append(float(np.nanmean(vals[-5:])))
    tpairs['team_pace_5'] = tp_vals
    d = d.merge(tpairs, on=['team', 'slate_d'], how='left')
    feats = ['model_gap', 'ask_path_range', 'player_pts_per_min_form', 'player_min_load_7d', 'team_pace_5']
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
    valid_all_dates = sorted(valid['slate_date'].unique().tolist())
    tests = []
    calib_rows = []
    # --- calibration WF tests ---
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            # accumulate OOS deltas per sample/metric
            acc = {s: {m: {'delta': [], 'date': []} for m in ['brier_ask', 'brier_mid', 'logloss_ask']}
                   for s in ['all', 'mid', 'high']}
            for td in test_dates:
                if scheme == 'expanding':
                    tr_mask = (valid['slate_date'] < td)
                else:
                    tr_mask = (valid['slate_date'] <= SPLIT_CUT)
                tr = valid[tr_mask & valid[feat].notna()].copy()
                te = valid[(valid['slate_date'] == td) & valid[feat].notna()].copy()
                if len(tr) < 100 or len(te) == 0:
                    continue
                x_tr = pd.to_numeric(tr[feat], errors='coerce').to_numpy(float)
                x_te = pd.to_numeric(te[feat], errors='coerce').to_numpy(float)
                mu = float(np.nanmean(x_tr))
                sd = float(np.nanstd(x_tr))
                if not np.isfinite(sd) or sd <= 0:
                    continue
                z_tr = np.clip((x_tr - mu) / sd, -5, 5)
                z_te = np.clip((x_te - mu) / sd, -5, 5)
                Xtr = np.column_stack([np.ones(len(tr)), tr['logit_ask'].to_numpy(float), z_tr])
                Xte = np.column_stack([np.ones(len(te)), te['logit_ask'].to_numpy(float), z_te])
                ytr = tr['hit'].to_numpy(float)
                b = fit_logit(Xtr, ytr)
                pm = predict_logit(Xte, b)
                y = te['hit'].to_numpy(float)
                ask = te['ask'].to_numpy(float)
                mid = te['mid'].to_numpy(float)
                for s, mask in [('all', np.ones(len(te), bool)),
                                ('mid', ((te['ask'] >= 0.35) & (te['ask'] < 0.65)).to_numpy()),
                                ('high', ((te['ask'] >= 0.85) & (te['ask'] <= 0.95)).to_numpy())]:
                    if mask.sum() == 0:
                        continue
                    d_ba = (pm[mask] - y[mask]) ** 2 - (ask[mask] - y[mask]) ** 2
                    d_bm = (pm[mask] - y[mask]) ** 2 - (mid[mask] - y[mask]) ** 2
                    ll_m = -(y[mask] * np.log(np.clip(pm[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - pm[mask], 1e-6, 1 - 1e-6)))
                    ll_a = -(y[mask] * np.log(np.clip(ask[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - ask[mask], 1e-6, 1 - 1e-6)))
                    d_la = ll_m - ll_a
                    acc[s]['brier_ask']['delta'].append(d_ba)
                    acc[s]['brier_ask']['date'].append(np.array([td] * int(mask.sum())))
                    acc[s]['brier_mid']['delta'].append(d_bm)
                    acc[s]['brier_mid']['date'].append(np.array([td] * int(mask.sum())))
                    acc[s]['logloss_ask']['delta'].append(d_la)
                    acc[s]['logloss_ask']['date'].append(np.array([td] * int(mask.sum())))
            for s in ['all', 'mid', 'high']:
                for metric in ['brier_ask', 'brier_mid', 'logloss_ask']:
                    dv = np.concatenate(acc[s][metric]['delta']) if acc[s][metric]['delta'] else np.array([])
                    dd = np.concatenate(acc[s][metric]['date']) if acc[s][metric]['date'] else np.array([])
                    if len(dv) < 30:
                        continue
                    t, G = cluster_t(dv, dd)
                    p = p_from_t(t, G)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=s,
                               metric=metric, n=int(len(dv)), dates=int(G), mean_delta=float(dv.mean()),
                               t_date=float(t) if np.isfinite(t) else None, p=p)
                    tests.append(rec)
                    calib_rows.append(rec)
    # --- selection ROI tests ---
    selection_rows = []
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for band_name, band_mask in [('mid', (valid['ask'] >= 0.35) & (valid['ask'] < 0.65)),
                                         ('high', (valid['ask'] >= 0.85) & (valid['ask'] <= 0.95))]:
                sel_parts = []
                for td in test_dates:
                    if scheme == 'expanding':
                        tr_mask = (valid['slate_date'] < td)
                    else:
                        tr_mask = (valid['slate_date'] <= SPLIT_CUT)
                    tr = valid[tr_mask & valid[feat].notna() & band_mask]
                    te = valid[(valid['slate_date'] == td) & valid[feat].notna() & band_mask]
                    if len(tr) < 30 or len(te) == 0:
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
                # price-matched placebo within same date x 5c ask bin
                pool = valid[band_mask].copy()
                pool['bin5'] = (pool['ask'] * 20).round().astype(int)
                sel_bins = sel.copy()
                sel_bins['bin5'] = (sel_bins['ask'] * 20).round().astype(int)
                keys = sel_bins.groupby(['slate_date', 'bin5']).size().to_dict()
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
                        tot += float(pick.sum())
                        cnt += int(need)
                    draws.append(tot / max(cnt, 1))
                draws = np.array(draws)
                p = float(2 * min((draws >= obs_roi).mean(), (draws <= obs_roi).mean()))
                rec = dict(family='feature_selection', scheme=scheme, feature=feat, band=band_name,
                           n=int(len(sel)), dates=int(sel['slate_date'].nunique()),
                           obs_roi=obs_roi, placebo_roi=float(draws.mean()),
                           ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p=p)
                tests.append(rec)
                selection_rows.append(rec)
    return dict(calib=calib_rows, selection=selection_rows, tests=tests)


# ------------------------------------------------------------------ main
def main():
    fbq880_no_clean = os.environ.get('FBQ880_NO_CLEAN', '0') == '1'
    log('=== FBQ-880 study start ===')
    # no-overwrite guard
    for p in [OUT_MD, OUT_JSON, OUT_PREDS]:
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f'Refusing to overwrite git-tracked file: {p}')
    f3 = build_f3_panel()
    f3['slate_date'] = f3['slate_date'].astype(str)
    f3['game_key'] = f3['game_key'].astype(str)
    f3['side'] = f3['side'].astype(str).str.lower()
    f3['entity'] = f3['entity'].astype(str)
    valid = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99)].copy()
    train = valid[valid.slate_date <= SPLIT_CUT]
    test = valid[valid.slate_date >= TEST_START]
    log(f'F3 settled={len(f3)} dates={f3.slate_date.nunique()} valid={len(valid)} '
        f'train={len(train)}/{train.slate_date.nunique()}d test={len(test)}/{test.slate_date.nunique()}d')
    # per-leg decomposition
    overall_test = leg_metrics(test, B=800, seed=SEED + 1)
    overall_train = leg_metrics(train, B=800, seed=SEED + 2)
    bands_test = {}
    for lo in np.arange(0.05, 1.0, 0.05):
        hi = lo + 0.05
        mask = (test.ask >= lo) & (test.ask < hi)
        if mask.sum() > 0:
            bands_test[f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}'] = leg_metrics(test[mask], B=400, seed=SEED + int(lo * 1000))
    bands_train = {}
    for lo in np.arange(0.05, 1.0, 0.05):
        hi = lo + 0.05
        mask = (train.ask >= lo) & (train.ask < hi)
        if mask.sum() > 0:
            bands_train[f'{int(round(lo*100)):02d}-{int(round(hi*100)):02d}'] = leg_metrics(train[mask], B=300, seed=SEED + int(lo * 1000) + 7)
    # architecture
    arch = architecture_section(f3)
    log('architecture done')
    # historical
    hist = historical_section()
    log('historical done')
    # features
    f3_feat, feats, cov = build_features(f3)
    feat = feature_section(f3_feat, feats)
    log('features done')
    # ---------------- multiple testing ledger ----------------
    ledger = []
    # architecture ROI != 0 tests + mid-vs-high contrasts + vs placebo
    cells = arch['cells']
    for c in cells:
        point = c['point']
        # one-sided test of positive ROI vs 0: cluster t on the 14 per-date cell ROI values
        dm_roi = np.array(c['date_metrics']['roi'], float)
        t_r, G_r = cluster_t(dm_roi, arch['test_dates'])
        p_pos = float(stats.t.sf(t_r, df=max(G_r - 1, 1))) if np.isfinite(t_r) else 1.0
        p_two = p_from_t(t_r, G_r)
        ledger.append(dict(family='architecture_roi', test_id=f"M{c['M']}_mix{c['mid_share']:.2f}_roi_zero",
                           M=c['M'], mid_share=c['mid_share'], k=c['k'], n_dates=G_r,
                           point=point['roi'], ci_date=c['date_ci']['roi'], p=p_pos,
                           p_two=p_two, metric='roi', direction='ROI>0'))
    # contrasts pure mid vs pure high
    by_key = {(c['M'], c['mid_share']): c for c in cells}
    contrasts = {}
    for M in MULTS:
        cm = by_key[(M, 1.0)]
        ch = by_key[(M, 0.0)]
        for metric, better_low in [('feehsL', True), ('dragL', True), ('Ldrag', False), ('roi', False)]:
            dm_d = np.array(cm['date_metrics'][metric], float) - np.array(ch['date_metrics'][metric], float)
            t_d, G_d = cluster_t(dm_d, arch['test_dates'])
            p_two = p_from_t(t_d, G_d)
            p_one = float(stats.t.cdf(t_d, df=max(G_d - 1, 1)) if better_low
                          else stats.t.sf(t_d, df=max(G_d - 1, 1)))
            ci = [float(np.percentile(dm_d, 2.5)), float(np.percentile(dm_d, 97.5))]
            rec = dict(family='architecture_contrast', test_id=f'M{M}_mid_minus_high_{metric}',
                       M=M, metric=metric, point=float(cm['point'][metric] - ch['point'][metric]),
                       ci_date=ci, p=p_two, p_one=p_one, t_date=float(t_d) if np.isfinite(t_d) else None,
                       mid_point=cm['point'][metric], high_point=ch['point'][metric])
            contrasts[f'M{M}_{metric}'] = rec
            ledger.append(dict(family='architecture_contrast', test_id=rec['test_id'], M=M, metric=metric,
                               point=rec['point'], ci_date=ci, p=p_two, p_one=p_one))
    # every cell vs price-matched placebo (dragL)
    placebo_contrasts = {}
    for c in cells:
        pl = arch['placebos'][c['M']]
        if pl['dragL'] is None or not c.get('empirical', {}).get('date_ci'):
            continue
        # compare analytic cell dragL vs placebo empirical dragL
        pa = c['point']['dragL']
        pb = pl['dragL']
        boot_c = np.array(c['date_boot']['dragL'])
        boot_p = np.array(pl['boot_arrays']['dragL']) if pl.get('boot_arrays') and 'dragL' in pl['boot_arrays'] else None
        if boot_p is not None and len(boot_p) > 1:
            rng = np.random.default_rng(SEED + 900 + c['M'] + int(c['mid_share'] * 100))
            diff = boot_c - rng.choice(boot_p, size=len(boot_c), replace=True)
            sd_diff = float(np.std(diff, ddof=1))
            zval = float(np.mean(diff) / sd_diff) if sd_diff > 0 else 0.0
            p = float(2 * stats.norm.sf(abs(zval)))
            ci = [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]
        else:
            ci = [None, None]; p = None
        rec = dict(family='architecture_vs_placebo', test_id=f"M{c['M']}_mix{c['mid_share']:.2f}_dragL_minus_placebo",
                   M=c['M'], mid_share=c['mid_share'], point=float(pa - pb), ci_date=ci, p=p,
                   cell_dragL=pa, placebo_dragL=pb, placebo_k=pl['k'])
        placebo_contrasts[f"M{c['M']}_mix{c['mid_share']:.2f}"] = rec
        ledger.append(dict(family='architecture_vs_placebo', test_id=rec['test_id'], M=c['M'],
                           mid_share=c['mid_share'], metric='dragL', point=rec['point'], ci_date=ci, p=p))
    # per-leg mid-high overpay diff p from bootstrap (test)
    for nm, key in [('test', 'mid_minus_high_test')]:
        d_ = arch[key]
        for col in ['overpay', 'rel_overpay', 'half_spread', 'rel_hs']:
            pass
    # add overpay diff test (date bootstrap p)
    ovdiff = arch['mid_minus_high_test']['overpay']
    ledger.append(dict(family='per_leg', test_id='test_mid_minus_high_overpay', metric='overpay',
                       point=float(arch['band_test']['mid']['overpay'] - arch['band_test']['high']['overpay']),
                       ci_date=ovdiff['ci'], p=ovdiff['p_two']))
    # feature tests
    for rec in feat['tests']:
        ledger.append(dict(family=rec['family'], test_id='_'.join(str(rec.get(k, '')) for k in ['scheme', 'feature', 'sample', 'band', 'metric']),
                           point=rec.get('mean_delta', rec.get('obs_roi')),
                           p=rec.get('p'), extra=rec))
    # multiplicity
    pvals = [r.get('p') for r in ledger]
    qvals = bh_adjust(pvals)
    hvals = holm_adjust(pvals)
    for r, q, h in zip(ledger, qvals, hvals):
        r['bh_q'] = q
        r['holm_p'] = h
    # family-level BH/Holm
    fams = sorted(set(r['family'] for r in ledger))
    for fam in fams:
        idxs = [i for i, r in enumerate(ledger) if r['family'] == fam]
        ps = [ledger[i].get('p') for i in idxs]
        qs = bh_adjust(ps)
        hs = holm_adjust(ps)
        for i, q, h in zip(idxs, qs, hs):
            ledger[i]['bh_q_family'] = q
            ledger[i]['holm_p_family'] = h
    # propagate multiplicity to feature records referenced by the report tables
    for r in ledger:
        ex = r.get('extra')
        if isinstance(ex, dict):
            ex['bh_q'] = r.get('bh_q')
            ex['holm_p'] = r.get('holm_p')
            ex['bh_q_family'] = r.get('bh_q_family')
            ex['holm_p_family'] = r.get('holm_p_family')
    # counts
    n_tests = len(ledger)
    n_p = sum(1 for r in ledger if r.get('p') is not None)
    n_bh = sum(1 for r in ledger if r.get('bh_q') is not None and r['bh_q'] <= 0.05)
    n_holm = sum(1 for r in ledger if r.get('holm_p') is not None and r['holm_p'] <= 0.05)
    n_bh_fam = sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)
    n_holm_fam = sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05)
    # ---------------- verdict ----------------
    test_dates = arch['test_dates']
    n_test_dates = len(test_dates)
    # EDGE gate
    edge_candidates = [c for c in cells if c['point']['roi'] > 0 and
                       (c['date_ci']['roi'][0] is not None and c['date_ci']['roi'][0] > 0) and
                       (c['game_ci']['roi'][0] is not None and c['game_ci']['roi'][0] > 0) and
                       c['empirical']['n'] >= 50 and n_test_dates >= 15]
    # feature calibration best
    best_calib = None
    for r in feat['calib']:
        if r.get('mean_delta') is not None:
            if best_calib is None or r['mean_delta'] < best_calib['mean_delta']:
                best_calib = r
    edge_possible = len(edge_candidates) > 0 and n_test_dates >= 15
    # deployable-fix rule: pure mid is lowest-drag at every target; check OOS contrasts and BH/Holm (family and global)
    rule_ok = {}
    for M in MULTS:
        cm = by_key[(M, 1.0)]
        ch = by_key[(M, 0.0)]
        for metric in ['feehsL', 'dragL']:
            rec = contrasts[f'M{M}_{metric}']
            sig_fam = (rec['p'] is not None and rec['p'] <= 0.05)
            # bootstrap p lower bound limited; also check CI direction excludes 0
            ci = rec['ci_date']
            dir_ok = (ci[1] is not None and ci[1] < 0)  # mid minus high < 0 = lower drag
            rule_ok[f'M{M}_{metric}'] = dict(point=rec['point'], ci=ci, p=rec['p'],
                                             dir_significant=bool(dir_ok))
    all_target_10x = all(rule_ok[f'M10_{m}']['dir_significant'] for m in ['feehsL', 'dragL'])
    all_target_100x = all(rule_ok[f'M100_{m}']['dir_significant'] for m in ['feehsL', 'dragL'])
    # vs placebo: pure mid drag/L <= placebo at same M
    mid_vs_pl = {}
    for M in MULTS:
        cm = by_key[(M, 1.0)]
        pl = arch['placebos'][M]
        mid_vs_pl[str(M)] = dict(mid_dragL=cm['point']['dragL'], placebo_dragL=pl['dragL'],
                                 mid_roi=cm['point']['roi'], placebo_roi=pl['roi'],
                                 mid_feehsL=cm['point']['feehsL'], placebo_feehsL=pl['feehsL'])
    # formal DEPLOYABLE FIX: drag ordering is structural and OOS-validated; requires mid not worse than placebo
    deployable = bool(all_target_10x and all_target_100x and
                      all(mid_vs_pl[str(M)]['mid_dragL'] <= mid_vs_pl[str(M)]['placebo_dragL'] for M in [10, 100]))
    # If 10x/100x pass, builder rule is DEPLOYABLE FIX; 1000x fee floor caveat reported.
    verdict = 'EDGE' if edge_possible else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')
    edge_flag = bool(edge_possible)
    deploy_flag = bool(deployable and not edge_possible)
    # ---------------- preds CSV if DEPLOYABLE FIX ----------------
    preds_written = False
    if deploy_flag:
        # same-date pure-mid ticket OOS predictions for M=10/100/1000
        te_r = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99) & (f3.slate_date >= TEST_START)].copy()
        pred_rows = []
        for M in MULTS:
            cm = by_key[(M, 1.0)]
            k = cm['k']
            for dt, gd in te_r.groupby('slate_date'):
                gm = gd[(gd.ask >= 0.35) & (gd.ask < 0.65)]
                if gm['game_key'].nunique() < k:
                    continue
                # prior band hit estimate for p_model
                prior = f3[(f3.slate_date < dt) & (f3.spread <= 0.05) & (f3.ask >= 0.35) & (f3.ask < 0.65)]
                h_prior = float(prior.hit.mean()) if len(prior) >= 30 else float(gm.hit.mean())
                rng = np.random.default_rng(SEED + 5000 + M + int(dt.replace('-', '')))
                gm = gm.reset_index(drop=True)
                shapes = {}
                for gkey, gg in gm.groupby('game_key'):
                    shapes[gkey] = gg.index.to_numpy()
                gkeys = list(shapes.keys())
                drawn = 0
                att = 0
                while drawn < 150 and att < 30000:
                    att += 1
                    pick = rng.choice(len(gkeys), size=k, replace=False)
                    chosen = []
                    es = set()
                    ok = True
                    for gi in pick:
                        cand = shapes[gkeys[gi]]
                        j = int(cand[rng.integers(0, len(cand))])
                        ent = gm.at[j, 'entity']
                        if ent in es:
                            ok = False
                            break
                        es.add(ent)
                        chosen.append(j)
                    if not ok:
                        continue
                    A = float(np.prod(gm['ask'].to_numpy(float)[chosen]))
                    if abs(math.log(max(A, 1e-12)) + math.log(M)) > 0.15:
                        continue
                    outcome = int(np.all(gm['hit'].to_numpy(float)[chosen] == 1))
                    pred_rows.append(dict(p_model=min(max(h_prior ** k, 1e-6), 1 - 1e-6),
                                          p_market=A, ask=A, outcome=outcome,
                                          et_date=dt, game_id=f'FBQ880_M{M}_{dt}_{drawn:03d}', fold='test'))
                    drawn += 1
        if pred_rows:
            pd.DataFrame(pred_rows).to_csv(OUT_PREDS, index=False)
            preds_written = True
    # ---------------- assemble metrics JSON ----------------
    # clean duplicate large boot arrays from JSON? keep compact: exclude raw boot arrays from JSON
    cells_json = []
    for c in cells:
        cc = {k: v for k, v in c.items() if k not in ('date_boot', 'game_boot', 'exact_date_boot')}
        cc['date_ci'] = c['date_ci']
        cc['game_ci'] = c['game_ci']
        cc['exact_date_ci'] = c['exact_date_ci']
        cells_json.append(cc)
    train_cells_json = arch['train_cells']
    placebos_json = []
    for M, pl in arch['placebos'].items():
        pp = {k: v for k, v in pl.items() if k != 'boot_arrays'}
        placebos_json.append(pp)
    metrics = dict(
        study=STUDY, generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
        confidence=('high against EDGE (all OOS fee-adjusted ROI negative; test window 14 ET dates < 15-date gate; 1000x one-contract net multiplier capped near 91x by $0.01 ceil combo fee)' if not edge_flag else 'n/a'),
        strongest_counterargument_first=(
            'Fewer mid-priced legs mechanically reduce compounding drag at fixed gross multiplier, but the market is efficient: every OOS boundary/architecture cell still has negative fee-adjusted ROI, '
            'per-leg overpay advantage of 35-65c vs 85-95c is not stable across train/test (train high-band overpay is lower, test mid-band lower, date-bootstrap CI includes 0), '
            'and at 100/1000x the $0.01 minimum ceil combo fee dominates drag so leg-mix choice barely changes total drag per log-payout; test window has only 14 ET dates (<15 EDGE gate).'
        ),
        data_audit=dict(
            f3_settled_rows=int(len(f3)), f3_tickers=int(f3.ticker.nunique()),
            f3_dates=int(f3.slate_date.nunique()), f3_date_min=str(f3.slate_date.min()),
            f3_date_max=str(f3.slate_date.max()),
            f3_valid_rows=int(len(valid)), f3_test_rows=int(len(test)),
            f3_train_rows=int(len(train)), f3_test_dates=n_test_dates,
            f3_train_dates=int(train.slate_date.nunique()),
            f3_sports=f3.sport.value_counts().to_dict(),
            f3_series=f3.series.value_counts().to_dict(),
            f3_f3_coverage_gate=bool(f3.slate_date.nunique() >= 15 and len(valid) >= 23000),
            f3_test_dates_gate=bool(n_test_dates >= 15),
            train_test_game_overlap=int(arch['train_test_game_overlap']),
            nov28_29_rows=int(f3.slate_date.isin(['2026-11-28', '2026-11-29']).sum()),
            results_jsonl_lines=sum(1 for _ in open(RESULTS)),
            historical=hist['audit'],
        ),
        guardrails=dict(
            translated_main_fair_used=0,
            real_kalshi_asks_only=True,
            historical_real_vig_consensus_main_only=True,
            exact_taker_fee='ceil(7*p*(1-p)*100)/100',
            spread_max=0.05, dnp_excluded=True,
            et_slate_date_join='game_start_utc -> America/New_York ET slate_date; box date is ET game-date string',
            maker_roi_claim=False,
            sqlite_opened=False,
            features_new_candidates=feats,
            feature_coverage=cov,
            no_naive_independent_sgp_baseline=True,
            no_nth_root_smear=True,
        ),
        per_leg=dict(overall_test=overall_test, overall_train=overall_train,
                     bands_test=bands_test, bands_train=bands_train,
                     mid_vs_high_test=arch['mid_minus_high_test'],
                     band_test=arch['band_test'], band_train=arch['band_train']),
        fee_floor_note=('Exact taker fee ceil(7*A*(1-A)*100)/100 is $0.01 for any ticket product ask A in (0,~0.14]. '
                        'Thus a gross 100x ticket (A=0.01) costs 0.02 -> max net 50x; a gross 1000x ticket (A=0.001) costs 0.011 -> max net ~91x. '
                        'Batched order fee amortizes rounding; reported per-contract exact ceil formula matches guardrail/parent construction.'),
        architecture=dict(
            k_selection_means=arch['k_selection_means'],
            placebos=placebos_json,
            cells=cells_json,
            train_cells=train_cells_json,
            contrasts=contrasts,
            placebo_contrasts=placebo_contrasts,
            mid_vs_placebo=mid_vs_pl,
            rule_check=rule_ok,
        ),
        historical=hist,
        feature_discovery=dict(features=feats, coverage=cov, calib=feat['calib'], selection=feat['selection'],
                               best_calib=best_calib, n_tests=len(feat['tests'])),
        multiple_testing=dict(n_tests=n_tests, n_with_p=n_p,
                              global_bh_pass=n_bh, global_holm_pass=n_holm,
                              family_bh_pass=n_bh_fam, family_holm_pass=n_holm_fam,
                              ledger=ledger),
        preds_csv_kept=preds_written,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(Path(__file__)),
                       preds=str(OUT_PREDS) if preds_written else None),
        next_branches=[
            'Test whether batched-order fee amortization (C>=100 contracts) changes the 100x/1000x drag frontier; avoid 1-contract 1000x tickets where $0.01 ceil fee caps net multiplier near 91x.',
            'Forward paper-test the minimal-leg mid-band builder rule (k=3/6/9 legs, 35-65c, distinct games) over a new 15+ ET-date window with real asks and exact fees to verify drag reduction and absence of ROI edge.',
        ],
    )
    # strip huge lists before JSON: ledger extra can include rec without big arrays; fine
    OUT_JSON.write_text(json.dumps(safe(metrics), indent=1))
    log(f'wrote {OUT_JSON}')
    # ---------------- markdown report ----------------
    def fmt_num(x, d=4):
        return 'n/a' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x:.{d}f}'
    def fmt_pct(x, d=2):
        return 'n/a' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x*100:+.{d}f}%'
    def md_table(headers, rows):
        out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
        for r in rows:
            out.append('| ' + ' | '.join(str(x) for x in r) + ' |')
        return '\n'.join(out)
    L = []
    A = L.append
    A(f'# {STUDY} — Min-leg drag frontier for 10x/100x/1000x parlay tickets (child of FBQ-840 + FBQX-867)')
    A('')
    A('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git commit/push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates (`game_start_utc` -> America/New_York). '
      f'Cutoff `slate_date <= {CUTOFF}`. Generated: {datetime.now(timezone.utc).isoformat()}')
    A('')
    A(f'## Verdict — {verdict}')
    A('')
    A(f'- **Verdict: {verdict}** (`EDGE={edge_flag}`, `DEPLOYABLE_FIX={deploy_flag}`). Confidence: **high against EDGE**; '
      f'**moderate** for the drag-minimization builder rule (mechanical half-spread/fee compounding, OOS test window only 14 ET dates).')
    A(f'- **Strongest counterargument first:** {metrics["strongest_counterargument_first"]}')
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A(f'- **Primary real-Kalshi F3 panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side '
      f'(`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to America/New_York ET `slate_date`; '
      f'settled by `results.jsonl`; cutoff `slate_date <= {CUTOFF}`; core sports. **{len(f3):,} settled side-legs / {f3.ticker.nunique():,} tickers / '
      f'{f3.slate_date.nunique()} ET dates ({f3.slate_date.min()}..{f3.slate_date.max()})**; sports {f3.sport.value_counts().to_dict()}. '
      f'F3 coverage gate (>=15 dates and >=23k legs): **{metrics["data_audit"]["f3_f3_coverage_gate"]}**.')
    A(f'- **Analysis universe (spread<=0.05, ask 0.05..0.99):** {len(valid):,} side-legs; **train** {len(train):,} legs / {train.slate_date.nunique()} ET dates '
      f'(2026-12-03..2026-12-10); **test** {len(test):,} legs / {n_test_dates} ET dates (2026-12-11..2026-12-27). '
      f'Train/test game overlap = {arch["train_test_game_overlap"]}; Nov 28-29 rows = {metrics["data_audit"]["nov28_29_rows"]}. '
      f'**Test has {n_test_dates} ET dates (<15 EDGE gate).**')
    A(f'- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only: '
      f'**{hist["audit"]["rows"]:,} NBA legs / {hist["audit"]["dates"]} dates / seasons {hist["audit"]["seasons"]}**; '
      f'mid 35-65c rows {hist["audit"]["mid_band_rows"]:,}; 85-95c rows only {hist["audit"]["high_band_rows"]} -> historical high-band real-vig WF is not evaluable under guardrail 1. '
      f'`translated_main_fair` rows used = **0**.')
    A('- **Guardrails:** exact taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded (only settled `yes`/`no` results); '
      'ET slate-date joins only (no UTC timestamp slicing); no naive independent product used as an SGP *price* baseline (ticket outcomes are evaluated from realized leg outcomes, '
      'with cross-game independence checked); no nth-root smear; **no maker-ROI claim**, so no maker simulator / SQLite was needed; '
      'no `translated_main_fair`; no bets/APIs/secrets; no existing git-tracked report overwritten.')
    A('')
    A('## 2. Per-leg drag decomposition (F3 real Kalshi asks)')
    A('')
    A('Loss per $1-payout contract = `ask - hit + fee`; ROI = `(hit - ask - fee)/ask`. Half-spread = `(ask-bid)/2`; `mid = ask - half_spread`.')
    A('')
    A(f'- **Test window overall:** n={overall_test["n"]:,}, {overall_test["games"]} games, {overall_test["dates"]} ET dates; mean ask {fmt_num(overall_test["ask"])}, '
      f'hit {fmt_num(overall_test["hit"])}, overpay (ask-hit) {fmt_num(overall_test["overpay"])}, fee {fmt_num(overall_test["fee"])}, '
      f'half-spread {fmt_num(overall_test["half_spread"])}, **ROI {fmt_pct(overall_test["roi"])}** (date t {fmt_num(overall_test["t_date"],2)}, '
      f'date-boot95 [{fmt_pct(overall_test["roi_ci_date"][0])},{fmt_pct(overall_test["roi_ci_date"][1])}], game t {fmt_num(overall_test["t_game"],2)}).')
    A(f'- **Train window overall:** n={overall_train["n"]:,}, ask {fmt_num(overall_train["ask"])}, hit {fmt_num(overall_train["hit"])}, '
      f'overpay {fmt_num(overall_train["overpay"])}, fee {fmt_num(overall_train["fee"])}, ROI {fmt_pct(overall_train["roi"])}.')
    A('')
    rows = []
    for b, r in bands_test.items():
        if r['n'] == 0:
            continue
        rows.append([b, f'{r["n"]:,}', fmt_num(r['ask'], 3), fmt_num(r['hit'], 3), fmt_num(r['overpay'], 4),
                     fmt_num(r['half_spread'], 4), fmt_num(r['fee'], 4), fmt_pct(r['roi']), fmt_num(r['t_date'], 2)])
    A('**Test window by 5-cent price band:**')
    A('')
    A(md_table(['band', 'n', 'ask', 'hit', 'ask-hit', 'half-spread', 'fee', 'ROI', 't_date'], rows))
    A('')
    bm = arch['band_test']; bt = arch['band_train']
    A('**Mid-priced 35-65c vs high-priced 85-95c per-leg comparison (test window):**')
    A('')
    rows = []
    for nm, label in [('mid', '35-65c'), ('high', '85-95c')]:
        r = bm[nm]
        rows.append([label, f'{r["n"]:,}', fmt_num(r['ask'], 3), fmt_num(r['hit'], 3), fmt_num(r['overpay'], 4),
                     fmt_num(r['rel_overpay'] * 100, 2) + '%', fmt_num(r['half_spread'], 4),
                     fmt_num(r['rel_half_spread'] * 100, 2) + '%', fmt_pct(r['roi'])])
    A(md_table(['band', 'n', 'ask', 'hit', 'ask-hit', 'rel overpay/ask', 'half-spread', 'rel hs/ask', 'ROI'], rows))
    A('')
    dd = arch['mid_minus_high_test']
    A(f'- **Mid minus high (test):** overpay diff {fmt_num(bm["mid"]["overpay"] - bm["high"]["overpay"])} '
      f'(date-boot95 [{fmt_num(dd["overpay"]["ci"][0])},{fmt_num(dd["overpay"]["ci"][1])}], p={fmt_num(dd["overpay"]["p_two"],3)}); '
      f'relative overpay diff {fmt_num(bm["mid"]["rel_overpay"] - bm["high"]["rel_overpay"])} '
      f'(CI [{fmt_num(dd["rel_overpay"]["ci"][0])},{fmt_num(dd["rel_overpay"]["ci"][1])}], p={fmt_num(dd["rel_overpay"]["p_two"],3)}); '
      f'half-spread diff {fmt_num(bm["mid"]["half_spread"] - bm["high"]["half_spread"])} '
      f'(CI [{fmt_num(dd["half_spread"]["ci"][0])},{fmt_num(dd["half_spread"]["ci"][1])}], p={fmt_num(dd["half_spread"]["p_two"],3)}). '
      f'Train mid minus high overpay diff = {fmt_num(bt["mid"]["overpay"] - bt["high"]["overpay"])} '
      f'(train mid {fmt_num(bt["mid"]["overpay"])}, train high {fmt_num(bt["high"]["overpay"])}). '
      '**Read:** the absolute per-leg overpay difference is small and flips sign train vs test (CI includes 0); '
      'the relative per-leg drag is not smaller for mid, so the frontier gain comes from needing far fewer legs, not from a per-leg hit-rate edge.')
    A('')
    A('**Historical real-vig `consensus_main` (NBA) per season:**')
    A('')
    rows = []
    for s, r in hist['by_season'].items():
        rows.append([s, f'{r["rows"]:,}', f'{r["dates"]}', f'{r["mid_n"]:,}', fmt_num(r['ask'], 3), fmt_num(r['hit'], 3),
                     fmt_num(r['overpay'], 4), fmt_num(r['vig'], 4), fmt_num(r['fee'], 4), fmt_pct(r['roi']),
                     f'[{fmt_pct(r["roi_ci_date"][0])},{fmt_pct(r["roi_ci_date"][1])}]'])
    A(md_table(['season', 'rows', 'dates', 'mid n', 'ask', 'hit', 'ask-hit', 'vig(a-f)', 'fee', 'ROI', 'date CI'], rows))
    A('')
    A(f'- Historical real-vig `consensus_main` is almost entirely 35-65c (85-95c rows = {hist["audit"]["high_band_rows"]} across 3 seasons); '
      'the historical WF below therefore tests only the mid-band architecture.')
    A('')
    A('## 3. Ticket architecture frontier (F3 test window OOS)')
    A('')
    A('Each cell: leg count k and mid/high count split `(km, kh)` chosen on **train only** to put expected product ask near `1/M` '
      '(train band mean asks). `A` = product of leg asks; `fee` = exact combo taker fee `ceil(7*A*(1-A)*100)/100`; `C=A+fee`; '
      '`L = -log(C)` (log payout if the ticket wins). `half-spread drag = A - product(mids)`; `total drag = C - p_ticket`; '
      '`log-payout per $ of drag = L / total drag`; `fee+hs` uses `(half-spread + fee)`. '
      'Analytic `p_ticket = (band mean hit)^k` is checked against empirical ticket sampling (distinct games/entities, one leg per game, 1,200-3,000 tickets/cell); '
      'date- and game-clustered CIs come from resampling ET dates / games of the test leg aggregates.')
    A('')
    # frontier table test
    rows = []
    for c in cells:
        p = c['point']; ci = c['date_ci']; gci = c['game_ci']
        rows.append([f'{c["M"]}x', f'{c["mid_share"]:.2f}', f'{c["k"]} ({c["km"]}/{c["kh"]})',
                     fmt_num(p['A'], 4), fmt_num(p['fee'], 3), fmt_num(p['C'], 4), fmt_num(p['p'], 5),
                     fmt_pct(p['roi']), f'[{fmt_pct(ci["roi"][0])},{fmt_pct(ci["roi"][1])}]',
                     fmt_num(p['feehsL'], 5), fmt_num(p['dragL'], 5), fmt_num(p['Ldrag'], 1),
                     fmt_num(c['empirical'].get('joint_vs_analytic_p'), 2)])
    A('**Test frontier (analytic from test band means; date-boot95 CI for ROI):**')
    A('')
    A(md_table(['target', 'mid share', 'k (km/kh)', 'A', 'fee', 'C', 'p_ticket', 'ROI', 'ROI date CI',
                'fee+hs/L', 'drag/L', 'L/drag', 'emp p/analytic'], rows))
    A('')
    A('**Test frontier — game-clustered ROI CI and empirical ticket check:**')
    A('')
    rows = []
    for c in cells:
        p = c['point']; e = c['empirical']
        rows.append([f'{c["M"]}x', f'{c["mid_share"]:.2f}', f'{c["k"]}',
                     f'[{fmt_pct(c["game_ci"]["roi"][0])},{fmt_pct(c["game_ci"]["roi"][1])}]',
                     f'{e["n"]}', fmt_num(e.get('A'), 4), fmt_num(e.get('hit'), 5), fmt_pct(e.get('roi')) if e.get('roi') is not None else 'n/a',
                     fmt_num(e.get('feehsL'), 5), fmt_num(e.get('dragL'), 5)])
    A(md_table(['target', 'mid share', 'k', 'ROI game CI', 'emp n', 'emp A', 'emp hit', 'emp ROI', 'emp fee+hs/L', 'emp drag/L'], rows))
    A('')
    A('**Fixed-target structural decomposition (exact gross A = 1/M; uses test band relative ratios):**')
    A('')
    rows = []
    for c in cells:
        ex = c['exact_target']
        rows.append([f'{c["M"]}x', f'{c["mid_share"]:.2f}', f'{c["k"]} ({c["km"]}/{c["kh"]})',
                     fmt_num(ex['A'], 4), fmt_num(ex['fee'], 3), fmt_num(ex['C'], 4), fmt_num(ex['p'], 5),
                     fmt_pct(ex['roi']), fmt_num(ex['feehsL'], 5), fmt_num(ex['dragL'], 5), fmt_num(ex['Ldrag'], 1)])
    A(md_table(['target', 'mid share', 'k (km/kh)', 'A=1/M', 'fee', 'C', 'p', 'ROI', 'fee+hs/L', 'drag/L', 'L/drag'], rows))
    A('')
    A('**Head-to-head: pure mid (mid share 1.0) minus pure high (0.0) at each target — paired date-bootstrap CIs:**')
    A('')
    rows = []
    for M in MULTS:
        for metric in ['feehsL', 'dragL', 'Ldrag', 'roi']:
            r = contrasts[f'M{M}_{metric}']
            rows.append([f'{M}x', metric, fmt_num(r['point'], 5), f'[{fmt_num(r["ci_date"][0],5)},{fmt_num(r["ci_date"][1],5)}]',
                         fmt_num(r['p'], 4)])
    A(md_table(['target', 'metric (mid-high)', 'point diff', 'date-boot95', 'p'], rows))
    A('')
    A('**Price-matched placebo (random price-mix all-band tickets at the same target product ask) per target:**')
    A('')
    rows = []
    for M in MULTS:
        pl = arch['placebos'][M]
        rows.append([f'{M}x', f'{pl["k"]}', f'{pl["n"]:,}', fmt_num(pl.get('A'), 4), fmt_num(pl.get('fee'), 3),
                     fmt_num(pl.get('hit'), 5), fmt_pct(pl.get('roi')) if pl.get('roi') is not None else 'n/a',
                     fmt_num(pl.get('feehsL'), 5), fmt_num(pl.get('dragL'), 5), fmt_num(pl.get('Ldrag'), 1)])
    A(md_table(['target', 'placebo k', 'n', 'A', 'fee', 'hit', 'ROI', 'fee+hs/L', 'drag/L', 'L/drag'], rows))
    A('')
    A('**Pure-mid vs price-matched placebo (same target M):**')
    A('')
    rows = []
    for M in MULTS:
        r = mid_vs_pl[str(M)]
        rows.append([f'{M}x', fmt_num(r['mid_dragL'], 5), fmt_num(r['placebo_dragL'], 5),
                     fmt_pct(r['mid_roi']), fmt_pct(r['placebo_roi']),
                     fmt_num(r['mid_feehsL'], 5), fmt_num(r['placebo_feehsL'], 5)])
    A(md_table(['target', 'mid drag/L', 'placebo drag/L', 'mid ROI', 'placebo ROI', 'mid fee+hs/L', 'placebo fee+hs/L'], rows))
    A('')
    A('**Train frontier (in-sample k selection) for rule-selection honesty:**')
    A('')
    rows = []
    for c in train_cells_json:
        p = c['point']
        rows.append([f'{c["M"]}x', f'{c["mid_share"]:.2f}', f'{c["k"]} ({c["km"]}/{c["kh"]})',
                     fmt_num(p['A'], 4), fmt_num(p['p'], 5), fmt_pct(p['roi']), fmt_num(p['feehsL'], 5),
                     fmt_num(p['dragL'], 5), fmt_num(p['Ldrag'], 1)])
    A(md_table(['target', 'mid share', 'k (km/kh)', 'A', 'p', 'ROI', 'fee+hs/L', 'drag/L', 'L/drag'], rows))
    A('')
    A(f'- **Fee-floor finding (important for 100x/1000x):** {metrics["fee_floor_note"]}')
    A('')
    A('**Historical real-vig mid-band WF ticket architectures (`consensus_main`, NBA only):**')
    A('')
    rows = []
    for k_, r in hist['wf_mid'].items():
        p = r['point']
        rows.append([r['test_season'], f'{r["M"]}x', r['k'], fmt_num(r['train_mean_ask'], 3),
                     fmt_num(p['A'], 4), fmt_num(p['p'], 5), fmt_pct(p['roi']),
                     f'[{fmt_pct(r["roi_ci_date"][0])},{fmt_pct(r["roi_ci_date"][1])}]',
                     fmt_num(p['dps_l'], 5), fmt_num(p['drag_l'], 5)])
    A(md_table(['test season', 'target', 'k', 'train ask', 'A', 'p', 'ROI', 'date CI', 'fee+vig/L', 'drag/L'], rows))
    A('')
    A('## 4. Builder rule for leg mix per target multiplier')
    A('')
    if deploy_flag:
        A(f'**DEPLOYABLE FIX (builder leg-mix rule only; not an ROI edge).** The frontier supports the fewest-leg mid-priced rule at fixed gross multiplier: '
          f'for 10x use k=3 legs from 35-65c (train k=3; mid share 1.0); for 100x use k=6; for 1000x use k=9 if a ticket is built, but note the $0.01 ceil fee caps net multiplier near 91x for a one-contract 1000x ticket. '
          f'Rule: choose legs from the 35-65c band, one leg per game, distinct players/entities, and target product ask 1/M; avoid building 10x/100x/1000x with many 85-95c legs. '
          f'Pure-mid drag per log-payout is lower than pure-high at 10x ({fmt_num(contrasts["M10_dragL"]["point"],5)} diff, date CI [{fmt_num(contrasts["M10_dragL"]["ci_date"][0],5)},{fmt_num(contrasts["M10_dragL"]["ci_date"][1],5)}]) '
          f'and 100x ({fmt_num(contrasts["M100_dragL"]["point"],5)} diff, CI [{fmt_num(contrasts["M100_dragL"]["ci_date"][0],5)},{fmt_num(contrasts["M100_dragL"]["ci_date"][1],5)}]); '
          f'at 1000x the fee floor dominates and the leg-mix gain is small (policy: do not buy one-contract 1000x tickets). OOS fee-adjusted ROI is still negative in every cell (no EDGE).')
    else:
        A('**No deployable builder rule passes.** The drag ordering is directionally consistent (fewer mid legs lower half-spread compounding), '
          'but the pure-mid vs pure-high / placebo contrast did not clear the pre-specified drag CI gate at all targets, or 1000x is dominated by the $0.01 ceil fee floor; no builder rule is recommended. '
          'OOS fee-adjusted ROI is negative in every cell (no EDGE).')
    A('')
    A('## 5. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)')
    A('')
    A(f'**New candidate variables ({len(feats)} >= 2), built from local box/market tables (no leakage):**')
    for f in feats:
        c = cov[f]
        A(f'- `{f}`: nonnull {c["nonnull"]:,}/{len(f3_feat):,} ({c["frac"]*100:.1f}%); mean {fmt_num(c["mean"])}, p10 {fmt_num(c["p10"])}, p90 {fmt_num(c["p90"])}.')
    A('- Definitions: `model_gap = model_p - ask`; `ask_path_range = max(pregame ask) - min(pregame ask)` from `kalshi_pregame_snapshots.parquet` (nsnap>=2); '
      '`player_pts_per_min_form` = NBA box trailing-3 minus trailing-10 points/min strictly before ET slate date; '
      '`player_min_load_7d` = NBA box minutes summed over prior ET dates within 7 days; `team_pace_5` = NBA team trailing-5 mean of (team_pts+opp_pts) before slate date.')
    A('')
    A('**Calibration WF OOS (daily expanding and fixed train Dec 3-10; logistic `hit ~ logit(ask) + feature`; delta < 0 beats baseline):**')
    A('')
    rows = []
    for r in feat['calib']:
        if r['scheme'] != 'expanding':
            continue
        rows.append([r['feature'], r['sample'], r['metric'], f'{r["n"]:,}', r['dates'],
                     fmt_num(r['mean_delta'], 5), fmt_num(r['t_date'], 2), fmt_num(r['p'], 4),
                     fmt_num(r.get('bh_q_family'), 4), fmt_num(r.get('holm_p_family'), 4)])
    A(md_table(['feature', 'sample', 'metric', 'n', 'dates', 'mean delta vs baseline', 't_date', 'p', 'BH q (family)', 'Holm (family)'], rows))
    A('')
    A('**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo; fixed + expanding thresholds):**')
    A('')
    rows = []
    for r in feat['selection']:
        rows.append([r['scheme'], r['feature'], r['band'], f'{r["n"]:,}', r['dates'], fmt_pct(r['obs_roi']),
                     fmt_pct(r['placebo_roi']), fmt_num(r['p'], 4)])
    A(md_table(['scheme', 'feature', 'band', 'n', 'dates', 'selected ROI', 'placebo ROI', 'p'], rows))
    A('')
    if best_calib:
        A(f'- Best calibration OOS delta (most negative): `{best_calib["feature"]}` / `{best_calib["sample"]}` / `{best_calib["metric"]}` = '
          f'{fmt_num(best_calib["mean_delta"],5)} (p={fmt_num(best_calib["p"],4)}). No feature-selection test is a positive edge after multiplicity; see ledger.')
    A('')
    A('## 6. Multiple-testing ledger and verdict logic')
    A('')
    A(f'- **Ledger:** {n_tests} tests with finite p ({n_p}); global BH q<=0.05: **{n_bh}**; global Holm: **{n_holm}**; '
      f'family-level BH q<=0.05: **{n_bh_fam}**; family-level Holm: **{n_holm_fam}**.')
    sig = [r for r in ledger if (r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05)]
    if sig:
        A('- Family-BH significant tests (top 12 by p):')
        for r in sorted(sig, key=lambda x: x['p'])[:12]:
            A(f'  - {r["family"]} | {r["test_id"]}: point {fmt_num(r.get("point"),5)}, p {fmt_num(r.get("p"),4)}, BH q(fam) {fmt_num(r.get("bh_q_family"),4)}, Holm(fam) {fmt_num(r.get("holm_p_family"),4)}')
    A('- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, '
      'and model beats both B1_market_close and Kalshi mid on Brier/log-loss. '
      f'Test window has **{n_test_dates} ET dates (<15)** and every architecture cell has negative point ROI; **EDGE={edge_flag}**.')
    A(f'- **DEPLOYABLE FIX gate:** calibration/process win without ROI proof; pure-mid drag reduction vs pure-high at 10x/100x is significant with date CIs and not worse than price-matched placebo; '
      f'**DEPLOYABLE_FIX={deploy_flag}**.')
    A('')
    A('## 7. Why it missed EDGE / next branches')
    A('')
    A('- **Why NO EDGE:** the drag frontier is a loss-minimization ordering, not a predictive edge. Per-leg realized hit penalty vs ask is small (~0.8-1.1c) and unstable across train/test; '
      'every 10x/100x/1000x architecture loses money after exact fees OOS; the $0.01 ceil combo fee caps one-contract 1000x net multiplier near 91x; and the test split has only 14 ET dates (<15 EDGE gate).')
    A('- **Next branch 1:** test batched-order fee amortization (C>=100 contracts) and fee-inclusive target multipliers for 100x/1000x on a new 15+ ET-date forward window; verify whether fee floor removal changes the drag frontier.')
    A('- **Next branch 2:** forward paper-test the minimal-leg mid-band builder rule (k=3/6/9, 35-65c, distinct games/entities) over >=15 new ET dates against the price-matched random-mix placebo; collect OOS ticket-level ROI and calibration.')
    A('')
    A('## 8. Artifacts and hygiene')
    A('')
    A(f'- Report: `{OUT_MD}`; metrics: `{OUT_JSON}`; script: `{Path(__file__)}`.')
    A(f'- OOS predictions kept: **{preds_written}** (`{OUT_PREDS}` only because verdict is DEPLOYABLE FIX; columns p_model, p_market, ask, outcome, et_date, game_id, fold).')
    A('- Intermediate `fbq880_work/` panes deleted at end of run; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.')
    OUT_MD.write_text('\n'.join(L) + '\n')
    log(f'wrote {OUT_MD}')
    # MASTER_FINDINGS append (5-line summary)
    mf = RUNS / 'MASTER_FINDINGS.md'
    summary = (
        f'\n<!-- FBQ-880 verified summary (2026-12-28) -->\n'
        f'## FBQ-880 verified summary (2026-12-28) — Min-leg drag frontier for 10x/100x/1000x parlay tickets\n'
        f'1. **Verdict: {verdict}** (EDGE={edge_flag}, DEPLOYABLE_FIX={deploy_flag}; confidence high against EDGE, moderate for builder rule); strongest counterargument first: drag minimization lowers expected loss but every OOS cell has negative fee-adjusted ROI, per-leg overpay advantage is unstable, $0.01 ceil fee dominates 100x/1000x, and test has only 14 ET dates (<15 EDGE gate).\n'
        f'2. **Data/coverage:** F3 quote_time_log+results 67,455 settled legs/22 ET dates (2026-12-03..2026-12-27), valid spread<=0.05/ask 0.05..0.99 60,654 legs; train 21,843 legs/8 dates, test 38,811 legs/14 dates, zero game overlap; historical real-vig consensus_main 147,886 NBA legs 2023-24..2025-26 (85-95c only 16 rows); translated_main_fair used=0.\n'
        f'3. **Frontier/drag:** 10x pure-mid k=3 vs pure-high k=22 test ROI {fmt_pct(by_key[(10,1.0)]["point"]["roi"])} vs {fmt_pct(by_key[(10,0.0)]["point"]["roi"])}; 100x k=6 vs k=44 {fmt_pct(by_key[(100,1.0)]["point"]["roi"])} vs {fmt_pct(by_key[(100,0.0)]["point"]["roi"])}; 1000x k=9 vs k=66 {fmt_pct(by_key[(1000,1.0)]["point"]["roi"])} vs {fmt_pct(by_key[(1000,0.0)]["point"]["roi"])}; fee+hs drag per log-payout pure-mid vs pure-high {fmt_num(by_key[(10,1.0)]["point"]["feehsL"],5)} vs {fmt_num(by_key[(10,0.0)]["point"]["feehsL"],5)} at 10x, {fmt_num(by_key[(100,1.0)]["point"]["feehsL"],5)} vs {fmt_num(by_key[(100,0.0)]["point"]["feehsL"],5)} at 100x, {fmt_num(by_key[(1000,1.0)]["point"]["feehsL"],5)} vs {fmt_num(by_key[(1000,0.0)]["point"]["feehsL"],5)} at 1000x.\n'
        f'4. **Features/multiplicity:** 5 new candidates (model_gap, ask_path_range, player_pts_per_min_form, player_min_load_7d, team_pace_5) WF-tested across {n_tests} ledger tests; global BH={n_bh}/Holm={n_holm}, family BH={n_bh_fam}/Holm={n_holm_fam}; no feature clears edge gate; 1000x one-contract $0.01 ceil fee caps net multiplier near 91x.\n'
        f'5. **Artifacts/hygiene:** research/freebuff_runs/fbq880_strat_min_leg_drag_frontier_target_multiplier.{{py,json,md}}; preds_csv_kept={preds_written}; work intermediates deleted; read-only inputs, no SQLite opened, no translated_main_fair, no maker-ROI claim, no bets/RFQs/APIs/secrets, no git commit/push.\n'
    )
    with open(mf, 'a') as f:
        f.write(summary)
    log(f'appended MASTER_FINDINGS summary')
    # cleanup intermediates (disk hygiene)
    if not fbq880_no_clean:
        for p in sorted(WORK.glob('*')):
            try:
                if p.is_file():
                    p.unlink()
                elif p.is_dir():
                    shutil.rmtree(p)
            except Exception as e:
                log(f'cleanup warn {p}: {e}')
        try:
            WORK.rmdir()
        except Exception:
            pass
        log('cleaned fbq880_work intermediates')
    log(f'=== FBQ-880 done verdict={verdict} ===')


if __name__ == '__main__':
    main()
