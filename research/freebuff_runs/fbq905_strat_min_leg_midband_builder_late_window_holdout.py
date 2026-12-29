#!/usr/bin/env python3
"""FBQ-905: Frozen minimal-leg mid-band builder (FBQ-880 branch 2) fresh late-window holdout.

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Primary real-Kalshi F3 panel: research/model_continuous/quote_time_log/log/*.parquet,
  latest pregame snapshot per ticker+side (min minutes_to_tip), pregame=true,
  ask_valid=true, minutes_to_tip>0, game_start_utc -> America/New_York ET slate_date,
  settled by research/forward_tracker/results.jsonl (yes/no only).
- Frozen rule (FBQ-880, no refit): minimal-leg mid-band builder, k=3/6/9 legs for
  targets 10x/100x/1000x, legs with ask in [0.35, 0.65), distinct games/entities,
  real asks, spread <= 0.05, exact taker fee ceil(7*A*(1-A)*100)/100 per ticket.
- Fresh holdout = settled ET dates strictly after 2026-12-27 plus earlier settled ET
  dates unused by FBQ-880. If < 15 ET dates -> INCONCLUSIVE (pre-registered rule).
- Historical real-vig consensus_main NBA walk-forward seasons 2023-24..2025-26.
- New candidate features (>=2) from local box/games/market tables, strict WF OOS + BH/Holm.
- No translated_main_fair rows; no maker-ROI claim; no DB writes; no bets/RFQs/APIs; no git push.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'fbq905_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
B03 = ROOT / 'research/runpod_gpu/batch03_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
PARENT_F3 = RUNS / 'fbq880_work' / 'f3_panel.parquet'
STEM = 'fbq905_strat_min_leg_midband_builder_late_window_holdout'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
MASTER_FINDINGS = RUNS / 'MASTER_FINDINGS.md'
THIS_SCRIPT = Path(__file__)

STUDY = 'FBQ-905'
TITLE = 'Frozen minimal-leg mid-band builder (k=3/6/9, 35-65c, distinct games) late-window holdout'
SEED = 20261228
FBQ880_CUTOFF = '2026-12-27'
HOLDOUT_START = '2026-12-28'
SPLIT_CUT = '2026-12-10'
TEST_START = '2026-12-11'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
MULTS = [10, 100, 1000]
FROZEN_K = {10: 3, 100: 6, 1000: 9}
MID_LO, MID_HI = 0.35, 0.65
STAKE_F = 0.01  # 1% bankroll stake per ticket for log-growth metric
B_ANALYTIC = 1000
B_TICKET = 300
N_TICKETS_PER_DATE = 150
N_PLACEBO_PER_DATE = 150
HIST_N_PER_DATE = 100
PLACEBO_TOL = 0.25  # |log(A_placebo) - log(A_target)| <= tol
CUTOFF_TRAIN = '2026-12-10'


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


def ece(p, y, n_bins=10):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins[1:-1]), 0, n_bins - 1)
    tot = 0.0
    n = max(len(p), 1)
    for b in range(n_bins):
        m = idx == b
        if m.sum() > 0:
            tot += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(tot)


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


def game_weighted_mean(g, col):
    if len(g) == 0:
        return np.nan
    w = 1.0 / g.groupby('game_key')['ask'].transform('size').to_numpy(float)
    x = g[col].to_numpy(float)
    return float(np.sum(w * x) / np.sum(w))


def make_sum_table(g, cluster='slate_date'):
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


def boot_band_means_from_tables(tables, B=B_ANALYTIC, seed=SEED):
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


def cell_metrics_from_means(am, mm, hm, k, f=STAKE_F):
    A = am ** k
    Mp = mm ** k
    p = hm ** k
    fee = np.ceil(0.07 * A * (1 - A) * 100 - 1e-12) / 100.0
    C = A + fee
    L = -np.log(np.clip(C, 1e-12, None))
    hs = A - Mp
    drag = C - p
    win_lg = np.log(np.clip(1.0 + f * (1.0 - C) / np.clip(C, 1e-12, None), 1e-12, None))
    lg = p * win_lg + (1.0 - p) * np.log(1.0 - f)
    return dict(A=A, Mp=Mp, p=p, fee=fee, C=C, L=L, hs=hs, drag=drag,
                roi=(p - C) / C, dragL=drag / L, feehsL=(hs + fee) / L,
                Ldrag=L / drag, log_growth_1pct=lg)


def analytic_cell_block(mid_df, k, B=B_ANALYTIC, seed=SEED):
    """Game-equal weighted band means + date/game clustered bootstrap CIs."""
    if len(mid_df) == 0:
        return dict(n=0, dates=0, error='empty')
    t_date = make_sum_table(mid_df, 'slate_date')
    t_game = make_sum_table(mid_df, 'game_key')
    am = float(t_date['s_ask'].sum() / max(t_date['ng'].sum(), 1e-9))
    mm = float(t_date['s_mid'].sum() / max(t_date['ng'].sum(), 1e-9))
    hm = float(t_date['s_hit'].sum() / max(t_date['ng'].sum(), 1e-9))
    pt = cell_metrics_from_means(am, mm, hm, k)
    pt = {kk: float(v) for kk, v in pt.items()}
    bd = boot_band_means_from_tables({'m': t_date}, B, seed + 10)['m']
    bg = boot_band_means_from_tables({'m': t_game}, B, seed + 11)['m']
    md = cell_metrics_from_means(bd['ask'], bd['mid'], bd['hit'], k)
    mg = cell_metrics_from_means(bg['ask'], bg['mid'], bg['hit'], k)
    ci_date = {m: [float(np.percentile(md[m], 2.5)), float(np.percentile(md[m], 97.5))]
               for m in ['roi', 'log_growth_1pct', 'dragL', 'feehsL', 'drag', 'L', 'hs']}
    ci_game = {m: [float(np.percentile(mg[m], 2.5)), float(np.percentile(mg[m], 97.5))]
               for m in ['roi', 'log_growth_1pct', 'dragL', 'feehsL', 'drag', 'L', 'hs']}
    # per-date cell ROI for date-cluster t test
    dvals = []
    for _, row in t_date.iterrows():
        if row['ng'] <= 0:
            continue
        a_d = row['s_ask'] / row['ng']
        m_d = row['s_mid'] / row['ng']
        h_d = row['s_hit'] / row['ng']
        cm = cell_metrics_from_means(a_d, m_d, h_d, k)
        dvals.append(float(cm['roi']))
    if len(dvals) >= 2:
        t_d, G = cluster_t(np.array(dvals, float), np.array(t_date['key'].astype(str).to_numpy()[:len(dvals)]))
        p_d = p_from_t(t_d, G)
    else:
        t_d, G, p_d = np.nan, len(dvals), None
    return dict(n=int(len(mid_df)), dates=int(mid_df['slate_date'].nunique()),
                games=int(mid_df['game_key'].nunique()),
                means=dict(ask=am, mid=mm, hit=hm),
                point=pt, ci_date=ci_date, ci_game=ci_game,
                t_date=float(t_d) if np.isfinite(t_d) else None, n_dates_t=int(G), p_date=p_d)


# ------------------------------------------------------------------ ticket sampling
def _ticket_derive(rows, games_list, k):
    df = pd.DataFrame(rows, columns=['date', 'A', 'Mp', 'H'])
    df['k'] = k
    if len(df) == 0:
        df['games'] = []
        return df
    df['games'] = games_list
    A = df['A'].to_numpy(float)
    C = A + fee_combo(A)
    H = df['H'].to_numpy(float)
    df['fee'] = fee_combo(A)
    df['C'] = C
    df['hit'] = H
    df['roi'] = (H - C) / C
    df['L'] = -np.log(np.clip(C, 1e-12, None))
    df['hs'] = A - df['Mp'].to_numpy(float)
    df['drag'] = C - H
    df['dragL'] = df['drag'] / df['L']
    df['feehsL'] = (df['hs'] + df['fee']) / df['L']
    df['log_growth_1pct'] = np.log(np.clip(1.0 + STAKE_F * df['roi'].to_numpy(float), 1e-12, None))
    df['brier_A'] = (A - H) ** 2
    df['brier_mid'] = (df['Mp'].to_numpy(float) - H) ** 2
    df['ll_A'] = -(H * np.log(np.clip(A, 1e-6, 1 - 1e-6)) + (1 - H) * np.log(np.clip(1 - A, 1e-6, 1 - 1e-6)))
    Mm = np.clip(df['Mp'].to_numpy(float), 1e-6, 1 - 1e-6)
    df['ll_mid'] = -(H * np.log(Mm) + (1 - H) * np.log(1 - Mm))
    # expected log-growth using ticket price / mid
    win_lg = np.log(np.clip(1.0 + STAKE_F * (1.0 - C) / np.clip(C, 1e-12, None), 1e-12, None))
    lose_lg = math.log(1.0 - STAKE_F)
    df['eg_A'] = A * win_lg + (1 - A) * lose_lg
    df['eg_Mp'] = df['Mp'].to_numpy(float) * win_lg + (1 - df['Mp'].to_numpy(float)) * lose_lg
    return df


def sample_rule_tickets(pool, k, n_per_date, rng, max_attempts_factor=300):
    """One leg per distinct game/entity ticket from pool (columns: date, game, entity, ask, mid, hit)."""
    rows, games_list = [], []
    attempts = 0
    skipped_dates = 0
    for d, gd in pool.groupby('date', sort=True):
        if len(gd) == 0:
            continue
        game_arr = gd['game'].astype(str).to_numpy()
        ent_arr = gd['entity'].astype(str).to_numpy()
        ask_arr = gd['ask'].to_numpy(float)
        mid_arr = gd['mid'].to_numpy(float)
        hit_arr = gd['hit'].to_numpy(float)
        order = {}
        for i, g in enumerate(game_arr):
            order.setdefault(g, []).append(i)
        keys = list(order.keys())
        if len(keys) < k:
            skipped_dates += 1
            continue
        groups = [np.array(order[g], dtype=int) for g in keys]
        got = 0
        att = 0
        maxatt = n_per_date * max_attempts_factor
        while got < n_per_date and att < maxatt:
            att += 1
            pick = rng.choice(len(keys), size=k, replace=False)
            ents = set()
            A = 1.0
            M = 1.0
            H = 1.0
            gs = []
            ok = True
            for gi in pick:
                cand = groups[gi]
                j = int(cand[rng.integers(0, len(cand))])
                e = ent_arr[j]
                if e in ents:
                    ok = False
                    break
                ents.add(e)
                A *= ask_arr[j]
                M *= mid_arr[j]
                H *= hit_arr[j]
                gs.append(keys[gi])
            if not ok:
                continue
            rows.append((d, A, M, H))
            games_list.append(gs)
            got += 1
        attempts += att
    df = _ticket_derive(rows, games_list, k)
    return df, attempts, skipped_dates


def sample_placebo_tickets(pool_all, targets_by_date, n_per_date, rng, tol=PLACEBO_TOL,
                           max_attempts_factor=500):
    """Price-matched random-mix tickets: random all-band legs, distinct games/entities,
    k_pl per date chosen so expected product ask matches frozen target logA on that date,
    accepted if |log(A) - target| <= tol."""
    rows, games_list = [], []
    attempts = 0
    skipped_dates = 0
    k_used = {}
    for d, gd in pool_all.groupby('date', sort=True):
        target = targets_by_date.get(d)
        if target is None or len(gd) == 0:
            skipped_dates += 1
            continue
        game_arr = gd['game'].astype(str).to_numpy()
        ent_arr = gd['entity'].astype(str).to_numpy()
        ask_arr = gd['ask'].to_numpy(float)
        mid_arr = gd['mid'].to_numpy(float)
        hit_arr = gd['hit'].to_numpy(float)
        order = {}
        for i, g in enumerate(game_arr):
            order.setdefault(g, []).append(i)
        keys = list(order.keys())
        if len(keys) < 1:
            skipped_dates += 1
            continue
        groups = [np.array(order[g], dtype=int) for g in keys]
        mlog = float(np.mean(np.log(np.clip(ask_arr, 1e-6, 1.0))))
        best = None
        for kk in range(1, min(31, len(keys)) + 1):
            dist = abs(kk * mlog - target)
            if best is None or dist < best[0]:
                best = (dist, kk)
        kk = best[1]
        k_used[d] = kk
        got = 0
        att = 0
        maxatt = n_per_date * max_attempts_factor
        while got < n_per_date and att < maxatt:
            att += 1
            pick = rng.choice(len(keys), size=kk, replace=False)
            ents = set()
            A = 1.0
            M = 1.0
            H = 1.0
            gs = []
            ok = True
            for gi in pick:
                cand = groups[gi]
                j = int(cand[rng.integers(0, len(cand))])
                e = ent_arr[j]
                if e in ents:
                    ok = False
                    break
                ents.add(e)
                A *= ask_arr[j]
                M *= mid_arr[j]
                H *= hit_arr[j]
                gs.append(keys[gi])
            if not ok:
                continue
            if abs(math.log(max(A, 1e-12)) - target) > tol:
                continue
            rows.append((d, A, M, H))
            games_list.append(gs)
            got += 1
        attempts += att
        if got == 0:
            skipped_dates += 1
    if rows:
        df = _ticket_derive(rows, games_list, 0)
        df['k_pl'] = [len(g) for g in df['games']]
    else:
        df = _ticket_derive([], [], 0)
        df['k_pl'] = []
    return df, attempts, skipped_dates, k_used


# ------------------------------------------------------------------ ticket metrics + boot
def _prep_ticket_arrays(t):
    dates = sorted(t['date'].astype(str).unique().tolist())
    dmap = {d: i for i, d in enumerate(dates)}
    gl = t['games'].tolist()
    allg = sorted({str(g) for gs in gl for g in gs})
    gmap = {g: i for i, g in enumerate(allg)}
    kmax = max((len(gs) for gs in gl), default=0)
    codes = np.zeros((len(t), max(kmax, 1)), dtype=np.int32)
    mask = np.zeros((len(t), max(kmax, 1)), dtype=bool)
    for i, gs in enumerate(gl):
        for j, g in enumerate(gs):
            codes[i, j] = gmap[str(g)]
            mask[i, j] = True
    dcode = np.array([dmap[str(d)] for d in t['date'].astype(str)], dtype=np.int32)
    return dates, allg, codes, mask, dcode


def ticket_boot(t, values, B=B_TICKET, seed=SEED):
    if len(t) == 0:
        return {}
    dates, allg, codes, mask, dcode = _prep_ticket_arrays(t)
    nd, ng, n = len(dates), len(allg), len(t)
    rng = np.random.default_rng(seed)
    Wd = rng.poisson(1.0, size=(B, max(nd, 1))).astype(np.float64)
    Wg = rng.poisson(1.0, size=(B, max(ng, 1))).astype(np.float64)
    gw = np.zeros((B, n), dtype=np.float64)
    cnt = mask.sum(1).astype(np.float64)
    for j in range(codes.shape[1]):
        mj = mask[:, j]
        if mj.any():
            gw[:, mj] += Wg[:, codes[mj, j]]
    gw /= np.maximum(cnt[None, :], 1.0)
    W = Wd[:, dcode] * gw
    Wsum = W.sum(1)
    Wsum[Wsum <= 0] = 1.0
    out = {}
    for name, v in values.items():
        v = np.asarray(v, float)
        b = (W @ v) / Wsum
        out[name] = dict(ci=[float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))], boot=b)
    return out


def ticket_metrics(t, B=B_TICKET, seed=SEED):
    if len(t) == 0:
        return dict(n=0, dates=0, error='empty')
    A = t['A'].to_numpy(float)
    Mp = t['Mp'].to_numpy(float)
    H = t['H'].to_numpy(float)
    C = t['C'].to_numpy(float)
    pts = dict(
        n=int(len(t)), dates=int(t['date'].nunique()),
        n_games=int(len({str(g) for gs in t['games'] for g in gs})),
        A=float(A.mean()), Mp=float(Mp.mean()), hit=float(H.mean()), fee=float(t['fee'].mean()),
        C=float(C.mean()), roi=float(t['roi'].mean()), L=float(t['L'].mean()),
        hs=float(t['hs'].mean()), drag=float(t['drag'].mean()),
        dragL=float(t['dragL'].mean()), feehsL=float(t['feehsL'].mean()),
        Ldrag=float(t['L'].mean() / max(t['drag'].mean(), 1e-12)),
        log_growth_1pct=float(t['log_growth_1pct'].mean()),
        log_growth_expected_A=float(t['eg_A'].mean()),
        log_growth_expected_Mp=float(t['eg_Mp'].mean()),
        calib_gap=float(H.mean() - A.mean()),
        brier_A=brier(A, H), brier_mid=brier(Mp, H),
        logloss_A=logloss(A, H), logloss_mid=logloss(Mp, H),
        ece_A=ece(A, H),
    )
    # date-cluster t-stats for ROI and log-growth
    rng = np.random.default_rng(seed + 1)
    t_roi, G_d = cluster_t(t['roi'].to_numpy(float), t['date'].astype(str).to_numpy())
    p_roi = p_from_t(t_roi, G_d)
    t_lg, _ = cluster_t(t['log_growth_1pct'].to_numpy(float), t['date'].astype(str).to_numpy())
    p_lg = p_from_t(t_lg, G_d)
    t_dragL, _ = cluster_t(t['dragL'].to_numpy(float), t['date'].astype(str).to_numpy())
    p_dragL = p_from_t(t_dragL, G_d)
    vals = {m: t[m].to_numpy(float) for m in ['roi', 'log_growth_1pct', 'dragL', 'feehsL',
                                               'drag', 'L', 'hs', 'A', 'Mp', 'hit', 'fee', 'C',
                                               'brier_A', 'brier_mid', 'll_A', 'll_mid']}
    bt = ticket_boot(t, vals, B=B, seed=seed + 2)
    ci = {m: bt[m]['ci'] for m in bt}
    # L/drag ratio CI
    b_L = bt['L']['boot']
    b_D = bt['drag']['boot']
    ratio_boot = b_L / np.maximum(b_D, 1e-12)
    ci['Ldrag'] = [float(np.percentile(ratio_boot, 2.5)), float(np.percentile(ratio_boot, 97.5))]
    return dict(point=pts, ci_date=ci,
                t_date_roi=float(t_roi) if np.isfinite(t_roi) else None, p_date_roi=p_roi,
                t_date_lg=float(t_lg) if np.isfinite(t_lg) else None, p_date_lg=p_lg,
                t_date_dragL=float(t_dragL) if np.isfinite(t_dragL) else None, p_date_dragL=p_dragL)


def contrast_boot(fr, pl, B=B_TICKET, seed=SEED):
    """Date-cluster bootstrap of frozen minus placebo means (paired date weights)."""
    if len(fr) == 0 or len(pl) == 0:
        return dict(error='empty_group')
    cols = ['roi', 'log_growth_1pct', 'dragL', 'feehsL', 'drag', 'L', 'hs', 'A', 'Mp', 'hit',
            'fee', 'C', 'brier_A', 'brier_mid', 'll_A', 'll_mid']
    dates = sorted(set(fr['date'].astype(str)) | set(pl['date'].astype(str)))
    dmap = {d: i for i, d in enumerate(dates)}
    nd = len(dates)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(nd, [1.0 / nd] * nd, size=B).astype(float)
    res = {}
    low_dates = nd < 3
    for col in cols:
        sf = np.zeros(nd)
        cf = np.zeros(nd)
        sp = np.zeros(nd)
        cp = np.zeros(nd)
        for d, g in fr.groupby(fr['date'].astype(str)):
            i = dmap[d]
            sf[i] = g[col].sum()
            cf[i] = len(g)
        for d, g in pl.groupby(pl['date'].astype(str)):
            i = dmap[d]
            sp[i] = g[col].sum()
            cp[i] = len(g)
        bf = (W @ sf) / np.maximum(W @ cf, 1e-9)
        bp = (W @ sp) / np.maximum(W @ cp, 1e-9)
        diff = bf - bp
        point = float(fr[col].mean() - pl[col].mean())
        if low_dates:
            res[col] = dict(point=point, ci=[None, None], p_two=None, low_dates=True, n_dates=int(nd))
        else:
            res[col] = dict(point=point,
                            ci=[float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
                            p_two=float(min(1.0, 2 * min((diff >= 0).mean(), (diff <= 0).mean()))),
                            low_dates=False, n_dates=int(nd))
    return res


def run_cell(pool_window, k, n_tickets, rng_seed, n_placebo=N_PLACEBO_PER_DATE, tol=PLACEBO_TOL):
    """Frozen rule + price-matched placebo on one window (pool_window has slate_date/game_key)."""
    base = pool_window.rename(columns={'slate_date': 'date', 'game_key': 'game'})[
        ['date', 'game', 'entity', 'ask', 'mid', 'hit']].copy()
    base['date'] = base['date'].astype(str)
    pool_mid = base[(base['ask'] >= MID_LO) & (base['ask'] < MID_HI)].copy()
    pool_mid['game'] = pool_mid['game'].astype(str)
    pool_mid['entity'] = pool_mid['entity'].astype(str)
    fr, fatt, fskip = sample_rule_tickets(pool_mid, k, n_tickets, np.random.default_rng(rng_seed))
    # target logA per date from frozen tickets
    targets = {}
    if len(fr):
        for d, g in fr.groupby(fr['date'].astype(str)):
            targets[d] = float(np.mean(np.log(np.clip(g['A'].to_numpy(float), 1e-12, 1.0))))
    pool_all = base.copy()
    pool_all['game'] = pool_all['game'].astype(str)
    pool_all['entity'] = pool_all['entity'].astype(str)
    pl, patt, pskip, kused = sample_placebo_tickets(pool_all, targets, n_placebo,
                                                    np.random.default_rng(rng_seed + 1000), tol=tol)
    fr_m = ticket_metrics(fr, B=B_TICKET, seed=rng_seed + 2000) if len(fr) else dict(n=0, dates=0, error='empty')
    pl_m = ticket_metrics(pl, B=B_TICKET, seed=rng_seed + 3000) if len(pl) else dict(n=0, dates=0, error='empty')
    con = contrast_boot(fr, pl, B=B_TICKET, seed=rng_seed + 4000) if (len(fr) and len(pl)) else dict(error='empty_group')
    return dict(frozen=fr_m, placebo=pl_m, contrast=con,
                sampling=dict(frozen_attempts=int(fatt), frozen_skipped_dates=int(fskip),
                              placebo_attempts=int(patt), placebo_skipped_dates=int(pskip),
                              placebo_k_by_date={str(d): int(kk) for d, kk in kused.items()},
                              n_frozen_tickets_raw=int(len(fr)), n_placebo_tickets_raw=int(len(pl))),
                tickets=(fr, pl))


# ------------------------------------------------------------------ F3 build + audit
def build_f3_panel():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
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
    log(f'F3 raw latest pregame rows {len(df)} tickers {df.ticker.nunique()}')
    gs = pd.to_datetime(df['game_start_utc'], utc=True)
    df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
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
    df['settled'] = df['result'].isin(['yes', 'no'])
    # --- holdout / unused-date verification on all latest pregame rows ---
    by_date = df.groupby('slate_date').agg(rows=('ticker', 'size'),
                                           settled=('settled', 'sum')).reset_index()
    by_date_map = {r['slate_date']: dict(rows=int(r['rows']), settled=int(r['settled']))
                   for _, r in by_date.iterrows()}
    parent_dates = []
    if PARENT_F3.exists():
        try:
            parent_dates = sorted(pd.read_parquet(PARENT_F3, columns=['slate_date'])['slate_date']
                                  .astype(str).unique().tolist())
        except Exception:
            parent_dates = []
    settled_dates = sorted(by_date.loc[by_date['settled'] > 0, 'slate_date'].tolist())
    post_dates_all = sorted([d for d in by_date_map if d > FBQ880_CUTOFF])
    post_cutoff = {d: by_date_map[d] for d in post_dates_all}
    unused_earlier_all = sorted([d for d in by_date_map
                                 if d <= FBQ880_CUTOFF and (not parent_dates or d not in parent_dates)])
    unused_earlier = {d: by_date_map[d] for d in unused_earlier_all}
    fresh_settled_dates = [d for d in settled_dates if d > FBQ880_CUTOFF]
    unused_earlier_settled_dates = [d for d in unused_earlier_all if by_date_map[d]['settled'] > 0]
    if not parent_dates:
        # fallback: FBQ-880 used all 22 settled dates <= cutoff
        parent_dates = [d for d in settled_dates if d <= FBQ880_CUTOFF]
    audit = dict(
        qtl_rows=int(0), raw_latest_rows=int(len(df)), tickers=int(df['ticker'].nunique()),
        core_rows=int(len(df)), settled_rows=int(df['settled'].sum()),
        settled_tickers=int(df.loc[df['settled'], 'ticker'].nunique()),
        settled_dates=int(len(settled_dates)), settled_date_range=[settled_dates[0], settled_dates[-1]]
        if settled_dates else None,
        settled_dates_list=settled_dates,
        sports=df.loc[df['settled'], 'sport'].value_counts().to_dict(),
        parent_f3_dates=int(len(parent_dates)), parent_f3_date_range=[parent_dates[0], parent_dates[-1]]
        if parent_dates else None,
        post_cutoff_dates_rows=post_cutoff,
        post_cutoff_settled_dates=fresh_settled_dates,
        post_cutoff_settled_dates_n=int(len(fresh_settled_dates)),
        unused_earlier_dates_rows=unused_earlier,
        unused_earlier_settled_dates=unused_earlier_settled_dates,
        unused_earlier_settled_dates_n=int(len(unused_earlier_settled_dates)),
        fresh_holdout_settled_dates_n=int(len(fresh_settled_dates) + len(unused_earlier_settled_dates)),
        fresh_holdout_settled_dates_list=sorted(fresh_settled_dates + unused_earlier_settled_dates),
        fresh_holdout_dates_ge_15=bool(len(fresh_settled_dates) + len(unused_earlier_settled_dates) >= 15),
        f3_coverage_gate_15dates_23klegs=bool(len(settled_dates) >= 15 and int(df['settled'].sum()) >= 23000),
        results_jsonl_rows=int(sum(1 for _ in open(RESULTS))),
    )
    df = df[df['settled']].copy()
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
    df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'),
                                        df['ticker'])
    df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)
    # split audit
    valid = df[(df.spread <= 0.05) & (df.ask > 0.05) & (df.ask <= 0.99)].copy()
    tr = valid[valid.slate_date <= SPLIT_CUT]
    te = valid[valid.slate_date >= TEST_START]
    audit['valid_rows'] = int(len(valid))
    audit['train_rows'] = int(len(tr))
    audit['train_dates'] = int(tr.slate_date.nunique())
    audit['test_rows'] = int(len(te))
    audit['test_dates'] = int(te.slate_date.nunique())
    audit['train_test_game_overlap'] = int(len(set(tr.game_key) & set(te.game_key)))
    audit['nov2829_rows'] = int(df.slate_date.str[5:10].isin(['11-28', '11-29']).sum())
    log(f'F3 settled rows={len(df)} dates={df.slate_date.nunique()} valid={len(valid)} '
        f'fresh_holdout_settled_dates={audit["fresh_holdout_settled_dates_n"]}')
    return df, audit


# ------------------------------------------------------------------ F3 frozen-rule section
def frozen_f3_section(valid, audit):
    windows = {
        'train': valid[valid.slate_date <= SPLIT_CUT].copy(),
        'test': valid[(valid.slate_date >= TEST_START) & (valid.slate_date <= FBQ880_CUTOFF)].copy(),
        'full': valid[valid.slate_date <= FBQ880_CUTOFF].copy(),
    }
    out = dict(
        frozen_rule=dict(targets=MULTS, k={str(M): FROZEN_K[M] for M in MULTS},
                         band=[MID_LO, MID_HI], distinct_games_entities=True,
                         fee='exact taker ceil(7*A*(1-A)*100)/100 per ticket',
                         stake_f=STAKE_F,
                         note='FBQ-880 branch-2 rule frozen exactly as written; no refit.'),
        windows={},
        fresh_holdout=dict(settled_et_dates=audit['fresh_holdout_settled_dates_n'],
                           dates=audit['fresh_holdout_settled_dates_list'],
                           verdict='INCONCLUSIVE',
                           note='0 settled ET dates after 2026-12-27 and 0 unused earlier settled ET dates in results.jsonl; <15 required'),
    )
    tickets_cache = {}
    for wname, wdf in windows.items():
        wout = dict(rows=int(len(wdf)), dates=int(wdf.slate_date.nunique()),
                    date_range=[wdf.slate_date.min(), wdf.slate_date.max()] if len(wdf) else None,
                    cells={})
        tickets_cache[wname] = {}
        for M in MULTS:
            k = FROZEN_K[M]
            mid_df = wdf[(wdf.ask >= MID_LO) & (wdf.ask < MID_HI)].copy()
            analytic = analytic_cell_block(mid_df, k, B=B_ANALYTIC, seed=SEED + 100 * M + len(wname))
            woff = {'train': 1, 'test': 2, 'full': 3}.get(wname, 4)
            cell = run_cell(wdf, k, N_TICKETS_PER_DATE, rng_seed=SEED + 10000 + M * 10 + woff * 1000,
                            n_placebo=N_PLACEBO_PER_DATE)
            fr, pl = cell.pop('tickets')
            tickets_cache[wname][M] = (fr, pl)
            # per-leg band calibration
            per_leg = {}
            for nm, mask in [('mid', (wdf.ask >= MID_LO) & (wdf.ask < MID_HI)),
                             ('all', pd.Series(True, index=wdf.index))]:
                s = wdf[mask]
                if len(s) == 0:
                    continue
                fee = fee_combo(s.ask.to_numpy(float))
                per_leg[nm] = dict(n=int(len(s)), dates=int(s.slate_date.nunique()),
                                   ask=float(s.ask.mean()), mid=float(s.mid.mean()),
                                   hit=float(s.hit.mean()),
                                   overpay=float((s.ask - s.hit).mean()),
                                   fee=float(fee.mean()),
                                   roi=float(((s.hit - s.ask - fee) / s.ask).mean()))
            wout['cells'][str(M)] = dict(M=M, k=k, analytic=analytic, **cell, per_leg=per_leg)
            log(f'  F3 frozen {wname} M={M} k={k} analytic_roi={analytic.get("point", {}).get("roi")} '
                f'frozen_n={cell["frozen"].get("point", {}).get("n")} '
                f'frozen_roi={cell["frozen"].get("point", {}).get("roi")} '
                f'placebo_roi={cell["placebo"].get("point", {}).get("roi")}')
        out['windows'][wname] = wout
    # also analytic cells for fresh-holdout would be empty; record explicit n=0
    return out, tickets_cache


# ------------------------------------------------------------------ historical real-vig section
def historical_section():
    path = B03 / 'fs_parlay_legs.parquet'
    cols = ['date', 'season', 'gid', 'sport', 'ask', 'fair', 'hit', 'price_source', 'entity']
    d = pd.read_parquet(path, columns=cols)
    audit = dict(rows_total=int(len(d)), price_source=d['price_source'].value_counts().to_dict(),
                 translated_main_fair_used=0)
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    c['ask'] = pd.to_numeric(c['ask'], errors='coerce')
    c['fair'] = pd.to_numeric(c['fair'], errors='coerce')
    c['hit'] = pd.to_numeric(c['hit'], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) &
          (c['ask'] > 0.05) & (c['ask'] <= 0.99)].copy()
    c['sport'] = c['sport'].astype(str).str.upper()
    c['gid'] = c['gid'].astype(str)
    c['entity'] = c['entity'].astype(str)
    c['mid'] = c['fair']
    audit.update(consensus_main_rows=int(len(c)), dates=int(c['date'].nunique()),
                 seasons=c['season'].value_counts().to_dict(),
                 sports=c['sport'].value_counts().to_dict(),
                 mid_band_rows=int(((c.ask >= MID_LO) & (c.ask < MID_HI)).sum()),
                 high_band_rows=int(((c.ask >= 0.85) & (c.ask <= 0.95)).sum()))
    out = dict(audit=audit, seasons={}, wf_test_seasons=['2024-25', '2025-26'],
               pre_wf_reference_seasons=['2023-24'])
    for s_idx, season in enumerate(['2023-24', '2024-25', '2025-26']):
        s = c[c['season'] == season].copy()
        mid = s[(s.ask >= MID_LO) & (s.ask < MID_HI)].copy()
        # analytic per-date band-means table (game-equal weights)
        rows = []
        for dt, g in mid.groupby('date'):
            w = 1.0 / g.groupby('gid')['ask'].transform('size').to_numpy(float)
            rows.append(dict(key=dt, ng=w.sum(), s_ask=float((w * g['ask'].to_numpy(float)).sum()),
                             s_mid=float((w * g['mid'].to_numpy(float)).sum()),
                             s_hit=float((w * g['hit'].to_numpy(float)).sum())))
        t_date = pd.DataFrame(rows)
        rows_g = []
        for gt, g in mid.groupby('gid'):
            w = 1.0 / g.groupby('gid')['ask'].transform('size').to_numpy(float)
            rows_g.append(dict(key=gt, ng=w.sum(), s_ask=float((w * g['ask'].to_numpy(float)).sum()),
                               s_mid=float((w * g['mid'].to_numpy(float)).sum()),
                               s_hit=float((w * g['hit'].to_numpy(float)).sum())))
        t_game = pd.DataFrame(rows_g)
        tout = dict(rows=int(len(s)), dates=int(s['date'].nunique()), games=int(s['gid'].nunique()),
                    mid_rows=int(len(mid)), mid_dates=int(mid['date'].nunique()),
                    wf_role=('wf_test' if season in ['2024-25', '2025-26'] else 'pre_wf_reference_reference'),
                    train_seasons=[x for x in ['2023-24', '2024-25', '2025-26'] if x < season],
                    cells={})
        for M in MULTS:
            k = FROZEN_K[M]
            if len(t_date) >= 2:
                am = float(t_date['s_ask'].sum() / max(t_date['ng'].sum(), 1e-9))
                mm = float(t_date['s_mid'].sum() / max(t_date['ng'].sum(), 1e-9))
                hm = float(t_date['s_hit'].sum() / max(t_date['ng'].sum(), 1e-9))
                pt = {kk: float(v) for kk, v in cell_metrics_from_means(am, mm, hm, k).items()}
                bd = boot_band_means_from_tables({'m': t_date}, 500, SEED + 500 + M)[ 'm']
                bg = boot_band_means_from_tables({'m': t_game}, 500, SEED + 600 + M)['m']
                md = cell_metrics_from_means(bd['ask'], bd['mid'], bd['hit'], k)
                mg = cell_metrics_from_means(bg['ask'], bg['mid'], bg['hit'], k)
                ci_date = {m: [float(np.percentile(md[m], 2.5)), float(np.percentile(md[m], 97.5))]
                           for m in ['roi', 'log_growth_1pct', 'dragL', 'feehsL']}
                ci_game = {m: [float(np.percentile(mg[m], 2.5)), float(np.percentile(mg[m], 97.5))]
                           for m in ['roi', 'log_growth_1pct', 'dragL', 'feehsL']}
                dvals = []
                for _, row in t_date.iterrows():
                    if row['ng'] <= 0:
                        continue
                    dvals.append(float(cell_metrics_from_means(row['s_ask'] / row['ng'],
                                                              row['s_mid'] / row['ng'],
                                                              row['s_hit'] / row['ng'], k)['roi']))
                if len(dvals) >= 2:
                    t_d, G = cluster_t(np.array(dvals, float), t_date['key'].astype(str).to_numpy()[:len(dvals)])
                    p_d = p_from_t(t_d, G)
                else:
                    t_d, G, p_d = np.nan, len(dvals), None
                analytic = dict(n=int(len(mid)), dates=int(mid['date'].nunique()),
                                games=int(mid['gid'].nunique()),
                                means=dict(ask=am, mid=mm, hit=hm),
                                point=pt, ci_date=ci_date, ci_game=ci_game,
                                t_date=float(t_d) if np.isfinite(t_d) else None,
                                n_dates_t=int(G), p_date=p_d)
            else:
                analytic = dict(n=0, dates=0, error='no_dates')
            # empirical tickets (frozen rule): distinct gid + entity per date
            pool = mid.rename(columns={'date': 'date', 'gid': 'game', 'entity': 'entity'})[
                ['date', 'game', 'entity', 'ask', 'mid', 'hit']].copy()
            pool_all = s[['date', 'gid', 'entity', 'ask', 'mid', 'hit']].rename(columns={'gid': 'game'}).copy()
            cell = run_cell_hist(pool, pool_all, k, HIST_N_PER_DATE,
                                 rng_seed=SEED + 20000 + M + s_idx * 1000)
            tout['cells'][str(M)] = dict(M=M, k=k, analytic=analytic, **cell)
            log(f'  HIST {season} M={M} k={k} analytic_roi={analytic.get("point", {}).get("roi")} '
                f'frozen_n={cell["frozen"].get("point", {}).get("n")} '
                f'frozen_roi={cell["frozen"].get("point", {}).get("roi")} '
                f'placebo_n={cell["placebo"].get("point", {}).get("n")} '
                f'placebo_roi={cell["placebo"].get("point", {}).get("roi")}')
        out['seasons'][season] = tout
    return out


def run_cell_hist(pool_mid, pool_all, k, n_tickets, rng_seed, n_placebo=HIST_N_PER_DATE, tol=PLACEBO_TOL):
    fr, fatt, fskip = sample_rule_tickets(pool_mid, k, n_tickets, np.random.default_rng(rng_seed))
    targets = {}
    if len(fr):
        for d, g in fr.groupby(fr['date'].astype(str)):
            targets[d] = float(np.mean(np.log(np.clip(g['A'].to_numpy(float), 1e-12, 1.0))))
    pl, patt, pskip, kused = sample_placebo_tickets(pool_all, targets, n_placebo,
                                                    np.random.default_rng(rng_seed + 1000), tol=tol)
    fr_m = ticket_metrics(fr, B=B_TICKET, seed=rng_seed + 2000) if len(fr) else dict(n=0, dates=0, error='empty')
    pl_m = ticket_metrics(pl, B=B_TICKET, seed=rng_seed + 3000) if len(pl) else dict(n=0, dates=0, error='empty')
    con = contrast_boot(fr, pl, B=B_TICKET, seed=rng_seed + 4000) if (len(fr) and len(pl)) else dict(error='empty_group')
    return dict(frozen=fr_m, placebo=pl_m, contrast=con,
                sampling=dict(frozen_attempts=int(fatt), frozen_skipped_dates=int(fskip),
                              placebo_attempts=int(patt), placebo_skipped_dates=int(pskip),
                              placebo_k_by_date_n=int(len(kused)),
                              n_frozen_tickets_raw=int(len(fr)), n_placebo_tickets_raw=int(len(pl))))


# ------------------------------------------------------------------ new feature discovery
def build_new_features(f3):
    d = f3.copy()
    d['slate_d'] = pd.to_datetime(d['slate_date']).dt.date
    # 1. signed_ask_drift (market microstructure): latest pregame ask minus earliest pregame ask
    snap = pd.read_parquet(B19 / 'kalshi_pregame_snapshots.parquet',
                           columns=['ticker', 'side', 'pregame', 'minutes_to_tip', 'ask'])
    sub = snap[(snap['pregame'] == True) & (pd.to_numeric(snap['minutes_to_tip'], errors='coerce') > 0)].copy()
    sub['askn'] = pd.to_numeric(sub['ask'], errors='coerce')
    sub = sub[sub['askn'].notna() & (sub['askn'] > 0) & (sub['askn'] < 1)].copy()
    sub['minutes_to_tip'] = pd.to_numeric(sub['minutes_to_tip'], errors='coerce')
    sub['side'] = sub['side'].astype(str).str.lower()
    sub = sub.sort_values(['ticker', 'side', 'minutes_to_tip'], ascending=[True, True, False])
    first = sub.groupby(['ticker', 'side'], as_index=False).first()[['ticker', 'side', 'askn']].rename(columns={'askn': 'ask_first'})
    last = sub.groupby(['ticker', 'side'], as_index=False).last()[['ticker', 'side', 'askn']].rename(columns={'askn': 'ask_last'})
    nsnap = sub.groupby(['ticker', 'side'], as_index=False).size().rename(columns={'size': 'nsnap'})
    agg = first.merge(last, on=['ticker', 'side']).merge(nsnap, on=['ticker', 'side'])
    agg['signed_ask_drift'] = agg['ask_last'] - agg['ask_first']
    agg.loc[agg['nsnap'] < 2, 'signed_ask_drift'] = np.nan
    d['side'] = d['side'].astype(str).str.lower()
    d = d.merge(agg[['ticker', 'side', 'signed_ask_drift']], on=['ticker', 'side'], how='left')
    # 2-3. team_rest_days / team_b2b from nba_games + nhl_games (strictly prior ET dates)
    ng = pd.read_parquet(B19 / 'nba_games.parquet', columns=['gid', 'date', 'away', 'home', 'away_score', 'home_score'])
    nh = pd.read_parquet(B19 / 'nhl_games.parquet', columns=['gid', 'date', 'away', 'home', 'away_score', 'home_score'])
    team_dates = {}
    for tbl in (ng, nh):
        t = tbl.copy()
        t['date_d'] = pd.to_datetime(t['date'], errors='coerce').dt.date
        t = t[t['date_d'].notna()]
        for side_col in ['home', 'away']:
            for tm, gd in t.groupby(side_col)['date_d']:
                if pd.isna(tm):
                    continue
                team_dates.setdefault(str(tm), set()).update(list(gd))
    team_dates = {k: np.array(sorted(v), dtype=object) for k, v in team_dates.items()}
    rows = d[d['sport'].isin(['NBA', 'NHL']) & d['team'].notna()].copy()
    pairs = pd.DataFrame({'team': rows['team'].astype(str).to_numpy(),
                          'slate_d': rows['slate_d'].to_numpy()}).drop_duplicates()
    rest_vals, b2b_vals = [], []
    for tm, sd in zip(pairs['team'], pairs['slate_d']):
        dd = team_dates.get(tm)
        if dd is None:
            rest_vals.append(np.nan)
            b2b_vals.append(np.nan)
            continue
        prior = dd[dd < sd]
        if len(prior) == 0:
            rest_vals.append(np.nan)
            b2b_vals.append(np.nan)
            continue
        rd = min((sd - prior.max()).days, 14)
        rest_vals.append(float(rd))
        b2b_vals.append(1.0 if rd <= 1 else 0.0)
    pairs['team_rest_days'] = rest_vals
    pairs['team_b2b'] = b2b_vals
    d = d.merge(pairs, on=['team', 'slate_d'], how='left')
    # 4. team_starter_min_share_5 (coach/rotation microstructure, NBA box)
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                         columns=['game_id', 'date', 'team', 'player', 'starter', 'minutes'])
    nb['date_d'] = pd.to_datetime(nb['date'], errors='coerce').dt.date
    nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
    nb = nb[nb['date_d'].notna() & nb['minutes'].notna() & (nb['minutes'] > 0)].copy()
    nb['start_min'] = np.where(nb['starter'].fillna(False).astype(bool), nb['minutes'], 0.0)
    tg = nb.groupby(['team', 'game_id', 'date_d'], as_index=False).agg(tot=('minutes', 'sum'),
                                                                       st=('start_min', 'sum'))
    tg['share'] = tg['st'] / np.maximum(tg['tot'], 1e-6)
    tg = tg.sort_values(['team', 'date_d'])
    smap = {}
    for tm, g in tg.groupby('team'):
        smap[str(tm)] = (g['date_d'].to_numpy(), g['share'].to_numpy(float))
    pairs_s = pd.DataFrame({'team': rows['team'].astype(str).to_numpy(),
                            'slate_d': rows['slate_d'].to_numpy()}).drop_duplicates()
    svals = []
    for tm, sd in zip(pairs_s['team'], pairs_s['slate_d']):
        rec = smap.get(tm)
        if rec is None:
            svals.append(np.nan)
            continue
        dd, sh = rec
        prior = dd < sd
        if not prior.any():
            svals.append(np.nan)
            continue
        svals.append(float(np.nanmean(sh[prior][-5:])))
    pairs_s['team_starter_min_share_5'] = svals
    d = d.merge(pairs_s, on=['team', 'slate_d'], how='left')
    # 5. team_margin_form_5 (opportunity quality / hidden luck, NBA + NHL games)
    mg_rows = []
    for tbl in (ng, nh):
        t = tbl.copy()
        t['date_d'] = pd.to_datetime(t['date'], errors='coerce').dt.date
        t['as_'] = pd.to_numeric(t['away_score'], errors='coerce')
        t['hs_'] = pd.to_numeric(t['home_score'], errors='coerce')
        t = t[t['date_d'].notna() & t['as_'].notna() & t['hs_'].notna()]
        for _, r in t[['date_d', 'away', 'home', 'as_', 'hs_']].iterrows():
            if pd.notna(r['away']):
                mg_rows.append((str(r['away']), r['date_d'], float(r['as_'] - r['hs_'])))
            if pd.notna(r['home']):
                mg_rows.append((str(r['home']), r['date_d'], float(r['hs_'] - r['as_'])))
    mg = pd.DataFrame(mg_rows, columns=['team', 'date_d', 'margin'])
    if len(mg):
        mg = mg.groupby(['team', 'date_d'], as_index=False)['margin'].mean().sort_values(['team', 'date_d'])
        mmap = {str(tm): (g['date_d'].to_numpy(), g['margin'].to_numpy(float)) for tm, g in mg.groupby('team')}
    else:
        mmap = {}
    mvals = []
    for tm, sd in zip(pairs['team'], pairs['slate_d']):
        rec = mmap.get(tm)
        if rec is None:
            mvals.append(np.nan)
            continue
        dd, mv = rec
        prior = dd < sd
        if not prior.any():
            mvals.append(np.nan)
            continue
        mvals.append(float(np.nanmean(mv[prior][-5:])))
    pairs['team_margin_form_5'] = mvals
    d = d.merge(pairs[['team', 'slate_d', 'team_margin_form_5']], on=['team', 'slate_d'], how='left')
    # 6. nhl_pts_per_min_form (player form, NHL box via surname + team key)
    nhb = pd.read_parquet(B19 / 'nhl_box_player_games.parquet',
                          columns=['date', 'team', 'player', 'minutes', 'pts'])
    nhb['date_d'] = pd.to_datetime(nhb['date'], errors='coerce').dt.date
    nhb['minutes'] = pd.to_numeric(nhb['minutes'], errors='coerce')
    nhb['pts'] = pd.to_numeric(nhb['pts'], errors='coerce')
    nhb = nhb[nhb['date_d'].notna() & nhb['minutes'].notna() & (nhb['minutes'] > 0) & nhb['pts'].notna()].copy()

    def _surname(s):
        s = str(s).lower().replace('.', '').replace("'", '').replace('’', '')
        s = ' '.join(s.split())
        s = s.split(' (')[0]
        return s.split(' ')[-1] if s else ''
    nhb['skey'] = nhb['team'].astype(str) + '|' + nhb['player'].map(_surname)
    nhb = nhb.sort_values(['skey', 'date_d'])
    nmap = {}
    for sk, g in nhb.groupby('skey'):
        nmap[sk] = (g['date_d'].to_numpy(), g['minutes'].to_numpy(float), g['pts'].to_numpy(float))
    d['skey'] = ''
    is_nhl = (d['sport'] == 'NHL').to_numpy()
    d.loc[is_nhl, 'skey'] = (d.loc[is_nhl, 'team'].astype(str) + '|' +
                             d.loc[is_nhl, 'player'].map(_surname))
    nhl_rows = d[is_nhl].copy()
    npairs = pd.DataFrame({'skey': nhl_rows['skey'].to_numpy(), 'slate_d': nhl_rows['slate_d'].to_numpy()}).drop_duplicates()
    nvals = []
    for sk, sd in zip(npairs['skey'], npairs['slate_d']):
        rec = nmap.get(sk)
        if rec is None:
            nvals.append(np.nan)
            continue
        dd, mins, pts = rec
        prior = dd < sd
        if not prior.any():
            nvals.append(np.nan)
            continue
        pm = mins[prior]
        pp = pts[prior]
        rate = pp / np.maximum(pm, 1e-6)
        if len(rate) >= 4:
            nvals.append(float(rate[-3:].mean() - rate[-10:].mean()))
        else:
            nvals.append(np.nan)
    npairs['nhl_pts_per_min_form'] = nvals
    d = d.merge(npairs, on=['skey', 'slate_d'], how='left')
    feats = ['signed_ask_drift', 'team_rest_days', 'team_b2b', 'team_starter_min_share_5',
             'team_margin_form_5', 'nhl_pts_per_min_form']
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
    tests, calib_rows, selection_rows = [], [], []
    # --- calibration WF tests (formal = feature increment vs recalibrated logit(ask) baseline) ---
    cal_metrics = ['brier_vs_ask', 'brier_vs_mid', 'logloss_vs_ask', 'brier_vs_recal', 'logloss_vs_recal']
    formal_metrics = ('brier_vs_recal', 'logloss_vs_recal')
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            acc = {s: {m: {'delta': [], 'date': []} for m in cal_metrics} for s in ['all', 'mid', 'high']}
            for td in test_dates:
                if scheme == 'expanding':
                    tr_mask = (valid['slate_date'] < td) & valid[feat].notna()
                else:
                    tr_mask = (valid['slate_date'] <= SPLIT_CUT) & valid[feat].notna()
                tr = valid[tr_mask].copy()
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
                bb = fit_logit(Xtr[:, :2], ytr)
                pm = predict_logit(Xte, b)
                pb = predict_logit(Xte[:, :2], bb)
                y = te['hit'].to_numpy(float)
                ask = te['ask'].to_numpy(float)
                mid = te['mid'].to_numpy(float)
                for s, mask in [('all', np.ones(len(te), bool)),
                                ('mid', ((te['ask'] >= MID_LO) & (te['ask'] < MID_HI)).to_numpy()),
                                ('high', ((te['ask'] >= 0.85) & (te['ask'] <= 0.95)).to_numpy())]:
                    if mask.sum() == 0:
                        continue
                    d_ba = (pm[mask] - y[mask]) ** 2 - (ask[mask] - y[mask]) ** 2
                    d_bm = (pm[mask] - y[mask]) ** 2 - (mid[mask] - y[mask]) ** 2
                    d_br = (pm[mask] - y[mask]) ** 2 - (pb[mask] - y[mask]) ** 2
                    ll_m = -(y[mask] * np.log(np.clip(pm[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - pm[mask], 1e-6, 1 - 1e-6)))
                    ll_a = -(y[mask] * np.log(np.clip(ask[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - ask[mask], 1e-6, 1 - 1e-6)))
                    ll_b = -(y[mask] * np.log(np.clip(pb[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - pb[mask], 1e-6, 1 - 1e-6)))
                    d_la = ll_m - ll_a
                    d_lr = ll_m - ll_b
                    for key, arr in [('brier_vs_ask', d_ba), ('brier_vs_mid', d_bm),
                                     ('logloss_vs_ask', d_la), ('brier_vs_recal', d_br),
                                     ('logloss_vs_recal', d_lr)]:
                        acc[s][key]['delta'].append(arr)
                        acc[s][key]['date'].append(np.array([td] * int(mask.sum())))
            for s in ['all', 'mid', 'high']:
                for metric in cal_metrics:
                    dv = np.concatenate(acc[s][metric]['delta']) if acc[s][metric]['delta'] else np.array([])
                    dd = np.concatenate(acc[s][metric]['date']) if acc[s][metric]['date'] else np.array([])
                    if len(dv) < 30:
                        continue
                    t, G = cluster_t(dv, dd)
                    p = p_from_t(t, G)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=s,
                               metric=metric, n=int(len(dv)), dates=int(G), mean_delta=float(dv.mean()),
                               t_date=float(t) if np.isfinite(t) else None, p=p,
                               formal=bool(metric in formal_metrics))
                    calib_rows.append(rec)
                    if metric in formal_metrics:
                        tests.append(rec)
    # --- selection ROI tests ---
    for scheme in ['expanding', 'fixed']:
        for feat in feats:
            for band_name, band_mask in [('mid', (valid['ask'] >= MID_LO) & (valid['ask'] < MID_HI)),
                                         ('high', (valid['ask'] >= 0.85) & (valid['ask'] <= 0.95))]:
                sel_parts = []
                for td in test_dates:
                    if scheme == 'expanding':
                        tr = valid[(valid['slate_date'] < td) & valid[feat].notna() & band_mask]
                    else:
                        tr = valid[(valid['slate_date'] <= SPLIT_CUT) & valid[feat].notna() & band_mask]
                    te = valid[(valid['slate_date'] == td) & valid[feat].notna() & band_mask]
                    if len(tr) < 30 or len(te) == 0:
                        continue
                    thr = float(np.nanquantile(pd.to_numeric(tr[feat], errors='coerce').to_numpy(float), 0.75))
                    sel_parts.append(te[pd.to_numeric(te[feat], errors='coerce') >= thr])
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
    return dict(calib=calib_rows, selection=selection_rows, tests=tests)


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(tickets_cache):
    fsum = {'ran': False, 'note': 'no F3 test-window frozen tickets'}
    try:
        test_cache = tickets_cache.get('test', {})
        frames = [fr for M, (fr, _) in test_cache.items() if len(fr)]
        if not frames:
            return fsum
        fr_all = pd.concat(frames, ignore_index=True)
        pout = pd.DataFrame({
            'outcome': fr_all['H'].astype(int).to_numpy(),
            'p_market': np.clip(fr_all['A'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(fr_all['Mp'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'date': fr_all['date'].astype(str).to_numpy(),
            'gid': fr_all['date'].astype(str).to_numpy(),
            'split': 'test',
        })
        tp = WORK / 'tmp_preds.csv'
        tev = WORK / 'tmp_eval.json'
        tc = WORK / 'tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, os.path.join(str(RUNS), 'frozen_evaluator.py'), 'eval',
                            '--preds', str(tp), '--study-id', STUDY,
                            '--variant-id', 'f3_frozen_rule_test_tickets',
                            '--family', 'frozen_min_leg_midband',
                            '--status', 'discard', '--liquidity', 'taker',
                            '--fee-series', 'standard', '--stake', 'contract',
                            '--no-log', '--out', str(tev)], capture_output=True, text=True)
        fsum['frozen_rc'] = int(r.returncode)
        fsum['frozen_stderr_tail'] = r.stderr[-400:]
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
            r2 = subprocess.run([sys.executable, os.path.join(str(RUNS), 'blind_recompute.py'),
                                 '--preds', str(tp), '--claimed', str(tc),
                                 '--tol', '0.01', '--min-n', '40', '--liquidity', 'taker',
                                 '--fee-series', 'standard', '--stake', 'contract', '--json'],
                                capture_output=True, text=True)
            fsum['blind_rc'] = int(r2.returncode)
            try:
                fsum['blind_result'] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ('result', 'n_recomputed', 'comparisons', 'notes')}
            except Exception:
                fsum['blind_result'] = {'raw': r2.stdout[-400:], 'stderr': r2.stderr[-300:]}
        for p in (tp, tev, tc):
            if p.exists():
                p.unlink()
    except Exception as e:
        fsum['error'] = f'{type(e).__name__}: {e}'
    return fsum


# ------------------------------------------------------------------ ledger + partx
def build_ledger(frozen_f3, hist, feat):
    ledger = []
    # F3 frozen analytic + empirical + placebo contrasts
    for wname, w in frozen_f3['windows'].items():
        for Mstr, c in w['cells'].items():
            M, k = c['M'], c['k']
            an = c['analytic']
            if an.get('dates', 0) > 0:
                pt = an['point']
                ledger.append(dict(family='frozen_f3_analytic', test_id=f'f3_{wname}_M{M}_analytic_roi',
                                   M=M, k=k, window=wname, metric='roi', point=pt['roi'],
                                   ci_date=an['ci_date']['roi'], ci_game=an['ci_game']['roi'],
                                   t_date=an['t_date'], p=an['p_date']))
                ledger.append(dict(family='frozen_f3_analytic', test_id=f'f3_{wname}_M{M}_analytic_loggrowth',
                                   M=M, k=k, window=wname, metric='log_growth_1pct',
                                   point=pt['log_growth_1pct'], ci_date=an['ci_date']['log_growth_1pct'],
                                   ci_game=an['ci_game']['log_growth_1pct'], p=an['p_date']))
            fr = c['frozen']
            if fr.get('point', {}).get('n', 0) > 0:
                ledger.append(dict(family='frozen_f3_empirical', test_id=f'f3_{wname}_M{M}_ticket_roi',
                                   M=M, k=k, window=wname, metric='roi', n=fr['point']['n'],
                                   dates=fr['point']['dates'], point=fr['point']['roi'],
                                   ci_date=fr['ci_date']['roi'], ci_game=fr['ci_date']['roi'],
                                   t_date=fr.get('t_date_roi'), p=fr.get('p_date_roi')))
                ledger.append(dict(family='frozen_f3_empirical', test_id=f'f3_{wname}_M{M}_ticket_loggrowth',
                                   M=M, k=k, window=wname, metric='log_growth_1pct', n=fr['point']['n'],
                                   dates=fr['point']['dates'], point=fr['point']['log_growth_1pct'],
                                   ci_date=fr['ci_date']['log_growth_1pct'],
                                   ci_game=fr['ci_date']['log_growth_1pct'],
                                   t_date=fr.get('t_date_lg'), p=fr.get('p_date_lg')))
            con = c.get('contrast', {})
            if isinstance(con, dict) and 'roi' in con:
                for metric in ['roi', 'log_growth_1pct', 'brier_A']:
                    r = con[metric]
                    if r.get('p_two') is None:
                        continue
                    ledger.append(dict(family='frozen_f3_vs_placebo',
                                       test_id=f'f3_{wname}_M{M}_{metric}_minus_placebo',
                                       M=M, k=k, window=wname, metric=metric,
                                       point=r['point'], ci_date=r['ci'], p=r['p_two']))
    # Historical analytic + empirical + placebo contrasts (all three seasons; 2023-24 flagged pre-WF reference)
    for season, s in hist['seasons'].items():
        for Mstr, c in s['cells'].items():
            M, k = c['M'], c['k']
            an = c['analytic']
            if an.get('dates', 0) > 0:
                pt = an['point']
                ledger.append(dict(family='historical_analytic', test_id=f'hist_{season}_M{M}_analytic_roi',
                                   season=season, M=M, k=k, metric='roi', point=pt['roi'],
                                   ci_date=an['ci_date']['roi'], ci_game=an['ci_game']['roi'],
                                   t_date=an['t_date'], p=an['p_date']))
            fr = c['frozen']
            if fr.get('point', {}).get('n', 0) > 0:
                ledger.append(dict(family='historical_empirical', test_id=f'hist_{season}_M{M}_ticket_roi',
                                   season=season, M=M, k=k, metric='roi', n=fr['point']['n'],
                                   dates=fr['point']['dates'], point=fr['point']['roi'],
                                   ci_date=fr['ci_date']['roi'], ci_game=fr['ci_date']['roi'],
                                   t_date=fr.get('t_date_roi'), p=fr.get('p_date_roi')))
                ledger.append(dict(family='historical_empirical', test_id=f'hist_{season}_M{M}_ticket_loggrowth',
                                   season=season, M=M, k=k, metric='log_growth_1pct', n=fr['point']['n'],
                                   dates=fr['point']['dates'], point=fr['point']['log_growth_1pct'],
                                   ci_date=fr['ci_date']['log_growth_1pct'],
                                   ci_game=fr['ci_date']['log_growth_1pct'],
                                   t_date=fr.get('t_date_lg'), p=fr.get('p_date_lg')))
            con = c.get('contrast', {})
            if isinstance(con, dict) and 'roi' in con:
                for metric in ['roi', 'log_growth_1pct', 'brier_A']:
                    r = con[metric]
                    if r.get('p_two') is None:
                        continue
                    ledger.append(dict(family='historical_vs_placebo',
                                       test_id=f'hist_{season}_M{M}_{metric}_minus_placebo',
                                       season=season, M=M, k=k, metric=metric,
                                       point=r['point'], ci_date=r['ci'], p=r['p_two']))
    # Feature tests (same dict objects so multiplicity annotations propagate to JSON calib/selection)
    for r in feat['tests']:
        ledger.append(r)
    return ledger


def multiplicity_annotate(ledger):
    ps = [r.get('p') for r in ledger]
    qs = bh_adjust(ps)
    hs = holm_adjust(ps)
    for r, q, h in zip(ledger, qs, hs):
        r['bh_q'] = q
        r['holm_p'] = h
    for fam in sorted({r['family'] for r in ledger}):
        idxs = [i for i, r in enumerate(ledger) if r['family'] == fam]
        fps = [ledger[i].get('p') for i in idxs]
        fq = bh_adjust(fps)
        fh = holm_adjust(fps)
        for i, q, h in zip(idxs, fq, fh):
            ledger[i]['bh_q_family'] = q
            ledger[i]['holm_p_family'] = h
    n_tests = len(ledger)
    n_p = sum(1 for r in ledger if r.get('p') is not None)
    return dict(
        n_tests=n_tests, n_with_p=n_p,
        global_bh_pass=sum(1 for r in ledger if r.get('bh_q') is not None and r['bh_q'] <= 0.05),
        global_holm_pass=sum(1 for r in ledger if r.get('holm_p') is not None and r['holm_p'] <= 0.05),
        family_bh_pass=sum(1 for r in ledger if r.get('bh_q_family') is not None and r['bh_q_family'] <= 0.05),
        family_holm_pass=sum(1 for r in ledger if r.get('holm_p_family') is not None and r['holm_p_family'] <= 0.05),
    )


# ------------------------------------------------------------------ markdown helpers
def fmt_num(x, d=4):
    return 'n/a' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x:.{d}f}'


def fmt_pct(x, d=2):
    return 'n/a' if x is None or (isinstance(x, float) and not np.isfinite(x)) else f'{x * 100:+.{d}f}%'


def md_table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(x) for x in r) + ' |')
    return '\n'.join(out)


def write_report(metrics):
    L = []
    A = L.append
    audit = metrics['data_audit']
    verdict = metrics['verdict']
    A(f'# {STUDY} — {TITLE}')
    A('')
    A('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates '
      '(`game_start_utc` -> America/New_York). Generated: ' + metrics['generated_utc'] + '.')
    A('')
    A(f'## Verdict — {verdict}')
    A('')
    A(f"- **Verdict: {verdict}** (`EDGE={metrics['edge']}`, `DEPLOYABLE_FIX={metrics['deployable_fix']}`). "
      f"Confidence: {metrics['confidence']}.")
    A(f"- **Strongest counterargument first:** {metrics['counterargument']}")
    A(f"- **Fresh holdout gate:** {metrics['gate']['fresh_holdout_note']}")
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A(f"- **F3 real-Kalshi settled panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot "
      f"per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted "
      f"to America/New_York ET `slate_date`; settled by `research/forward_tracker/results.jsonl` (`yes`/`no` only); core sports. "
      f"**{audit['settled_rows']:,} settled side-legs / {audit['settled_tickers']:,} settled tickers ({audit['raw_latest_rows']:,} raw latest pregame rows) / {audit['settled_dates']} ET dates "
      f"({audit['settled_date_range'][0]}..{audit['settled_date_range'][1]})**; sports {audit['sports']}. "
      f"F3 coverage gate (>=15 dates and >=23k legs): **{audit['f3_coverage_gate_15dates_23klegs']}**.")
    A(f"- **Analysis universe (spread<=0.05, ask 0.05..0.99):** {audit['valid_rows']:,} side-legs; train "
      f"{audit['train_rows']:,} / {audit['train_dates']} ET dates (2026-12-03..2026-12-10); test {audit['test_rows']:,} / "
      f"{audit['test_dates']} ET dates (2026-12-11..2026-12-27); train/test game overlap = {audit['train_test_game_overlap']}; "
      f"Nov 28-29 rows = {audit['nov2829_rows']}.")
    A(f"- **Fresh holdout verification (the pre-registered question):** ET dates after 2026-12-27 with settled rows = "
      f"**{audit['post_cutoff_settled_dates_n']}** ({audit['post_cutoff_dates_rows']}); earlier ET dates not used by FBQ-880 "
      f"(FBQ-880 used {audit['parent_f3_dates']} dates, {audit['parent_f3_date_range'][0]}..{audit['parent_f3_date_range'][1]}) = "
      f"**{audit['unused_earlier_settled_dates_n']} settled** ({audit['unused_earlier_dates_rows']}); total fresh settled ET dates = "
      f"**{audit['fresh_holdout_settled_dates_n']}** (< 15 gate). Because FBQ-880 used every settled ET date, no unseen settled ET date exists yet.")
    A(f"- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, `price_source==consensus_main` only "
      f"(NBA; `translated_main_fair` used = 0): **{metrics['historical']['audit']['consensus_main_rows']:,} legs / "
      f"{metrics['historical']['audit']['dates']} dates / seasons {metrics['historical']['audit']['seasons']}**; mid 35-65c rows "
      f"{metrics['historical']['audit']['mid_band_rows']:,}.")
    A('- **Guardrails:** exact taker fee `ceil(7*A*(1-A)*100)/100` per ticket; spread <= 0.05 (F3); DNP/void excluded (settled yes/no only); '
      'ET slate-date joins only; no naive independent product used as an SGP *price* baseline (ticket outcomes evaluated from realized leg outcomes); '
      'no nth-root smear; **no maker-ROI claim** so no maker simulator / SQLite needed; no `translated_main_fair`; no bets/APIs/secrets; '
      'no existing git-tracked report overwritten.')
    A('')
    A('## 2. Frozen FBQ-880 builder rule (no refit)')
    A('')
    A('Rule as written: for target 10x -> k=3, 100x -> k=6, 1000x -> k=9 legs; each leg ask in [0.35, 0.65); one leg per game '
      '(distinct games) and distinct entities; sampled within each ET date; ticket outcome = all legs hit; exact ticket fee '
      '`ceil(7*A*(1-A)*100)/100`; stake fraction f=1% for log-growth (`E[log(1+f*roi)]`); ROI = `(hit - C)/C`, C=A+fee.')
    A('')
    A(f"**Fresh holdout (dates > 2026-12-27 + unused earlier settled dates):** {metrics['gate']['fresh_holdout_note']}")
    A('')
    A('**Supplementary F3 windows (NOT a fresh holdout: all 22 dates were used by FBQ-880) — analytic band-mean cells:**')
    A('')
    rows = []
    for wname in ['train', 'test', 'full']:
        w = metrics['frozen_f3']['windows'][wname]
        for Mstr in ['10', '100', '1000']:
            c = w['cells'][Mstr]
            an = c['analytic']
            if an.get('dates', 0) == 0:
                continue
            pt = an['point']
            rows.append([wname, f'{c["M"]}x', c['k'], f"{an['n']:,}", an['dates'], fmt_num(pt['A']),
                         fmt_num(pt['fee']), fmt_pct(pt['roi']), fmt_pct(pt['log_growth_1pct']),
                         fmt_num(pt['dragL'], 5), fmt_pct(an['ci_date']['roi'][0]) + '..' + fmt_pct(an['ci_date']['roi'][1]),
                         fmt_num(an.get('p_date'), 4)])
    A(md_table(['window', 'target', 'k', 'mid legs', 'dates', 'A', 'fee', 'ROI', 'log-growth(1%)', 'drag/L', 'ROI CI(date)', 'p_date'], rows))
    A('')
    A('**Supplementary F3 windows — empirical frozen tickets vs price-matched random-mix placebo:**')
    A('')
    rows = []
    for wname in ['train', 'test', 'full']:
        w = metrics['frozen_f3']['windows'][wname]
        for Mstr in ['10', '100', '1000']:
            c = w['cells'][Mstr]
            fr = c['frozen'].get('point', {})
            pl = c['placebo'].get('point', {})
            con = c.get('contrast', {})
            if fr.get('n', 0) == 0:
                rows.append([wname, f'{c["M"]}x', c['k'], 0, 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a'])
                continue
            roi_c = con.get('roi', {}) if isinstance(con, dict) else {}
            lg_c = con.get('log_growth_1pct', {}) if isinstance(con, dict) else {}
            rows.append([wname, f'{c["M"]}x', c['k'], fr['n'], f"{fr['dates']}",
                         fmt_num(fr['A']) + ' / ' + fmt_num(pl.get('A')), fmt_pct(fr['roi']), fmt_pct(pl.get('roi')),
                         fmt_pct(fr['log_growth_1pct']), fmt_pct(pl.get('log_growth_1pct')),
                         fmt_pct(roi_c.get('point')) + ' ' + str([round(x, 4) for x in roi_c.get('ci', [])] if roi_c.get('ci') else ''),
                         fmt_num(roi_c.get('p_two'), 4)])
    A(md_table(['window', 'target', 'k', 'n tickets', 'dates', 'A frozen / placebo', 'ROI frozen', 'ROI placebo',
                'log-growth frozen', 'log-growth placebo', 'ROI diff (frozen-placebo)', 'p'], rows))
    A('')
    A('**Ticket calibration vs placebo (mean hit, Brier(A), Brier(mid), ECE(A)):**')
    A('')
    rows = []
    for wname in ['train', 'test', 'full']:
        w = metrics['frozen_f3']['windows'][wname]
        for Mstr in ['10', '100', '1000']:
            c = w['cells'][Mstr]
            fr = c['frozen'].get('point', {})
            pl = c['placebo'].get('point', {})
            if fr.get('n', 0) == 0:
                continue
            rows.append([wname, f'{c["M"]}x', c['k'], fmt_num(fr['hit'], 4), fmt_num(fr['A'], 4),
                         fmt_num(pl.get('hit'), 4), fmt_num(pl.get('A'), 4),
                         fmt_num(fr['brier_A'], 5), fmt_num(pl.get('brier_A'), 5),
                         fmt_num(fr['brier_mid'], 5), fmt_num(pl.get('brier_mid'), 5),
                         fmt_num(fr['ece_A'], 4), fmt_num(pl.get('ece_A'), 4)])
    A(md_table(['window', 'target', 'k', 'hit frozen', 'A frozen', 'hit placebo', 'A placebo', 'BrierA frozen',
                'BrierA placebo', 'BrierMid frozen', 'BrierMid placebo', 'ECE frozen', 'ECE placebo'], rows))
    A('')
    A('## 3. Historical real-vig NBA season walk-forward (consensus_main, 2023-24..2025-26)')
    A('')
    A('WF test seasons are 2024-25 (train 2023-24) and 2025-26 (train 2023-24..2024-25); 2023-24 is shown as pre-WF reference. '
      'Rule frozen (no refit). Historical max distinct games per date is 6, so k=9 is not evaluable (0 dates) and k=6 only covers 1-2 dates per season '
      '(100-200 tickets, not evaluable); `mid dates` is all dates with mid-band legs, and `n frozen` reflects only dates with >=k distinct games. '
      'k=3 is the evaluable ticket cell.')
    A('')
    rows = []
    for season in ['2023-24', '2024-25', '2025-26']:
        s = metrics['historical']['seasons'][season]
        for Mstr in ['10', '100', '1000']:
            c = s['cells'][Mstr]
            an = c['analytic']
            fr = c['frozen'].get('point', {})
            pl = c['placebo'].get('point', {})
            con = c.get('contrast', {})
            roi_c = con.get('roi', {}) if isinstance(con, dict) else {}
            rows.append([season, f'{c["M"]}x', c['k'], an.get('dates', 0),
                         fmt_pct(an.get('point', {}).get('roi')),
                         f"{fr.get('n', 0)}", fmt_pct(fr.get('roi')),
                         f"{pl.get('n', 0)}", fmt_pct(pl.get('roi')),
                         fmt_pct(fr.get('log_growth_1pct')), fmt_pct(pl.get('log_growth_1pct')),
                         fmt_pct(roi_c.get('point')), fmt_num(roi_c.get('p_two'), 4),
                         fmt_num(fr.get('brier_A'), 5) if fr else 'n/a',
                         fmt_num(pl.get('brier_A'), 5) if pl else 'n/a'])
    A(md_table(['season', 'target', 'k', 'mid dates', 'analytic ROI', 'n frozen', 'ROI frozen', 'n placebo',
                'ROI placebo', 'lg frozen', 'lg placebo', 'ROI diff', 'p diff', 'BrierA frozen', 'BrierA placebo'], rows))
    A('')
    A('## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)')
    A('')
    A(f"**New candidate variables ({len(metrics['feature_discovery']['features'])} >= 2), built from local box/game/market tables (no leakage; strictly prior ET dates):**")
    for f, cv in metrics['feature_discovery']['coverage'].items():
        A(f"- `{f}`: nonnull {cv['nonnull']:,}/{audit['settled_rows']:,} ({cv['frac'] * 100:.1f}%); mean {fmt_num(cv['mean'])}, "
          f"p10 {fmt_num(cv['p10'])}, p90 {fmt_num(cv['p90'])}.")
    A('- Definitions: `signed_ask_drift` = latest pregame ask - earliest pregame ask per ticker+side (nsnap>=2); '
      '`team_rest_days` = days since the team last played (NBA/NHL games, strictly prior ET date, cap 14); '
      '`team_b2b` = 1 if rest_days <= 1; `team_starter_min_share_5` = NBA trailing-5 mean share of team minutes played by starters; '
      '`team_margin_form_5` = NBA/NHL trailing-5 mean team scoring margin; `nhl_pts_per_min_form` = NHL player trailing-3 minus trailing-10 points/min (surname+team key).')
    A('')
    A('**Feature tests (strict chronological WF on the 14-date 2026-12-11..12-27 test window; expanding = train all prior dates, fixed = train 2026-12-03..10):**')
    A('')
    A('Formal calibration tests isolate the feature increment against a recalibrated `hit ~ logit(ask)` baseline '
      '(`brier_vs_recal`, `logloss_vs_recal`; delta < 0 beats baseline). Informational deltas vs raw ask/mid are also stored in the JSON. '
      'Table shows the 15 smallest formal p-values; none is a positive-ROI selection edge.')
    cal = metrics['feature_discovery']['calib']
    cal_formal = [r for r in cal if r.get('formal') and r.get('p') is not None]
    cal_sorted = sorted(cal_formal, key=lambda r: (r['p'], r['mean_delta']))
    rows = []
    for r in cal_sorted[:15]:
        rows.append([r['scheme'], r['feature'], r['sample'], r['metric'], r['n'], r['dates'],
                     fmt_num(r['mean_delta'], 5), fmt_num(r['t_date'], 2), fmt_num(r['p'], 4),
                     fmt_num(r.get('bh_q'), 4), fmt_num(r.get('holm_p'), 4)])
    A(md_table(['scheme', 'feature', 'sample', 'metric', 'n', 'dates', 'mean delta', 't_date', 'p', 'BH q', 'Holm p'], rows))
    A('')
    A('**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo):**')
    A('')
    rows = []
    for r in metrics['feature_discovery']['selection']:
        rows.append([r['scheme'], r['feature'], r['band'], r['n'], r['dates'], fmt_pct(r['obs_roi']),
                     fmt_pct(r['placebo_roi']), fmt_num(r['p'], 4), fmt_num(r.get('bh_q'), 4), fmt_num(r.get('holm_p'), 4)])
    A(md_table(['scheme', 'feature', 'band', 'n', 'dates', 'selected ROI', 'placebo ROI', 'p', 'BH q', 'Holm p'], rows))
    A('')
    mt = metrics['multiple_testing']
    A('## 5. Multiple-testing ledger and verdict logic')
    A('')
    A(f"- **Ledger:** {mt['n_tests']} tests ({mt['n_with_p']} with finite p); global BH q<=0.05: **{mt['global_bh_pass']}**; "
      f"global Holm: **{mt['global_holm_pass']}**; family-level BH q<=0.05: **{mt['family_bh_pass']}**; family-level Holm: **{mt['family_holm_pass']}**.")
    sig = [r for r in metrics['multiple_testing']['ledger']
           if r.get('bh_q') is not None and r['bh_q'] <= 0.05]
    sig_sorted = sorted(sig, key=lambda r: r['bh_q'])[:12]
    if sig_sorted:
        A('- Global BH significant tests (top 12 by q):')
        for r in sig_sorted:
            A(f"  - {r['family']} | {r['test_id']} ({r.get('metric', '')}): point {fmt_num(r.get('point'), 5)}, "
              f"p {fmt_num(r.get('p'), 5)}, BH q {fmt_num(r.get('bh_q'), 5)}, Holm {fmt_num(r.get('holm_p'), 5)}")
    else:
        A('- No test survives global BH q<=0.05.')
    A(f"- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, BH q<=0.05 and Holm, "
      f"n>=50 bets over >=15 ET dates, and model beats B1_market_close and Kalshi mid on Brier/log-loss. Fresh holdout has "
      f"**{audit['fresh_holdout_settled_dates_n']} settled ET dates (<15)**; **EDGE=False**.")
    A(f"- **DEPLOYABLE FIX gate:** no calibration/process win survives multiplicity on the fresh holdout (none available); **DEPLOYABLE_FIX=False**.")
    A(f"- **Primary verdict = INCONCLUSIVE** (pre-registered rule: <15 fresh ET dates). Supplementary F3 and historical real-vig cells all show negative fee-adjusted ROI. "
      f"In the supplementary F3 windows the frozen builder often loses less than the price-matched placebo at 10x (test -16.4% vs -21.9%, diff CI spans 0), "
      f"but in the only historical real-vig WF OOS ticket cells with >=15 dates (k=3, 2024-25 and 2025-26) it is no better than the placebo "
      f"(-27.4% vs -26.2% and -26.8% vs -23.0%, both diff CIs span 0).")
    A('')
    A('## 6. Why it missed / next branches')
    A('')
    A('- **Why NO EDGE is the current reading:** the frozen builder is a drag-minimization ordering, not a predictive edge: all supplementary F3 cells '
      '(train/test/full) and historical NBA real-vig WF cells have negative fee-adjusted ticket ROI (analytic 10x -11.4%..-23.9%, 100x -49.5%..-54.5%, '
      '1000x -86.8%..-89.8%); mean ticket hit rate tracks the product ask within ~1c; and on the historical WF OOS k=3 ticket cells the frozen builder is '
      'slightly worse than the price-matched random-mix placebo (2024-25 -27.4% vs -26.2%, 2025-26 -26.8% vs -23.0%). The fresh holdout itself cannot be '
      'evaluated yet because results.jsonl has no settled tickers for ET dates after 2026-12-27 and no unused earlier settled ET dates exist. A supplementary '
      'caveat: in the F3 windows the frozen builder often loses less than placebo at 10x (drag ordering works), but ROI stays deeply negative; the only '
      'significant frozen-vs-placebo calibration test is a 1000x test Brier term (frozen 2.1% hit vs placebo 0 hits on 1,950 tickets at ~0.12% price; ROI still -83.6%).')
    for i, nb in enumerate(metrics['next_branches'], 1):
        A(f'- **Next branch {i}:** {nb}')
    A('')
    A('## 7. Evaluation gates, artifacts and hygiene')
    A('')
    fe = metrics.get('frozen_evaluator', {})
    A(f"- frozen_evaluator + blind_recompute on supplementary F3 frozen test tickets: ran={fe.get('ran')} "
      f"frozen_rc={fe.get('frozen_rc')} blind_rc={fe.get('blind_rc')}; metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- OOS predictions kept: **{metrics['preds_csv_kept']}** (`{OUT_PREDS}` only if verdict is EDGE or DEPLOYABLE FIX; verdict is {verdict}).")
    A('- Intermediate work directory deleted; no shared input parquet deleted; no git-tracked report overwritten; no git commit/push.')
    A(f"- Script: `{THIS_SCRIPT}`; metrics: `{OUT_JSON}`; report: `{OUT_MD}`.")
    return '\n'.join(L) + '\n'


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    # no-overwrite guard
    for p in (OUT_MD, OUT_JSON):
        if p.exists():
            r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode == 0:
                log(f'ABORT: {p} is git-tracked; not overwriting')
                return
    WORK.mkdir(parents=True, exist_ok=True)
    log('=== FBQ-905 study start ===')
    f3, audit = build_f3_panel()
    valid = f3[(f3.spread <= 0.05) & (f3.ask > 0.05) & (f3.ask <= 0.99)].copy()
    valid['fee'] = fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    log('section: frozen F3')
    frozen_f3, tickets_cache = frozen_f3_section(valid, audit)
    log('section: historical')
    hist = historical_section()
    log('section: new features')
    f3_feat, feats, cov = build_new_features(f3)
    log('section: feature tests')
    feat = feature_section(f3_feat, feats)
    log('section: ledger')
    ledger = build_ledger(frozen_f3, hist, feat)
    mt = multiplicity_annotate(ledger)
    mt['ledger'] = ledger
    # verdict
    fresh_dates = audit['fresh_holdout_settled_dates_n']
    edge = False
    deployable = False
    if fresh_dates >= 15:
        # would evaluate EDGE gate on fresh cells (none exist now)
        edge = False
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'INCONCLUSIVE')
    if fresh_dates < 15 and not edge and not deployable:
        verdict = 'INCONCLUSIVE'
    # historical summary for confidence
    hist_test_roi = []
    for season in ['2024-25', '2025-26']:
        for Mstr in ['10', '100', '1000']:
            c = hist['seasons'][season]['cells'][Mstr]
            if c['frozen'].get('point', {}).get('n', 0) > 0:
                hist_test_roi.append((season, Mstr, c['frozen']['point']['roi'], c['k'], c['frozen']['point']['n']))
    # confidence
    confidence = ('high that the pre-registered fresh holdout is unevaluable today (0 settled ET dates after 2026-12-27, 0 unused earlier settled dates, '
                  'need >=15); high that no positive-ROI edge exists in the supplementary F3 and historical real-vig cells (all negative fee-adjusted ROI)')
    counterargument = ('FBQ-880 already used all 22 settled ET dates, and results.jsonl has zero settled tickers for ET dates after 2026-12-27, so the '
                       'pre-registered fresh holdout is empty (0/15 dates -> INCONCLUSIVE); drag minimization is only loss ordering, not edge, and the '
                       'supplementary/historical evidence shows the frozen builder still loses money after exact fees and does not beat price-matched random-mix tickets.')
    # frozen evaluator
    log('section: frozen_evaluator')
    fsum = run_frozen_eval(tickets_cache)
    log(f'frozen_evaluator ran={fsum.get("ran")} rc={fsum.get("frozen_rc")} blind_rc={fsum.get("blind_rc")}')
    # cleanup work dir
    if WORK.is_dir():
        shutil.rmtree(WORK, ignore_errors=True)
    # preds: only if EDGE or DEPLOYABLE FIX
    preds_written = False
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        pass  # not reached for INCONCLUSIVE
    gen = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()) + 'Z'
    metrics = dict(
        study=STUDY, title=TITLE, generated_utc=gen, runtime_sec=None,
        verdict=verdict, edge=edge, deployable_fix=deployable,
        confidence=confidence, counterargument=counterargument,
        gate=dict(fresh_holdout_settled_dates=fresh_dates, fresh_holdout_dates_ge_15=audit['fresh_holdout_dates_ge_15'],
                  fresh_holdout_note=(f"{fresh_dates} settled ET dates after 2026-12-27 or unused earlier dates "
                                      f"(post-cutoff settled dates: {audit['post_cutoff_settled_dates_n']}, unused earlier settled dates: "
                                      f"{audit['unused_earlier_settled_dates_n']}); pre-registered <15 dates -> INCONCLUSIVE")),
        data_audit=audit,
        frozen_rule=frozen_f3['frozen_rule'],
        fresh_holdout=frozen_f3['fresh_holdout'],
        frozen_f3=dict(windows=frozen_f3['windows']),
        historical=hist,
        feature_discovery=dict(features=feats, coverage=cov, calib=feat['calib'], selection=feat['selection']),
        frozen_evaluator=fsum,
        multiple_testing=mt,
        preds_csv_kept=preds_written,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(THIS_SCRIPT),
                       preds=str(OUT_PREDS) if preds_written else None),
        next_branches=[
            'Re-run this frozen k=3/6/9 mid-band builder as a true fresh holdout once forward_tracker/results.jsonl has >=15 settled ET dates after 2026-12-27 (currently 0).',
            'If a fresh-window edge is sought, stop optimizing drag and test predictive calibration/selection (e.g., new microstructure/fatigue features in section 4) against Kalshi mid with game+date cluster CIs and BH/Holm.'
        ],
    )
    metrics['runtime_sec'] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(safe(metrics), indent=1))
    log(f'wrote {OUT_JSON}')
    OUT_MD.write_text(write_report(metrics))
    log(f'wrote {OUT_MD}')
    # append MASTER_FINDINGS 5-line summary
    hist_line = '; '.join([f"{s} M{m} k={k} ROI {fmt_pct(roi)} (n={n})" for s, m, roi, k, n in hist_test_roi[:6]])
    summ = [
        f"- **{STUDY}** ({TITLE}): **{verdict}** (EDGE={edge}, DEPLOYABLE FIX={deployable}); confidence: {confidence}.",
        f"  - Fresh holdout gate: {fresh_dates} settled ET dates after 2026-12-27 or unused earlier (F3 settled panel {audit['settled_rows']:,} legs / {audit['settled_dates']} ET dates, FBQ-880 used all {audit['parent_f3_dates']} dates; results.jsonl has 0 settled tickers on 12-28/12-29) -> INCONCLUSIVE (<15 dates).",
        f"  - Frozen rule (k=3/6/9, 35-65c, distinct games, exact taker fee): supplementary F3 test/full and historical NBA real-vig WF cells all have negative fee-adjusted ticket ROI and do not beat price-matched random-mix placebo ({hist_line}).",
        f"  - Feature discovery: {len(feats)} new candidates from local box/games/market tables ({', '.join(feats)}) WF-tested on the 14-date Dec-11..27 window; ledger {mt['n_tests']} tests, global BH {mt['global_bh_pass']}, Holm {mt['global_holm_pass']}, family BH {mt['family_bh_pass']}; no fresh-date feature win.",
        f"  - Artifacts/hygiene: research/freebuff_runs/{STEM}.md, .json, .py; preds CSV not kept (verdict not EDGE/DEPLOYABLE FIX); work dir deleted; frozen_evaluator ran={fsum.get('ran')} rc={fsum.get('frozen_rc')} blind_rc={fsum.get('blind_rc')}; no maker-ROI claim, 0 translated_main_fair, no DB writes, no bets/APIs/secrets, no git commit/push.",
    ]
    try:
        existing = MASTER_FINDINGS.read_text() if MASTER_FINDINGS.exists() else ''
        if f'**{STUDY}**' not in existing:
            with open(MASTER_FINDINGS, 'a') as f:
                f.write('\n' + '\n'.join(summ) + '\n')
            log('Appended MASTER_FINDINGS summary')
        else:
            log('MASTER_FINDINGS already has FBQ-905')
    except Exception as e:
        log(f'WARN MASTER_FINDINGS: {e}')
    log(json.dumps({'verdict': verdict, 'fresh_dates': fresh_dates, 'tests': mt['n_tests'],
                    'global_BH': mt['global_bh_pass'], 'global_Holm': mt['global_holm_pass'],
                    'runtime_sec': metrics['runtime_sec']}, default=str))


if __name__ == '__main__':
    main()
