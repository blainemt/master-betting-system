#!/usr/bin/env python3
"""FBQ-310: Cross-Game Stacking of Uncorrelated Same-Player Shooting-NO
Clusters (2x3=6-Leg & 3x3=9-Leg) vs Single-Game K=3 Rollovers Under Kalshi
RFQ Haircuts.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl  (read-only calibration only)

No SQLite DB is opened. No live models/daemons/recorders/APIs/bets/secrets touched.
Outputs only inside research/freebuff_runs/:
  fbq310_cross_game_stacking_same_player_shooting_no_clusters.py
  fbq310_cross_game_stacking_same_player_shooting_no_clusters.json
  fbq310_cross_game_stacking_same_player_shooting_no_clusters.md
No raw row-level prediction dumps are written.
"""
from __future__ import annotations

import json
import math
import os
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
ROOT = Path('/workspace/master-betting')
STUDY = 'FBQ-310'
SEED = 310
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
H_GRID = [0.60, 0.70, 0.7705, 0.85]
BAD_MMDD = {'11-28', '11-29'}
STATS = ['pts', 'reb', 'ast', 'tpm']
TUPLE_LIST = [
    ('pts', 'tpm'),
    ('pts', 'reb', 'tpm'),
    ('pts', 'ast', 'tpm'),
]
TUPLE_NAMES = ['+'.join(t) for t in TUPLE_LIST]
FAMILIES = TUPLE_NAMES + ['mixed']
STRATEGIES = ['C1_single', 'C2_stack', 'C3_stack', 'rollover_2stage']
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}
# Discrete H grid used for fast h_crit point/CI evaluation (step 0.01)
HC_GRID = np.round(np.linspace(0.10, 2.00, 191), 4)
N_STACK = 40       # sampled stacks per date per homogeneous family
N_STACK_MIXED = 30  # sampled stacks per date for mixed family
N_ROLL = 40        # sampled rollover pairs per consecutive-date pair


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


T0 = time.time()


def shash(s):
    return zlib.crc32(str(s).encode()) % 100000


def fee(price, coef):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(coef * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is None or o is pd.NA:
        return None
    return o


# ---------------------------------------------------------------------------
# Bootstrap helpers (date- and game-clustered, B>=1000)
# ---------------------------------------------------------------------------
def cluster_counts(clusters, seed):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    return codes, ncl, counts


def rows_to_arrays(rows):
    n = len(rows)
    out = {
        'hit': np.array([r['prod_hit'] for r in rows], float),
        'prod_p': np.array([r['prod_p'] for r in rows], float),
        'prod_hit': np.array([r['prod_hit'] for r in rows], float),
        'prod_ask': np.array([r['prod_ask'] for r in rows], float),
        'lprod_test': np.array([r.get('lprod_test', 1.0) for r in rows], float),
        'lprod_train': np.array([r.get('lprod_train', 1.0) for r in rows], float),
        'dates': np.array([r['date'] for r in rows], dtype=str),
        'gids': np.array([r['gid_anchor'] for r in rows], dtype=str),
        'n_legs': np.array([r['n_legs'] for r in rows], float),
        'roll_a1': np.array([r.get('roll_a1', np.nan) for r in rows], float),
        'roll_a2': np.array([r.get('roll_a2', np.nan) for r in rows], float),
    }
    return out


def ticket_cost_grid(arr, coef, grid=HC_GRID):
    if np.all(np.isfinite(arr['roll_a1'])):
        a1 = arr['roll_a1'][:, None]
        a2 = arr['roll_a2'][:, None]
        c1 = a1 / grid[None, :]
        c2 = a2 / grid[None, :]
        return (c1 + fee(c1, coef)) * (c2 + fee(c2, coef))
    c = arr['prod_ask'][:, None] / grid[None, :]
    return c + fee(c, coef)


def ticket_cost_at(arr, H, coef):
    if np.all(np.isfinite(arr['roll_a1'])):
        c1 = arr['roll_a1'] / H
        c2 = arr['roll_a2'] / H
        return (c1 + fee(c1, coef)) * (c2 + fee(c2, coef))
    c = arr['prod_ask'] / H
    return c + fee(c, coef)


def hcrit_from_grid(cost_grid, hit, grid=HC_GRID):
    mc = cost_grid.mean(axis=0)
    mh = float(np.mean(hit))
    cond = mc <= mh
    if not cond.any():
        return None
    return float(grid[int(np.argmax(cond))])


def hcrit_boot(T_cost, T_hit, grid=HC_GRID):
    cond = T_cost <= T_hit[:, None]
    has = cond.any(axis=1)
    idx = cond.argmax(axis=1)
    out = grid[idx].astype(float)
    out[~has] = np.nan
    return out


def eval_cell(rows, strategy, seed, label=None):
    arr = rows_to_arrays(rows)
    n = len(rows)
    if n < MIN_N:
        return {'n': int(n), 'insufficient': True}
    hit = arr['hit']
    pp = arr['prod_p']
    ph = arr['prod_hit']
    lp = arr['lprod_test']
    dates = arr['dates']
    gids = arr['gids']
    cg_t = ticket_cost_grid(arr, TAKER)
    cg_m = ticket_cost_grid(arr, MAKER)
    c_primary = ticket_cost_at(arr, H_PRIMARY, TAKER)
    roi = float((hit.sum() - c_primary.sum()) / max(c_primary.sum(), 1e-12))
    L = float(ph.mean() / max(pp.mean(), 1e-12))
    expL = float((pp * lp).sum() / max(pp.sum(), 1e-12))
    out = {
        'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'mean_n_legs': float(arr['n_legs'].mean()),
        'mean_cost_primary': float(c_primary.mean()),
        'mean_model_prob': float(pp.mean()),
        'mean_hit': float(ph.mean()),
        'roi': roi,
        'L': L,
        'expected_L_product': expL,
        'L_ratio_vs_expected': float(L / max(expL, 1e-12)),
        'h_crit_taker': hcrit_from_grid(cg_t, hit),
        'h_crit_maker': hcrit_from_grid(cg_m, hit),
        'roi_at_H': {str(H): float((hit.sum() - ticket_cost_at(arr, H, TAKER).sum()) /
                                  max(ticket_cost_at(arr, H, TAKER).sum(), 1e-12))
                     for H in H_GRID},
        'roi_at_H_maker': {str(H): float((hit.sum() - ticket_cost_at(arr, H, MAKER).sum()) /
                                        max(ticket_cost_at(arr, H, MAKER).sum(), 1e-12))
                           for H in H_GRID},
    }
    # Precompute cluster-level sums
    fields = {
        'hit': hit, 'cost': c_primary, 'phit': ph, 'pprod': pp, 'pp_lp': pp * lp,
    }
    for scheme, clusters, off in [('date', dates, 0), ('gid', gids, 17)]:
        codes, ncl, counts = cluster_counts(clusters, seed + off)
        S = np.column_stack([
            np.bincount(codes, weights=fields[k], minlength=ncl)
            for k in ['hit', 'cost', 'phit', 'pprod', 'pp_lp']
        ])
        T = counts @ S
        Scg = np.zeros((ncl, len(HC_GRID)))
        np.add.at(Scg, codes, cg_t)
        Tcg = counts @ Scg
        roi_b = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        L_b = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        expL_b = T[:, 4] / np.maximum(T[:, 3], 1e-12)
        ratio_b = L_b / np.maximum(expL_b, 1e-12)
        hc_b = hcrit_boot(Tcg, T[:, 0])
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                   float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'L_ratio_{scheme}_ci'] = [float(np.percentile(ratio_b, 2.5)),
                                       float(np.percentile(ratio_b, 97.5))]
        hh = hc_b[np.isfinite(hc_b)]
        out[f'h_crit_{scheme}_ci'] = ([float(np.percentile(hh, 2.5)),
                                       float(np.percentile(hh, 97.5))]
                                      if len(hh) else None)
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def eval_compare(rowsA, stratA, rowsB, stratB, seed, coef=TAKER, Hp=H_PRIMARY):
    """Cluster-bootstrap difference A - B on ROI, h_crit and lift L.
    Higher ROI/L is better; lower h_crit is better. Groups are resampled on
    the union of their date or anchor-gid clusters."""
    nA, nB = len(rowsA), len(rowsB)
    if nA < MIN_N or nB < MIN_N:
        return {'sufficient': False, 'n_A': int(nA), 'n_B': int(nB)}
    A = rows_to_arrays(rowsA)
    Bg = rows_to_arrays(rowsB)
    out = {'sufficient': True, 'n_A': int(nA), 'n_B': int(nB)}

    def point(D):
        cg = ticket_cost_grid(D, coef)
        cp = ticket_cost_at(D, Hp, coef)
        roi = float((D['hit'].sum() - cp.sum()) / max(cp.sum(), 1e-12))
        hc = hcrit_from_grid(cg, D['hit'])
        L = float(D['prod_hit'].mean() / max(D['prod_p'].mean(), 1e-12))
        return roi, hc, L

    roiA, hcA, LA = point(A)
    roiB, hcB, LB = point(Bg)
    out.update({
        'A_roi': roiA, 'B_roi': roiB, 'diff_roi': float(roiA - roiB),
        'A_hcrit': hcA, 'B_hcrit': hcB,
        'diff_hcrit': None if (hcA is None or hcB is None) else float(hcA - hcB),
        'A_L': LA, 'B_L': LB, 'diff_L': float(LA - LB),
    })

    n = nA + nB
    isA = np.concatenate([np.ones(nA, bool), np.zeros(nB, bool)])
    hit = np.concatenate([A['hit'], Bg['hit']]).astype(float)
    pp = np.concatenate([A['prod_p'], Bg['prod_p']]).astype(float)
    ph = np.concatenate([A['prod_hit'], Bg['prod_hit']]).astype(float)
    cg = np.vstack([ticket_cost_grid(A, coef), ticket_cost_grid(Bg, coef)])
    cp = np.concatenate([ticket_cost_at(A, Hp, coef),
                         ticket_cost_at(Bg, Hp, coef)])
    for scheme, clA, clB, off in [('date', A['dates'], Bg['dates'], 0),
                                  ('gid', A['gids'], Bg['gids'], 23)]:
        all_cl = np.concatenate([clA.astype(str), clB.astype(str)])
        codes, ncl, counts = cluster_counts(all_cl, seed + off)
        m = isA.astype(float)
        mb = (~isA).astype(float)
        S = np.column_stack([
            np.bincount(codes, weights=hit * m, minlength=ncl),
            np.bincount(codes, weights=cp * m, minlength=ncl),
            np.bincount(codes, weights=pp * m, minlength=ncl),
            np.bincount(codes, weights=ph * m, minlength=ncl),
            np.bincount(codes, weights=hit * mb, minlength=ncl),
            np.bincount(codes, weights=cp * mb, minlength=ncl),
            np.bincount(codes, weights=pp * mb, minlength=ncl),
            np.bincount(codes, weights=ph * mb, minlength=ncl),
        ])
        T = counts @ S
        ScgA = np.zeros((ncl, len(HC_GRID)))
        ScgB = np.zeros((ncl, len(HC_GRID)))
        np.add.at(ScgA, codes, cg * m[:, None])
        np.add.at(ScgB, codes, cg * mb[:, None])
        TcgA = counts @ ScgA
        TcgB = counts @ ScgB
        hcAb = hcrit_boot(TcgA, T[:, 0])
        hcBb = hcrit_boot(TcgB, T[:, 4])
        d_hc = hcAb - hcBb
        roiAb = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        roiBb = (T[:, 4] - T[:, 5]) / np.maximum(T[:, 5], 1e-12)
        d_roi = roiAb - roiBb
        LAb = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        LBb = T[:, 6] / np.maximum(T[:, 7], 1e-12)
        d_L = LAb - LBb
        for key, dd in [('roi', d_roi), ('hcrit', d_hc), ('L', d_L)]:
            dd = dd[np.isfinite(dd)]
            if len(dd) == 0:
                out[f'diff_{key}_{scheme}_ci'] = None
                out[f'p_{scheme}_{key}'] = 1.0
                continue
            out[f'diff_{key}_{scheme}_ci'] = [float(np.percentile(dd, 2.5)),
                                              float(np.percentile(dd, 97.5))]
            p_le = (1.0 + np.sum(dd <= 0)) / (len(dd) + 1.0)
            p_ge = (1.0 + np.sum(dd >= 0)) / (len(dd) + 1.0)
            p_beat = p_ge if key == 'hcrit' else p_le
            out[f'p_{scheme}_{key}'] = float(p_beat)
        out[f'n_clusters_{scheme}'] = int(ncl)
    for key in ['roi', 'hcrit', 'L']:
        pd_ = out.get(f'p_date_{key}', 1.0)
        pg_ = out.get(f'p_gid_{key}', 1.0)
        out[f'p_max_{key}'] = float(max(pd_, pg_))
        ci_d = out.get(f'diff_{key}_date_ci')
        ci_g = out.get(f'diff_{key}_gid_ci')
        dv = out[f'diff_{key}']
        if key == 'hcrit':
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv < 0 and ci_d is not None and ci_g is not None
                and ci_d[1] < 0 and ci_g[1] < 0)
        else:
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv > 0 and ci_d is not None and ci_g is not None
                and ci_d[0] > 0 and ci_g[0] > 0)
    return out


