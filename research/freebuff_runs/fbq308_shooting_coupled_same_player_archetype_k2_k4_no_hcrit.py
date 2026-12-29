#!/usr/bin/env python3
"""FBQ-308: Shooting-Coupled Same-Player Archetype Stratification
(3PA-Share & Usage Terciles) for K=2..4 PTS+3PM+REB/AST NO Bundles
& Break-Even h_crit Frontier.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl  (read-only calibration only)

No SQLite DB is opened. No live models/daemons/recorders/APIs/bets/secrets touched.
Outputs only inside research/freebuff_runs/:
  fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.py
  fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json
  fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.md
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
STUDY = 'FBQ-308'
SEED = 308
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
H_GRID = [0.65, 0.70, 0.7705, 0.85]
BAD_MMDD = {'11-28', '11-29'}

STATS = ['pts', 'reb', 'ast', 'tpm']
TUPLES = [
    ('pts', 'tpm'),
    ('pts', 'reb', 'tpm'),
    ('pts', 'ast', 'tpm'),
    ('pts', 'reb', 'ast', 'tpm'),
]
BANDS = [('mid', 0.45, 0.65), ('high', 0.65, 0.85)]
TERCILES = ['T1_low', 'T2_mid', 'T3_high']
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}
# Discrete H grid used to bootstrap h_crit fast (step 0.02)
HC_GRID = np.round(np.linspace(0.20, 3.00, 141), 4)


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


def eval_cell(hit, cost, prod_hit, prod_p, dates, gids, seed):
    n = len(hit)
    if n < MIN_N:
        return {'n': int(n), 'insufficient': True}
    out = {
        'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'roi': float((hit.sum() - cost.sum()) / max(cost.sum(), 1e-12)),
        'L': float(prod_hit.mean() / max(prod_p.mean(), 1e-12)),
    }
    cols = {'hit': hit, 'cost': cost, 'phit': prod_hit, 'pprod': prod_p}
    for scheme, clusters, off in [('date', dates, 0), ('gid', gids, 17)]:
        codes, ncl, counts = cluster_counts(clusters, seed + off)
        S = np.column_stack([
            np.bincount(codes, weights=np.asarray(cols[k], float), minlength=ncl)
            for k in ['hit', 'cost', 'phit', 'pprod']
        ])
        T = counts @ S
        roi_b = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        L_b = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                   float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def h_crit_point(prod_ask, hit, coef):
    mh = float(np.mean(hit))
    if mh <= 0:
        return None
    lo, hi = 1e-4, 1e6
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        c = prod_ask / mid
        cost = c + fee(c, coef)
        if float(cost.mean()) <= mh:
            hi = mid
        else:
            lo = mid
    return float(hi)


def roi_at_H(prod_ask, hit, H, coef):
    c = prod_ask / H
    cost = c + fee(c, coef)
    return float((hit.sum() - cost.sum()) / max(cost.sum(), 1e-12))


def cost_at_H(prod_ask, H, coef):
    c = prod_ask / H
    return c + fee(c, coef)


def _hcrit_from_costgrid(T_cost, T_hit, grid=HC_GRID):
    """Smallest grid H where sum(cost) <= sum(hit), per bootstrap replicate."""
    cond = T_cost <= T_hit[:, None]
    has = cond.any(axis=1)
    idx = cond.argmax(axis=1)
    out = grid[idx].astype(float)
    out[~has] = np.nan
    return out


def eval_compare(A, Bgrp, seed, coef=TAKER, Hp=H_PRIMARY):
    """Paired cluster bootstrap of A - Bgrp on h_crit, ROI@Hp, and lift L.
    Uses union clusters; same resample applied to both groups (paired)."""
    nA, nB = len(A['hit']), len(Bgrp['hit'])
    if nA < MIN_N or nB < MIN_N:
        return {'sufficient': False, 'n_A': int(nA), 'n_B': int(nB)}
    out = {'sufficient': True, 'n_A': int(nA), 'n_B': int(nB)}
    # point values
    for tag, D in [('A', A), ('B', Bgrp)]:
        out[f'{tag}_roi'] = roi_at_H(D['prod_ask'], D['hit'], Hp, coef)
        out[f'{tag}_hcrit'] = h_crit_point(D['prod_ask'], D['hit'], coef)
        out[f'{tag}_L'] = float(D['prod_hit'].mean() / max(D['prod_p'].mean(), 1e-12))
    for key in ['roi', 'hcrit', 'L']:
        va, vb = out[f'A_{key}'], out[f'B_{key}']
        out[f'diff_{key}'] = None if (va is None or vb is None) else float(va - vb)

    n = nA + nB
    isA = np.concatenate([np.ones(nA, bool), np.zeros(nB, bool)])
    hit = np.concatenate([A['hit'], Bgrp['hit']]).astype(float)
    pa = np.concatenate([A['prod_ask'], Bgrp['prod_ask']]).astype(float)
    pp = np.concatenate([A['prod_p'], Bgrp['prod_p']]).astype(float)
    ph = np.concatenate([A['prod_hit'], Bgrp['prod_hit']]).astype(float)
    cost_p = cost_at_H(pa, Hp, coef)
    # per-row cost matrix on HC grid (taker)
    cg = pa[:, None] / HC_GRID[None, :]
    cost_grid = cg + fee(cg, coef)

    for scheme, clA, clB, off in [('date', A['date'], Bgrp['date'], 0),
                                  ('gid', A['gid'], Bgrp['gid'], 23)]:
        all_cl = np.concatenate([np.asarray(clA).astype(str),
                                 np.asarray(clB).astype(str)])
        codes, ncl, counts = cluster_counts(all_cl, seed + off)
        m = isA.astype(float)
        mb = (~isA).astype(float)
        S = np.column_stack([
            np.bincount(codes, weights=hit * m, minlength=ncl),
            np.bincount(codes, weights=cost_p * m, minlength=ncl),
            np.bincount(codes, weights=pp * m, minlength=ncl),
            np.bincount(codes, weights=ph * m, minlength=ncl),
            np.bincount(codes, weights=hit * mb, minlength=ncl),
            np.bincount(codes, weights=cost_p * mb, minlength=ncl),
            np.bincount(codes, weights=pp * mb, minlength=ncl),
            np.bincount(codes, weights=ph * mb, minlength=ncl),
        ])
        T = counts @ S
        # cost grid sums per group
        ScgA = np.zeros((ncl, len(HC_GRID)))
        ScgB = np.zeros((ncl, len(HC_GRID)))
        np.add.at(ScgA, codes, cost_grid * m[:, None])
        np.add.at(ScgB, codes, cost_grid * mb[:, None])
        TcgA = counts @ ScgA
        TcgB = counts @ ScgB
        hcA = _hcrit_from_costgrid(TcgA, T[:, 0])
        hcB = _hcrit_from_costgrid(TcgB, T[:, 4])
        d_hc = hcA - hcB
        roiA = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        roiB = (T[:, 4] - T[:, 5]) / np.maximum(T[:, 5], 1e-12)
        d_roi = roiA - roiB
        LA = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        LB = T[:, 6] / np.maximum(T[:, 7], 1e-12)
        d_L = LA - LB
        for key, d in [('roi', d_roi), ('hcrit', d_hc), ('L', d_L)]:
            dd = d[np.isfinite(d)]
            if len(dd) == 0:
                out[f'diff_{key}_{scheme}_ci'] = None
                out[f'p_{scheme}_{key}'] = 1.0
                out[f'p_two_{scheme}_{key}'] = 1.0
                continue
            out[f'diff_{key}_{scheme}_ci'] = [float(np.percentile(dd, 2.5)),
                                              float(np.percentile(dd, 97.5))]
            p_le = (1.0 + np.sum(dd <= 0)) / (len(dd) + 1.0)
            p_ge = (1.0 + np.sum(dd >= 0)) / (len(dd) + 1.0)
            # Direction: lower h_crit is better; higher ROI/L is better.
            p_beat = p_ge if key == 'hcrit' else p_le
            out[f'p_{scheme}_{key}'] = float(p_beat)
            out[f'p_two_{scheme}_{key}'] = float(min(1.0, 2.0 * min(p_le, p_ge)))
        out[f'n_clusters_{scheme}'] = int(ncl)
    # summary per metric
    for key in ['roi', 'hcrit', 'L']:
        ci_d = out.get(f'diff_{key}_date_ci')
        ci_g = out.get(f'diff_{key}_gid_ci')
        pd_ = out.get(f'p_date_{key}', 1.0)
        pg_ = out.get(f'p_gid_{key}', 1.0)
        out[f'p_max_{key}'] = float(max(pd_, pg_))
        dv = out[f'diff_{key}']
        if key == 'hcrit':
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv < 0 and
                ci_d is not None and ci_g is not None and ci_d[1] < 0 and ci_g[1] < 0)
        else:
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv > 0 and
                ci_d is not None and ci_g is not None and ci_d[0] > 0 and ci_g[0] > 0)
    return out


# ---------------------------------------------------------------------------
# 1. Load historical data + causal rolling player archetype
# ---------------------------------------------------------------------------
def load_hist():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over',
            'pts', 'reb', 'ast', 'tpm', 'min_actual', 'player']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['gid'] = b.gid.astype(str)
    b['pid'] = b.pid.astype(str)
    b['date'] = b.date_et.astype(str)
    b['mmdd'] = b.date.str[5:10]
    n_before = len(b)
    b = b[~b.mmdd.isin(BAD_MMDD)].copy()
    n_excl = n_before - len(b)
    b = b[b.stat.isin(STATS)].copy()
    b = b[np.isfinite(b.nv_over) & np.isfinite(b.over) & np.isfinite(b.min_actual)].copy()
    log(f'hist rows after filters: {len(b)} (excluded Nov28-29 rows={n_excl}); '
        f'seasons {b.season.value_counts().to_dict()}')

    # Unique player-game table for causal rolling archetype stats
    pg = (b.drop_duplicates(['gid', 'pid', 'date'])
           .sort_values(['pid', 'date'])
           [['gid', 'pid', 'date', 'season', 'pts', 'tpm', 'min_actual', 'player']]
           .copy())
    # Collapse a player's same-date rows (rare doubleheaders) before rolling
    g = (pg.groupby(['pid', 'date'], as_index=False)
         .agg(pts=('pts', 'sum'), tpm=('tpm', 'sum'),
              min_actual=('min_actual', 'mean')))
    g = g.sort_values(['pid', 'date']).reset_index(drop=True)
    g['c_pts'] = g.groupby('pid')['pts'].cumsum() - g['pts']
    g['c_tpm'] = g.groupby('pid')['tpm'].cumsum() - g['tpm']
    g['nprior'] = g.groupby('pid').cumcount()

    def roll_sd(s):
        vals = s.to_numpy(float)
        out = np.full(len(vals), np.nan)
        for i in range(2, len(vals)):
            out[i] = np.std(vals[:i], ddof=1)
        return pd.Series(out, index=s.index)

    g['roll_min_sd'] = g.groupby('pid')['min_actual'].transform(roll_sd)
    g['share'] = 3.0 * g['c_tpm'] / g['c_pts'].clip(lower=1.0)
    g.loc[g['nprior'] < 5, ['share', 'roll_min_sd']] = np.nan

    # Latest causal share per player (as of end of base history) for F3 mapping
    last_share = (g.dropna(subset=['share'])
                  .sort_values(['pid', 'date'])
                  .groupby('pid')
                  .tail(1)
                  .set_index('pid')['share'].to_dict())
    name_to_share = {}
    for pid, share in last_share.items():
        nm = pg.loc[pg.pid == pid, 'player'].iloc[0]
        if isinstance(nm, str) and nm.strip():
            name_to_share[nm.strip().lower()] = float(share)
    # Also map by player name using last causal share per pid
    g2 = g[['pid', 'date', 'share', 'roll_min_sd', 'nprior']]
    meta = (pg.merge(g2, on=['pid', 'date'], how='left')
            [['gid', 'pid', 'date', 'season', 'min_actual', 'share', 'roll_min_sd']])
    log(f'player-games={len(meta)}, valid share={int(meta.share.notna().sum())}, '
        f'players with final share={len(name_to_share)}')

    pv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='nv_over', aggfunc='first')
    hv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='over', aggfunc='first')
    return b, meta, pv, hv, n_excl, name_to_share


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
        'source': 'fs_parlay_forward_legs NBA Dec2026 ask - f_p_model',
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
                asks, players, stats = [], [], []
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
                if not ok:
                    continue
                prod = 1.0
                for a in asks:
                    prod *= a
                if prod <= 0 or price <= 0:
                    continue
                known = len(players) == len(lg_list)
                same = bool(known and len(set(players)) == 1)
                recs.append({
                    'tag': o.get('tag'), 'source': o.get('source'),
                    'n_legs': len(lg_list), 'price': float(price),
                    'prod_ask': float(prod), 'H': float(prod / price),
                    'known_players': bool(known), 'same_player': same,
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
        'note': ('No same-player multi-leg fills are present in the real Kalshi fill '
                 'ledger; empirical same-player haircut cannot be estimated directly '
                 'from fills, so the same-player NO analysis sweeps the fixed H grid '
                 '{0.65, 0.70, 0.7705, 0.85}. Cross-player fills are reported as a '
                 'reference only.'),
    }


# ---------------------------------------------------------------------------
# 3. Build historical same-player NO tickets + attach causal archetype
# ---------------------------------------------------------------------------
def build_hist_tickets(meta, pv, hv):
    meta_idx = meta.set_index(['gid', 'pid', 'date'])
    out = {}
    for tup in TUPLES:
        tl = list(tup)
        if not all(c in pv.columns and c in hv.columns for c in tl):
            continue
        x = pv[tl].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p_over = x.to_numpy(float)
        h_over = hv.loc[idx, tl].to_numpy(float)
        # NO side only
        p = 1.0 - p_over
        hit = 1.0 - h_over
        prod_p = np.prod(p, axis=1)
        prod_hit = np.prod(hit, axis=1)
        band_p = np.mean(p, axis=1)
        band = np.full(len(p), 'none', dtype=object)
        band[(band_p >= 0.45) & (band_p <= 0.65)] = 'mid'
        band[(band_p > 0.65) & (band_p <= 0.85)] = 'high'
        m = meta_idx.reindex(idx)
        seasons = m['season'].to_numpy()
        shares = m['share'].to_numpy(float)
        mins_sd = m['roll_min_sd'].to_numpy(float)
        gids = idx.get_level_values('gid').astype(str).to_numpy()
        pids = idx.get_level_values('pid').astype(str).to_numpy()
        dates = idx.get_level_values('date').astype(str).to_numpy()
        out[('+'.join(tup), len(tup))] = {
            'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
            'side': 'NO', 'p': p, 'hit': hit,
            'prod_p': prod_p, 'prod_hit': prod_hit,
            'leg_prob_mean': band_p, 'band': band,
            'share': shares, 'roll_min_sd': mins_sd,
            'gid': gids, 'pid': pids, 'date': dates,
            'season': seasons,
        }
    return out


def tercile_edges(meta, train_seasons):
    x = meta.loc[(meta.season.isin(train_seasons)) & meta.share.notna(), 'share'].to_numpy(float)
    e1, e2 = np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])
    return float(e1), float(e2)


def assign_tercile(share, edges):
    e1, e2 = edges
    out = np.full(len(share), None, dtype=object)
    ok = np.isfinite(share)
    out[ok & (share <= e1)] = 'T1_low'
    out[ok & (share > e1) & (share <= e2)] = 'T2_mid'
    out[ok & (share > e2)] = 'T3_high'
    return out


# ---------------------------------------------------------------------------
# 4. Build F3 Dec-2026 real-ask NO tickets
# ---------------------------------------------------------------------------
def build_f3_tickets(nba):
    d = nba[(nba.date >= '2026-12-01') &
            nba.market.isin(['points', 'rebounds', 'assists', 'threes']) &
            (nba.side == 'NO')].copy()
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
    out = {}
    for tup in TUPLES:
        tl = list(tup)
        if not all(c in pv.columns for c in tl):
            continue
        x = pv[tl].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p = x.to_numpy(float)
        a = av.loc[idx, tl].to_numpy(float)
        h = hv.loc[idx, tl].to_numpy(float)
        prod_a = np.prod(a, axis=1)
        prod_p = np.prod(p, axis=1)
        prod_hit = np.prod(h, axis=1)
        band_p = np.mean(p, axis=1)
        band = np.full(len(p), 'none', dtype=object)
        band[(band_p >= 0.45) & (band_p <= 0.65)] = 'mid'
        band[(band_p > 0.65) & (band_p <= 0.85)] = 'high'
        out[('+'.join(tup), len(tup))] = {
            'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
            'side': 'NO', 'p': p, 'hit': h, 'ask': a,
            'prod_ask': prod_a, 'prod_p': prod_p, 'prod_hit': prod_hit,
            'band': band,
            'player_key': idx.get_level_values('player_key').astype(str).to_numpy(),
            'dates': idx.get_level_values('date').astype(str).to_numpy(),
            'gids': idx.get_level_values('gid').astype(str).to_numpy(),
        }
    return out, d


# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    log(f'{STUDY} start')
    b, meta, pv, hv, n_excl, name_to_share = load_hist()
    fwd, nba_fwd, gap_pool, gap_stats = load_forward()
    log(f'gap pool n={gap_stats["pool_n"]} median={gap_stats["median"]:.4f}')
    haircut = calibrate_haircut()
    log('haircut calibration: same=%d cross=%d unknown=%d' % (
        haircut.get('same_player_empirical', {}).get('n', 0),
        haircut.get('cross_player_empirical', {}).get('n', 0),
        haircut.get('unknown_player_classification', {}).get('n', 0)))

    tickets = build_hist_tickets(meta, pv, hv)
    log(f'historical NO tuple keys: {len(tickets)}')
    f3_tickets, f3_legs = build_f3_tickets(nba_fwd)
    log(f'F3 NO tuple keys: {len(f3_tickets)}; F3 NO legs={len(f3_legs)}')

    overlap_assertions = {}
    all_cells = []
    compare_tests = []  # top-vs-bottom tercile comparisons
    fold_edges = {}

    for fold, fdef in FOLDS.items():
        train_seasons = fdef['train']
        test_season = fdef['test']
        tr_gids = set(meta.loc[meta.season.isin(train_seasons), 'gid'].astype(str))
        te_gids = set(meta.loc[meta.season == test_season, 'gid'].astype(str))
        overlap = tr_gids & te_gids
        overlap_assertions[fold] = {
            'n_train_gids': int(len(tr_gids)), 'n_test_gids': int(len(te_gids)),
            'gid_overlap': int(len(overlap)),
        }
        assert len(overlap) == 0, f'{fold}: gid overlap {len(overlap)} between train and test'
        edges = tercile_edges(meta, train_seasons)
        fold_edges[fold] = edges
        log(f'===== {fold}: train {train_seasons} -> test {test_season}; '
            f'train_gids={len(tr_gids)} test_gids={len(te_gids)} overlap=0; '
            f'3PM-share tercile edges=({edges[0]:.4f}, {edges[1]:.4f}) =====')

        for (st, K), tk in tickets.items():
            te_mask = tk['season'] == test_season
            if not te_mask.any():
                continue
            n_te = int(te_mask.sum())
            seed_inj = SEED + 5000 * (0 if fold == 'F1' else 1) + 100 * K + \
                (shash(st) % 997)
            rng = np.random.default_rng(seed_inj)
            p_te = tk['p'][te_mask]
            g = rng.choice(gap_pool, size=(n_te, K), replace=True)
            ask = np.clip(p_te + g, 0.01, 0.99)
            if 'prod_ask_fold' not in tk:
                tk['prod_ask_fold'] = {}
                tk['tercile_fold'] = {}
            tk['prod_ask_fold'][fold] = np.prod(ask, axis=1)
            tk['tercile_fold'][fold] = assign_tercile(tk['share'][te_mask], edges)

            prod_ask_te = tk['prod_ask_fold'][fold]
            terc_te = tk['tercile_fold'][fold]
            prod_p_te = tk['prod_p'][te_mask]
            prod_hit_te = tk['prod_hit'][te_mask]
            hit_te = tk['prod_hit'][te_mask]
            dates_te = tk['date'][te_mask]
            gids_te = tk['gid'][te_mask]
            band_te = tk['band'][te_mask]

            for band_name, lo, hi in BANDS:
                for terc in TERCILES:
                    bm = (band_te == band_name) & (terc_te == terc)
                    n_cell = int(bm.sum())
                    if n_cell == 0:
                        continue
                    hit = hit_te[bm]
                    prod_p = prod_p_te[bm]
                    prod_hit = prod_hit_te[bm]
                    prod_ask = prod_ask_te[bm]
                    dates = dates_te[bm]
                    gids = gids_te[bm]
                    seed = SEED + 1000 * (0 if fold == 'F1' else 1) + 37 * K + \
                        (shash(st) % 97) + {'mid': 3, 'high': 7}[band_name] + \
                        {'T1_low': 1, 'T2_mid': 2, 'T3_high': 3}[terc]
                    if n_cell < MIN_N:
                        all_cells.append({
                            'fold': fold, 'test_season': test_season,
                            'K': K, 'stat_tuple': st, 'side': 'NO',
                            'band': band_name, 'tercile': terc,
                            'n': n_cell,
                            'n_games': int(pd.Series(gids).nunique()),
                            'n_dates': int(pd.Series(dates).nunique()),
                            'insufficient': True,
                        })
                        continue
                    cost_primary = cost_at_H(prod_ask, H_PRIMARY, TAKER)
                    res = eval_cell(hit, cost_primary, prod_hit, prod_p, dates, gids, seed)
                    rec = {
                        'fold': fold, 'test_season': test_season,
                        'K': K, 'stat_tuple': st, 'side': 'NO',
                        'band': band_name, 'tercile': terc,
                        'H_primary': H_PRIMARY,
                        'roi_at_H': {
                            str(H): roi_at_H(prod_ask, hit, H, TAKER) for H in H_GRID
                        },
                        'roi_at_H_maker': {
                            str(H): roi_at_H(prod_ask, hit, H, MAKER) for H in H_GRID
                        },
                        'h_crit_taker': h_crit_point(prod_ask, hit, TAKER),
                        'h_crit_maker': h_crit_point(prod_ask, hit, MAKER),
                        'share_mean': float(tk['share'][te_mask][bm].mean()),
                        'insufficient': False,
                    }
                    rec.update(res)
                    all_cells.append(rec)

                # Top (T3) vs bottom (T1) tercile paired comparison
                m_top = (band_te == band_name) & (terc_te == 'T3_high')
                m_bot = (band_te == band_name) & (terc_te == 'T1_low')
                A = {
                    'hit': hit_te[m_top], 'prod_ask': prod_ask_te[m_top],
                    'prod_p': prod_p_te[m_top], 'prod_hit': prod_hit_te[m_top],
                    'date': dates_te[m_top], 'gid': gids_te[m_top],
                }
                Bg = {
                    'hit': hit_te[m_bot], 'prod_ask': prod_ask_te[m_bot],
                    'prod_p': prod_p_te[m_bot], 'prod_hit': prod_hit_te[m_bot],
                    'date': dates_te[m_bot], 'gid': gids_te[m_bot],
                }
                seed_c = SEED + 30000 + 1000 * (0 if fold == 'F1' else 1) + 41 * K + \
                    (shash(st) % 97) + {'mid': 5, 'high': 11}[band_name]
                cmp = eval_compare(A, Bg, seed_c)
                cmp.update({
                    'fold': fold, 'test_season': test_season,
                    'K': K, 'stat_tuple': st, 'side': 'NO', 'band': band_name,
                    'comparison': 'T3_high vs T1_low (same-player 3PM-share terciles)',
                })
                if cmp.get('sufficient'):
                    compare_tests.append(cmp)

        log(f'{fold} cells so far: {len(all_cells)}; comparisons={len(compare_tests)}')

    # -----------------------------------------------------------------------
    # Multiplicity corrections across the FULL family:
    #   all evaluated F1/F2 cell ROI tests + all top-vs-bottom comparisons
    # -----------------------------------------------------------------------
    eval_cells = [c for c in all_cells if not c.get('insufficient')]
    log(f'F1/F2 evaluated cells: {len(eval_cells)}; top-vs-bottom comparisons: '
        f'{len(compare_tests)}')

    # Build full family rows: (type, ref, p_value)
    family = []
    for c in eval_cells:
        family.append(('cell_roi', c, c['p_max']))
    for cmp in compare_tests:
        # one-sided "top beats bottom" p for ROI, hcrit, L
        for key in ['roi', 'hcrit', 'L']:
            family.append((f'compare_{key}', cmp, cmp.get(f'p_max_{key}', 1.0)))
    p_full = np.array([x[2] for x in family], float)
    qbh_full = bh_adjust(p_full)
    qholm_full = holm_adjust(p_full)
    for (typ, ref, _), qb, qh in zip(family, qbh_full, qholm_full):
        ref[f'q_bh_full_{typ}'] = float(qb)
        ref[f'q_holm_full_{typ}'] = float(qh)
    # Also cell-only family BH (for transparency) and compare-only family
    if eval_cells:
        p_cells = np.array([c['p_max'] for c in eval_cells], float)
        qbc, qhc = bh_adjust(p_cells), holm_adjust(p_cells)
        for c, a, b_ in zip(eval_cells, qbc, qhc):
            c['q_bh_cells'] = float(a)
            c['q_holm_cells'] = float(b_)
    for key in ['roi', 'hcrit', 'L']:
        sub = [c for c in compare_tests]
        if sub:
            ps = np.array([c.get(f'p_max_{key}', 1.0) for c in sub], float)
            qb, qh = bh_adjust(ps), holm_adjust(ps)
            for c, a, b_ in zip(sub, qb, qh):
                c[f'q_bh_compare_{key}'] = float(a)
                c[f'q_holm_compare_{key}'] = float(b_)

    # Gate evaluation: cell key across both F1 and F2
    key_fn = lambda c: (c['K'], c['stat_tuple'], c['band'], c['tercile'])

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
            'K': key[0], 'stat_tuple': key[1], 'side': 'NO',
            'band': key[2], 'tercile': key[3],
            'F1_roi': f1['roi'], 'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_L': f1['L'],
            'F1_h_crit_taker': f1['h_crit_taker'],
            'F1_q_bh_full': f1.get('q_bh_full_cell_roi'),
            'F1_ok': f1ok,
            'F2_roi': f2['roi'], 'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_L': f2['L'],
            'F2_h_crit_taker': f2['h_crit_taker'],
            'F2_q_bh_full': f2.get('q_bh_full_cell_roi'),
            'F2_ok': f2ok,
            'edge_pass_both': bool(f1ok and f2ok),
        })
    edge_gate = bool(any(r['edge_pass_both'] for r in gate_rows))

    # Top-vs-bottom improvement gate across both folds:
    # top strictly beats bottom on ROI (and h_crit) in both F1 & F2,
    # date- and gid-clustered 95% CI > 0, full-family BH q <= 0.05.
    cmp_by_key = {}
    for cmp in compare_tests:
        k = (cmp['K'], cmp['stat_tuple'], cmp['band'])
        cmp_by_key.setdefault(k, {})[cmp['fold']] = cmp
    cmp_gate_rows = []
    for k, fr in sorted(cmp_by_key.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        roi_beats_both = bool(
            f1.get('beats_ci_both_roi') and f2.get('beats_ci_both_roi') and
            f1.get('q_bh_full_compare_roi', 1.0) <= 0.05 and
            f2.get('q_bh_full_compare_roi', 1.0) <= 0.05)
        hcrit_beats_both = bool(
            f1.get('beats_ci_both_hcrit') and f2.get('beats_ci_both_hcrit') and
            f1.get('q_bh_full_compare_hcrit', 1.0) <= 0.05 and
            f2.get('q_bh_full_compare_hcrit', 1.0) <= 0.05)
        cmp_gate_rows.append({
            'K': k[0], 'stat_tuple': k[1], 'band': k[2],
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
            'top_beats_bottom_roi_both': roi_beats_both,
            'top_beats_bottom_hcrit_both': hcrit_beats_both,
        })
    deployable_gate = bool(any(r['top_beats_bottom_roi_both'] for r in cmp_gate_rows))

    # -----------------------------------------------------------------------
    # F3 Dec-2026 zero-refit real-ask sanity check
    # Assign tercile using F2 train edges + each player's final causal base share
    # -----------------------------------------------------------------------
    edges_f3 = fold_edges['F2']
    f3_cells = []
    f3_source = 'F2-train tercile edges + last causal player share from fs_nba_base'
    for (st, K), tk in f3_tickets.items():
        pks = tk['player_key']
        shares = np.array([name_to_share.get(str(pk).strip().lower(), np.nan)
                           for pk in pks], float)
        terc = assign_tercile(shares, edges_f3)
        for band_name, lo, hi in BANDS:
            for tname in TERCILES:
                bm = (tk['band'] == band_name) & (terc == tname)
                n_cell = int(bm.sum())
                if n_cell == 0:
                    continue
                hit = tk['prod_hit'][bm]
                prod_p = tk['prod_p'][bm]
                prod_ask = tk['prod_ask'][bm]
                dates = tk['dates'][bm]
                gids = tk['gids'][bm]
                seed = SEED + 90000 + 1000 * K + (shash(st) % 97) + \
                    {'mid': 3, 'high': 7}[band_name] + \
                    {'T1_low': 1, 'T2_mid': 2, 'T3_high': 3}[tname]
                if n_cell < MIN_N:
                    f3_cells.append({
                        'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                        'side': 'NO', 'band': band_name, 'tercile': tname,
                        'n': n_cell,
                        'n_games': int(pd.Series(gids).nunique()),
                        'insufficient': True,
                    })
                    continue
                cost = cost_at_H(prod_ask, H_PRIMARY, TAKER)
                res = eval_cell(hit, cost, hit, prod_p, dates, gids, seed)
                rec = {
                    'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                    'side': 'NO', 'band': band_name, 'tercile': tname,
                    'H_primary': H_PRIMARY,
                    'roi_at_H': {str(H): roi_at_H(prod_ask, hit, H, TAKER)
                                 for H in H_GRID},
                    'roi_at_H_maker': {str(H): roi_at_H(prod_ask, hit, H, MAKER)
                                       for H in H_GRID},
                    'h_crit_taker': h_crit_point(prod_ask, hit, TAKER),
                    'h_crit_maker': h_crit_point(prod_ask, hit, MAKER),
                    'share_mean': float(shares[bm][np.isfinite(shares[bm])].mean())
                    if np.isfinite(shares[bm]).any() else None,
                    'insufficient': False,
                }
                rec.update(res)
                f3_cells.append(rec)
    f3_eval = [c for c in f3_cells if not c.get('insufficient')]
    if f3_eval:
        p3 = np.array([c['p_max'] for c in f3_eval], float)
        q3, h3 = bh_adjust(p3), holm_adjust(p3)
        for c, a, b_ in zip(f3_eval, q3, h3):
            c['q_bh_f3'] = float(a)
            c['q_holm_f3'] = float(b_)
    log(f'F3 evaluated cells: {len(f3_eval)}')

    # Frontier summary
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
                    'K': bc['K'], 'stat_tuple': bc['stat_tuple'],
                    'tercile': bc['tercile'], 'band': bc['band'],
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
        'hypothesis': ('Stratifying same-player K=2..4 PTS+3PM(+REB/AST) NO bundles '
                       'by train-only rolling 3PM-share terciles isolates a high-3PA '
                       'shooting-coupled core with lower break-even h_crit and higher '
                       'post-fee ROI that survives harsher Kalshi RFQ haircuts.'),
        'fee_formula': ('taker ceil(0.07*p*(1-p)*100)/100; '
                        'maker stress ceil(0.0175*p*(1-p)*100)/100'),
        'H_primary': H_PRIMARY, 'H_grid': H_GRID,
        'coef_taker': TAKER, 'coef_maker': MAKER,
        'excluded_dates': ['11-28', '11-29'],
        'n_excluded_nov28_29_rows': int(n_excl),
        'archetype_definition': ('causal player rolling 3PM-share of points = '
                                 '3 * sum_prior_tpm / max(sum_prior_pts, 1), '
                                 'strictly prior dates t < d, min 5 prior games; '
                                 'tercile edges fit on train seasons only'),
        'tercile_edges': fold_edges,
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
            'n_tickets_keys': int(len(tickets)),
            'n_f3_tuple_keys': int(len(f3_tickets)),
            'f3_tercile_source': f3_source,
        },
        'haircut_calibration': haircut,
        'cells_F1_F2': eval_cells,
        'cells_insufficient': [c for c in all_cells if c.get('insufficient')],
        'f3_cells': f3_cells,
        'compare_tests': compare_tests,
        'gate_rows': gate_rows,
        'compare_gate_rows': cmp_gate_rows,
        'h_crit_frontier': frontier,
        'multiplicity': {
            'full_family_size': int(len(family)),
            'full_family_bh_05': int(np.sum(qbh_full <= 0.05)),
            'full_family_holm_05': int(np.sum(qholm_full <= 0.05)),
            'min_bh_full': float(np.min(qbh_full)) if len(qbh_full) else None,
            'min_holm_full': float(np.min(qholm_full)) if len(qholm_full) else None,
            'min_p_full': float(np.min(p_full)) if len(p_full) else None,
            'n_cell_tests': int(len(eval_cells)),
            'n_compare_tests': int(len(compare_tests)),
        },
    }
    out_json = HERE / 'fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json'
    out_json.write_text(json.dumps(sanitize(payload), indent=1))
    log(f'Wrote {out_json.name} ({out_json.stat().st_size / 1e6:.2f} MB)')

    write_markdown(payload)
    log('Wrote markdown')
    append_master_findings(payload)
    log('Done')


def fmt_ci(ci):
    if ci is None:
        return 'n/a'
    return f'[{ci[0] * 100:+.2f}%, {ci[1] * 100:+.2f}%]'


def pct(x):
    if x is None:
        return 'n/a'
    return f'{x * 100:+.2f}%'


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-308: Shooting-Coupled Same-Player Archetype Stratification '
      '(3PA-Share & Usage Terciles) for K=2..4 PTS+3PM+REB/AST NO Bundles '
      '& Break-Even h_crit Frontier')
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
    A('- Same-player aligned NO bundles: K=2 `pts+tpm`; K=3 `pts+reb+tpm`, '
      '`pts+ast+tpm`; K=4 `pts+reb+ast+tpm`. Band = mean NO leg fair probability: '
      'mid `0.45-0.65`, high `0.65-0.85`.')
    A('- Archetype: causal player rolling 3PM-share of points '
      '`3 * sum_prior_tpm / max(sum_prior_pts, 1)` strictly from prior dates '
      '`t < d` (min 5 prior games). Tercile edges (`q33`, `q67`) fit on train '
      'seasons only: F1 train 2023-24 edges '
      f"{P['tercile_edges']['F1'][0]:.4f}/{P['tercile_edges']['F1'][1]:.4f}; "
      f"F2 train 2023-24..2024-25 edges "
      f"{P['tercile_edges']['F2'][0]:.4f}/{P['tercile_edges']['F2'][1]:.4f}.")
    A('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> '
      'test 2025-26; F3 zero-refit Dec-2026 NBA real-ask forward panel. '
      'Nov 28-29 excluded; zero gid overlap asserted.')
    A('- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress '
      '`ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected NBA real-ask '
      f"gap pool (n={P['data']['gap_pool']['pool_n']}, "
      f"median {P['data']['gap_pool']['median']:.4f}).")
    A('- `h_crit` = smallest RFQ haircut H where mean fee-inclusive cost '
      '`prod_ask/H + fee` <= mean hit. ROI reported at H in '
      '{0.65, 0.70, 0.7705, 0.85}. Lift `L = mean(prod_hit)/mean(prod_p)`.')
    A('- Multiplicity: BH and Holm across the FULL family of '
      f"{P['multiplicity']['full_family_size']} tests "
      f"({P['multiplicity']['n_cell_tests']} F1/F2 cell ROI tests + "
      f"3 metrics x {P['multiplicity']['n_compare_tests']} top-vs-bottom "
      'comparisons), `p_max = max(p_date, p_gid)` from B=1000 date- and '
      'gid-clustered bootstraps.')
    A('')
    A('## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)')
    HC = P['haircut_calibration']
    if HC.get('available'):
        A(f"- Usable combo records: {HC['n_usable_combo_records']} "
          f"(from {HC['n_jsonl_lines']} jsonl lines). "
          f"Definition: {HC['haircut_definition']}.")
        for nm, key in [('same-player', 'same_player_empirical'),
                        ('cross-player', 'cross_player_empirical'),
                        ('unknown-classification', 'unknown_player_classification')]:
            d = HC.get(key, {})
            if d.get('n', 0) > 0:
                A(f"- {nm}: n={d['n']}, n_legs median={d['n_legs_median']:.0f}, "
                  f"H median={d['H_median']:.4f} "
                  f"(q25={d['H_q25']:.4f}, q75={d['H_q75']:.4f}), "
                  f"price median={d['price_median']:.4f}.")
        A(f"- Same-player fills available: **{HC['same_player_fill_count']}**. {HC['note']}")
    else:
        A(f"- Calibration unavailable: {HC.get('note')}")
    A('')
    A('## 3. Pass/Fail gate')
    A('- **EDGE:** cell with post-fee H=0.7705 ROI > 0 and date- and gid-clustered '
      '95% CI > 0 in BOTH F1 and F2, full-family BH q <= 0.05.')
    A('- **DEPLOYABLE FIX:** top-tercile strictly beats bottom-tercile on '
      'post-fee ROI in BOTH F1 and F2, both-cluster 95% CI > 0, full-family '
      'BH q <= 0.05.')
    A('')
    A('## 4. F1 / F2 tested cells (H=0.7705 taker, injected ask-gap)')
    A('Cell = tuple x band x tercile. Insufficient n<30 cells are listed in JSON.')
    A('')
    A('| K | tuple | band | tercile | F1 n | F1 ROI [date CI] [gid CI] | '
      'F1 h_crit | F1 q_bh | F2 n | F2 ROI [date CI] [gid CI] | F2 h_crit | F2 q_bh |')
    A('|---|---|---|---|---:|---|---:|---:|---:|---|---:|---:|')
    keyed = {}
    for c in P['cells_F1_F2']:
        k = (c['K'], c['stat_tuple'], c['band'], c['tercile'])
        keyed.setdefault(k, {})[c['fold']] = c

    def cell_str(c):
        if c is None:
            return 'n/a'
        hc = c['h_crit_taker']
        hcs = f'{hc:.3f}' if hc is not None else 'n/a'
        return (f"{c['n']} | {pct(c['roi'])} {fmt_ci(c['roi_date_ci'])} "
                f"{fmt_ci(c['roi_gid_ci'])} | {hcs} | "
                f"{c.get('q_bh_full_cell_roi', 1.0):.3f}")

    for k in sorted(keyed.keys()):
        fr = keyed[k]
        A(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | "
          f"{cell_str(fr.get('F1'))} | {cell_str(fr.get('F2'))} |")
    A('')
    A('## 5. Top-vs-bottom tercile comparisons (T3_high minus T1_low)')
    A('Paired date- and gid-clustered bootstrap; one-sided "top beats bottom" p '
      'in full family. Lower h_crit is better, so a negative diff_hcrit means '
      'top tercile survives a harsher RFQ haircut.')
    A('')
    A('| K | tuple | band | fold | n_top/n_bot | diff ROI [date/gid CI] p | '
      'diff h_crit [date/gid CI] p | diff L p |')
    A('|---|---|---|---|---|---|---|---|')
    for c in sorted(P['compare_tests'],
                    key=lambda x: (x['K'], x['stat_tuple'], x['band'], x['fold'])):
        A(f"| {c['K']} | {c['stat_tuple']} | {c['band']} | {c['fold']} | "
          f"{c['n_A']}/{c['n_B']} | "
          f"{pct(c.get('diff_roi'))} {fmt_ci(c.get('diff_roi_date_ci'))}/"
          f"{fmt_ci(c.get('diff_roi_gid_ci'))} p={c.get('p_max_roi', 1.0):.3f} | "
          f"{(c.get('diff_hcrit') if c.get('diff_hcrit') is not None else float('nan')):+.3f} "
          f"{fmt_ci(c.get('diff_hcrit_date_ci'))}/"
          f"{fmt_ci(c.get('diff_hcrit_gid_ci'))} p={c.get('p_max_hcrit', 1.0):.3f} | "
          f"{c.get('p_max_L', 1.0):.3f} |")
    A('')
    A('## 6. ROI at H grid across F1 / F2 / F3')
    A('| H | fold | cells | positive ROI | best cell |')
    A('|---|---|---:|---:|---|')
    for H, fd in P['h_crit_frontier'].items():
        for fold in ['F1', 'F2', 'F3']:
            d = fd.get(fold, {})
            bc = d.get('best_cell')
            bcs = (f"K={bc['K']} {bc['stat_tuple']} {bc['tercile']} {bc['band']} "
                   f"{pct(bc['roi_at_H'])}") if bc else 'n/a'
            A(f"| {H} | {fold} | {d.get('n_cells', 0)} | "
              f"{d.get('n_positive_roi', 0)} | {bcs} |")
    A('')
    A('## 7. Gate rows')
    A('| K | tuple | band | tercile | F1 ROI q | F2 ROI q | edge both |')
    A('|---|---|---|---|---|---|---|')
    if P['gate_rows']:
        for r in P['gate_rows']:
            A(f"| {r['K']} | {r['stat_tuple']} | {r['band']} | {r['tercile']} | "
              f"{pct(r['F1_roi'])} {r['F1_q_bh_full'] if r['F1_q_bh_full'] is not None else 1.0:.3f} | "
              f"{pct(r['F2_roi'])} {r['F2_q_bh_full'] if r['F2_q_bh_full'] is not None else 1.0:.3f} | "
              f"{r['edge_pass_both']} |")
    else:
        A('| n/a | n/a | n/a | n/a | n/a | n/a | n/a |')
    A('')
    A('## 8. Multiplicity summary')
    M = P['multiplicity']
    A(f"- Full family size: {M['full_family_size']}; BH q<=0.05: "
      f"{M['full_family_bh_05']}; Holm <=0.05: {M['full_family_holm_05']}; "
      f"min BH q={M['min_bh_full']}; min Holm p={M['min_holm_full']}; "
      f"min raw p={M['min_p_full']}.")
    A('')
    A('## 9. F3 Dec 2026 zero-refit real-ask sanity check')
    A(f"Terciles assigned via {P['data']['f3_tercile_source']}.")
    A('')
    A('| K | tuple | band | tercile | n | ROI@0.7705 | h_crit | q_bh_f3 |')
    A('|---|---|---|---|---:|---|---:|---:|')
    if not P['f3_cells']:
        A('| n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a |')
    for c in P['f3_cells']:
        if c.get('insufficient'):
            A(f"| {c['K']} | {c['stat_tuple']} | {c['band']} | {c['tercile']} | "
              f"{c['n']} | insufficient | n/a | n/a |")
        else:
            hc = c['h_crit_taker']
            hcs = f'{hc:.3f}' if hc is not None else 'n/a'
            A(f"| {c['K']} | {c['stat_tuple']} | {c['band']} | {c['tercile']} | "
              f"{c['n']} | {pct(c['roi'])} | {hcs} | {c.get('q_bh_f3', 1.0):.3f} |")
    A('')
    md = HERE / 'fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.md'
    md.write_text('\n'.join(L) + '\n')


def append_master_findings(P):
    M = P['multiplicity']
    mk = HERE / 'MASTER_FINDINGS.md'
    # Summarize best cells
    cells = [c for c in P['cells_F1_F2']]
    def best_by_fold(fold):
        xs = [c for c in cells if c['fold'] == fold]
        return max(xs, key=lambda c: c['roi']) if xs else None
    b1, b2 = best_by_fold('F1'), best_by_fold('F2')
    f3n = len([c for c in P['f3_cells'] if not c.get('insufficient')])
    lines = [
        '',
        f"## FBQ-308 verified summary ({time.strftime('%Y-%m-%d')})",
        f"1. **Verdict: {P['verdict']}** (EDGE={P['edge_gate']}, "
        f"DEPLOYABLE_FIX={P['deployable_gate']}); same-player NO bundles "
        "K=2 `pts+tpm`, K=3 `pts+reb+tpm`/`pts+ast+tpm`, K=4 `pts+reb+ast+tpm`, "
        "bands mid 0.45-0.65 & high 0.65-0.85, train-only causal 3PM-share "
        f"terciles (F1 edges {P['tercile_edges']['F1'][0]:.3f}/"
        f"{P['tercile_edges']['F1'][1]:.3f}, F2 edges "
        f"{P['tercile_edges']['F2'][0]:.3f}/{P['tercile_edges']['F2'][1]:.3f}); "
        "F1/F2 zero gid overlap, Nov 28-29 excluded.",
        f"2. **Best cells:** F1 best = "
        + (f"K={b1['K']} {b1['stat_tuple']} {b1['band']} {b1['tercile']} "
           f"ROI {b1['roi'] * 100:+.2f}% (n={b1['n']}, h_crit "
           f"{b1['h_crit_taker']:.3f}, q={b1.get('q_bh_full_cell_roi', 1.0):.3f})"
           if b1 else 'n/a')
        + "; F2 best = "
        + (f"K={b2['K']} {b2['stat_tuple']} {b2['band']} {b2['tercile']} "
           f"ROI {b2['roi'] * 100:+.2f}% (n={b2['n']}, h_crit "
           f"{b2['h_crit_taker']:.3f}, q={b2.get('q_bh_full_cell_roi', 1.0):.3f})"
           if b2 else 'n/a') + ".",
        f"3. **Multiplicity:** full family {M['full_family_size']} tests "
        f"({M['n_cell_tests']} F1/F2 cell ROI + 3 x {M['n_compare_tests']} "
        f"top-vs-bottom tercile comparisons); BH q<=0.05={M['full_family_bh_05']}, "
        f"Holm<=0.05={M['full_family_holm_05']}, min BH q={M['min_bh_full']}, "
        f"min Holm p={M['min_holm_full']}; B=1000 date+gid clustered bootstrap, "
        "exact taker fee ceil(0.07*p*(1-p)*100)/100 and maker stress "
        "ceil(0.0175*p*(1-p)*100)/100.",
        f"4. **Top-vs-bottom tercile & F3:** "
        f"ROI top>T1 in both folds & BH q<=0.05 comparisons = "
        f"{sum(1 for r in P['compare_gate_rows'] if r['top_beats_bottom_roi_both'])}; "
        f"h_crit top>T1 both folds & q<=0.05 = "
        f"{sum(1 for r in P['compare_gate_rows'] if r['top_beats_bottom_hcrit_both'])}; "
        f"F3 Dec-2026 real-ask evaluated cells={f3n} "
        f"(insufficient/small-n remain reported).",
        "5. **Artifacts:** "
        "`fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.py/.json/.md`; "
        "read-only parquet inputs, no SQLite opened, no raw prediction dumps "
        "retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(mk, 'a') as fh:
        fh.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
