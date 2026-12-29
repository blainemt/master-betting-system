#!/usr/bin/env python3
"""SLQ-027: Regime-Conditioned Stress Test of FBQ-308/310 Shooting-Coupled
Same-Player NO Clusters: Blowout Spread, Implied Team Total, Pace & B2B
Fatigue vs Unconditioned Baseline.

Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/odds_hist.db  (STRICTLY read-only URI file:...?mode=ro; player_points
                      prop lines only, used to build a team-total proxy)
  parent study JSONs (read-only): fbq308..., fbq299...

Outputs only inside research/freebuff_runs/:
  slq027_shooting_coupled_no_clusters_game_environment_regime_filter.py
  slq027_shooting_coupled_no_clusters_game_environment_regime_filter.json
  slq027_shooting_coupled_no_clusters_game_environment_regime_filter.md
No raw row-level prediction dumps are written. No SQLite write. No live
models/recorders/daemons/ports/bets/APIs/credentials touched.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
ROOT = Path('/workspace/master-betting')
STUDY = 'SLQ-027'
SEED = 27
B = 1000
MIN_N = 30
MIN_DAYS = 14
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
H_GRID = [0.50, 0.60, 0.618, 0.70, 0.7705]
BAD_MMDD = {'11-28', '11-29'}
STAKE_FRAC = 0.01  # per-ticket bankroll fraction for dLogW/day

STATS = ['pts', 'reb', 'ast', 'tpm']
TUPLES = [
    ('pts', 'tpm'),
    ('pts', 'reb', 'tpm'),
    ('pts', 'ast', 'tpm'),
    ('pts', 'reb', 'ast', 'tpm'),
]
TERCILES = ['T1_low', 'T2_mid', 'T3_high']
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}
HC_GRID = np.round(np.linspace(0.20, 3.00, 141), 4)

# Pre-registered regime definitions (all applied inside FBQ-308 mid-band cells)
REGIMES = [
    ('r1_blowout', 'R1_spread', '|team_spread_proxy| >= 8.5'),
    ('r1_tight', 'R1_spread', '|team_spread_proxy| < 4.5'),
    ('r1_favorite', 'R1_spread', 'team_spread_proxy > 0 (favorite)'),
    ('r1_underdog', 'R1_spread', 'team_spread_proxy < 0 (underdog)'),
    ('r1_spread_high_terc', 'R1_spread', '|team_spread_proxy| > train q67'),
    ('r1_spread_low_terc', 'R1_spread', '|team_spread_proxy| <= train q33'),
    ('r1_pace_slow', 'R1_pace', 'pace_game <= train q33'),
    ('r1_pace_fast', 'R1_pace', 'pace_game > train q67'),
    ('r2_total_low', 'R2_team_total', 'team_total_proxy <= train q33'),
    ('r2_total_mid', 'R2_team_total', 'train q33 < team_total_proxy <= train q67'),
    ('r2_total_high', 'R2_team_total', 'team_total_proxy > train q67'),
    ('r3_b2b', 'R3_fatigue', 'team back-to-back (prev game previous day)'),
    ('r3_rest_disadv', 'R3_fatigue', 'opponent rest_days > team rest_days'),
    ('r3_rested', 'R3_fatigue', 'team rest_days >= 2'),
    ('r4_minvol_high', 'R4_minvol', 'roll_min_sd > train q67'),
    ('r4_minvol_low', 'R4_minvol', 'roll_min_sd <= train q33'),
    ('r5_t3_minvol_high', 'R5_interaction', 'T3_high & minvol_high'),
    ('r5_t3_b2b', 'R5_interaction', 'T3_high & b2b'),
    ('r5_t3_blowout', 'R5_interaction', 'T3_high & blowout'),
    ('r5_t3_total_low', 'R5_interaction', 'T3_high & total_low'),
]
REGIME_IDS = [r[0] for r in REGIMES]

T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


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


def cost_at_H(prod_ask, H, coef):
    c = prod_ask / H
    return c + fee(c, coef)


def roi_at_H(prod_ask, hit, H, coef):
    c = prod_ask / H
    cost = c + fee(c, coef)
    return float((hit.sum() - cost.sum()) / max(cost.sum(), 1e-12))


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


def dlogw_rows(prod_ask, hit, H=H_PRIMARY, coef=TAKER):
    c = cost_at_H(prod_ask, H, coef)
    ret = hit / np.maximum(c, 1e-12) - 1.0
    return np.log(np.maximum(1.0 + STAKE_FRAC * ret, 1e-12))


def eval_cell(hit, cost, prod_hit, prod_p, dates, gids, seed, logw, n_window):
    n = len(hit)
    if n < MIN_N:
        return {'n': int(n), 'insufficient': True}
    out = {
        'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'roi': float((hit.sum() - cost.sum()) / max(cost.sum(), 1e-12)),
        'L': float(prod_hit.mean() / max(prod_p.mean(), 1e-12)),
        'dlogw_day': float(logw.sum() / max(n_window, 1)),
        'too_short': bool(pd.Series(dates).nunique() < MIN_DAYS),
    }
    cols = {'hit': hit, 'cost': cost, 'phit': prod_hit, 'pprod': prod_p, 'logw': logw}
    for scheme, clusters, off in [('date', dates, 0), ('gid', gids, 17)]:
        codes, ncl, counts = cluster_counts(clusters, seed + off)
        S = np.column_stack([
            np.bincount(codes, weights=np.asarray(cols[k], float), minlength=ncl)
            for k in ['hit', 'cost', 'phit', 'pprod', 'logw']
        ])
        T = counts @ S
        roi_b = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        L_b = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        dw_b = T[:, 4] / max(n_window, 1)
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                   float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'dlogw_{scheme}_ci'] = [float(np.percentile(dw_b, 2.5)),
                                     float(np.percentile(dw_b, 97.5))]
        out[f'p_{scheme}_dlogw'] = float((1.0 + np.sum(dw_b <= 0)) / (B + 1.0))
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['p_max_dlogw'] = float(max(out['p_date_dlogw'], out['p_gid_dlogw']))
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def _hcrit_from_costgrid(T_cost, T_hit, grid=HC_GRID):
    cond = T_cost <= T_hit[:, None]
    has = cond.any(axis=1)
    idx = cond.argmax(axis=1)
    out = grid[idx].astype(float)
    out[~has] = np.nan
    return out


def eval_compare(A, Bgrp, seed, n_window, coef=TAKER, Hp=H_PRIMARY):
    """Paired cluster bootstrap of A - complement on h_crit, ROI@Hp, L, dLogW/day."""
    nA, nB = len(A['hit']), len(Bgrp['hit'])
    if nA < MIN_N or nB < MIN_N:
        return {'sufficient': False, 'n_A': int(nA), 'n_B': int(nB)}
    out = {'sufficient': True, 'n_A': int(nA), 'n_B': int(nB)}
    for tag, D in [('A', A), ('B', Bgrp)]:
        out[f'{tag}_roi'] = roi_at_H(D['prod_ask'], D['hit'], Hp, coef)
        out[f'{tag}_hcrit'] = h_crit_point(D['prod_ask'], D['hit'], coef)
        out[f'{tag}_L'] = float(D['prod_hit'].mean() / max(D['prod_p'].mean(), 1e-12))
        out[f'{tag}_dlogw_day'] = float(np.sum(dlogw_rows(D['prod_ask'], D['hit'], Hp, coef)) /
                                        max(n_window, 1))
    for key in ['roi', 'hcrit', 'L', 'dlogw_day']:
        va, vb = out[f'A_{key}'], out[f'B_{key}']
        out[f'diff_{key}'] = None if (va is None or vb is None) else float(va - vb)

    n = nA + nB
    isA = np.concatenate([np.ones(nA, bool), np.zeros(nB, bool)])
    hit = np.concatenate([A['hit'], Bgrp['hit']]).astype(float)
    pa = np.concatenate([A['prod_ask'], Bgrp['prod_ask']]).astype(float)
    pp = np.concatenate([A['prod_p'], Bgrp['prod_p']]).astype(float)
    ph = np.concatenate([A['prod_hit'], Bgrp['prod_hit']]).astype(float)
    cost_p = cost_at_H(pa, Hp, coef)
    logw = dlogw_rows(pa, hit, Hp, coef)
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
            np.bincount(codes, weights=logw * m, minlength=ncl),
            np.bincount(codes, weights=logw * mb, minlength=ncl),
        ])
        T = counts @ S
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
        d_dw = (T[:, 8] - T[:, 9]) / max(n_window, 1)
        for key, d in [('roi', d_roi), ('hcrit', d_hc), ('L', d_L), ('dlogw_day', d_dw)]:
            dd = d[np.isfinite(d)]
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
    for key in ['roi', 'hcrit', 'L', 'dlogw_day']:
        ci_d = out.get(f'diff_{key}_date_ci')
        ci_g = out.get(f'diff_{key}_gid_ci')
        out[f'p_max_{key}'] = float(max(out.get(f'p_date_{key}', 1.0),
                                         out.get(f'p_gid_{key}', 1.0)))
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
    cols = ['gid', 'event_id', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over',
            'pts', 'reb', 'ast', 'tpm', 'min_actual', 'player', 'team', 'opp',
            'home', 'spread_proxy_home', 'pace_game']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['gid'] = b.gid.astype(str)
    b['pid'] = b.pid.astype(str)
    b['date'] = b.date_et.astype(str)
    b['mmdd'] = b.date.str[5:10]
    b['event_id'] = b.event_id.astype(str)
    n_before = len(b)
    b = b[~b.mmdd.isin(BAD_MMDD)].copy()
    n_excl = n_before - len(b)
    b = b[b.stat.isin(STATS)].copy()
    b = b[np.isfinite(b.nv_over) & np.isfinite(b.over) & np.isfinite(b.min_actual)].copy()
    log(f'hist rows after filters: {len(b)} (excluded Nov28-29 rows={n_excl}); '\
        f'seasons {b.season.value_counts().to_dict()}')

    # Unique player-game table for causal rolling archetype stats
    pg = (b.drop_duplicates(['gid', 'pid', 'date'])
           .sort_values(['pid', 'date'])
           [['gid', 'event_id', 'pid', 'date', 'season', 'pts', 'tpm',
             'min_actual', 'player', 'team']]
           .copy())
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

    # Latest causal player values (end of base history) for F3 zero-refit mapping
    last_share, last_minvol = {}, {}
    for pid, share in (g.dropna(subset=['share'])
                       .sort_values(['pid', 'date']).groupby('pid').tail(1)
                       .set_index('pid')['share'].to_dict().items()):
        nm = pg.loc[pg.pid == pid, 'player'].iloc[0]
        if isinstance(nm, str) and nm.strip():
            last_share[nm.strip().lower()] = float(share)
    for pid, mv in (g.dropna(subset=['roll_min_sd'])
                    .sort_values(['pid', 'date']).groupby('pid').tail(1)
                    .set_index('pid')['roll_min_sd'].to_dict().items()):
        nm = pg.loc[pg.pid == pid, 'player'].iloc[0]
        if isinstance(nm, str) and nm.strip():
            last_minvol[nm.strip().lower()] = float(mv)

    g2 = g[['pid', 'date', 'share', 'roll_min_sd', 'nprior']]
    meta = (pg.merge(g2, on=['pid', 'date'], how='left')
            [['gid', 'event_id', 'pid', 'date', 'season', 'team', 'min_actual',
              'share', 'roll_min_sd']])
    log(f'player-games={len(meta)}, valid share={int(meta.share.notna().sum())}, '\
        f'players share={len(last_share)} minvol={len(last_minvol)}')

    pv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='nv_over', aggfunc='first')
    hv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='over', aggfunc='first')
    return b, meta, pv, hv, n_excl, last_share, last_minvol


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
# 2. Pre-game regime features strictly causal / train-only edges
# ---------------------------------------------------------------------------
def build_regime_features(b, meta):
    """Return:
      game_feat: gid -> abs_spread, spread_proxy_home, pace_game
      team_feat: (gid, team) -> team_spread, team_total_proxy, b2b_calc,
                 rest_days_calc, opp_rest_days_calc, rest_disadv_calc
    All strictly pre-game. Spread proxy from fs_nba_base rating proxy (flagged).
    Team total proxy from odds_hist.db read-only player_points closing lines.
    B2B/rest recomputed chronologically from prior team game dates.
    """
    # nba_base includes only STATS rows and finite filters; schedule dates per team
    sched = (b[['gid', 'date', 'season', 'team', 'home']]
             .drop_duplicates(['gid', 'team']).copy())
    sched['dt'] = pd.to_datetime(sched['date'])
    sched = sched.sort_values(['team', 'dt', 'gid']).reset_index(drop=True)
    sched['prev_dt'] = sched.groupby(['team', 'season'])['dt'].shift(1)
    sched['rest_days_calc'] = (sched['dt'] - sched['prev_dt']).dt.days
    sched['b2b_calc'] = (sched['rest_days_calc'] == 1).astype(float)
    sched.loc[sched['prev_dt'].isna(), ['rest_days_calc', 'b2b_calc']] = np.nan

    # game-level spread proxy
    game_feat = (b.drop_duplicates('gid')[['gid', 'spread_proxy_home', 'pace_game']]
                 .copy())
    game_feat['abs_spread'] = game_feat['spread_proxy_home'].abs()
    game_feat = game_feat.set_index('gid')

    # team perspective spread: positive = team favored
    tf = sched.copy()
    # opponent and opponent rest
    opp = sched[['gid', 'team', 'rest_days_calc']].rename(
        columns={'team': 'opp', 'rest_days_calc': 'opp_rest_days_calc'})
    b_opp = b[['gid', 'team', 'opp']].drop_duplicates(['gid', 'team'])
    tf = tf.merge(b_opp, on=['gid', 'team'], how='left')
    tf = tf.merge(opp, on=['gid', 'opp'], how='left')
    tf = tf.merge(game_feat.reset_index()[['gid', 'spread_proxy_home', 'abs_spread']],
                  on='gid', how='left')
    tf['team_spread'] = np.where(tf['home'] == 1, tf['spread_proxy_home'],
                                 -tf['spread_proxy_home'])
    tf['rest_disadv_calc'] = (tf['opp_rest_days_calc'] > tf['rest_days_calc']).astype(float)
    tf.loc[tf['rest_days_calc'].isna() | tf['opp_rest_days_calc'].isna(),
           'rest_disadv_calc'] = np.nan

    # team_total_proxy from odds_hist.db read-only (player_points closing lines)
    dbp = ROOT / 'data' / 'odds_hist.db'
    con = sqlite3.connect(f'file:{dbp}?mode=ro', uri=True)
    try:
        props = pd.read_sql(
            'SELECT event_id, book, player, line, snapshot_ts FROM prop_lines '
            'WHERE sport="basketball_nba" AND market="player_points"', con)
    finally:
        con.close()
    props['pl'] = props['player'].astype(str).str.strip().str.lower()
    props = props.sort_values('snapshot_ts')
    latest = props.groupby(['event_id', 'book', 'pl']).tail(1)
    med = (latest.groupby(['event_id', 'pl'])['line'].median().reset_index()
           .rename(columns={'pl': 'player_l'}))
    pmap = b[['event_id', 'player', 'team']].drop_duplicates().copy()
    pmap['player_l'] = pmap['player'].astype(str).str.strip().str.lower()
    mm = pmap.merge(med, on=['event_id', 'player_l'], how='left')
    tp = (mm.groupby(['event_id', 'team'])
          .agg(team_total_proxy=('line', 'sum'), n_pp_lines=('line', 'count'))
          .reset_index())
    tp.loc[tp['n_pp_lines'] < 5, 'team_total_proxy'] = np.nan
    gid_ev = b[['gid', 'event_id']].drop_duplicates()
    tp = tp.merge(gid_ev, on='event_id', how='left')
    tf = tf.merge(tp[['gid', 'team', 'team_total_proxy', 'n_pp_lines']],
                  on=['gid', 'team'], how='left')

    # Proxy vs realized team points sanity (realized only for validation, not used)
    u = b.drop_duplicates(['gid', 'pid'])[['gid', 'team', 'pts']]
    act = u.groupby(['gid', 'team'])['pts'].sum().rename('actual_team_pts').reset_index()
    chk = tf.merge(act, on=['gid', 'team'], how='left')
    corr = float(chk['team_total_proxy'].corr(chk['actual_team_pts']))

    team_feat = tf.set_index(['gid', 'team'])[
        ['team_spread', 'abs_spread', 'team_total_proxy', 'b2b_calc',
         'rest_days_calc', 'opp_rest_days_calc', 'rest_disadv_calc']]
    info = {
        'n_games': int(tf.gid.nunique()),
        'n_team_games': int(len(tf)),
        'team_total_proxy_n': int(tf.team_total_proxy.notna().sum()),
        'team_total_proxy_corr_actual_team_pts': corr,
        'team_total_proxy_source': ('odds_hist.db read-only player_points closing '
                                    'median lines summed by team (proxy; no team '
                                    'total_line in fs_nba_base / fs_parlay_legs)'),
        'spread_proxy_source': ('fs_nba_base spread_proxy_home = rating_home - '
                                'rating_away (pre-game rating proxy, corr 0.44 with '
                                'realized home margin; NOT a closing Vegas spread)'),
        'b2b_recomputed_mean': float(tf.b2b_calc.mean()),
        'rest_disadv_mean': float(tf.rest_disadv_calc.mean()),
    }
    return game_feat, team_feat, info


def assign_tercile(x, edges):
    e1, e2 = edges
    out = np.full(len(x), None, dtype=object)
    ok = np.isfinite(x)
    out[ok & (x <= e1)] = 'T1_low'
    out[ok & (x > e1) & (x <= e2)] = 'T2_mid'
    out[ok & (x > e2)] = 'T3_high'
    return out


def quantile_edges(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    e1, e2 = np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])
    return float(e1), float(e2)


# ---------------------------------------------------------------------------
# 3. Ticket construction with attached pre-game regime features
# ---------------------------------------------------------------------------
def build_hist_tickets(meta, pv, hv, game_feat, team_feat):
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
        min_actual = m['min_actual'].to_numpy(float)
        gids = idx.get_level_values('gid').astype(str).to_numpy()
        pids = idx.get_level_values('pid').astype(str).to_numpy()
        dates = idx.get_level_values('date').astype(str).to_numpy()
        teams = m['team'].to_numpy()

        # attach team/game pre-game features
        tidx = pd.MultiIndex.from_arrays([gids, teams])
        tf = team_feat.reindex(tidx)
        abs_spread = tf['abs_spread'].to_numpy(float)
        team_spread = tf['team_spread'].to_numpy(float)
        team_total = tf['team_total_proxy'].to_numpy(float)
        b2b = tf['b2b_calc'].to_numpy(float)
        rest_days = tf['rest_days_calc'].to_numpy(float)
        rest_disadv = tf['rest_disadv_calc'].to_numpy(float)
        pace = game_feat.reindex(gids)['pace_game'].to_numpy(float)
        out[('+'.join(tup), len(tup))] = {
            'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
            'side': 'NO', 'p': p, 'hit': hit,
            'prod_p': prod_p, 'prod_hit': prod_hit,
            'leg_prob_mean': band_p, 'band': band,
            'share': shares, 'roll_min_sd': mins_sd,
            'min_actual': min_actual,
            'abs_spread': abs_spread, 'team_spread': team_spread,
            'team_total_proxy': team_total, 'b2b': b2b,
            'rest_days': rest_days, 'rest_disadv': rest_disadv,
            'pace_game': pace,
            'gid': gids, 'pid': pids, 'date': dates,
            'season': seasons,
        }
    return out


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
# 4. Minutes-shock decomposition (FBQ-299 method)
# ---------------------------------------------------------------------------
def build_decile_lookup(meta, max_min=80):
    pg = meta[['date', 'min_actual']].dropna().sort_values('date')
    dates = sorted(pg.date.unique())
    out = {}
    vals = np.arange(max_min + 1, dtype=float)
    for i, d in enumerate(dates):
        prior = pg.loc[pg.date < d, 'min_actual'].to_numpy(float)
        if len(prior) < 200:
            prior = pg['min_actual'].to_numpy(float)
        edges = np.quantile(prior, np.linspace(0.1, 0.9, 9))
        dec = np.searchsorted(edges, vals, side='right')
        out[d] = np.clip(dec, 0, 9).astype(int)
    return out


def assign_deciles(dates, min_actual, lookup):
    out = np.zeros(len(dates), dtype=int)
    m_int = np.clip(np.rint(min_actual).astype(int), 0, 80)
    for d in np.unique(dates):
        sel = dates == d
        out[sel] = lookup[d][m_int[sel]]
    return out


def decompose_minutes(prod_p, prod_hit, dec):
    n = len(prod_p)
    tot_p = float(prod_p.sum())
    tot_h = float(prod_hit.sum())
    L_marg = tot_h / max(tot_p, 1e-12)
    L_within = 0.0
    for di in range(10):
        dm = dec == di
        if dm.sum() == 0:
            continue
        pd_m = float(prod_p[dm].sum())
        hd_m = float(prod_hit[dm].sum())
        share = float(dm.mean())
        if pd_m > 1e-12:
            L_within += share * (hd_m / pd_m)
    return {
        'L': float(L_marg),
        'L_within_minutes': float(L_within),
        'L_minutes_shock': float(L_marg - L_within),
    }


def regime_masks(tk, tname_full_per_row, fold_edges, fold, f):
    """Return dict regime_id -> bool mask over full ticket array (mid band subset)."""
    es = fold_edges[fold]
    sp_e1, sp_e2 = es['spread_abs']
    pa_e1, pa_e2 = es['pace']
    tot_e1, tot_e2 = es['team_total']
    mv_e1, mv_e2 = es['minvol']
    abs_spread = tk['abs_spread']
    team_spread = tk['team_spread']
    pace = tk['pace_game']
    total = tk['team_total_proxy']
    b2b = tk['b2b']
    rest = tk['rest_days']
    rest_adv = tk['rest_disadv']
    mv = tk['roll_min_sd']
    T3 = (tname_full_per_row == 'T3_high')
    m = {}
    m['r1_blowout'] = np.isfinite(abs_spread) & (abs_spread >= 8.5)
    m['r1_tight'] = np.isfinite(abs_spread) & (abs_spread < 4.5)
    m['r1_favorite'] = np.isfinite(team_spread) & (team_spread > 0)
    m['r1_underdog'] = np.isfinite(team_spread) & (team_spread < 0)
    m['r1_spread_high_terc'] = np.isfinite(abs_spread) & (abs_spread > sp_e2)
    m['r1_spread_low_terc'] = np.isfinite(abs_spread) & (abs_spread <= sp_e1)
    m['r1_pace_slow'] = np.isfinite(pace) & (pace <= pa_e1)
    m['r1_pace_fast'] = np.isfinite(pace) & (pace > pa_e2)
    m['r2_total_low'] = np.isfinite(total) & (total <= tot_e1)
    m['r2_total_mid'] = np.isfinite(total) & (total > tot_e1) & (total <= tot_e2)
    m['r2_total_high'] = np.isfinite(total) & (total > tot_e2)
    m['r3_b2b'] = np.isfinite(b2b) & (b2b == 1)
    m['r3_rest_disadv'] = np.isfinite(rest_adv) & (rest_adv == 1)
    m['r3_rested'] = np.isfinite(rest) & (rest >= 2)
    m['r4_minvol_high'] = np.isfinite(mv) & (mv > mv_e2)
    m['r4_minvol_low'] = np.isfinite(mv) & (mv <= mv_e1)
    m['r5_t3_minvol_high'] = T3 & m['r4_minvol_high']
    m['r5_t3_b2b'] = T3 & m['r3_b2b']
    m['r5_t3_blowout'] = T3 & m['r1_blowout']
    m['r5_t3_total_low'] = T3 & m['r2_total_low']
    return m


# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    log(f'{STUDY} start')
    b, meta, pv, hv, n_excl, last_share, last_minvol = load_hist()
    fwd, nba_fwd, gap_pool, gap_stats = load_forward()
    log(f'gap pool n={gap_stats["pool_n"]} median={gap_stats["median"]:.4f}')

    game_feat, team_feat, feat_info = build_regime_features(b, meta)
    log(f'regime features: {json.dumps(feat_info)}')

    dec_lookup = build_decile_lookup(meta)
    log(f'decile lookup dates={len(dec_lookup)}')

    tickets = build_hist_tickets(meta, pv, hv, game_feat, team_feat)
    log(f'historical NO tuple keys: {len(tickets)}')
    f3_tickets, f3_legs = build_f3_tickets(nba_fwd)
    log(f'F3 NO tuple keys: {len(f3_tickets)}; F3 NO legs={len(f3_legs)}')

    # fold-specific train-only edges
    fold_edges = {}
    fold_days_window = {}
    overlap_assertions = {}
    for fold, fdef in FOLDS.items():
        train_seasons = fdef['train']
        test_season = fdef['test']
        tr_gids = set(meta.loc[meta.season.isin(train_seasons), 'gid'].astype(str))
        te_gids = set(meta.loc[meta.season == test_season, 'gid'].astype(str))
        assert len(tr_gids & te_gids) == 0, f'{fold}: gid overlap'
        overlap_assertions[fold] = {
            'n_train_gids': int(len(tr_gids)), 'n_test_gids': int(len(te_gids)),
            'gid_overlap': int(len(tr_gids & te_gids)),
        }
        meta_tr = meta[meta.season.isin(train_seasons)]
        share_edges = quantile_edges(meta_tr.loc[meta_tr.share.notna(), 'share'])
        minvol_edges = quantile_edges(
            meta_tr.loc[meta_tr.roll_min_sd.notna(), 'roll_min_sd'])
        # game-level train spread edges
        gf_tr = game_feat.reset_index().copy()
        gf_tr['season'] = b.drop_duplicates('gid').set_index('gid').loc[
            gf_tr['gid'], 'season'].values
        gf_tr = gf_tr[gf_tr.season.isin(train_seasons)]
        spread_edges = quantile_edges(gf_tr['abs_spread'])
        pace_edges = quantile_edges(gf_tr['pace_game'])
        # team-level train total proxy edges
        tf_reset = team_feat.reset_index().copy()
        tf_reset['season'] = b.drop_duplicates(['gid', 'team']).set_index(
            ['gid', 'team']).loc[
            pd.MultiIndex.from_frame(tf_reset[['gid', 'team']]), 'season'].values
        tf_tr = tf_reset[tf_reset.season.isin(train_seasons)]
        total_edges = quantile_edges(tf_tr['team_total_proxy'])
        fold_edges[fold] = {
            'share': share_edges,
            'minvol': minvol_edges,
            'spread_abs': spread_edges,
            'pace': pace_edges,
            'team_total': total_edges,
        }
        fold_days_window[fold] = int(meta.loc[meta.season == test_season, 'date'].nunique())
        log(f'{fold}: train={train_seasons} test={test_season} edges='\
            f'{ {k: [round(x,4) for x in v] for k,v in fold_edges[fold].items()} } '\
            f'n_days_window={fold_days_window[fold]}')

    # verify FBQ-308 baseline reproduction
    try:
        fbq308 = json.load(open(HERE /
            'fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json'))
        ref_cells = {}
        for c in fbq308.get('cells_F1_F2', []):
            if c.get('band') == 'mid':
                ref_cells[(c['fold'], c['K'], c['stat_tuple'], c['tercile'])] = c
    except Exception as e:
        log(f'could not load fbq308 json: {e}')
        ref_cells = {}

    all_cells = []
    compare_tests = []
    baseline_cells = []
    repro_check = []

    for fold, fdef in FOLDS.items():
        train_seasons = fdef['train']
        test_season = fdef['test']
        f = fold
        n_window = fold_days_window[fold]
        es = fold_edges[fold]
        for (st, K), tk in tickets.items():
            te_mask = tk['season'] == test_season
            if not te_mask.any():
                continue
            n_te = int(te_mask.sum())
            seed_inj = SEED + 5000 * (0 if fold == 'F1' else 1) + 100 * K + \
                (shash(st) % 997)
            # NB: FBQ-308 used SEED=308 for gap injection. Use same 308 seed offset
            # so ask draws reproduce the parent baseline exactly.
            seed_inj_fbq = 308 + 5000 * (0 if fold == 'F1' else 1) + 100 * K + \
                (shash(st) % 997)
            rng = np.random.default_rng(seed_inj_fbq)
            p_te = tk['p'][te_mask]
            g = rng.choice(gap_pool, size=(n_te, K), replace=True)
            ask = np.clip(p_te + g, 0.01, 0.99)
            prod_ask_te = np.prod(ask, axis=1)
            terc_te = assign_tercile(tk['share'][te_mask], es['share'])
            prod_p_te = tk['prod_p'][te_mask]
            prod_hit_te = tk['prod_hit'][te_mask]
            dates_te = tk['date'][te_mask]
            gids_te = tk['gid'][te_mask]
            band_te = tk['band'][te_mask]
            min_te = tk['min_actual'][te_mask]
            dec_te = assign_deciles(dates_te, min_te, dec_lookup)
            if 'tercile_fold' not in tk:
                tk['tercile_fold'] = {}
                tk['prod_ask_fold'] = {}
            tk['tercile_fold'][fold] = terc_te
            tk['prod_ask_fold'][fold] = prod_ask_te
            tkte = {k: tk[k][te_mask] for k in
                    ['abs_spread', 'team_spread', 'pace_game', 'team_total_proxy',
                     'b2b', 'rest_days', 'rest_disadv', 'roll_min_sd']}
            rm = regime_masks(tkte, terc_te, fold_edges, fold, f)

            for tname in TERCILES:
                base_mask = (band_te == 'mid') & (terc_te == tname)
                if not base_mask.any():
                    continue
                A_base = {
                    'hit': prod_hit_te[base_mask],
                    'prod_ask': prod_ask_te[base_mask],
                    'prod_p': prod_p_te[base_mask],
                    'prod_hit': prod_hit_te[base_mask],
                    'date': dates_te[base_mask],
                    'gid': gids_te[base_mask],
                }
                n_b = int(base_mask.sum())
                logw_b = dlogw_rows(A_base['prod_ask'], A_base['hit'])
                # baseline metrics (unconditioned FBQ-308 cell)
                base_roi = roi_at_H(A_base['prod_ask'], A_base['hit'], H_PRIMARY, TAKER)
                base_hc = h_crit_point(A_base['prod_ask'], A_base['hit'], TAKER)
                base_L = float(A_base['prod_hit'].mean() /
                               max(A_base['prod_p'].mean(), 1e-12))
                base_dw = float(logw_b.sum() / max(n_window, 1))
                baseline_cells.append({
                    'fold': fold, 'test_season': test_season,
                    'K': K, 'stat_tuple': st, 'side': 'NO', 'band': 'mid',
                    'tercile': tname,
                    'n': n_b,
                    'n_games': int(pd.Series(A_base['gid']).nunique()),
                    'n_dates': int(pd.Series(A_base['date']).nunique()),
                    'date_min': str(A_base['date'].min()),
                    'date_max': str(A_base['date'].max()),
                    'roi_at_H_primary': base_roi,
                    'h_crit_taker': base_hc,
                    'h_crit_maker': h_crit_point(A_base['prod_ask'], A_base['hit'], MAKER),
                    'L': base_L,
                    'dlogw_day': base_dw,
                    'roi_at_H': {str(H): roi_at_H(A_base['prod_ask'], A_base['hit'], H, TAKER)
                                 for H in H_GRID},
                    'roi_at_H_maker': {str(H): roi_at_H(A_base['prod_ask'], A_base['hit'], H, MAKER)
                                       for H in H_GRID},
                })
                rc = ref_cells.get((fold, K, st, tname))
                if rc is not None:
                    repro_check.append({
                        'fold': fold, 'K': K, 'stat_tuple': st, 'tercile': tname,
                        'n_repro': n_b, 'n_fbq308': rc['n'],
                        'n_match': bool(n_b == rc['n']),
                        'roi_repro': base_roi,
                        'roi_fbq308': rc.get('roi'),
                        'roi_abs_diff': abs(base_roi - rc.get('roi', float('nan'))),
                    })

                # per-regime cells within base cell
                for rid in REGIME_IDS:
                    rmask = base_mask & rm[rid]
                    n_cell = int(rmask.sum())
                    if n_cell == 0:
                        continue
                    dts = dates_te[rmask]
                    gds = gids_te[rmask]
                    if n_cell < MIN_N:
                        all_cells.append({
                            'fold': fold, 'test_season': test_season,
                            'K': K, 'stat_tuple': st, 'side': 'NO', 'band': 'mid',
                            'tercile': tname, 'regime': rid,
                            'n': n_cell,
                            'n_games': int(pd.Series(gds).nunique()),
                            'n_dates': int(pd.Series(dts).nunique()),
                            'date_min': str(dts.min()) if n_cell else None,
                            'date_max': str(dts.max()) if n_cell else None,
                            'insufficient': True,
                            'too_short': True,
                        })
                        continue
                    hit = prod_hit_te[rmask]
                    prod_p = prod_p_te[rmask]
                    prod_ask = prod_ask_te[rmask]
                    cost_primary = cost_at_H(prod_ask, H_PRIMARY, TAKER)
                    logw = dlogw_rows(prod_ask, hit)
                    seed_c = SEED + 1000 * (0 if fold == 'F1' else 1) + 37 * K + \
                        (shash(st) % 97) + {'T1_low': 1, 'T2_mid': 2, 'T3_high': 3}[tname] + \
                        (shash(rid) % 89)
                    res = eval_cell(hit, cost_primary, hit, prod_p, dts, gds,
                                    seed_c, logw, n_window)
                    dec = assign_deciles(dts, min_te[rmask], dec_lookup)
                    decomp = decompose_minutes(prod_p, hit, dec)
                    rec = {
                        'fold': fold, 'test_season': test_season,
                        'K': K, 'stat_tuple': st, 'side': 'NO', 'band': 'mid',
                        'tercile': tname, 'regime': rid,
                        'regime_family': dict((r[0], r[1]) for r in REGIMES)[rid],
                        'H_primary': H_PRIMARY,
                        'roi_at_H': {str(H): roi_at_H(prod_ask, hit, H, TAKER)
                                     for H in H_GRID},
                        'roi_at_H_maker': {str(H): roi_at_H(prod_ask, hit, H, MAKER)
                                           for H in H_GRID},
                        'h_crit_taker': h_crit_point(prod_ask, hit, TAKER),
                        'h_crit_maker': h_crit_point(prod_ask, hit, MAKER),
                        'L_within_minutes': decomp['L_within_minutes'],
                        'L_minutes_shock': decomp['L_minutes_shock'],
                        'date_min': str(dts.min()), 'date_max': str(dts.max()),
                        'share_mean': float(tk['share'][te_mask][rmask].mean()),
                        'insufficient': False,
                    }
                    rec.update(res)
                    all_cells.append(rec)

                    # paired comparison: regime subset vs complement in same base cell
                    comp_mask = base_mask & (~rm[rid])
                    if comp_mask.sum() >= MIN_N:
                        Bgrp = {
                            'hit': prod_hit_te[comp_mask],
                            'prod_ask': prod_ask_te[comp_mask],
                            'prod_p': prod_p_te[comp_mask],
                            'prod_hit': prod_hit_te[comp_mask],
                            'date': dates_te[comp_mask],
                            'gid': gids_te[comp_mask],
                        }
                        A_cmp = {
                            'hit': hit, 'prod_ask': prod_ask, 'prod_p': prod_p,
                            'prod_hit': hit, 'date': dts, 'gid': gds,
                        }
                        seed_cmp = SEED + 30000 + 1000 * (0 if fold == 'F1' else 1) + \
                            41 * K + (shash(st) % 97) + \
                            {'T1_low': 3, 'T2_mid': 5, 'T3_high': 9}[tname] + \
                            (shash(rid) % 83)
                        cmp = eval_compare(A_cmp, Bgrp, seed_cmp, n_window)
                        cmp.update({
                            'fold': fold, 'test_season': test_season,
                            'K': K, 'stat_tuple': st, 'side': 'NO', 'band': 'mid',
                            'tercile': tname, 'regime': rid,
                            'comparison': 'regime subset vs same-base-cell complement',
                        })
                        if cmp.get('sufficient'):
                            compare_tests.append(cmp)

        log(f'{fold} cells so far: {len(all_cells)}; comparisons={len(compare_tests)}')

    # -----------------------------------------------------------------------
    # Multiplicity corrections across the FULL family:
    # cell tests (ROI, dLogW) + paired comparisons (ROI, hcrit, L, dLogW)
    # -----------------------------------------------------------------------
    eval_cells = [c for c in all_cells if not c.get('insufficient')]
    log(f'F1/F2 evaluated regime cells: {len(eval_cells)}; comparisons: {len(compare_tests)}')

    family = []
    for c in eval_cells:
        family.append((('cell_roi'), c, c['p_max'], 'q_bh_full_cell_roi', 'q_holm_full_cell_roi'))
        family.append((('cell_dlogw'), c, c['p_max_dlogw'],
                       'q_bh_full_cell_dlogw', 'q_holm_full_cell_dlogw'))
    for cmp in compare_tests:
        for key in ['roi', 'hcrit', 'L', 'dlogw_day']:
            family.append((f'compare_{key}', cmp, cmp.get(f'p_max_{key}', 1.0),
                           f'q_bh_full_compare_{key}', f'q_holm_full_compare_{key}'))
    p_full = np.array([x[2] for x in family], float)
    qbh_full = bh_adjust(p_full)
    qholm_full = holm_adjust(p_full)
    for (typ, ref, _, kb, kh), qb, qh in zip(family, qbh_full, qholm_full):
        ref[kb] = float(qb)
        ref[kh] = float(qh)

    # also cell-only multiplicity for transparency
    if eval_cells:
        p_cells = np.array([c['p_max'] for c in eval_cells], float)
        qbc, qhc = bh_adjust(p_cells), holm_adjust(p_cells)
        for c, a, b_ in zip(eval_cells, qbc, qhc):
            c['q_bh_cells_only'] = float(a)
            c['q_holm_cells_only'] = float(b_)

    # Gate evaluation across F1 and F2 for same base cell x regime
    key_fn = lambda c: (c['K'], c['stat_tuple'], c['tercile'], c['regime'])
    cell_by_key = {}
    for c in eval_cells:
        cell_by_key.setdefault(key_fn(c), {})[c['fold']] = c
    cmp_by_key = {}
    for cmp in compare_tests:
        k = (cmp['K'], cmp['stat_tuple'], cmp['tercile'], cmp['regime'])
        cmp_by_key.setdefault(k, {})[cmp['fold']] = cmp

    def edge_ok(c):
        return bool(c is not None and not c.get('insufficient') and
                    not c.get('too_short') and c['n_dates'] >= MIN_DAYS and
                    c['roi'] > 0 and c['roi_date_ci'][0] > 0 and
                    c['roi_gid_ci'][0] > 0 and
                    c.get('q_bh_full_cell_roi', 1.0) <= 0.05)

    def beat_ok(cmpx, key):
        return bool(cmpx is not None and cmpx.get('sufficient') and
                    cmpx.get(f'beats_ci_both_{key}') and
                    cmpx.get(f'q_bh_full_compare_{key}', 1.0) <= 0.05)

    gate_rows = []
    for key in sorted(cell_by_key.keys()):
        fr = cell_by_key[key]
        cf = cmp_by_key.get(key, {})
        f1, f2 = fr.get('F1'), fr.get('F2')
        c1, c2 = cf.get('F1'), cf.get('F2')
        if f1 is None or f2 is None:
            continue
        roi_edge_both = edge_ok(f1) and edge_ok(f2)
        beat_roi_both = beat_ok(c1, 'roi') and beat_ok(c2, 'roi')
        beat_hcrit_both = beat_ok(c1, 'hcrit') and beat_ok(c2, 'hcrit')
        beat_roi_hcrit_both = beat_roi_both and beat_hcrit_both
        beat_dlogw_both = beat_ok(c1, 'dlogw_day') and beat_ok(c2, 'dlogw_day')
        beat_all_both = beat_roi_hcrit_both and beat_dlogw_both
        gate_rows.append({
            'K': key[0], 'stat_tuple': key[1], 'tercile': key[2], 'regime': key[3],
            'F1_n': f1['n'], 'F1_roi': f1['roi'],
            'F1_roi_date_ci': f1['roi_date_ci'], 'F1_roi_gid_ci': f1['roi_gid_ci'],
            'F1_h_crit': f1['h_crit_taker'], 'F1_L': f1['L'],
            'F1_dlogw_day': f1['dlogw_day'],
            'F1_q_bh_full_roi': f1.get('q_bh_full_cell_roi'),
            'F1_edge_ok': edge_ok(f1),
            'F1_diff_roi': None if c1 is None else c1.get('diff_roi'),
            'F1_diff_roi_date_ci': None if c1 is None else c1.get('diff_roi_date_ci'),
            'F1_diff_roi_gid_ci': None if c1 is None else c1.get('diff_roi_gid_ci'),
            'F1_diff_hcrit': None if c1 is None else c1.get('diff_hcrit'),
            'F1_diff_hcrit_date_ci': None if c1 is None else c1.get('diff_hcrit_date_ci'),
            'F1_diff_hcrit_gid_ci': None if c1 is None else c1.get('diff_hcrit_gid_ci'),
            'F1_diff_dlogw_day': None if c1 is None else c1.get('diff_dlogw_day'),
            'F1_diff_dlogw_date_ci': None if c1 is None else c1.get('diff_dlogw_day_date_ci'),
            'F1_diff_dlogw_gid_ci': None if c1 is None else c1.get('diff_dlogw_day_gid_ci'),
            'F1_q_bh_diff_roi': None if c1 is None else c1.get('q_bh_full_compare_roi'),
            'F1_q_bh_diff_hcrit': None if c1 is None else c1.get('q_bh_full_compare_hcrit'),
            'F1_q_bh_diff_dlogw': None if c1 is None else c1.get('q_bh_full_compare_dlogw_day'),
            'F2_n': f2['n'], 'F2_roi': f2['roi'],
            'F2_roi_date_ci': f2['roi_date_ci'], 'F2_roi_gid_ci': f2['roi_gid_ci'],
            'F2_h_crit': f2['h_crit_taker'], 'F2_L': f2['L'],
            'F2_dlogw_day': f2['dlogw_day'],
            'F2_q_bh_full_roi': f2.get('q_bh_full_cell_roi'),
            'F2_edge_ok': edge_ok(f2),
            'F2_diff_roi': None if c2 is None else c2.get('diff_roi'),
            'F2_diff_roi_date_ci': None if c2 is None else c2.get('diff_roi_date_ci'),
            'F2_diff_roi_gid_ci': None if c2 is None else c2.get('diff_roi_gid_ci'),
            'F2_diff_hcrit': None if c2 is None else c2.get('diff_hcrit'),
            'F2_diff_hcrit_date_ci': None if c2 is None else c2.get('diff_hcrit_date_ci'),
            'F2_diff_hcrit_gid_ci': None if c2 is None else c2.get('diff_hcrit_gid_ci'),
            'F2_diff_dlogw_day': None if c2 is None else c2.get('diff_dlogw_day'),
            'F2_diff_dlogw_date_ci': None if c2 is None else c2.get('diff_dlogw_day_date_ci'),
            'F2_diff_dlogw_gid_ci': None if c2 is None else c2.get('diff_dlogw_day_gid_ci'),
            'F2_q_bh_diff_roi': None if c2 is None else c2.get('q_bh_full_compare_roi'),
            'F2_q_bh_diff_hcrit': None if c2 is None else c2.get('q_bh_full_compare_hcrit'),
            'F2_q_bh_diff_dlogw': None if c2 is None else c2.get('q_bh_full_compare_dlogw_day'),
            'roi_edge_both_folds': roi_edge_both,
            'beat_roi_both_folds': beat_roi_both,
            'beat_hcrit_both_folds': beat_hcrit_both,
            'beat_roi_and_hcrit_both_folds': beat_roi_hcrit_both,
            'beat_dlogw_both_folds': beat_dlogw_both,
            'beat_all_incl_dlogw_both_folds': beat_all_both,
        })

    n_edge_both = int(sum(1 for r in gate_rows if r['roi_edge_both_folds']))
    n_beat_roi_hcrit = int(sum(1 for r in gate_rows if r['beat_roi_and_hcrit_both_folds']))
    n_beat_all = int(sum(1 for r in gate_rows if r['beat_all_incl_dlogw_both_folds']))

    # Verdict definitions (pre-registered for this study):
    # EDGE: regime-conditioned cell passes the FBQ-308-style ROI edge gate in BOTH
    #   folds AND beats its unconditioned same-cell baseline on BOTH ROI and h_crit
    #   in both folds (clustered CI + full-family BH q<=0.05).
    # DEPLOYABLE FIX: additionally beats baseline on dLogW/day in both folds.
    edge_gate = bool(any(r['roi_edge_both_folds'] and r['beat_roi_and_hcrit_both_folds']
                         for r in gate_rows))
    deployable_gate = bool(any(r['roi_edge_both_folds'] and
                               r['beat_all_incl_dlogw_both_folds'] for r in gate_rows))
    if deployable_gate:
        verdict = 'DEPLOYABLE FIX'
    elif edge_gate:
        verdict = 'EDGE'
    else:
        verdict = 'NO EDGE'
    log(f'VERDICT={verdict} edge_gate={edge_gate} deployable_gate={deployable_gate}')

    # -----------------------------------------------------------------------
    # Mechanism summary per regime family (pooled across tuples/terciles)
    # -----------------------------------------------------------------------
    mech_rows = []
    for rid in REGIME_IDS:
        for fold in ['F1', 'F2']:
            sub = [c for c in eval_cells if c['fold'] == fold and c['regime'] == rid]
            if not sub:
                continue
            w = np.array([c['n'] for c in sub], float)
            def wmean(key):
                v = np.array([c.get(key) if c.get(key) is not None else np.nan
                              for c in sub], float)
                ok = np.isfinite(v)
                return float(np.sum(v[ok] * w[ok]) / max(w[ok].sum(), 1e-12))
            mech_rows.append({
                'regime': rid, 'fold': fold,
                'n_cells': int(len(sub)),
                'n_rows': int(w.sum()),
                'wmean_L': wmean('L'),
                'wmean_L_within': wmean('L_within_minutes'),
                'wmean_L_shock': wmean('L_minutes_shock'),
                'wmean_roi': wmean('roi'),
                'wmean_hcrit': wmean('h_crit_taker'),
                'wmean_dlogw_day': wmean('dlogw_day'),
            })
    # Also baseline mechanism per fold (all base cells pooled across terciles)
    baseline_mech = []
    for fold in ['F1', 'F2']:
        sub = [c for c in baseline_cells if c['fold'] == fold]
        w = np.array([c['n'] for c in sub], float)
        def bwm(key):
            v = np.array([c.get(key) for c in sub], float)
            return float(np.sum(v * w) / max(w.sum(), 1e-12))
        baseline_mech.append({
            'fold': fold, 'n_cells': len(sub), 'n_rows': int(w.sum()),
            'wmean_L': bwm('L'), 'wmean_roi': bwm('roi_at_H_primary'),
            'wmean_hcrit': bwm('h_crit_taker'), 'wmean_dlogw_day': bwm('dlogw_day'),
        })

    # Direct statement on blowout/B2B minutes-shock term (pooled cells)
    def mech_shift(regime_ids):
        out = {}
        for fold in ['F1', 'F2']:
            A = [c for c in eval_cells if c['fold'] == fold and c['regime'] in regime_ids]
            Bc = [c for c in eval_cells if c['fold'] == fold and
                  c['regime'] not in regime_ids]
            def wm(sub, key):
                if not sub:
                    return None
                w = np.array([c['n'] for c in sub], float)
                v = np.array([c[key] for c in sub], float)
                return float(np.sum(v * w) / max(w.sum(), 1e-12))
            out[fold] = {
                'group_L_shock': wm(A, 'L_minutes_shock'),
                'other_L_shock': wm(Bc, 'L_minutes_shock'),
                'group_L_within': wm(A, 'L_within_minutes'),
                'other_L_within': wm(Bc, 'L_within_minutes'),
            }
        return out
    mech_shift_out = {
        'blowout_ge85': mech_shift({'r1_blowout'}),
        'b2b': mech_shift({'r3_b2b'}),
        'minvol_high': mech_shift({'r4_minvol_high'}),
        't3_high_minvol_high': mech_shift({'r5_t3_minvol_high'}),
    }

    # -----------------------------------------------------------------------
    # F3 Dec-2026 zero-refit real-ask sanity check
    # Assign terciles via F2 train edges + last causal player share from base.
    # R1-R3 features unavailable in forward panel; only share/minvol mapping.
    # -----------------------------------------------------------------------
    edges_f3 = fold_edges['F2']
    f3_window = int(pd.Series(f3_legs['date']).nunique()) if len(f3_legs) else 0
    f3_cells = []
    for (st, K), tk in f3_tickets.items():
        pks = tk['player_key']
        shares = np.array([last_share.get(str(pk).strip().lower(), np.nan)
                           for pk in pks], float)
        minvols = np.array([last_minvol.get(str(pk).strip().lower(), np.nan)
                            for pk in pks], float)
        terc = assign_tercile(shares, edges_f3['share'])
        mv_hi = np.isfinite(minvols) & (minvols > edges_f3['minvol'][1])
        mv_lo = np.isfinite(minvols) & (minvols <= edges_f3['minvol'][0])
        for band_name in ['mid', 'high']:
            for tname in TERCILES:
                bm = (tk['band'] == band_name) & (terc == tname)
                n_cell = int(bm.sum())
                if n_cell == 0:
                    continue
                dts = tk['dates'][bm]
                if n_cell < MIN_N or pd.Series(dts).nunique() < MIN_DAYS:
                    f3_cells.append({
                        'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                        'side': 'NO', 'band': band_name, 'tercile': tname,
                        'regime': 'baseline', 'n': n_cell,
                        'n_days': int(pd.Series(dts).nunique()),
                        'n_games': int(pd.Series(tk['gids'][bm]).nunique()),
                        'date_min': str(dts.min()), 'date_max': str(dts.max()),
                        'insufficient': True, 'too_short': True,
                        'flag': 'TOO SHORT / insufficient (n<30 or n_days<14)',
                    })
                    continue
                hit = tk['prod_hit'][bm]
                prod_p = tk['prod_p'][bm]
                prod_ask = tk['prod_ask'][bm]
                gids = tk['gids'][bm]
                seed = SEED + 90000 + 1000 * K + (shash(st) % 97) + \
                    {'mid': 3, 'high': 7}[band_name] + \
                    {'T1_low': 1, 'T2_mid': 2, 'T3_high': 3}[tname]
                cost = cost_at_H(prod_ask, H_PRIMARY, TAKER)
                logw = dlogw_rows(prod_ask, hit)
                res = eval_cell(hit, cost, hit, prod_p, dts, gids, seed, logw, f3_window)
                rec = {
                    'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                    'side': 'NO', 'band': band_name, 'tercile': tname,
                    'regime': 'baseline',
                    'H_primary': H_PRIMARY,
                    'roi_at_H': {str(H): roi_at_H(prod_ask, hit, H, TAKER) for H in H_GRID},
                    'roi_at_H_maker': {str(H): roi_at_H(prod_ask, hit, H, MAKER) for H in H_GRID},
                    'h_crit_taker': h_crit_point(prod_ask, hit, TAKER),
                    'h_crit_maker': h_crit_point(prod_ask, hit, MAKER),
                    'n_days': int(pd.Series(dts).nunique()),
                    'date_min': str(dts.min()), 'date_max': str(dts.max()),
                    'insufficient': False,
                    'too_short': bool(pd.Series(dts).nunique() < MIN_DAYS or n_cell < MIN_N),
                    'share_mean': float(shares[bm][np.isfinite(shares[bm])].mean())
                    if np.isfinite(shares[bm]).any() else None,
                }
                rec.update(res)
                f3_cells.append(rec)
                # R4 last-known minvol zero-refit cells
                for rid, mask in [('r4_minvol_high', mv_hi), ('r4_minvol_low', mv_lo)]:
                    bm2 = bm & mask
                    n2 = int(bm2.sum())
                    if n2 == 0:
                        continue
                    dts2 = tk['dates'][bm2]
                    if n2 < MIN_N or pd.Series(dts2).nunique() < MIN_DAYS:
                        f3_cells.append({
                            'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                            'side': 'NO', 'band': band_name, 'tercile': tname,
                            'regime': rid, 'n': n2,
                            'n_days': int(pd.Series(dts2).nunique()),
                            'n_games': int(pd.Series(tk['gids'][bm2]).nunique()),
                            'date_min': str(dts2.min()), 'date_max': str(dts2.max()),
                            'insufficient': True, 'too_short': True,
                            'flag': 'TOO SHORT / insufficient (n<30 or n_days<14)',
                        })
                        continue
                    hit2 = tk['prod_hit'][bm2]
                    pp2 = tk['prod_p'][bm2]
                    pa2 = tk['prod_ask'][bm2]
                    gd2 = tk['gids'][bm2]
                    seed2 = seed + 17
                    res2 = eval_cell(hit2, cost_at_H(pa2, H_PRIMARY, TAKER), hit2, pp2,
                                     dts2, gd2, seed2,
                                     dlogw_rows(pa2, hit2), f3_window)
                    rec2 = {
                        'stage': 'F3_realask', 'K': K, 'stat_tuple': st,
                        'side': 'NO', 'band': band_name, 'tercile': tname,
                        'regime': rid, 'H_primary': H_PRIMARY,
                        'roi_at_H': {str(H): roi_at_H(pa2, hit2, H, TAKER) for H in H_GRID},
                        'roi_at_H_maker': {str(H): roi_at_H(pa2, hit2, H, MAKER) for H in H_GRID},
                        'h_crit_taker': h_crit_point(pa2, hit2, TAKER),
                        'h_crit_maker': h_crit_point(pa2, hit2, MAKER),
                        'n_days': int(pd.Series(dts2).nunique()),
                        'date_min': str(dts2.min()), 'date_max': str(dts2.max()),
                        'insufficient': False,
                        'too_short': bool(pd.Series(dts2).nunique() < MIN_DAYS or n2 < MIN_N),
                    }
                    rec2.update(res2)
                    f3_cells.append(rec2)

    f3_note = ('F3 forward panel (fs_parlay_forward_legs.parquet) has no pre-game '
               'spread_proxy, team_total_proxy, b2b/rest, or minutes columns; '
               'R1-R3 subset evaluations are NOT COMPUTABLE. Only zero-refit share '
               'tercile (T3 via last causal base share) and R4 last-known minvol '
               'tercile mapping are computable; R5 interaction is share-only and '
               'flagged. All Dec-2026 mid-band cells are TOO SHORT / insufficient.')

    # mechanism summary of minutes-shock vs within-minutes per fold (weighted)
    payload = {
        'study': STUDY, 'seed': SEED, 'B': B,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'edge_gate': edge_gate,
        'deployable_gate': deployable_gate,
        'confidence': 'moderate' if verdict != 'NO EDGE' else 'moderate',
        'hypothesis': ('Pre-game game-environment and minutes-risk regimes '
                       '(blowout spread, low implied team total, underdog, slow pace, '
                       'back-to-back fatigue, high minutes volatility, and a '
                       'Minutes-Shock x High-3PM-Share interaction) amplify lift L, '
                       'OOS ROI and break-even h_crit of FBQ-308/310 shooting-coupled '
                       'mid-band K=2..4 NO clusters above the unconditioned FBQ-308 '
                       'baseline while surviving date/game clustered CIs and '
                       'full-family BH/Holm correction.'),
        'fee_formula': ('taker ceil(0.07*p*(1-p)*100)/100; '
                        'maker stress ceil(0.0175*p*(1-p)*100)/100'),
        'H_primary': H_PRIMARY, 'H_grid': H_GRID,
        'coef_taker': TAKER, 'coef_maker': MAKER,
        'excluded_dates': ['11-28', '11-29'],
        'n_excluded_nov28_29_rows': int(n_excl),
        'min_n': MIN_N, 'min_days_flag': MIN_DAYS,
        'dlogw_definition': (
            'per-ticket sequential bankroll fraction f=0.01: '
            'log(1 + f*(hit/cost_at_H_primary - 1)); dLogW/day = sum over tickets / '
            'n_days_window (all test-season NBA dates in the fold, so volume loss / '
            'fewer betting days is penalized). Primary at taker fee, H=0.7705.'),
        'regime_definitions': [{'regime': r[0], 'family': r[1], 'definition': r[2]}
                               for r in REGIMES],
        'data': {
            'sources': {
                'nba_base': 'research/freebuff_runs/fs_nba_base.parquet',
                'forward_legs': 'research/freebuff_runs/fs_parlay_forward_legs.parquet',
                'odds_hist': 'data/odds_hist.db (read-only URI, player_points props only)',
            },
            'sqlite_opened_readonly': True,
            'sqlite_path': 'data/odds_hist.db?mode=ro',
            'folds': {
                'F1': 'train 2023-24 -> test 2024-25',
                'F2': 'train 2023-24..2024-25 -> test 2025-26',
                'F3': 'zero-refit Dec 2026 NBA real-ask forward panel',
            },
            'gid_overlap_assertions': overlap_assertions,
            'gap_pool': gap_stats,
            'regime_feature_info': feat_info,
            'fold_edges': fold_edges,
            'fold_days_window': fold_days_window,
            'n_tickets_keys': int(len(tickets)),
            'n_f3_tuple_keys': int(len(f3_tickets)),
        },
        'reproduction_check_vs_fbq308': repro_check,
        'baseline_cells_F1_F2': baseline_cells,
        'cells_F1_F2': eval_cells,
        'cells_insufficient': [c for c in all_cells if c.get('insufficient')],
        'compare_tests': compare_tests,
        'gate_rows': gate_rows,
        'gate_summary': {
            'n_regime_cell_keys_both_folds': int(len(gate_rows)),
            'n_roi_edge_both_folds': n_edge_both,
            'n_beat_roi_and_hcrit_both_folds': n_beat_roi_hcrit,
            'n_beat_all_incl_dlogw_both_folds': n_beat_all,
        },
        'mechanism_summary_by_regime': mech_rows,
        'baseline_mechanism': baseline_mech,
        'minutes_shock_shift': mech_shift_out,
        'f3_cells': f3_cells,
        'f3_note': f3_note,
        'multiplicity': {
            'full_family_size': int(len(family)),
            'full_family_bh_05': int(np.sum(qbh_full <= 0.05)),
            'full_family_holm_05': int(np.sum(qholm_full <= 0.05)),
            'min_bh_full': float(np.min(qbh_full)) if len(qbh_full) else None,
            'min_holm_full': float(np.min(qholm_full)) if len(qholm_full) else None,
            'min_p_full': float(np.min(p_full)) if len(p_full) else None,
            'n_cell_tests': int(len(eval_cells)),
            'n_compare_tests': int(len(compare_tests)),
            'n_cell_roi_tests': int(len(eval_cells)),
            'n_cell_dlogw_tests': int(len(eval_cells)),
            'n_compare_metric_tests': int(4 * len(compare_tests)),
        },
    }
    out_json = HERE / \
        'slq027_shooting_coupled_no_clusters_game_environment_regime_filter.json'
    out_json.write_text(json.dumps(sanitize(payload), indent=1))
    log(f'Wrote {out_json.name} ({out_json.stat().st_size / 1e6:.2f} MB)')

    write_markdown(payload)
    log('Wrote markdown')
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
    A('# SLQ-027: Regime-Conditioned Stress Test of FBQ-308/310 Shooting-Coupled '
      'Same-Player NO Clusters\n')
    A(f"**Verdict: {P['verdict']}** (EDGE={P['edge_gate']}, "
      f"DEPLOYABLE_FIX={P['deployable_gate']}; confidence: {P['confidence']})\n")
    A('Research only. Read-only SQLite on `data/odds_hist.db` via URI '
      '`file:...?mode=ro` (player_points prop lines only, used to build a team '
      'total proxy). No other DB opened; no recorders, live models, ports, bets, '
      'RFQ endpoints, or credential files touched; no raw prediction dumps kept.\n')

    A('## 1. Strongest counterargument (tested first)\n')
    A('Conditioning FBQ-308/310 shooting-coupled mid-band NO clusters on pre-game '
      'game-environment regimes (spread, team total, B2B, minutes volatility) may '
      'just slice an already-narrow mid-band 3PM-share tercile sample into small '
      'buckets, inflate variance, and fail full-family BH/Holm against the '
      'unconditioned FBQ-308 baseline - as FBQ-298 foul-trouble conditioning and '
      'SLQ-015 generic core environment regimes did (`NO EDGE`). Even if a regime '
      'raises raw lift L, volume loss can lower daily dLogW/day. This study prices '
      'that in: every cell is compared with its same-base-cell complement on ROI, '
      'h_crit, L and dLogW/day with date- and game-clustered CIs and full-family '
      'BH/Holm.\n')

    A('## 2. Reproduction of FBQ-308 mid-band universe\n')
    rc = P['reproduction_check_vs_fbq308']
    if rc:
        n_ok = sum(1 for r in rc if r['n_match'])
        maxdiff = max((r['roi_abs_diff'] or 0) for r in rc)
        A(f'- Baseline cells matched FBQ-308 JSON n counts in {n_ok}/{len(rc)} cases; '
          f'max |ROI diff| = {maxdiff:.6f} (injected ask-gap seed and tercile edges '
          'replicated from FBQ-308).')
    A(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
      f"test 2025-26; Nov 28-29 excluded (rows={P['n_excluded_nov28_29_rows']}); "
      f"zero gid overlap: {P['data']['gid_overlap_assertions']}.")
    A(f"- Mid band = mean NO leg fair prob 0.45-0.65; tuples K=2 pts+tpm, "
      f"K=3 pts+reb+tpm & pts+ast+tpm, K=4 pts+reb+ast+tpm; train-only 3PM-share "
      f"tercile edges: F1 {P['data']['fold_edges']['F1']['share']}, "
      f"F2 {P['data']['fold_edges']['F2']['share']}.\n")

    A('## 3. Pre-game causal regime features\n')
    fi = P['data']['regime_feature_info']
    A(f"- Spread proxy: {fi['spread_proxy_source']}.")
    A(f"- Pace: pre-game `pace_game` (mean of team and opponent pre-game pace); "
      f"train-only tercile edges F1={P['data']['fold_edges']['F1']['pace']}, "
      f"F2={P['data']['fold_edges']['F2']['pace']}.")
    A(f"- Team total proxy: {fi['team_total_proxy_source']}; n={fi['team_total_proxy_n']} "
      f"team-games, corr with realized team points = "
      f"{fi['team_total_proxy_corr_actual_team_pts']:.3f}.")
    A(f"- B2B / rest recomputed chronologically from prior team game dates: "
      f"b2b mean={fi['b2b_recomputed_mean']:.3f}, rest_disadv mean="
      f"{fi['rest_disadv_mean']:.3f}.")
    A('- All tercile edges (3PM-share, |spread|, team_total_proxy, roll_min_sd) '
      'fit on the TRAIN fold only; min-5-prior-game causal rolling share and '
      'rolling minutes std. Regime definitions are listed in the JSON '
      '`regime_definitions`.\n')

    A('## 4. Head-to-head OOS evaluation vs unconditioned baseline\n')
    gs = P['gate_summary']
    A(f"- Tested regime x base-cell keys present in both folds: "
      f"{gs['n_regime_cell_keys_both_folds']}.")
    A(f"- Keys where the regime cell itself passes the FBQ-308-style ROI edge gate "
      f"in BOTH folds (ROI>0, date & gid CI>0, full-family BH q<=0.05, n_days>=14): "
      f"{gs['n_roi_edge_both_folds']}.")
    A(f"- Keys beating their own unconditioned complement on BOTH ROI AND h_crit in "
      f"BOTH folds (clustered CI + full-family BH q<=0.05): "
      f"{gs['n_beat_roi_and_hcrit_both_folds']}.")
    A(f"- Keys also beating baseline on dLogW/day in BOTH folds: "
      f"{gs['n_beat_all_incl_dlogw_both_folds']}.\n")
    A('### Top gate rows (sorted by F1/F2 min ROI, best 15)\n')
    rows = [r for r in P['gate_rows']
            if r.get('F1_roi') is not None and r.get('F2_roi') is not None]
    rows.sort(key=lambda r: min(r['F1_roi'], r['F2_roi']), reverse=True)
    A('| K | tuple | tercile | regime | F1 n | F1 ROI [date/gid CI] | F1 h_crit | '
      'F1 dLogW | F2 n | F2 ROI [date/gid CI] | F2 h_crit | F2 dLogW | beat ROI+hcrit |')
    A('|---|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---|')
    for r in rows[:15]:
        A(f"| {r['K']} | {r['stat_tuple']} | {r['tercile']} | {r['regime']} | "
          f"{r['F1_n']} | {pct(r['F1_roi'])} {fmt_ci(r['F1_roi_date_ci'])} "
          f"{fmt_ci(r['F1_roi_gid_ci'])} | {r['F1_h_crit']:.3f} | "
          f"{r['F1_dlogw_day']:+.4f} | {r['F2_n']} | {pct(r['F2_roi'])} "
          f"{fmt_ci(r['F2_roi_date_ci'])} {fmt_ci(r['F2_roi_gid_ci'])} | "
          f"{r['F2_h_crit']:.3f} | {r['F2_dlogw_day']:+.4f} | "
          f"{r['beat_roi_and_hcrit_both_folds']} |")
    A('')

    A('## 5. Multiplicity\n')
    mp = P['multiplicity']
    A(f"- Full family size: {mp['full_family_size']} tests (cell ROI & dLogW + paired "
      f"comparison ROI/h_crit/L/dLogW across F1 & F2).")
    A(f"- BH q<=0.05: {mp['full_family_bh_05']}; Holm <=0.05: "
      f"{mp['full_family_holm_05']}; min BH q={mp['min_bh_full']}; min Holm p="
      f"{mp['min_holm_full']}; min raw p={mp['min_p_full']}.\n")

    A('## 6. Mechanism: within-minutes shooting vs minutes-shock lift\n')
    A('FBQ-299 decomposition: L_within = population-weighted conditional lift by '
      'realized-minutes decile (prior dates only); L_minutes_shock = L - L_within.\n')
    A('| regime | fold | cells | rows | wmean L | wmean L_within | wmean L_shock | '
      'wmean ROI | wmean h_crit | wmean dLogW |')
    A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for m in P['mechanism_summary_by_regime']:
        A(f"| {m['regime']} | {m['fold']} | {m['n_cells']} | {m['n_rows']} | "
          f"{m['wmean_L']:.3f} | {m['wmean_L_within']:.3f} | "
          f"{m['wmean_L_shock']:+.3f} | {pct(m['wmean_roi'])} | "
          f"{m['wmean_hcrit']:.3f} | {m['wmean_dlogw_day']:+.4f} |")
    A('')
    A('### Does blowout/B2B raise the minutes-shock term? (pooled weighted mean)\n')
    for k, v in P['minutes_shock_shift'].items():
        A(f"- {k}: F1 group L_shock={v['F1']['group_L_shock']} vs other="
          f"{v['F1']['other_L_shock']}; F2 group L_shock={v['F2']['group_L_shock']} "
          f"vs other={v['F2']['other_L_shock']}")
    A('')

    A('## 7. F3 Dec-2026 zero-refit real-ask sanity check\n')
    A(P['f3_note'] + '\n')
    mid_f3 = [c for c in P['f3_cells'] if c['band'] == 'mid']
    A(f"- F3 mid-band cells: {len(mid_f3)}; evaluated: "
      f"{sum(1 for c in mid_f3 if not c.get('insufficient'))}; "
      f"insufficient/TOO SHORT: "
      f"{sum(1 for c in mid_f3 if c.get('insufficient'))}.")
    hi_eval = [c for c in P['f3_cells'] if c['band'] == 'high'
               and not c.get('insufficient')]
    if hi_eval:
        A('- F3 high-band context (not the primary mid-band target, all negative '
          'in FBQ-308; shown for completeness):')
        A('| K | tuple | tercile | regime | n | n_days | ROI@0.7705 | h_crit |')
        A('|---|---|---|---|---:|---:|---:|---:|')
        for c in hi_eval[:20]:
            A(f"| {c['K']} | {c['stat_tuple']} | {c['tercile']} | {c.get('regime')} | "
              f"{c['n']} | {c['n_days']} | {pct(c['roi'])} | {c['h_crit_taker']:.3f} |")
    A('')

    A('## 8. Limitations & data notes\n')
    A('- Spread input is a pre-game team-rating proxy (`spread_proxy_home = '
      'rating_home - rating_away`), NOT a closing Vegas spread; its correlation '
      'with realized margin is ~0.44, so R1 bins are noisy relative to true closing '
      'spreads (same limitation as SLQ-015).')
    A('- Team implied total is a proxy: sum of closing median player_points prop '
      'lines per team from `odds_hist.db` (read-only); no team total_line exists in '
      '`fs_nba_base.parquet` or `fs_parlay_legs.parquet` (f_total is 100% null).')
    A('- Historical legs use the same injected NBA real-ask gap pool as FBQ-308/310 '
      '(synthetic-ask caveat applies; F3 uses real Kalshi asks but lacks regime '
      'features).')
    A('- dLogW/day uses a fixed 1% bankroll fraction per ticket at taker fee and '
      'H=0.7705, divided by all test-season NBA dates (volume loss penalized).')
    A('- No same-player multi-leg RFQ fills exist in the real Kalshi ledger; the H '
      'grid is a stress sweep, not an empirically calibrated same-player haircut.\n')

    A('## 9. Key observations\n')
    A('- B2B raises raw ROI but loses on volume/compounding: K=4 T3_high r3_b2b '
      'F1 n=178 ROI +67.39%, F2 n=169 ROI +89.92%, but diff ROI BH q>0.05 and '
      'dLogW/day +0.0068/+0.0091 vs rested complement +0.0604/+0.0445.')
    A('- Slow pace (r1_pace_slow) is the closest directional near-miss: 5 keys '
      'favorable point direction on ROI and h_crit in both folds, but none reaches '
      'both-cluster CI>0 in both folds or BH q<=0.05, and F2 dLogW diff is negative.')
    A('- B2B/blowout do not boost the minutes-shock term; B2B L_shock is +0.014 F1 '
      'and -0.002 F2 vs other +0.017/+0.014. Higher B2B L is within-minutes shooting.')
    A('- 0/208 regime keys beat their own complement on both ROI and h_crit (both-fold '
      'CI + full-family BH q<=0.05); only 3 r3_rested cells beat on dLogW by volume.')
    A('- F3 Dec-2026: all 18 cells TOO SHORT/insufficient (mid n=1-3; high n=88-148 '
      'but n_days=10-12<14); R1-R3 features unavailable in forward panel.\n')
    A('## 10. Conclusion\n')
    if P['verdict'] == 'NO EDGE':
        A('No pre-game game-environment or minutes-risk regime cell beats the '
          'unconditioned FBQ-308 mid-band shooting-coupled NO cluster baseline on '
          'both ROI and h_crit (and on dLogW/day) in BOTH F1 and F2 after '
          'date/game-clustered CIs and full-family BH/Holm correction. Consistent '
          'with FBQ-298 and SLQ-015, regime conditioning fragments an already '
          'narrow mid-band sample. The unconditioned FBQ-308 T3_high mid-band '
          'K=2..4 NO clusters remain the baseline structure.')
    else:
        A(f"Verdict {P['verdict']}: see gate_rows for the surviving regime cell(s). "
          'Treat as conditional on the spread/team-total proxy limitations above.')
    out_md = HERE / \
        'slq027_shooting_coupled_no_clusters_game_environment_regime_filter.md'
    out_md.write_text('\n'.join(L))


if __name__ == '__main__':
    main()