# ---------------------------------------------------------------------------
# 1. Load historical data / clusters and forward gap pool / F3 panel
# ---------------------------------------------------------------------------
def load_hist():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over',
            'min_actual', 'player']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['gid'] = b.gid.astype(str)
    b['pid'] = b.pid.astype(str)
    b['date'] = b.date_et.astype(str)
    b['mmdd'] = b.date.str[5:10]
    n_before = len(b)
    b = b[~b.mmdd.isin(BAD_MMDD)].copy()
    n_excl = n_before - len(b)
    b = b[b.stat.isin(STATS)].copy()
    b = b[np.isfinite(b.nv_over) & np.isfinite(b.over) &
          np.isfinite(b.min_actual)].copy()
    log(f'hist rows after filters: {len(b)} (excluded Nov28-29 rows={n_excl}); '
        f'seasons {b.season.value_counts().to_dict()}')
    idx_cols = ['gid', 'pid', 'date', 'season']
    pv = b.pivot_table(index=idx_cols, columns='stat', values='nv_over',
                       aggfunc='first')
    hv = b.pivot_table(index=idx_cols, columns='stat', values='over',
                       aggfunc='first')
    clusters = {}
    for tup in TUPLE_LIST:
        tl = list(tup)
        if not all(c in pv.columns and c in hv.columns for c in tl):
            continue
        x = pv[tl].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p_legs = 1.0 - x.to_numpy(float)          # NO leg fair prob
        h_legs = 1.0 - hv.loc[idx, tl].to_numpy(float)
        prod_p = np.prod(p_legs, axis=1)
        prod_hit = np.prod(h_legs, axis=1)
        band_p = p_legs.mean(axis=1)
        mid = (band_p >= 0.45) & (band_p <= 0.65)
        keep = np.where(mid)[0]
        dates = idx.get_level_values('date').astype(str).to_numpy()
        # Drop any row that touches Nov 28-29 (already removed at leg level)
        keep = keep[~pd.Series(dates[keep]).str[5:10].isin(BAD_MMDD).to_numpy()]
        clusters['+'.join(tup)] = {
            'K': len(tup), 'tuple': '+'.join(tup),
            'gid': idx.get_level_values('gid').astype(str).to_numpy()[keep],
            'pid': idx.get_level_values('pid').astype(str).to_numpy()[keep],
            'date': dates[keep],
            'season': idx.get_level_values('season').astype(str).to_numpy()[keep],
            'p_legs': p_legs[keep],
            'prod_p': prod_p[keep],
            'prod_hit': prod_hit[keep],
            'n_total_mid': int(len(keep)),
        }
    return b, clusters, n_excl


def load_forward():
    f = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet')
    f['date'] = f.date.astype(str)
    f = f[~f.date.str[5:10].isin(BAD_MMDD)].copy()
    mask = ((f.sport == 'NBA') & np.isfinite(f.ask) & np.isfinite(f.f_p_model) &
            f.hit.isin([0, 1]))
    nba = f[mask].copy()
    nba['gap'] = nba['ask'] - nba['f_p_model']
    gap_pool = nba.gap.to_numpy(float)
    gap_stats = {
        'pool_n': int(len(gap_pool)),
        'mean': float(np.mean(gap_pool)),
        'median': float(np.median(gap_pool)),
        'q25': float(np.percentile(gap_pool, 25)),
        'q75': float(np.percentile(gap_pool, 75)),
        'q90': float(np.percentile(gap_pool, 90)),
        'source': 'fs_parlay_forward_legs NBA ask - f_p_model',
    }
    return f, nba, gap_pool, gap_stats


