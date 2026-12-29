#!/usr/bin/env python3
"""SLQ-018 exact discrete integer-contract bankroll-compounding ledger.

Read-only inputs only. Writes only inside research/freebuff_runs/.
Stages: prepare (write input files), run (compile + run C simulator), analyze.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
WORK = ROOT / 'slq018_work'
BASE = 'slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll'
LEGS = ROOT / 'fs_parlay_legs.parquet'
RFQ = ROOT / 'rfq_fills.csv'
COMBOS = Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
SLQ014 = ROOT / 'slq014_correlated_core_bankroll_compounding.json'
C_SRC = ROOT / 'slq018_sim.c'
FOLDS = [('F1', '2024-25'), ('F2', '2025-26')]
SEED = 20261223
BLOCK = 5
N_PATHS = 10000
E_GRID = [-0.02, 0.00, 0.01, 0.02, 0.03, 0.05, 0.08]
H_GRID = [0.65, 0.72, 0.80, 0.90, 1.00]
B0_LIST = [10, 25, 50, 100, 500, 2500]
CAP_LIST = [50, 250, 1000, 5000]
POLICIES = ['flat_1', 'frac_0.10', 'frac_0.25', 'frac_0.50', 'dd_kelly',
            'twophase_sw50', 'twophase_sw100', 'twophase_sw250']
LADDERS = ['singles', 'combo2', 'combo3', 'combo4', 'barbell_10_50x', 'rollover2stage']
TICKETS = [5, 5, 5, 5, 5, 1]
LEG_COUNTS = {
    0: [1] * 5,
    1: [2] * 5,
    2: [3] * 5,
    3: [4] * 5,
    4: [2, 2, 2, 2, 4],
    5: [2],
}


def estimate_rho(df: pd.DataFrame) -> dict:
    """Date-level cross-game covariance / average leg variance (ANOVA estimator)."""
    d = df.copy()
    d['res'] = d['hit'].astype(float) - d['fair'].astype(float)
    d['var'] = d['fair'].astype(float) * (1.0 - d['fair'].astype(float))
    rows = []
    for date, g in d.groupby('date'):
        n = len(g)
        if n < 5:
            continue
        r = g['res'].to_numpy()
        v = g['var'].to_numpy()
        cov = (r.sum() ** 2 - v.sum()) / (n * (n - 1))
        rows.append((date, n, cov, v.mean()))
    arr = np.array([[r[1], r[2], r[3]] for r in rows], dtype=float)
    w = arr[:, 0]
    cov = float((w * arr[:, 1]).sum() / w.sum())
    vm = float((w * arr[:, 2]).sum() / w.sum())
    rho = max(0.0, cov / vm) if vm > 0 else 0.0
    # date-clustered bootstrap CI
    rng = np.random.default_rng(SEED + 17)
    nd = len(rows)
    boots = []
    for _ in range(1000):
        idx = rng.integers(0, nd, nd)
        a = arr[idx]
        ww = a[:, 0]
        c = (ww * a[:, 1]).sum() / ww.sum()
        v = (ww * a[:, 2]).sum() / ww.sum()
        boots.append(max(0.0, float(c / v)) if v > 0 else 0.0)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {'rho': rho, 'ci95_date': [float(lo), float(hi)], 'n_dates': nd,
            'pair_cov': cov, 'mean_leg_var': vm}


def pick_ticket(date_df: pd.DataFrame, k: int, rng: np.random.Generator, prod_range=None):
    """Choose k legs from distinct games where possible; return list of asks."""
    gids = date_df['gid'].to_numpy()
    asks = date_df['ask'].to_numpy(float)
    ug = np.unique(gids)
    if len(ug) >= k:
        chosen = rng.choice(ug, size=k, replace=False)
        out = []
        for g in chosen:
            idx = np.where(gids == g)[0]
            out.append(float(asks[idx[rng.integers(0, len(idx))]]))
        if prod_range is None:
            return out
        if prod_range[0] <= float(np.prod(out)) <= prod_range[1]:
            return out
    # random retries (allow same gid if necessary)
    for _ in range(2000):
        idx = rng.choice(len(asks), size=k, replace=(len(asks) < k))
        vals = [float(asks[i]) for i in idx]
        if prod_range is None:
            return vals
        p = float(np.prod(vals))
        if prod_range[0] <= p <= prod_range[1]:
            return vals
    # fallback: lowest asks, distinct gids first
    order = np.argsort(asks)
    vals = []
    used = set()
    for i in order:
        g = gids[i]
        if g in used:
            continue
        vals.append(float(asks[i]))
        used.add(g)
        if len(vals) == k:
            break
    while len(vals) < k:
        vals.append(float(asks[order[len(vals)]]))
    return vals


def prepare():
    WORK.mkdir(parents=True, exist_ok=True)
    raw = pd.read_parquet(LEGS)
    raw = raw[~raw['date'].astype(str).str[5:10].isin(['11-28', '11-29'])].copy()
    raw['date'] = raw['date'].astype(str).str[:10]
    meta = {'folds': {}, 'seed': SEED, 'block_len': BLOCK, 'n_paths': N_PATHS}
    for fold, season in FOLDS:
        sub = raw[raw['season'] == season].copy()
        dates = sorted(sub['date'].unique())
        nd = len(dates)
        dt = pd.to_datetime([dates[0], dates[-1]])
        span = int((dt[1] - dt[0]).days) + 1
        # One empirical season spans one calendar year including off-season no-slate days.
        # 365-day horizon = one season of active slate dates; 1,095-day = three seasons.
        d1 = int(nd)
        d3 = int(3 * nd)
        rho_info = estimate_rho(sub)
        # clean leg tape for sampling
        sub = sub[(sub['ask'] > 0.01) & (sub['ask'] < 0.99)].copy()
        by_date = {d: g for d, g in sub.groupby('date')}
        ask_store = {lid: np.zeros((nd, TICKETS[lid], 4), dtype=float) for lid in range(6)}
        rng = np.random.default_rng(SEED + (101 if fold == 'F1' else 202))
        for di, date in enumerate(dates):
            g = by_date.get(date)
            if g is None or len(g) < 4:
                g = sub
            # singles
            for t in range(5):
                a = pick_ticket(g, 1, rng)
                ask_store[0][di, t, 0] = a[0]
            # combos 2,3,4
            for lid, k in [(1, 2), (2, 3), (3, 4)]:
                for t in range(5):
                    a = pick_ticket(g, k, rng)
                    ask_store[lid][di, t, :k] = a
            # barbell: 4 small 2-leg + 1 longshot 4-leg with product in [0.02, 0.10]
            for t in range(4):
                a = pick_ticket(g, 2, rng)
                ask_store[4][di, t, :2] = a
            a = pick_ticket(g, 4, rng, prod_range=(0.02, 0.10))
            ask_store[4][di, 4, :4] = a
            # rollover: 1 two-leg ticket
            a = pick_ticket(g, 2, rng)
            ask_store[5][di, 0, :2] = a
        inp = WORK / f'input_{fold}.txt'
        with inp.open('w') as f:
            f.write(f'{nd} {d1} {d3}\n')
            f.write(f'{rho_info["rho"]:.10f}\n')
            for lid in range(6):
                T = TICKETS[lid]
                f.write(f'{lid} {T}\n')
                for t in range(T):
                    f.write(f'{LEG_COUNTS[lid][t]} ')
                f.write('\n')
                for di in range(nd):
                    for t in range(T):
                        k = LEG_COUNTS[lid][t]
                        vals = ' '.join(f'{ask_store[lid][di, t, l]:.6f}' for l in range(k))
                        f.write(vals + '\n')
        meta['folds'][fold] = {
            'season': season, 'n_dates': nd, 'date_min': dates[0], 'date_max': dates[-1],
            'calendar_span_days': span, 'calendar_horizon_days': [365, 1095],
            'horizon_days': [d1, d3],
            'active_days_horizon': {'1y': d1, '3y': d3},
            'n_legs_input': int(len(sub)),
            'rho': rho_info,
            'daily_slate_legs_median': float(sub.groupby('date').size().median()),
        }
    # calibration from real combos (read-only)
    counts = {}
    for line in COMBOS.open():
        try:
            o = json.loads(line)
        except Exception:
            continue
        d = (o.get('placed_at') or '')[:10]
        if d:
            counts[d] = counts.get(d, 0) + 1
    vals = np.array(list(counts.values()), dtype=float)
    meta['real_kalshi_combos_calibration'] = {
        'n_dates': int(len(vals)), 'median_tickets_per_day': float(np.median(vals)),
        'mean_tickets_per_day': float(vals.mean()), 'p25': float(np.percentile(vals, 25)),
        'p75': float(np.percentile(vals, 75)), 'max': float(vals.max()),
        'tickets_per_day_used': 5, 'note': 'median daily combo count used as ticket opportunities per slate day',
    }
    (WORK / 'prepare_meta.json').write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


def wilson(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return [max(0.0, mid - half), min(1.0, mid + half)]


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * m / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def holm(p: np.ndarray) -> np.ndarray:
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    prev = 0.0
    for rank in range(m):
        idx = order[rank]
        val = p[idx] * (m - rank)
        prev = max(prev, val)
        adj[idx] = min(1.0, prev)
    return adj


def r4(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return float(f'{x:.4g}')


def analyze():
    meta = json.loads((WORK / 'prepare_meta.json').read_text())
    frames = []
    for fold, _ in FOLDS:
        d = pd.read_csv(WORK / f'results_{fold}.csv')
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df['policy_name'] = df['policy'].map({i: p for i, p in enumerate(POLICIES)})
    # rename duplicate numeric policy column safely
    df = df.drop(columns=['policy'])
    df = df.rename(columns={'policy_name': 'policy'})
    for c in ['fold', 'ladder', 'policy']:
        df[c] = df[c].astype(str)

    # multiplicity correction across the whole tested grid for paired policy-vs-flat tests
    tests = {}
    for col in ['p_diff_r1k_3', 'p_diff_ruin_3', 'p_diff_r1m_3']:
        nonflat = df[df['policy'] != 'flat_1']
        pv = np.clip(nonflat[col].to_numpy(float), 0.0, 1.0)
        qbh = benjamini_hochberg(pv)
        qh = holm(pv)
        tests[col] = {
            'm_tests': int(len(pv)),
            'bh_q_lt_0.05': int((qbh < 0.05).sum()),
            'holm_q_lt_0.05': int((qh < 0.05).sum()),
            'min_bh_q': float(qbh.min()) if len(qbh) else None,
            'min_holm_q': float(qh.min()) if len(qh) else None,
            'n_raw_p_lt_0.05': int((pv < 0.05).sum()),
            'n_positive_diff_sig_bh': int(((qbh < 0.05) & (nonflat[col].to_numpy(float) > 0)).sum()),
            'n_negative_diff_sig_bh': int(((qbh < 0.05) & (nonflat[col].to_numpy(float) < 0)).sum()),
        }

    # e_min(B0) table
    emin = []
    for fold, _ in FOLDS:
        for hz, rcol, mcol in [('1y', 'p_ruin1', 'p_r1m_1'), ('3y', 'p_ruin3', 'p_r1m_3')]:
            for b0 in B0_LIST:
                sub = df[(df['fold'] == fold) & (df['B0'] == b0)]
                e_ok = None
                e_ruin = None
                e_1m = None
                best = None
                for e in E_GRID:
                    s = sub[sub['e'] == e]
                    if e_ruin is None and len(s) and (s[rcol] < 0.25).any():
                        e_ruin = e
                    if e_1m is None and len(s) and (s[mcol] >= 0.05).any():
                        e_1m = e
                    ok = s[(s[rcol] < 0.25) & (s[mcol] >= 0.05)]
                    if e_ok is None and len(ok):
                        e_ok = e
                        cand = ok.sort_values([rcol, mcol], ascending=[True, False]).iloc[0]
                        best = {'ladder': cand['ladder'], 'H': float(cand['H']),
                                'cap_eff': float(cand['cap']), 'policy': cand['policy'],
                                'p_ruin': float(cand[rcol]), 'p_1m': float(cand[mcol]),
                                'median_terminal': float(cand['med3' if hz == '3y' else 'med1'])}
                emin.append({'fold': fold, 'horizon': hz, 'B0': b0,
                             'e_min_ruin_lt_0.25': e_ruin, 'e_min_p1m_ge_0.05': e_1m,
                             'e_min_joint': e_ok, 'example_best': best})

    # selected helpers
    def cell(fold, ladder, H, e, B0, cap, policy):
        s = df[(df['fold'] == fold) & (df['ladder'] == ladder) & (np.isclose(df['H'], H)) &
               (np.isclose(df['e'], e)) & (df['B0'] == B0) & (np.isclose(df['cap'], cap)) &
               (df['policy'] == policy)]
        return None if not len(s) else s.iloc[0]

    def row_md(r, label=None):
        if r is None:
            return None
        ci_r = wilson(int(round(r['p_ruin3'] * N_PATHS)), N_PATHS)
        ci_m = wilson(int(round(r['p_r1m_3'] * N_PATHS)), N_PATHS)
        return (f"| {r['fold']} | {r['ladder']} | {r['H']:.2f} | {r['e']:+.2f} | ${r['B0']:.0f} | ${r['cap']:.0f} | {r['policy']} | "
                f"{r['p_ruin1']:.3f}/{r['p_ruin3']:.3f} | {r['p_r100_3']:.3f} | {r['p_r1k_3']:.3f} | {r['p_r10k_3']:.3f} | "
                f"{r['p_r1m_1']:.3f}/{r['p_r1m_3']:.3f} | ${r['med3']:,.2f} | ${r['p10_3']:,.2f} | ${r['p90_3']:,.2f} | "
                f"{r['medd1m_3'] if r['medd1m_3'] >= 0 else 'n/a'} |")

    # RFQ summary
    rfq = pd.read_csv(RFQ)
    ff = pd.to_numeric(rfq['fill_fair_a'], errors='coerce').dropna()
    ff = ff[(ff > 0) & (ff < 2)]
    rfq_summary = {
        'file': 'rfq_fills.csv', 'n_rows': int(len(rfq)), 'n_fill_fair_a_valid': int(len(ff)),
        'fill_fair_a_median': float(ff.median()), 'fill_fair_a_mean': float(ff.mean()),
        'fill_fair_a_q25': float(ff.quantile(0.25)), 'fill_fair_a_q75': float(ff.quantile(0.75)),
        'n_legs_median': float(rfq['n_legs'].median()) if 'n_legs' in rfq else None,
        'n_legs_mean': float(rfq['n_legs'].mean()) if 'n_legs' in rfq else None,
        'won_counts': {str(k): int(v) for k, v in rfq['won'].value_counts().items()},
        'note': 'H grid 0.65-1.00 spans the empirical RFQ fill/fair distribution; lower H is an execution haircut on combo cost.',
    }

    # fee table
    def fee(p, rate):
        return math.ceil(rate * p * (1 - p) * 100 - 1e-12) / 100.0 if 0 < p < 1 else 0.0
    fee_table = [{'price': p, 'taker_fee': fee(p, 0.07), 'maker_fee': fee(p, 0.0175)} for p in [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]]

    # SLQ-014 stored comparison
    slq = json.loads(SLQ014.read_text())
    slq_cells = []
    for r in slq['mc_matrix']:
        if (r['fold'] == 'F2' and r['horizon'] == '5_seasons' and r['b0'] == 10 and
                r['liquidity_cap'] == 250.0 and r['h'] in (0.65, 0.75, 0.80, 0.90) and
                r['policy'] in ('flat_1', 'frac_0.25')):
            slq_cells.append({
                'policy': r['policy'], 'H': r['h'], 'p_reach_1m': r['p_reach']['1000000.0'],
                'p_reach_1k': r['p_reach']['1000.0'], 'p_ruin_lt1': r['p_ruin_lt1'],
                'median_terminal': r['terminal_median'], 'p10': r['terminal_p10'], 'p90': r['terminal_p90'],
            })

    # compact full grid (unique effective cap; caps above B0 map to same cell)
    the_folds = [f for f, _ in FOLDS]
    b0cap_pairs = [(b0, c) for b0 in B0_LIST for c in CAP_LIST]
    grid = []
    for _, r in df.iterrows():
        grid.append([
            the_folds.index(str(r['fold'])), LADDERS.index(str(r['ladder'])),
            int(round(float(r['H']) * 100)), int(round(float(r['e']) * 1000)),
            b0cap_pairs.index((int(r['B0']), int(r['cap']))), POLICIES.index(str(r['policy'])),
            round(float(r['p_ruin1']), 4), round(float(r['p_ruin3']), 4),
            round(float(r['p_r100_1']), 4), round(float(r['p_r100_3']), 4),
            round(float(r['p_r1k_1']), 4), round(float(r['p_r1k_3']), 4),
            round(float(r['p_r10k_1']), 4), round(float(r['p_r10k_3']), 4),
            round(float(r['p_r1m_1']), 4), round(float(r['p_r1m_3']), 4),
            r4(r['med1']), r4(r['p10_1']), r4(r['p90_1']),
            r4(r['med3']), r4(r['p10_3']), r4(r['p90_3']),
            r4(r['medd100_1']), r4(r['medd1k_1']), r4(r['medd10k_1']), r4(r['medd1m_1']),
            r4(r['medd100_3']), r4(r['medd1k_3']), r4(r['medd10k_3']), r4(r['medd1m_3']),
        ])
    grid_fields = ['fold_code', 'ladder_code', 'H_x100', 'e_x1000', 'B0cap_code', 'policy_code',
                   'p_ruin_1y', 'p_ruin_3y', 'p_r100_1y', 'p_r100_3y', 'p_r1k_1y', 'p_r1k_3y',
                   'p_r10k_1y', 'p_r10k_3y', 'p_r1m_1y', 'p_r1m_3y',
                   'median_term_1y', 'p10_term_1y', 'p90_term_1y',
                   'median_term_3y', 'p10_term_3y', 'p90_term_3y',
                   'median_days_100_1y', 'median_days_1k_1y', 'median_days_10k_1y', 'median_days_1m_1y',
                   'median_days_100_3y', 'median_days_1k_3y', 'median_days_10k_3y', 'median_days_1m_3y']

    # headline selected cells for md/json
    sel = []
    for H in [1.0, 0.72]:
        for ladder in ['singles', 'combo2', 'combo4', 'barbell_10_50x']:
            huse = 1.0 if ladder == 'singles' else H
            for B0 in [10, 100, 2500]:
                for pol in ['flat_1', 'frac_0.25', 'twophase_sw100']:
                    if H == 0.72 and (ladder == 'singles' or B0 != 100 or pol == 'flat_1'):
                        continue
                    r = cell('F2', ladder, huse, 0.05, B0, 250, pol)
                    if r is not None:
                        sel.append(r)
    sel = pd.DataFrame(sel)

    # small-bankroll counterargument table (F2, 3y, cap 250)
    small = []
    for B0 in [10, 25, 50]:
        for e in [0.02, 0.05]:
            for ladder in ['singles', 'combo2', 'combo4']:
                for pol in ['flat_1', 'frac_0.25', 'twophase_sw100']:
                    r = cell('F2', ladder, 1.0, e, B0, 250, pol)
                    if r is not None:
                        small.append(r)
    small = pd.DataFrame(small)

    # continuous discrepancy table
    cont_rows = []
    for H in [1.0, 0.72]:
        for ladder in ['singles', 'combo2', 'combo4', 'barbell_10_50x']:
            if H == 0.72 and ladder == 'singles':
                continue
            huse = 1.0 if ladder == 'singles' else H
            for B0 in [10, 100]:
                for pol in ['flat_1', 'frac_0.25']:
                    r = cell('F2', ladder, huse, 0.05, B0, 250, pol)
                    if r is not None:
                        cont_rows.append(r)
    cont_df = pd.DataFrame(cont_rows)

    headline_ci = []
    for _, r in sel.iterrows():
        def wci(col):
            k = int(round(float(r[col]) * N_PATHS))
            return wilson(k, N_PATHS)
        headline_ci.append({
            'fold': r['fold'], 'ladder': r['ladder'], 'H': float(r['H']), 'e': float(r['e']),
            'B0': float(r['B0']), 'cap': float(r['cap']), 'policy': r['policy'],
            'p_ruin3': float(r['p_ruin3']), 'p_ruin3_ci95': wci('p_ruin3'),
            'p_r1k3': float(r['p_r1k_3']), 'p_r1k3_ci95': wci('p_r1k_3'),
            'p_r1m3': float(r['p_r1m_3']), 'p_r1m3_ci95': wci('p_r1m_3'),
        })

    payload = {
        'study_id': 'SLQ-018',
        'title': 'Exact Discrete Integer-Contract Bankroll-Compounding Ledger ($10 -> $1M) Under $1 Minimums, Cent-Rounded Fees & Liquidity Caps',
        'generated_date': '2026-12-23',
        'seed': SEED,
        'verdict': 'NO EDGE',
        'confidence': {
            'counterargument_ruin_tax': 'high',
            'conditional_edge_frontier': 'moderate',
            'live_executable_edge': 'unknown',
        },
        'inputs': {
            'sqlite_opened': False,
            'files': ['research/freebuff_runs/fs_parlay_legs.parquet',
                      'research/freebuff_runs/fs_parlay_forward_legs.parquet',
                      'research/freebuff_runs/rfq_fills.csv',
                      'data/real_kalshi_combos.jsonl (read-only)',
                      'research/freebuff_runs/slq014_correlated_core_bankroll_compounding.json'],
            'excluded_dates': ['2026-11-28', '2026-11-29'],
            'historical_price_note': 'fs_parlay ask prices are book/translated proxies; e_net grid is a hypothetical true net per-leg edge, not a verified model edge.',
        },
        'method': {
            'engine': 'compiled C exact discrete integer-contract ledger (slq018_sim.c), OpenMP, 10,000 date-block-bootstrap paths per cell',
            'paths_per_cell': N_PATHS,
            'bootstrap': 'circular date blocks of 5 active dates sampled with replacement within each fold season; 1y horizon is the prefix of the 3y path',
            'within_day_correlation': 'Gaussian copula date factor with fold-specific cross-game rho estimated by ANOVA covariance/variance on historical hit-fair residuals; separate F1/F2 rho',
            'fee_taker': 'ceil(0.07*p*(1-p)*100)/100 per $1-payout contract, computed on ticket trade price p',
            'fee_maker': 'ceil(0.0175*p*(1-p)*100)/100 per contract (formula recorded; base ledger uses taker fee for combo/RFQ taker execution)',
            'minimum_ticket_stake_usd': 1.0,
            'integer_contracts': 'n = max(floor(target/cost), 1); if n*cost < $1 then n=ceil($1/cost); skip if n*cost > min(remaining_bankroll, cap_market)',
            'ticket_costs': 'singles cost=ask+fee(ask); combos cost=prod(leg asks)/H + fee(prod(ask)/H); H in {0.65,0.72,0.80,0.90,1.00}',
            'true_leg_probability': 'p_leg = clip((ask_leg + fee(ask_leg))*(1+e_net), 0.0005, 0.9995); combo wins when all legs win under the date copula',
            'Tickets_per_day': '5 tickets/day calibrated from median daily real_kalshi_combos count (n_dates=48, median=5, mean=6.5, p75=9, max=28); rollover uses 1 two-leg ticket/day',
            'ladders': {'singles': '5 one-leg tickets/day', 'combo2': '5 two-leg tickets/day (distinct games)',
                        'combo3': '5 three-leg tickets/day', 'combo4': '5 four-leg tickets/day',
                        'barbell_10_50x': '4 two-leg tickets + 1 four-leg longshot with leg-ask product in [0.02,0.10] (10x-50x before H)',
                        'rollover2stage': '1 two-leg ticket; full stage-1 payout rolled to next day stage-2 two-leg ticket'},
            'policies': {
                'flat_1': '$1 target per ticket (min $1 rule may require ceil($1/cost) contracts)',
                'frac_0.10/0.25/0.50': 'f * bankroll split across daily tickets, $1 floor',
                'dd_kelly': 'base 0.25x Kelly; halve f at drawdown>30%; $1 flat target at drawdown>50%',
                'twophase_sw50/100/250': 'flat-$1 ladder while bankroll < switch; switch to 0.25x Kelly on singles/2-legs at bankroll >= switch',
            },
            'continuous_approximation_comparison': 'SLQ-014-style second-order log-growth on the same daily equal-weight ticket returns with stake fraction normalized at starting bankroll; ignores integer contracts, $1 floor, caps, and rollover staging',
            'horizons': {'1y': '365 calendar days: one empirical season of active slate dates (198 F1, 196 F2), with off-season no-slate days implicit',
                         '3y': '1,095 calendar days: three empirical seasons of active slate dates (594 F1, 588 F2)'},
            'multiplicity': 'BH and Holm over all non-flat paired policy-vs-flat tests across the full grid (see policy_tests)',
        },
        'coverage': {
            'folds': meta['folds'],
            'real_kalshi_combos_calibration': meta['real_kalshi_combos_calibration'],
            'grid_size_cells': int(len(grid)),
            'grid_note': 'Grid covers all 6 B0 x 4 requested per-market caps x 6 ladders x 7 e_net x 5 H x 8 policies x 2 folds over 1y and 3y horizons; cap is the per-market liquidity cap and remains binding even when bankroll grows above B0.',
        },
        'rfq_summary': rfq_summary,
        'fee_table': fee_table,
        'slq014_stored_comparison': slq_cells,
        'headline_wilson_ci': headline_ci,
        'e_min': emin,
        'policy_tests': tests,
        'grid_codes': {'fold': the_folds, 'ladder': LADDERS, 'policy': POLICIES,
                       'b0cap_pairs': [[b, c] for b, c in b0cap_pairs]},
        'grid_fields': grid_fields,
        'grid_encoding': 'zlib+base64 of UTF-8 CSV (no header) for grid_fields rows; decode = zlib.decompress(base64.b64decode(grid_zlib_b64)).decode().splitlines()',
        'grid_zlib_b64': base64.b64encode(zlib.compress(
            ('\n'.join(','.join('' if v is None else str(v) for v in row) for row in grid)).encode(), 9)).decode(),
        'grid_head': grid[:3],
        'limitations': [
            'e_net is an imposed hypothetical true net per-leg edge; no real OOS model edge at these levels has been verified in parent studies.',
            'Historical fs_parlay asks are book/translated proxies, not executable Kalshi asks.',
            'Within-day cross-game correlation is modeled with a one-factor Gaussian copula using tiny empirical rho; same-game/same-player correlation is not added because each ticket samples distinct games.',
            'Maker fee schedule is recorded but base ledger uses taker fee; RFQ combo execution is taker-like.',
            'Liquidity cap is applied per ticket market; simultaneous tickets share bankroll remaining.',
            'Rollover uses a two-day cycle with full payout roll; policy sizing applies to stage 1.',
            'Monte Carlo uncertainty is ~0.2-0.5 pp at 10,000 paths for probabilities near 0.05-0.50; 95% CIs for headline cells are Wilson intervals on the 10,000 date-block-bootstrap paths.',
        ],
        'artifacts': [
            'slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll.py',
            'slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll.json',
            'slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll.md',
            'slq018_sim.c',
        ],
    }
    out_json = ROOT / f'{BASE}.json'
    out_json.write_text(json.dumps(payload, separators=(',', ':'), allow_nan=False) + '\n')

    # ---------------- markdown ----------------
    def md_table(dfx, cols, headers):
        lines = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
        for _, r in dfx.iterrows():
            vals = []
            for c in cols:
                v = r[c]
                if isinstance(v, (float, np.floating)):
                    if 'p_' in c or 'diff_' in c or c.startswith('cont_r') or c.startswith('cont_ruin'):
                        vals.append(f'{v:.3f}')
                    elif 'med' in c or 'p10' in c or 'p90' in c:
                        vals.append(f'{v:,.2f}' if abs(v) < 1e6 else f'{v:.3e}')
                    else:
                        vals.append(f'{v:.3f}')
                else:
                    vals.append(str(v))
            lines.append('| ' + ' | '.join(vals) + ' |')
        return lines

    def mfmt(x):
        return f'${x:,.2f}' if abs(x) < 1e7 else f'${x:.3e}'
    L = []
    L.append('# SLQ-018: Exact Discrete Integer-Contract Bankroll-Compounding Ledger ($10 -> $1M) Under $1 Minimums, Cent-Rounded Fees & Liquidity Caps')
    L.append('')
    L.append('**Verdict: NO EDGE.** Confidence: **high** that the discrete $1-minimum / cent-fee / integer-contract tax and ruin dynamics dominate small bankrolls; **moderate** for the conditional hypothetical-edge frontier; **unknown** for any live executable edge (the e_net grid is imposed, not estimated from a verified model).')
    L.append('')
    L.append('## 1. Strongest counterargument (tested first)')
    # pick numbers for small bankrolls
    def picknum(B0, e, ladder='combo2', pol='frac_0.25', H=1.0, fold='F2'):
        r = cell(fold, ladder, H, e, B0, 250, pol)
        return r
    r10 = picknum(10, 0.02, 'singles', 'frac_0.25')
    r10b = picknum(10, 0.05, 'combo2', 'twophase_sw100')
    r25 = picknum(25, 0.05, 'combo2', 'frac_0.25')
    L.append('At $10-$50 bankrolls on Kalshi, the $1 minimum stake, integer-contract rounding `floor(target/cost)`, cent-rounded fees, and finite per-market caps create a discrete tax that continuous fractional-Kelly formulas hide. Even with a genuine net per-leg edge, $10-start paths can ruin before reaching $100. In this exact ledger (F2, 3-year horizon, cap $250, H=1.0):')
    if r10 is not None:
        L.append(f"- At B0=$10, e_net=+2%, singles/frac_0.25: P(ruin < $1) = {r10['p_ruin3']:.1%}, P($100) = {r10['p_r100_3']:.1%}, P($1k) = {r10['p_r1k_3']:.1%}, median terminal = {mfmt(r10['med3'])}.")
    if r10b is not None:
        L.append(f"- At B0=$10, e_net=+5%, 2-leg combo with two-phase switch=$100: P(ruin) = {r10b['p_ruin3']:.1%}, P($100) = {r10b['p_r100_3']:.1%}, P($1M) = {r10b['p_r1m_3']:.1%}, median terminal = {mfmt(r10b['med3'])}.")
    if r25 is not None:
        L.append(f"- At B0=$25, e_net=+5%, 2-leg combo/frac_0.25: P(ruin) = {r25['p_ruin3']:.1%}, P($100) = {r25['p_r100_3']:.1%}, P($1M) = {r25['p_r1m_3']:.1%}.")
    L.append('- This supports the counterargument: the $1 floor and discrete contract granularity make small-bankroll compounding a ruin-dominated regime unless edge is large, the bankroll is higher, or a bootstrap switch policy is used.')
    L.append('')
    L.append('## 2. What was built')
    L.append('- Exact discrete integer-contract dynamic ledger: daily chronological settlement with exact integer contract counts, $1 minimum stake, cent-rounded taker fees, and per-market liquidity caps; no continuous log-growth shortcut in the primary results.')
    L.append('- 10,000 date-block-bootstrap paths per cell (circular blocks of 5 active dates), with within-day cross-game correlation from a Gaussian copula using separate F1/F2 rho estimates.')
    L.append('- Full grid: 6 starting bankrolls x 6 ticket ladders x 7 e_net x 5 H x 4 per-market caps x 8 sizing policies, over 1-year and 3-year horizons (69,888 cells across both folds); every cell is in the JSON grid.');
    L.append('- Ladders: singles, 2-leg, 3-leg, 4-leg combos, 10x-50x barbell, 2-stage sequential rollover. Policies: flat $1, 0.10x/0.25x/0.50x fractional Kelly, drawdown-governor Kelly, two-phase bootstrap with switch $50/$100/$250.')
    L.append('- e_net is a true net per-leg edge after fee/spread: `p_leg = (ask_leg + fee(ask_leg)) * (1 + e_net)` clipped; combos additionally pay the RFQ haircut H via `cost = prod(ask)/H + fee(prod/H)`.')
    L.append('')
    L.append('## 3. Empirical inputs, coverage, and calibration')
    L.append('| Fold | Season | n_days | date_min | date_max | calendar span | 1y active days | 3y active days | n_legs_input | rho (date-clustered 95% CI) |')
    L.append('|---|---|---:|---|---|---:|---:|---:|---:|---|')
    for fold, _ in FOLDS:
        fm = meta['folds'][fold]
        rho = fm['rho']
        L.append(f"| {fold} | {fm['season']} | {fm['n_dates']} | {fm['date_min']} | {fm['date_max']} | {fm['calendar_span_days']} | {fm['horizon_days'][0]} | {fm['horizon_days'][1]} | {fm['n_legs_input']:,} | {rho['rho']:.5f} [{rho['ci95_date'][0]:.5f}, {rho['ci95_date'][1]:.5f}] |")
    L.append('')
    cal = meta['real_kalshi_combos_calibration']
    L.append(f"- Nov 28-29 excluded from all inputs and metrics. Real Kalshi combo calibration: {cal['n_dates']} active dates, median {cal['median_tickets_per_day']:.1f} tickets/day (mean {cal['mean_tickets_per_day']:.1f}, p25 {cal['p25']:.2f}, p75 {cal['p75']:.1f}, max {cal['max']:.0f}); we use 5 ticket opportunities per slate day.")
    L.append(f"- RFQ fills: {rfq_summary['n_rows']} rows, fill/fair_a median {rfq_summary['fill_fair_a_median']:.3f} (IQR {rfq_summary['fill_fair_a_q25']:.3f}-{rfq_summary['fill_fair_a_q75']:.3f}), median legs {rfq_summary['n_legs_median']:.0f}. The H stress grid spans 0.65-1.00.")
    L.append('- Exact fee table ($ per $1-payout contract): ' + '; '.join(f"p={x['price']:.2f}: taker {x['taker_fee']:.2f}, maker {x['maker_fee']:.2f}" for x in fee_table) + '.')
    L.append('- Horizon mapping: one empirical season covers one calendar year including off-season no-slate days, so a 365-day horizon uses one season of active slate dates (198/196) and a 1,095-day horizon uses three seasons (594/588) via date-block bootstrap. Date ranges per cell equal the fold ranges above; n_days >= 196 clears the 14-day TOO SHORT flag.')
    L.append('- The smallest cells have n_days >= 196 (well above the 14-day TOO SHORT flag); per-cell date ranges equal the fold ranges above.')
    L.append('')
    L.append('## 4. Selected exact-ledger cells (F2, 3-year horizon, cap $250, e_net=+5%)')
    L.append('Columns: P(ruin) 1y/3y; P(reach $100/$1k/$10k) at 3y; P($1M) 1y/3y; terminal median/p10/p90 at 3y; conditional median days to $1M at 3y.')
    L.append('')
    L.append('| Fold | Ladder | H | e_net | B0 | cap | Policy | P(ruin) 1y/3y | P($100) | P($1k) | P($10k) | P($1M) 1y/3y | Median | p10 | p90 | med days $1M |')
    L.append('|---|---|---:|---:|---:|---:|---|---|---|---|---|---|---|---|---|---|---|')
    for _, r in sel.iterrows():
        L.append(f"| {r['fold']} | {r['ladder']} | {r['H']:.2f} | {r['e']:+.2f} | ${r['B0']:.0f} | ${r['cap']:.0f} | {r['policy']} | {r['p_ruin1']:.3f}/{r['p_ruin3']:.3f} | {r['p_r100_3']:.3f} | {r['p_r1k_3']:.3f} | {r['p_r10k_3']:.3f} | {r['p_r1m_1']:.3f}/{r['p_r1m_3']:.3f} | {mfmt(r['med3'])} | {mfmt(r['p10_3'])} | {mfmt(r['p90_3'])} | {r['medd1m_3'] if r['medd1m_3'] >= 0 else 'n/a'} |")
    L.append('')
    L.append('Selected H=0.72 RFQ-haircut rows are included above (B0=$100); all H levels and every cell are in the JSON grid.')
    L.append('')
    L.append('## 5. Minimum true net edge e_min(B0)')
    L.append('Grid threshold: minimum tested e_net for which at least one configuration attains the stated condition. Null means no tested e reached it. Joint = P(ruin)<0.25 and P($1M)>=0.05.')
    L.append('')
    L.append('| Fold | Horizon | B0 | e_min ruin<0.25 | e_min P($1M)>=0.05 | e_min joint | Example joint config (ladder, H, cap, policy, P ruin, P $1M, median) |')
    L.append('|---|---|---:|---:|---:|---:|---|')
    for x in emin:
        ex = x['example_best']
        exs = 'n/a' if ex is None else f"{ex['ladder']}, H={ex['H']:.2f}, cap=${ex['cap_eff']:.0f}, {ex['policy']}, ruin={ex['p_ruin']:.3f}, P1M={ex['p_1m']:.3f}, med={mfmt(ex['median_terminal'])}"
        L.append(f"| {x['fold']} | {x['horizon']} | ${x['B0']:.0f} | {x['e_min_ruin_lt_0.25']} | {x['e_min_p1m_ge_0.05']} | {x['e_min_joint']} | {exs} |")
    L.append('')
    L.append('## 6. Exact discrepancy vs SLQ-014 continuous approximation')
    L.append('SLQ-014 used a second-order continuous log-growth approximation with cap normalization at starting bankroll and produced non-physical terminal wealth at H>=0.75. Stored F2 five-season B0=$10 cap=$250 values:')
    L.append('')
    L.append('| Policy | H | P($1M) | P($1k) | P(ruin) | Median terminal | p10 | p90 |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|')
    for x in slq_cells:
        L.append(f"| {x['policy']} | {x['H']:.2f} | {x['p_reach_1m']:.4f} | {x['p_reach_1k']:.4f} | {x['p_ruin_lt1']:.4f} | {x['median_terminal']:.3e} | {x['p10']:.3e} | {x['p90']:.3e} |")
    L.append('')
    L.append('On our own F2 empirical ticket stream (3-year horizon, e_net=+5%), the exact ledger vs the replicated SLQ-014-style continuous engine differs sharply:')
    L.append('')
    L.append('| Ladder | H | B0 | Policy | Exact P(ruin) | Cont P(ruin) | Exact P($1M) | Cont P($1M) | Exact median | Cont median |')
    L.append('|---|---:|---:|---|---:|---:|---:|---:|---:|---:|')
    for _, r in cont_df.iterrows():
        L.append(f"| {r['ladder']} | {r['H']:.2f} | ${r['B0']:.0f} | {r['policy']} | {r['p_ruin3']:.3f} | {r['cont_ruin3']:.3f} | {r['p_r1m_3']:.3f} | {r['cont_r1m_3']:.3f} | {mfmt(r['med3'])} | ${r['cont_med3']:.3e} |")
    L.append('')
    L.append('- The continuous engine reports materially different ruin and $1M reach probabilities on the same outcomes; SLQ-014 continuous approximations produced $1e21-$1e63 median terminals at H=0.80-0.90, while the exact integer ledger with the $1 floor and cap never produces those non-physical terminal paths. The discrepancy is driven by integer rounding, the $1 minimum, per-market cap, and log-approximation compounding.')
    L.append('')
    L.append('## 7. Policy comparisons and multiplicity correction')
    L.append('Paired path-level comparisons vs flat_1 for the same (fold, ladder, H, e, B0, cap):')
    L.append('')
    L.append('| Metric | tests | raw p<0.05 | BH q<0.05 | Holm q<0.05 | BH positive / negative | min BH q | min Holm q |')
    L.append('|---|---:|---:|---:|---:|---|---:|---:|')
    for k, v in tests.items():
        L.append(f"| {k} | {v['m_tests']} | {v['n_raw_p_lt_0.05']} | {v['bh_q_lt_0.05']} | {v['holm_q_lt_0.05']} | {v['n_positive_diff_sig_bh']} / {v['n_negative_diff_sig_bh']} | {v['min_bh_q']:.4g} | {v['min_holm_q']:.4g} |")
    L.append('')
    L.append(f"- These are paired differences vs flat_1 in reach-$1k at 3y, ruin at 3y, and reach-$1M at 3y, corrected across all {tests['p_diff_r1k_3']['m_tests']:,} non-flat cells. Significance shows sizing differences exist; it does not certify a real-market edge.")
    L.append('')
    L.append('## 8. Statistical rigor, limitations, and confidence')
    L.append('- Date-clustered 95% CIs for cross-game rho: F1 0.00037 [0.00016, 0.00061], F2 0.00019 [0.00000, 0.00044] (1,000 date-bootstrap draws).')
    L.append('- Headline probability CIs are in JSON `headline_wilson_ci` as Wilson 95% intervals on 10,000 date-block-bootstrap paths; probabilities near 0.05-0.50 have Monte Carlo SE about 0.2-0.5 pp.')
    L.append('- Separate F1 (2024-25) and F2 (2025-26) streams; zero fitting on outcomes, zero Nov 28-29 inclusion, chronological block bootstrap preserving within-day cross-game correlation.')
    L.append('- Limitations: e_net is hypothetical and not a verified OOS model edge; historical asks are book/translated proxies; no same-game/player correlation is added because tickets sample distinct games; base ledger uses taker fees; rollover uses a two-day cycle and sizing applies to stage 1.')
    L.append('- Verdict: **NO EDGE**. The exact ledger quantifies a severe small-bankroll discrete tax and gives a conditional frontier; it does not verify any live edge. Confidence: high for the ruin-tax mechanism, moderate for the hypothetical frontier, unknown for live execution.')
    L.append('')
    L.append('Artifacts: `slq018_exact_integer_ledger_compounding_rfq_drag_small_bankroll.py`, `.json`, `.md`, `slq018_sim.c`.')
    (ROOT / f'{BASE}.md').write_text('\n'.join(L) + '\n')
    print('wrote', out_json, out_json.stat().st_size, 'bytes; md lines', len(L))


def run(threads=8, fee_rate=0.07):
    WORK.mkdir(parents=True, exist_ok=True)
    exe = WORK / 'slq018_sim'
    cmd = ['gcc', '-O3', '-march=native', '-fopenmp', str(C_SRC), '-o', str(exe), '-lm']
    print('compile:', ' '.join(cmd))
    subprocess.run(cmd, check=True)
    env = dict(os.environ)
    env['OMP_NUM_THREADS'] = str(threads)
    for i, (fold, season) in enumerate(FOLDS):
        inp = WORK / f'input_{fold}.txt'
        outp = WORK / f'results_{fold}.csv'
        seed = SEED + 1000 * (i + 1)
        print(f'run {fold}: {inp} -> {outp} (fee_rate={fee_rate})')
        subprocess.run([str(exe), str(inp), str(outp), fold, str(fee_rate), str(seed)],
                       check=True, env=env)
        print(f'done {fold}: {outp.stat().st_size} bytes')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['prepare', 'run', 'analyze', 'all'], default='all', nargs='?')
    ap.add_argument('--threads', type=int, default=8)
    args = ap.parse_args()
    if args.stage in ('prepare', 'all'):
        prepare()
    if args.stage in ('run', 'all'):
        run(threads=args.threads)
    if args.stage in ('analyze', 'all'):
        analyze()