# ---------------------------------------------------------------------------
# 2. Empirical RFQ haircut calibration from real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
def calibrate_haircut():
    path = ROOT / 'data' / 'real_kalshi_combos.jsonl'
    recs = []
    if not path.exists():
        return {'available': False, 'note': 'file missing'}
    n_lines = 0
    with open(path) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = o.get('yes_price')
            if price is None and o.get('cost') is not None and o.get('contracts'):
                try:
                    price = float(o['cost']) / float(o['contracts'])
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            legs = o.get('legs')
            sources = []
            if isinstance(legs, list) and len(legs) >= 2 and all(isinstance(x, dict) for x in legs):
                sources.append(legs)
            lf = o.get('legs_file')
            if lf:
                p = lf if lf.startswith('/') else os.path.join(ROOT, lf)
                if os.path.exists(p):
                    try:
                        lj = json.load(open(p))
                        if isinstance(lj, list) and len(lj) >= 2 and all(isinstance(x, dict) for x in lj):
                            sources.append(lj)
                    except Exception:
                        pass
            for lg_list in sources:
                asks, players, stats, games = [], [], [], []
                ok = True
                for lg in lg_list:
                    a = None
                    for k in ('market_ask', 'ask', 'ask_at_build', 'side_ask',
                              'price', 'yes_ask'):
                        if lg.get(k) is not None:
                            try:
                                av = float(lg[k])
                            except Exception:
                                continue
                            if 0 < av <= 1:
                                a = av
                                break
                    if a is None:
                        ok = False
                        break
                    asks.append(a)
                    pn = lg.get('player') or lg.get('who') or lg.get('player_key')
                    if pn:
                        players.append(str(pn).strip().lower())
                    st = lg.get('stat') or lg.get('market')
                    if st:
                        stats.append(str(st))
                    gm = lg.get('game') or lg.get('event')
                    if gm:
                        games.append(str(gm))
                if not ok:
                    continue
                prod = 1.0
                for a in asks:
                    prod *= a
                if prod <= 0 or price <= 0:
                    continue
                known = len(players) == len(lg_list)
                same = bool(known and len(set(players)) == 1)
                game_known = len(games) == len(lg_list)
                single_game = bool(game_known and len(set(games)) == 1)
                recs.append({
                    'tag': o.get('tag'), 'source': o.get('source'),
                    'n_legs': len(lg_list), 'price': float(price),
                    'prod_ask': float(prod), 'H': float(prod / price),
                    'known_players': bool(known), 'same_player': same,
                    'game_known': bool(game_known), 'single_game': single_game,
                    'stats': stats,
                })
                break
    seen = set()
    uniq = []
    for r in recs:
        key = (r['tag'], round(r['price'], 8), round(r['prod_ask'], 12), r['n_legs'])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    recs = uniq

    def stats_of(g):
        if not g:
            return {'n': 0}
        H = np.array([r['H'] for r in g], float)
        return {
            'n': int(len(g)),
            'n_legs_median': float(np.median([r['n_legs'] for r in g])),
            'H_median': float(np.median(H)),
            'H_q25': float(np.percentile(H, 25)),
            'H_q75': float(np.percentile(H, 75)),
            'price_median': float(np.median([r['price'] for r in g])),
            'prod_ask_median': float(np.median([r['prod_ask'] for r in g])),
        }

    same = [r for r in recs if r['same_player']]
    cross = [r for r in recs if r['known_players'] and not r['same_player']]
    unknown = [r for r in recs if not r['known_players']]
    # Leg-count schedule (cross-player + unknown combined; same-player is empty)
    bins = [(2, 3), (4, 6), (7, 9), (10, 19), (20, 10 ** 6)]
    leg_schedule = []
    for lo, hi in bins:
        g = [r for r in recs if lo <= r['n_legs'] <= hi]
        s = stats_of(g)
        s['leg_bin'] = f'{lo}-{hi if hi < 10**6 else "+"}'
        leg_schedule.append(s)
    structure = {
        'same_player': stats_of(same),
        'cross_player': stats_of(cross),
        'unknown_player_classification': stats_of(unknown),
        'single_game_cluster': stats_of([r for r in recs if r['single_game']]),
        'multi_game_cluster': stats_of([r for r in recs if r['game_known'] and not r['single_game']]),
    }
    return {
        'available': True,
        'source': 'data/real_kalshi_combos.jsonl (read-only) + referenced legs files',
        'n_jsonl_lines': int(n_lines),
        'n_usable_combo_records': int(len(recs)),
        'haircut_definition': 'H = product(side leg ask prices) / combo fill price; '
                              'cost = prod_ask / H + fee',
        'same_player_empirical': stats_of(same),
        'cross_player_empirical': stats_of(cross),
        'unknown_player_classification': stats_of(unknown),
        'same_player_fill_count': int(len(same)),
        'leg_count_schedule': leg_schedule,
        'cluster_structure_schedule': structure,
        'note': ('No same-player multi-leg fills are present in the real Kalshi fill '
                 'ledger; empirical same-player haircut cannot be estimated directly '
                 'from fills, so the same-player NO analysis sweeps the fixed stress '
                 'grid {0.60, 0.70, 0.7705, 0.85}. Cross-player / unknown fills by '
                 'total leg count are reported as a reference schedule only.'),
    }


# ---------------------------------------------------------------------------
# 3. Cluster / stack / rollover construction
# ---------------------------------------------------------------------------
def make_test_clusters(cl, test_season, fold, tuple_name, gap_pool):
    m = cl['season'] == test_season
    p_legs = cl['p_legs'][m]
    n, K = p_legs.shape
    rng = np.random.default_rng(
        SEED + 5000 * (0 if fold == 'F1' else 1) + 100 * K +
        (shash(tuple_name) % 997))
    gap = rng.choice(gap_pool, size=(n, K), replace=True)
    ask = np.clip(p_legs + gap, 0.01, 0.99)
    prod_ask = np.prod(ask, axis=1)
    dates = cl['date'][m]
    gids = cl['gid'][m]
    prod_p = cl['prod_p'][m]
    prod_hit = cl['prod_hit'][m]
    out = []
    for i in range(n):
        out.append({
            'gid': str(gids[i]), 'date': str(dates[i]),
            'prod_p': float(prod_p[i]), 'prod_hit': float(prod_hit[i]),
            'prod_ask': float(prod_ask[i]), 'K': int(K),
            'tuple': tuple_name, 'n_legs': int(K),
        })
    return out


def sample_stacks(cluster_rows, C, n_per_date, rng, family):
    by_date = {}
    for i, r in enumerate(cluster_rows):
        by_date.setdefault(r['date'], {}).setdefault(r['gid'], []).append(i)
    rows = []
    for d in sorted(by_date):
        groups = by_date[d]
        gids = sorted(groups.keys())
        if len(gids) < C:
            continue
        seen = set()
        tries = 0
        got = 0
        while got < n_per_date and tries < n_per_date * 8:
            tries += 1
            pick_gids = rng.choice(len(gids), size=C, replace=False)
            picks = sorted(int(rng.choice(groups[gids[g]])) for g in pick_gids)
            key = tuple(picks)
            if key in seen:
                continue
            seen.add(key)
            sel = [cluster_rows[j] for j in picks]
            rows.append({
                'gid_anchor': min(r['gid'] for r in sel),
                'date': d,
                'prod_p': float(np.prod([r['prod_p'] for r in sel])),
                'prod_hit': float(np.prod([r['prod_hit'] for r in sel])),
                'prod_ask': float(np.prod([r['prod_ask'] for r in sel])),
                'n_legs': int(sum(r['K'] for r in sel)),
                'K': int(sum(r['K'] for r in sel)),
                'tuple': family,
                'lprod_test': float(np.prod([r.get('lprod_test', 1.0) for r in sel])),
                'lprod_train': float(np.prod([r.get('lprod_train', 1.0) for r in sel])),
                'roll_a1': np.nan, 'roll_a2': np.nan,
            })
            got += 1
    return rows


def sample_rollovers(cluster_rows, n_per_pair, rng, family):
    by_date = {}
    for i, r in enumerate(cluster_rows):
        by_date.setdefault(r['date'], []).append(i)
    dates = sorted(by_date.keys())
    rows = []
    for di in range(len(dates) - 1):
        d1, d2 = dates[di], dates[di + 1]
        idx1, idx2 = by_date[d1], by_date[d2]
        seen = set()
        tries = 0
        got = 0
        while got < n_per_pair and tries < n_per_pair * 8:
            tries += 1
            i1 = int(rng.choice(idx1))
            i2 = int(rng.choice(idx2))
            if cluster_rows[i1]['gid'] == cluster_rows[i2]['gid']:
                continue
            key = (i1, i2)
            if key in seen:
                continue
            seen.add(key)
            r1, r2 = cluster_rows[i1], cluster_rows[i2]
            rows.append({
                'gid_anchor': min(r1['gid'], r2['gid']),
                'date': d1,
                'prod_p': float(r1['prod_p'] * r2['prod_p']),
                'prod_hit': float(r1['prod_hit'] * r2['prod_hit']),
                'prod_ask': float(r1['prod_ask'] * r2['prod_ask']),
                'n_legs': int(r1['K'] + r2['K']),
                'K': int(r1['K'] + r2['K']),
                'tuple': family,
                'lprod_test': float(r1.get('lprod_test', 1.0) * r2.get('lprod_test', 1.0)),
                'lprod_train': float(r1.get('lprod_train', 1.0) * r2.get('lprod_train', 1.0)),
                'roll_a1': float(r1['prod_ask']),
                'roll_a2': float(r2['prod_ask']),
            })
            got += 1
    return rows


# ---------------------------------------------------------------------------
# 4. Log-wealth compounding: $1 integer stakes + fractional Kelly
# ---------------------------------------------------------------------------
def simulate_logwealth(rows, lprod_train_key='lprod_train', lam=0.25,
                       per_ticket_cap=0.05, date_cap=0.50, bankroll0=1000.0,
                       coef=TAKER, Hp=H_PRIMARY, seed=0):
    """Chronological test-season simulation. Stakes are integer numbers of
    $1-payout contracts; probability forecast is model prob * train-fold
    empirical cluster lift product (strictly train-only)."""
    if not rows:
        return {'n_dates': 0, 'n_bets': 0, 'total_logW': 0.0,
                'final_bankroll': bankroll0, 'ruin': False, 'bets': [],
                'logw_date_ci': None, 'p_logw_le0': 1.0}
    arr = rows_to_arrays(rows)
    q = np.clip(arr['prod_p'] * arr[lprod_train_key], 1e-9, 0.999)
    c = ticket_cost_at(arr, Hp, coef)
    dates = arr['dates']
    hit = arr['hit']
    W = float(bankroll0)
    by_date = {}
    for i in range(len(rows)):
        by_date.setdefault(str(dates[i]), []).append(i)
    log_growth = []
    date_labels = []
    n_bets = 0
    total_spend = 0.0
    total_payout = 0.0
    n_win_bets = 0
    peak = W
    maxdd = 0.0
    ruin = False
    for d in sorted(by_date):
        if W <= 1e-9:
            ruin = True
            break
        idx = np.array(by_date[d], int)
        cc = c[idx]
        qq = q[idx]
        f = np.where((qq > cc) & (cc > 0) & np.isfinite(cc),
                     lam * (qq - cc) / np.maximum(1.0 - cc, 1e-9), 0.0)
        f = np.clip(f, 0.0, per_ticket_cap)
        budget = f * W
        units = np.floor(budget / np.maximum(cc, 1e-12)).astype(np.int64)
        units = np.where(np.isfinite(cc) & (cc > 0), units, 0)
        units = np.maximum(units, 0)
        spend = units * cc
        tot = float(spend.sum())
        if tot > date_cap * W and tot > 0:
            scale = (date_cap * W) / tot
            units = np.floor(units * scale).astype(np.int64)
            spend = units * cc
            tot = float(spend.sum())
        payout = float((units * hit[idx]).sum())
        nb = int(np.sum(units > 0))
        n_bets += nb
        total_spend += tot
        total_payout += payout
        n_win_bets += int(np.sum((units > 0) & (hit[idx] > 0.5)))
        Wnew = W - tot + payout
        lg = math.log(max(Wnew, 1e-12) / W)
        log_growth.append(lg)
        date_labels.append(d)
        if Wnew <= 1e-9:
            W = 0.0
            ruin = True
            break
        W = Wnew
        peak = max(peak, W)
        maxdd = max(maxdd, (peak - W) / max(peak, 1e-12))
    log_growth = np.array(log_growth, float)
    total_logW = float(log_growth.sum()) if len(log_growth) else 0.0
    # date-cluster bootstrap CI on total logW
    ci = None
    p_le0 = 1.0
    if len(log_growth) > 1:
        rng = np.random.default_rng(seed + 777)
        nD = len(log_growth)
        idxb = rng.integers(0, nD, size=(B, nD))
        sums = log_growth[idxb].sum(axis=1)
        ci = [float(np.percentile(sums, 2.5)), float(np.percentile(sums, 97.5))]
        p_le0 = float((1.0 + np.sum(sums <= 0)) / (B + 1.0))
    return {
        'n_dates': int(len(log_growth)),
        'n_bets': int(n_bets),
        'win_bets': int(n_win_bets),
        'total_spend': float(total_spend),
        'total_payout': float(total_payout),
        'realized_roi_on_staked': float((total_payout - total_spend) / max(total_spend, 1e-12)),
        'total_logW': total_logW,
        'final_bankroll': float(W),
        'bankroll_multiple': float(W / bankroll0),
        'max_drawdown': float(maxdd),
        'ruin': bool(ruin),
        'logw_date_ci': ci,
        'p_logw_le0': p_le0,
        'kelly_settings': {'lambda': lam, 'per_ticket_cap': per_ticket_cap,
                           'date_cap': date_cap, 'bankroll0': bankroll0,
                           'stake_unit': '$1-payout integer contracts',
                           'probability_forecast': 'prod_p * train-fold empirical cluster lift product'},
    }


# ---------------------------------------------------------------------------
# 5. F3 Dec-2026 zero-refit real-ask sanity check
# ---------------------------------------------------------------------------
def build_f3_clusters(nba_fwd, family):
    d = nba_fwd[(nba_fwd.date >= '2026-12-01') &
                nba_fwd.market.isin(list(FWD_MAP.keys())) &
                (nba_fwd.side == 'NO')].copy()
    d['stat'] = d.market.map(FWD_MAP)
    d = d[d.stat.notna()].copy()
    d = d.sort_values(['gid', 'player_key', 'stat', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'stat', 'side', 'date'], keep='first')
    pv = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='f_p_model', aggfunc='first')
    av = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='ask', aggfunc='first')
    hv = d.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                       values='hit', aggfunc='first')
    tuples = TUPLE_LIST if family == 'mixed' else [family.split('+')]
    rows = []
    for tup in tuples:
        tl = list(tup)
        if not all(c in pv.columns for c in tl):
            continue
        x = pv[tl].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p_legs = x.to_numpy(float)
        a_legs = av.loc[idx, tl].to_numpy(float)
        h_legs = hv.loc[idx, tl].to_numpy(float)
        band_p = p_legs.mean(axis=1)
        mid = (band_p >= 0.45) & (band_p <= 0.65)
        keep = np.where(mid)[0]
        for i in keep:
            rows.append({
                'gid': str(idx.get_level_values('gid')[i]),
                'pid': str(idx.get_level_values('player_key')[i]),
                'date': str(idx.get_level_values('date')[i]),
                'prod_p': float(np.prod(p_legs[i])),
                'prod_hit': float(np.prod(h_legs[i])),
                'prod_ask': float(np.prod(a_legs[i])),
                'K': int(len(tl)), 'tuple': '+'.join(tup),
                'n_legs': int(len(tl)),
                'lprod_test': 1.0, 'lprod_train': 1.0,
                'roll_a1': np.nan, 'roll_a2': np.nan,
            })
    return rows


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    log(f'{STUDY} start')
    b, clusters, n_excl = load_hist()
    fwd, nba_fwd, gap_pool, gap_stats = load_forward()
    log(f'gap pool n={gap_stats["pool_n"]} median={gap_stats["median"]:.4f}')
    haircut = calibrate_haircut()
    log('haircut calibration: same=%d cross=%d unknown=%d' % (
        haircut.get('same_player_empirical', {}).get('n', 0),
        haircut.get('cross_player_empirical', {}).get('n', 0),
        haircut.get('unknown_player_classification', {}).get('n', 0)))
    for fname in TUPLE_NAMES:
        log(f'mid-band clusters {fname}: total={clusters[fname]["n_total_mid"]} '
            f'by season={pd.Series(clusters[fname]["season"]).value_counts().to_dict()}')

    overlap_assertions = {}
    fold_edges_note = {}
    all_cells = []
    compare_tests = []
    logwealth = {}
    data_meta = {}

    for fold, fdef in FOLDS.items():
        train_seasons = fdef['train']
        test_season = fdef['test']
        tr_gids = set()
        for fname in TUPLE_NAMES:
            cl = clusters[fname]
            m = np.isin(cl['season'], train_seasons)
            tr_gids.update(cl['gid'][m].tolist())
        te_gids = set()
        for fname in TUPLE_NAMES:
            cl = clusters[fname]
            m = cl['season'] == test_season
            te_gids.update(cl['gid'][m].tolist())
        overlap = tr_gids & te_gids
        overlap_assertions[fold] = {
            'n_train_gids': int(len(tr_gids)), 'n_test_gids': int(len(te_gids)),
            'gid_overlap': int(len(overlap)),
        }
        assert len(overlap) == 0, f'{fold}: gid overlap {len(overlap)}'
        # Train-only empirical lift per tuple family
        L_train = {}
        for fname in TUPLE_NAMES:
            cl = clusters[fname]
            m = np.isin(cl['season'], train_seasons)
            L_train[fname] = float(cl['prod_hit'][m].mean() /
                                   max(cl['prod_p'][m].mean(), 1e-12))
        # Test-season single-cluster pools
        test_clusters = {}
        for fname in TUPLE_NAMES:
            test_clusters[fname] = make_test_clusters(
                clusters[fname], test_season, fold, fname, gap_pool)
        # Test-only empirical lift per tuple family (for independence ratio)
        L_test = {}
        for fname in TUPLE_NAMES:
            rr = test_clusters[fname]
            L_test[fname] = float(np.mean([r['prod_hit'] for r in rr]) /
                                  max(np.mean([r['prod_p'] for r in rr]), 1e-12))
        for fname in TUPLE_NAMES:
            for r in test_clusters[fname]:
                r['lprod_test'] = L_test[fname]
                r['lprod_train'] = L_train[fname]
        fold_edges_note[fold] = {'L_train_by_tuple': L_train,
                                 'L_test_by_tuple': L_test}
        log(f'===== {fold}: train {train_seasons} -> test {test_season}; '
            f'train_gids={len(tr_gids)} test_gids={len(te_gids)} overlap=0; '
            f'L_train={ {k: round(v, 4) for k, v in L_train.items()} }; '
            f'L_test={ {k: round(v, 4) for k, v in L_test.items()} } =====')

        for family in FAMILIES:
            if family == 'mixed':
                pool = []
                for fn in TUPLE_NAMES:
                    pool.extend(test_clusters[fn])
                nper_stack = N_STACK_MIXED
            else:
                pool = list(test_clusters[family])
                nper_stack = N_STACK
            data_meta.setdefault(fold, {})[family] = {
                'n_single_clusters_available': int(len(pool)),
                'dates_available': int(pd.Series([r['date'] for r in pool]).nunique()),
            }
            # C=1 rows
            c1_rows = [dict(r, gid_anchor=r['gid'], roll_a1=np.nan,
                            roll_a2=np.nan) for r in pool]
            # C=2, C=3 stacks
            rng2 = np.random.default_rng(SEED + 20000 + 1000 * (0 if fold == 'F1' else 1) +
                                         37 * shash(family))
            c2_rows = sample_stacks(pool, 2, nper_stack, rng2, family)
            rng3 = np.random.default_rng(SEED + 30000 + 1000 * (0 if fold == 'F1' else 1) +
                                         53 * shash(family))
            c3_rows = sample_stacks(pool, 3, nper_stack, rng3, family)
            rngr = np.random.default_rng(SEED + 40000 + 1000 * (0 if fold == 'F1' else 1) +
                                         71 * shash(family))
            roll_rows = sample_rollovers(pool, N_ROLL, rngr, family)
            strat_rows = {
                'C1_single': c1_rows,
                'C2_stack': c2_rows,
                'C3_stack': c3_rows,
                'rollover_2stage': roll_rows,
            }
            data_meta[fold][family].update({
                'n_C2_stack_rows': int(len(c2_rows)),
                'n_C3_stack_rows': int(len(c3_rows)),
                'n_rollover_rows': int(len(roll_rows)),
            })
            log(f'{fold} {family}: C1={len(c1_rows)} C2={len(c2_rows)} '
                f'C3={len(c3_rows)} rollover={len(roll_rows)}')

            for strat in STRATEGIES:
                rows = strat_rows[strat]
                seed = SEED + 50000 + 1000 * (0 if fold == 'F1' else 1) + \
                    101 * shash(family) + 7 * shash(strat)
                res = eval_cell(rows, strat, seed)
                rec = {
                    'fold': fold, 'test_season': test_season,
                    'family': family, 'strategy': strat,
                    'H_primary': H_PRIMARY,
                }
                rec.update(res)
                if not rec.get('insufficient'):
                    rec['is_mid_band_universe'] = True
                all_cells.append(rec)

                # Log-wealth compounding
                lw_seed = seed + 991
                lw = simulate_logwealth(rows, 'lprod_train', seed=lw_seed)
                logwealth[f'{fold}|{family}|{strat}'] = lw

            # Comparisons vs C=1 baseline and C2 vs rollover
            comps = [
                ('C2_stack', 'C1_single', 'C2_vs_C1'),
                ('C3_stack', 'C1_single', 'C3_vs_C1'),
                ('rollover_2stage', 'C1_single', 'rollover_vs_C1'),
                ('C2_stack', 'rollover_2stage', 'C2_vs_rollover'),
            ]
            for stratA, stratB, cname in comps:
                seed_c = SEED + 70000 + 1000 * (0 if fold == 'F1' else 1) + \
                    131 * shash(family) + 11 * shash(cname)
                cmp = eval_compare(strat_rows[stratA], stratA,
                                   strat_rows[stratB], stratB, seed_c)
                cmp.update({
                    'fold': fold, 'test_season': test_season,
                    'family': family, 'comparison': cname,
                    'A_strategy': stratA, 'B_strategy': stratB,
                })
                if cmp.get('sufficient'):
                    compare_tests.append(cmp)

        log(f'{fold} cells so far: {len(all_cells)}; comparisons={len(compare_tests)}')

    # -----------------------------------------------------------------------
    # Multiplicity across FULL family: all evaluated cell ROI tests +
    # all comparison metrics (roi, hcrit, L)
    # -----------------------------------------------------------------------
    eval_cells = [c for c in all_cells if not c.get('insufficient')]
    log(f'F1/F2 evaluated cells: {len(eval_cells)}; comparisons: {len(compare_tests)}')
    family_p = []
    for c in eval_cells:
        family_p.append(('cell_roi', c, c['p_max']))
    for cmp in compare_tests:
        for key in ['roi', 'hcrit', 'L']:
            family_p.append((f'compare_{key}', cmp, cmp.get(f'p_max_{key}', 1.0)))
    p_full = np.array([x[2] for x in family_p], float)
    qbh_full = bh_adjust(p_full)
    qholm_full = holm_adjust(p_full)
    for (typ, ref, _), qb, qh in zip(family_p, qbh_full, qholm_full):
        ref[f'q_bh_full_{typ}'] = float(qb)
        ref[f'q_holm_full_{typ}'] = float(qh)
    if eval_cells:
        p_cells = np.array([c['p_max'] for c in eval_cells], float)
        qbc, qhc = bh_adjust(p_cells), holm_adjust(p_cells)
        for c, a_, b_ in zip(eval_cells, qbc, qhc):
            c['q_bh_cells'] = float(a_)
            c['q_holm_cells'] = float(b_)

    # Gate evaluation: cell key = (family, strategy) across both folds
    key_fn = lambda c: (c['family'], c['strategy'])

    def edge_ok(c):
        return bool(c is not None and not c.get('insufficient') and
                    c['roi'] > 0 and c['roi_date_ci'][0] > 0 and
                    c['roi_gid_ci'][0] > 0 and
                    c.get('q_bh_full_cell_roi', 1.0) <= 0.05)

    cell_by_key = {}
    for c in eval_cells:
        cell_by_key.setdefault(key_fn(c), {})[c['fold']] = c
    gate_rows = []
    for key, fr in sorted(cell_by_key.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        f1ok, f2ok = edge_ok(f1), edge_ok(f2)
        gate_rows.append({
            'family': key[0], 'strategy': key[1],
            'F1_n': f1['n'], 'F1_roi': f1['roi'],
            'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_L': f1['L'],
            'F1_L_ratio': f1['L_ratio_vs_expected'],
            'F1_h_crit': f1['h_crit_taker'],
            'F1_q_bh_full': f1.get('q_bh_full_cell_roi'), 'F1_ok': f1ok,
            'F2_n': f2['n'], 'F2_roi': f2['roi'],
            'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_L': f2['L'],
            'F2_L_ratio': f2['L_ratio_vs_expected'],
            'F2_h_crit': f2['h_crit_taker'],
            'F2_q_bh_full': f2.get('q_bh_full_cell_roi'), 'F2_ok': f2ok,
            'edge_pass_both': bool(f1ok and f2ok),
        })
    edge_gate = bool(any(r['edge_pass_both'] for r in gate_rows))

    # DEPLOYABLE FIX: stack or rollover significantly beats same-family C=1
    # baseline on post-fee ROI@H_primary in BOTH folds (both clustered CIs >0,
    # full-family BH q<=0.05).
    deploy_keys = ['C2_vs_C1', 'C3_vs_C1', 'rollover_vs_C1']
    cmp_by_key = {}
    for cmp in compare_tests:
        cmp_by_key.setdefault((cmp['family'], cmp['comparison']), {})[cmp['fold']] = cmp
    cmp_gate_rows = []
    for (family, cname), fr in sorted(cmp_by_key.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        roi_beats_both = bool(
            cname in deploy_keys and
            f1.get('beats_ci_both_roi') and f2.get('beats_ci_both_roi') and
            f1.get('q_bh_full_compare_roi', 1.0) <= 0.05 and
            f2.get('q_bh_full_compare_roi', 1.0) <= 0.05)
        hcrit_beats_both = bool(
            f1.get('beats_ci_both_hcrit') and f2.get('beats_ci_both_hcrit') and
            f1.get('q_bh_full_compare_hcrit', 1.0) <= 0.05 and
            f2.get('q_bh_full_compare_hcrit', 1.0) <= 0.05)
        cmp_gate_rows.append({
            'family': family, 'comparison': cname,
            'F1_diff_roi': f1.get('diff_roi'),
            'F1_diff_roi_date_ci': f1.get('diff_roi_date_ci'),
            'F1_diff_roi_gid_ci': f1.get('diff_roi_gid_ci'),
            'F1_q_bh_full_roi': f1.get('q_bh_full_compare_roi'),
            'F1_diff_hcrit': f1.get('diff_hcrit'),
            'F1_diff_hcrit_date_ci': f1.get('diff_hcrit_date_ci'),
            'F1_diff_hcrit_gid_ci': f1.get('diff_hcrit_gid_ci'),
            'F1_q_bh_full_hcrit': f1.get('q_bh_full_compare_hcrit'),
            'F2_diff_roi': f2.get('diff_roi'),
            'F2_diff_roi_date_ci': f2.get('diff_roi_date_ci'),
            'F2_diff_roi_gid_ci': f2.get('diff_roi_gid_ci'),
            'F2_q_bh_full_roi': f2.get('q_bh_full_compare_roi'),
            'F2_diff_hcrit': f2.get('diff_hcrit'),
            'F2_diff_hcrit_date_ci': f2.get('diff_hcrit_date_ci'),
            'F2_diff_hcrit_gid_ci': f2.get('diff_hcrit_gid_ci'),
            'F2_q_bh_full_hcrit': f2.get('q_bh_full_compare_hcrit'),
            'beats_baseline_roi_both': roi_beats_both,
            'beats_baseline_hcrit_both': hcrit_beats_both,
        })
    deployable_gate = bool(any(r['beats_baseline_roi_both'] for r in cmp_gate_rows))

    # -----------------------------------------------------------------------
    # F3 Dec-2026 zero-refit real-ask sanity check (mid-band)
    # -----------------------------------------------------------------------
    f3_cells = []
    for family in FAMILIES:
        pool = build_f3_clusters(nba_fwd, family)
        if family == 'mixed':
            nper = N_STACK_MIXED
        else:
            nper = N_STACK
        rows_map = {
            'C1_single': [dict(r, gid_anchor=r['gid']) for r in pool],
            'C2_stack': sample_stacks(pool, 2, nper,
                                      np.random.default_rng(SEED + 90000 + shash(family)),
                                      family) if pool else [],
            'C3_stack': sample_stacks(pool, 3, nper,
                                      np.random.default_rng(SEED + 91000 + shash(family)),
                                      family) if pool else [],
        }
        for strat in ['C1_single', 'C2_stack', 'C3_stack']:
            rows = rows_map[strat]
            seed = SEED + 92000 + 17 * shash(family) + 5 * shash(strat)
            res = eval_cell(rows, strat, seed)
            rec = {'stage': 'F3_realask', 'family': family, 'strategy': strat,
                   'H_primary': H_PRIMARY}
            rec.update(res)
            f3_cells.append(rec)
    f3_eval = [c for c in f3_cells if not c.get('insufficient')]
    if f3_eval:
        p3 = np.array([c['p_max'] for c in f3_eval], float)
        q3, h3 = bh_adjust(p3), holm_adjust(p3)
        for c, a_, b_ in zip(f3_eval, q3, h3):
            c['q_bh_f3'] = float(a_)
            c['q_holm_f3'] = float(b_)
    log(f'F3 evaluated cells: {len(f3_eval)} (insufficient={len(f3_cells)-len(f3_eval)})')

    # Frontier summary over H grid
    frontier = {}
    for H in H_GRID:
        frontier[str(H)] = {}
        for fold in ['F1', 'F2']:
            fc = [c for c in eval_cells if c['fold'] == fold]
            pos = [c for c in fc if c['roi_at_H'][str(H)] > 0]
            bc = max(pos, key=lambda c: c['roi_at_H'][str(H)]) if pos else None
            frontier[str(H)][fold] = {
                'n_cells': len(fc), 'n_positive_roi': len(pos),
                'best_cell': None if bc is None else {
                    'family': bc['family'], 'strategy': bc['strategy'],
                    'roi_at_H': bc['roi_at_H'][str(H)],
                },
            }
        f3pos = [c for c in f3_eval if c['roi_at_H'][str(H)] > 0]
        frontier[str(H)]['F3'] = {
            'n_cells': len(f3_eval), 'n_positive_roi': len(f3pos),
        }

    if edge_gate:
        verdict = 'EDGE'
    elif deployable_gate:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    log(f'VERDICT={verdict} edge_gate={edge_gate} deployable_gate={deployable_gate}')

    payload = {
        'study': STUDY, 'seed': SEED, 'B': B,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'edge_gate': edge_gate,
        'deployable_gate': deployable_gate,
        'hypothesis': ('Stacking C=2/C=3 independent same-player shooting-coupled '
                       'NO clusters from distinct games on the same slate '
                       '(K=2 pts+tpm; K=3 pts+reb+tpm / pts+ast+tpm; mid-band) '
                       'compounds within-cluster lift multiplicatively and beats '
                       'single-game C=1 clusters, C=1 clusters and 2-stage '
                       'sequential C=1 rollovers under Kalshi RFQ haircuts.'),
        'fee_formula': ('taker ceil(0.07*p*(1-p)*100)/100; '
                        'maker stress ceil(0.0175*p*(1-p)*100)/100'),
        'H_primary': H_PRIMARY, 'H_grid': H_GRID,
        'coef_taker': TAKER, 'coef_maker': MAKER,
        'excluded_dates': ['11-28', '11-29'],
        'n_excluded_nov28_29_rows': int(n_excl),
        'stack_design': ('Per slate date, sample non-overlapping stacks of C '
                         'clusters drawn from C distinct gids; C1 uses all '
                         'eligible mid-band clusters; C2/C3 homogeneous stacks '
                         'sample up to N_STACK rows per date; mixed pools all '
                         '3 tuples. Rollover pairs a C1 cluster on date d with '
                         'a C1 cluster on the next slate date; effective cost '
                         'is the product of the two single-cluster fee-inclusive '
                         'costs (two separate haircuts).'),
        'data': {
            'sources': {
                'nba_base': 'research/freebuff_runs/fs_nba_base.parquet',
                'forward_legs': 'research/freebuff_runs/fs_parlay_forward_legs.parquet',
                'combo_calibration': 'data/real_kalshi_combos.jsonl',
            },
            'sqlite_opened': False,
            'folds': {
                'F1': 'train 2023-24 -> test 2024-25',
                'F2': 'train 2023-24..2024-25 -> test 2025-26',
                'F3': 'zero-refit Dec 2026 NBA real-ask forward panel',
            },
            'gid_overlap_assertions': overlap_assertions,
            'gap_pool': gap_stats,
            'fold_lift': fold_edges_note,
            'row_counts_by_fold_family': data_meta,
        },
        'haircut_calibration': haircut,
        'cells_F1_F2': eval_cells,
        'cells_insufficient': [c for c in all_cells if c.get('insufficient')],
        'f3_cells': f3_cells,
        'compare_tests': compare_tests,
        'gate_rows': gate_rows,
        'compare_gate_rows': cmp_gate_rows,
        'logwealth': logwealth,
        'h_crit_frontier': frontier,
        'multiplicity': {
            'full_family_size': int(len(family_p)),
            'full_family_bh_05': int(np.sum(qbh_full <= 0.05)),
            'full_family_holm_05': int(np.sum(qholm_full <= 0.05)),
            'min_bh_full': float(np.min(qbh_full)) if len(qbh_full) else None,
            'min_holm_full': float(np.min(qholm_full)) if len(qholm_full) else None,
            'min_p_full': float(np.min(p_full)) if len(p_full) else None,
            'n_cell_tests': int(len(eval_cells)),
            'n_compare_tests': int(len(compare_tests)),
        },
    }
    out_json = HERE / 'fbq310_cross_game_stacking_same_player_shooting_no_clusters.json'
    out_json.write_text(json.dumps(sanitize(payload), indent=1))
    log(f'Wrote {out_json.name} ({out_json.stat().st_size / 1e6:.2f} MB)')
    write_markdown(payload)
    log('Wrote markdown')
    append_master_findings(payload)
    log('Done')


# ---------------------------------------------------------------------------
# Markdown / summary writers
# ---------------------------------------------------------------------------
def fmt_ci(ci):
    if ci is None:
        return 'n/a'
    return f'[{ci[0] * 100:+.2f}%, {ci[1] * 100:+.2f}%]'


def fmt_ci_raw(ci, scale=1.0):
    if ci is None:
        return 'n/a'
    return f'[{ci[0] * scale:+.3f}, {ci[1] * scale:+.3f}]'


def pct(x):
    if x is None:
        return 'n/a'
    return f'{x * 100:+.2f}%'


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-310: Cross-Game Stacking of Uncorrelated Same-Player Shooting-NO '
      'Clusters (2x3=6-Leg & 3x3=9-Leg) vs Single-Game K=3 Rollovers Under '
      'Kalshi RFQ Haircuts')
    A('')
    A(f"**Verdict: {P['verdict']}** (EDGE={P['edge_gate']}, "
      f"DEPLOYABLE_FIX={P['deployable_gate']})")
    A('')
    A('Research only. No SQLite database was opened; no live models, recorders, '
      'daemons, ports, bets, RFQ endpoints, or credential files were touched; '
      'no raw prediction dumps were retained. All artifacts are inside '
      '`research/freebuff_runs/`.')
    A('')
    A('## 1. Design')
    A('- Eligible clusters: same-player shooting-coupled FBQ-299 mid-band NO '
      'clusters (mean NO leg fair prob `0.45-0.65`): K=2 `pts+tpm`; K=3 '
      '`pts+reb+tpm`, `pts+ast+tpm`. Additional `mixed` family pools all three '
      'tuples.')
    A('- Stacks: per slate date, non-overlapping cross-game stacks of '
      '`C in {1,2,3}` clusters drawn from distinct `gid`s. C=1 uses all '
      'eligible clusters; C=2/C=3 samples up to 40 stacks per date '
      '(30 for mixed). Mixed-K stacks span 4..9 legs; homogeneous K=3 stacks '
      'are 6 or 9 legs.')
    A('- Rollover: 2-stage sequential C=1 rollover pairs a C=1 cluster on date '
      '`d` with a C=1 cluster on the next slate date; effective cost is the '
      'product of the two single-cluster fee-inclusive costs, i.e. two separate '
      'RFQ haircuts instead of one total-leg haircut.')
    A('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> '
      'test 2025-26; F3 zero-refit Dec-2026 NBA real-ask forward panel. Nov '
      '28-29 excluded; zero `gid` overlap asserted.')
    A('- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress '
      '`ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected NBA '
      'real-ask gap pool (n=%d, median %.4f).' % (
          P['data']['gap_pool']['pool_n'],
          P['data']['gap_pool']['median']))
    A('- RFQ haircut `H` applied to total ticket ask product: '
      '`cost = prod_ask / H + fee`. Stress grid `H_total in {0.60, 0.70, '
      '0.7705, 0.85}`; primary `H=0.7705`.')
    A('- `h_crit` = smallest `H` where mean fee-inclusive cost <= mean hit. '
      'Lift `L = mean(prod_hit)/mean(prod_p)`. Cross-cluster independence is '
      'checked by `L_ratio = L_stack / E[prod_c L_c]` weighted by model '
      'probability.')
    A('')
    A('## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, '
      'read-only)')
    hc = P['haircut_calibration']
    A(f"- Usable combo records: {hc.get('n_usable_combo_records')} (from "
      f"{hc.get('n_jsonl_lines')} jsonl lines). Definition: "
      f"{hc.get('haircut_definition')}.")
    A(f"- Same-player fills available: **{hc.get('same_player_fill_count', 0)}**. "
      "Cross-player / unknown leg-count schedule only as reference; same-player "
      "analysis sweeps the fixed stress grid.")
    A('')
    A('| Leg count bin | n | n_legs median | H median | H q25 | H q75 | price median |')
    A('|---|---:|---:|---:|---:|---:|---:|')
    for s in hc.get('leg_count_schedule', []):
        if s.get('n', 0) == 0:
            A(f"| {s.get('leg_bin')} | 0 | n/a | n/a | n/a | n/a | n/a |")
        else:
            A(f"| {s['leg_bin']} | {s['n']} | {s['n_legs_median']:.0f} | "
              f"{s['H_median']:.4f} | {s['H_q25']:.4f} | {s['H_q75']:.4f} | "
              f"{s['price_median']:.4f} |")
    A('')
    A('| Cluster structure | n | H median | H q25 | H q75 |')
    A('|---|---:|---:|---:|---:|')
    for name in ['same_player', 'cross_player', 'unknown_player_classification',
                 'single_game_cluster', 'multi_game_cluster']:
        s = hc.get('cluster_structure_schedule', {}).get(name, {})
        if s.get('n', 0) == 0:
            A(f'| {name} | 0 | n/a | n/a | n/a |')
        else:
            A(f"| {name} | {s['n']} | {s['H_median']:.4f} | {s['H_q25']:.4f} | "
              f"{s['H_q75']:.4f} |")
    A('')
    A('## 3. Pass/Fail gate')
    A('- **EDGE:** cell with post-fee `H=0.7705` ROI > 0 and date- and '
      'gid-clustered 95% CI > 0 in BOTH F1 and F2, full-family BH q <= 0.05.')
    A('- **DEPLOYABLE FIX:** C=2/C=3 stack or 2-stage rollover beats the '
      'same-family C=1 baseline on post-fee ROI@H_primary in BOTH F1 and F2, '
      'both clustered 95% CIs > 0, full-family BH q <= 0.05.')
    A('')
    A('## 4. F1 / F2 tested cells (H=0.7705 taker, injected ask-gap)')
    A('| family | strategy | fold | n | mean legs | ROI [date CI] [gid CI] | '
      'L [date CI] | L_ratio vs prod(Lc) | h_crit | q_bh_full |')
    A('|---|---|---|---:|---:|---|---:|---:|---:|---:|')
    for c in sorted(P['cells_F1_F2'],
                    key=lambda x: (x['family'], x['strategy'], x['fold'])):
        A(f"| {c['family']} | {c['strategy']} | {c['fold']} | {c['n']} | "
          f"{c['mean_n_legs']:.1f} | {pct(c['roi'])} "
          f"{fmt_ci(c.get('roi_date_ci'))} {fmt_ci(c.get('roi_gid_ci'))} | "
          f"{c['L']:.3f} {fmt_ci_raw(c.get('L_date_ci'))} | "
          f"{c['L_ratio_vs_expected']:.3f} | "
          f"{c['h_crit_taker'] if c.get('h_crit_taker') is not None else float('nan'):.3f} | "
          f"{c.get('q_bh_full_cell_roi', 1.0):.3f} |")
    A('')
    A('## 5. Cross-cluster independence check')
    A('`L_ratio ~ 1` means the stack lift equals the product of constituent '
      'single-cluster lifts (independent cross-game residuals).')
    A('')
    A('| family | fold | C | n | L_stack | prod(L_c) expected | L_ratio [date CI] |')
    A('|---|---|---|---:|---:|---:|---|')
    for c in sorted(P['cells_F1_F2'],
                    key=lambda x: (x['family'], x['fold'], x['strategy'])):
        if c['strategy'] in ['C2_stack', 'C3_stack']:
            A(f"| {c['family']} | {c['fold']} | {c['strategy']} | {c['n']} | "
              f"{c['L']:.3f} | {c['expected_L_product']:.3f} | "
              f"{c['L_ratio_vs_expected']:.3f} "
              f"{fmt_ci_raw(c.get('L_ratio_date_ci'))} |")
    A('')
    A('## 6. Strategy comparisons vs baseline (paired cluster bootstrap)')
    A('| family | comparison | fold | nA/nB | diff ROI [date/gid CI] p | '
      'diff h_crit [date/gid CI] p | diff L p |')
    A('|---|---|---|---|---|---|---|')
    for c in sorted(P['compare_tests'],
                    key=lambda x: (x['family'], x['comparison'], x['fold'])):
        dh = c.get('diff_hcrit')
        A(f"| {c['family']} | {c['comparison']} | {c['fold']} | "
          f"{c['n_A']}/{c['n_B']} | {pct(c.get('diff_roi'))} "
          f"{fmt_ci(c.get('diff_roi_date_ci'))}/{fmt_ci(c.get('diff_roi_gid_ci'))} "
          f"p={c.get('p_max_roi', 1.0):.3f} | "
          f"{(dh if dh is not None else float('nan')):+.3f} "
          f"{fmt_ci_raw(c.get('diff_hcrit_date_ci'))}/"
          f"{fmt_ci_raw(c.get('diff_hcrit_gid_ci'))} "
          f"p={c.get('p_max_hcrit', 1.0):.3f} | "
          f"{c.get('p_max_L', 1.0):.3f} |")
    A('')
    A('## 7. ROI at H stress grid across F1 / F2 / F3')
    A('| H | fold | cells | positive ROI | best cell |')
    A('|---|---|---:|---:|---|')
    for H, fd in P['h_crit_frontier'].items():
        for fold in ['F1', 'F2', 'F3']:
            d = fd.get(fold, {})
            bc = d.get('best_cell')
            bcs = (f"{bc['family']} {bc['strategy']} {pct(bc['roi_at_H'])}"
                   if bc else 'n/a')
            A(f"| {H} | {fold} | {d.get('n_cells', 0)} | "
              f"{d.get('n_positive_roi', 0)} | {bcs} |")
    A('')
    A('## 8. Gate rows (EDGE)')
    A('| family | strategy | F1 ROI q | F2 ROI q | edge both |')
    A('|---|---|---|---|---|')
    if P['gate_rows']:
        for r in P['gate_rows']:
            A(f"| {r['family']} | {r['strategy']} | {pct(r['F1_roi'])} "
              f"{r['F1_q_bh_full'] if r['F1_q_bh_full'] is not None else 1.0:.3f} | "
              f"{pct(r['F2_roi'])} "
              f"{r['F2_q_bh_full'] if r['F2_q_bh_full'] is not None else 1.0:.3f} | "
              f"{r['edge_pass_both']} |")
    else:
        A('| n/a | n/a | n/a | n/a | n/a |')
    A('')
    A('## 9. Deployable-fix comparisons (vs C=1 baseline)')
    A('| family | comparison | F1 dROI q | F2 dROI q | beats baseline ROI both |')
    A('|---|---|---|---|---|')
    if P['compare_gate_rows']:
        for r in P['compare_gate_rows']:
            if r['comparison'] in ['C2_vs_C1', 'C3_vs_C1', 'rollover_vs_C1']:
                A(f"| {r['family']} | {r['comparison']} | "
                  f"{pct(r['F1_diff_roi'])} "
                  f"{(r['F1_q_bh_full_roi'] if r['F1_q_bh_full_roi'] is not None else 1.0):.3f} | "
                  f"{pct(r['F2_diff_roi'])} "
                  f"{(r['F2_q_bh_full_roi'] if r['F2_q_bh_full_roi'] is not None else 1.0):.3f} | "
                  f"{r['beats_baseline_roi_both']} |")
    else:
        A('| n/a | n/a | n/a | n/a | n/a |')
    A('')
    A('## 10. Log-wealth compounding ($1-payout integer stakes, fractional '
      'Kelly lambda=0.25, caps 5%/ticket & 50%/date, start $1000)')
    A('Probability forecast uses test-season model prob times train-fold '
      'empirical coverage lift (strictly train-only).')
    A('')
    A('| fold | family | strategy | dates | bets | spend | realized ROI | '
      'total logW | logW 95% date CI | final bankroll | max DD | ruin |')
    A('|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|')
    for k in sorted(P['logwealth'].keys()):
        lw = P['logwealth'][k]
        fold, fam, strat = k.split('|')
        A(f"| {fold} | {fam} | {strat} | {lw.get('n_dates', 0)} | "
          f"{lw.get('n_bets', 0)} | {lw.get('total_spend', 0.0):.2f} | "
          f"{pct(lw.get('realized_roi_on_staked'))} | "
          f"{lw.get('total_logW', 0.0):+.4f} | "
          f"{fmt_ci(lw.get('logw_date_ci'))} | "
          f"{lw.get('final_bankroll', 0.0):.2f} | "
          f"{lw.get('max_drawdown', 0.0):.3f} | {lw.get('ruin', False)} |")
    A('')
    A('## 11. Multiplicity summary')
    M = P['multiplicity']
    A(f"- Full family size: {M['full_family_size']} (cell ROI tests + "
      f"comparison ROI/h_crit/L tests); BH q<=0.05: {M['full_family_bh_05']}; "
      f"Holm <=0.05: {M['full_family_holm_05']}; min BH q={M['min_bh_full']}; "
      f"min Holm p={M['min_holm_full']}; min raw p={M['min_p_full']}.")
    A('')
    A('## 12. F3 Dec-2026 zero-refit real-ask sanity check')
    A(f"Evaluated F3 cells: {len(P['f3_cells']) - sum(1 for c in P['f3_cells'] if c.get('insufficient'))}; "
      f"insufficient/small-n: {sum(1 for c in P['f3_cells'] if c.get('insufficient'))}.")
    A('')
    A('| family | strategy | n | ROI@0.7705 | h_crit | q_bh_f3 |')
    A('|---|---|---:|---|---:|---:|')
    for c in P['f3_cells']:
        if c.get('insufficient'):
            A(f"| {c['family']} | {c['strategy']} | {c.get('n', 0)} | "
              f"insufficient | n/a | n/a |")
        else:
            A(f"| {c['family']} | {c['strategy']} | {c['n']} | "
              f"{pct(c.get('roi'))} | "
              f"{(c.get('h_crit_taker') if c.get('h_crit_taker') is not None else float('nan')):.3f} | "
              f"{c.get('q_bh_f3', 1.0):.3f} |")
    A('')
    A('## 13. Limitations')
    A('- fs_nba_base covers the prop-panel subset of games (~420-440/season); '
      'main lines have fair leg probabilities centered near 0.5, so mid-band '
      'NO clusters are the main historical universe.')
    A('- No same-player multi-leg fills exist in `real_kalshi_combos.jsonl`; '
      'the same-player stacked-combo haircut cannot be estimated directly and '
      'is stress-swept on {0.60, 0.70, 0.7705, 0.85}. Cross-player leg-count '
      'H medians are reference only.')
    A('- C=2/C=3 stacks are sampled (up to 40/date, 30/date mixed) instead of '
      'enumerating all combinations; anchor-gid clustering assigns each stack '
      'to its smallest gid for the gid bootstrap. Date-clustered CIs are the '
      'primary inference.')
    A('- The exact Kalshi fee has a $0.01 rounding floor per contract '
      '(`ceil`), which is large relative to low-probability multi-leg ticket '
      'prices and materially affects 6-9 leg stacks.')
    A('- F3 real-ask panel only has sparse mid-band NBA same-player legs in '
      'Dec 2026, so F3 cannot confirm or refute the F1/F2 mid-band cells.')
    out_md = HERE / 'fbq310_cross_game_stacking_same_player_shooting_no_clusters.md'
    out_md.write_text('\n'.join(L) + '\n')


def append_master_findings(P):
    path = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-310 verified summary'
    M = P['multiplicity']
    # Summarize best cells
    best_f1 = max(
        [c for c in P['cells_F1_F2'] if c['fold'] == 'F1' and c.get('roi') is not None],
        key=lambda c: c['roi'], default=None)
    best_f2 = max(
        [c for c in P['cells_F1_F2'] if c['fold'] == 'F2' and c.get('roi') is not None],
        key=lambda c: c['roi'], default=None)
    lines = [
        '',
        f'{marker} (2026-12-23)',
        f"1. **Verdict: {P['verdict']}** (EDGE={P['edge_gate']}, "
        f"DEPLOYABLE_FIX={P['deployable_gate']}); F1/F2 walk-forward same-player "
        f"shooting-coupled mid-band NO clusters (K=2 pts+tpm; K=3 pts+reb+tpm, "
        f"pts+ast+tpm) stacked cross-game C=1/2/3 plus mixed, vs 2-stage C=1 "
        f"rollovers; zero gid overlap, Nov 28-29 excluded.",
        f"2. **Best cells:** F1 best = {best_f1['family']} {best_f1['strategy']} "
        f"ROI {pct(best_f1['roi'])} (n={best_f1['n']}, h_crit "
        f"{best_f1['h_crit_taker']:.3f}, L_ratio "
        f"{best_f1['L_ratio_vs_expected']:.3f}); F2 best = "
        f"{best_f2['family']} {best_f2['strategy']} ROI {pct(best_f2['roi'])} "
        f"(n={best_f2['n']}, h_crit {best_f2['h_crit_taker']:.3f}, L_ratio "
        f"{best_f2['L_ratio_vs_expected']:.3f})." if best_f1 and best_f2 else
        '2. **Best cells:** n/a.',
        f"3. **Multiplicity & fees:** full family {M['full_family_size']} tests, "
        f"BH q<=0.05={M['full_family_bh_05']}, Holm<=0.05={M['full_family_holm_05']}, "
        f"min BH q={M['min_bh_full']}; B=1000 date+gid clustered bootstrap; exact "
        f"taker fee ceil(0.07*p*(1-p)*100)/100 and maker stress "
        f"ceil(0.0175*p*(1-p)*100)/100; H stress grid {{0.60,0.70,0.7705,0.85}}.",
        f"4. **Independence & RFQ:** mean L_ratio vs prod(L_c) across C=2/C=3 "
        f"cells reported in JSON; real Kalshi combos have "
        f"{P['haircut_calibration'].get('same_player_fill_count', 0)} same-player "
        f"multi-leg fills, cross-player median H~"
        f"{P['haircut_calibration'].get('cross_player_empirical', {}).get('H_median', float('nan')):.3f}; "
        f"F3 Dec-2026 evaluated cells="
        f"{sum(1 for c in P['f3_cells'] if not c.get('insufficient'))}.",
        f"5. **Artifacts:** `fbq310_cross_game_stacking_same_player_shooting_no_clusters.py/.json/.md`; "
        f"read-only parquet inputs, no SQLite opened, no raw prediction dumps retained, "
        f"no bets/APIs/secrets/live processes, no git push.",
    ]
    txt = path.read_text() if path.exists() else ''
    if marker in txt:
        # Remove existing FBQ-310 section from marker to end or next '## ' section
        start = txt.index(marker)
        seg = txt[start:]
        nxt = seg.find('\n## ', 10)
        if nxt > 0:
            new = txt[:start] + '\n'.join(lines[1:]) + '\n' + seg[nxt:]
        else:
            new = txt[:start] + '\n'.join(lines[1:]) + '\n'
        path.write_text(new)
    else:
        with open(path, 'a') as fh:
            fh.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
