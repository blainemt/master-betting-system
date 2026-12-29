#!/usr/bin/env python3
"""FBQ-330: Cross-Player Teammate-Spillover Substitutes for FBQ-308/310
Shooting-NO Clusters (High-3PA Wing PTS+3PM NO x Primary PG AST NO) vs
Kalshi RFQ Cross-Player Haircut (H~0.618).

Research only. Read-only inputs:
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl (and referenced legs_file JSON, read-only)
No SQLite DB is opened. No live models/daemons/recorders/APIs/bets/secrets
are touched. Outputs only inside research/freebuff_runs/. No raw row-level
prediction dumps are written.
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
STUDY = 'FBQ-330'
SEED = 330
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.618
H_GRID = [0.55, 0.618, 0.70, 0.7705, 0.85, 1.00]
BAD_MMDD = {'11-28', '11-29'}
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}
HC_GRID = np.round(np.linspace(0.10, 2.50, 241), 4)
BASE2KALSHI = {
    'ATL': 'ATL', 'BKN': 'BKN', 'BOS': 'BOS', 'CHA': 'CHA', 'CHI': 'CHI',
    'CLE': 'CLE', 'DAL': 'DAL', 'DEN': 'DEN', 'DET': 'DET', 'GS': 'GSW',
    'HOU': 'HOU', 'IND': 'IND', 'LAC': 'LAC', 'LAL': 'LAL', 'MEM': 'MEM',
    'MIA': 'MIA', 'MIL': 'MIL', 'MIN': 'MIN', 'NO': 'NOP', 'NY': 'NYK',
    'OKC': 'OKC', 'ORL': 'ORL', 'PHI': 'PHI', 'PHX': 'PHX', 'POR': 'POR',
    'SA': 'SAS', 'SAC': 'SAC', 'TOR': 'TOR', 'UTAH': 'UTA', 'WSH': 'WAS',
}
KALSHI_CODES = set(BASE2KALSHI.values())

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


def cluster_counts(clusters, seed):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    return codes, ncl, counts


def cost_at_H(pa, H, coef):
    c = pa / H
    return c + fee(c, coef)


def hcrit_point(pa, hit, coef):
    mh = float(np.mean(hit))
    if mh <= 0:
        return None
    lo, hi = 1e-4, 1e6
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        c = pa / mid
        if float(np.mean(c + fee(c, coef))) <= mh:
            hi = mid
        else:
            lo = mid
    return float(hi)


def hcrit_from_costgrid(T_cost, T_hit, grid=HC_GRID):
    cond = T_cost <= T_hit[:, None]
    has = cond.any(axis=1)
    idx = cond.argmax(axis=1)
    out = grid[idx].astype(float)
    out[~has] = np.nan
    return out


def rows_arrays(rows):
    return {
        'hit': np.asarray([r['hit'] for r in rows], float),
        'prod_p': np.asarray([r['prod_p'] for r in rows], float),
        'prod_ask': np.asarray([r['prod_ask'] for r in rows], float),
        'dates': np.asarray([r['date'] for r in rows], dtype=str),
        'gids': np.asarray([r['gid'] for r in rows], dtype=str),
    }


def eval_cell(rows, coef=TAKER, seed=SEED):
    n = len(rows)
    if n < MIN_N:
        return {'n': int(n), 'insufficient': True}
    arr = rows_arrays(rows)
    hit, pp, pa = arr['hit'], arr['prod_p'], arr['prod_ask']
    dates, gids = arr['dates'], arr['gids']
    cp = cost_at_H(pa, H_PRIMARY, coef)
    out = {
        'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'P_joint': float(hit.mean()),
        'independence_baseline': float(pp.mean()),
        'L': float(hit.mean() / max(pp.mean(), 1e-12)),
        'roi': float((hit.sum() - cp.sum()) / max(cp.sum(), 1e-12)),
        'h_crit_taker': hcrit_point(pa, hit, TAKER),
        'h_crit_maker': hcrit_point(pa, hit, MAKER),
        'roi_at_H_taker': {str(H): float((hit.sum() - cost_at_H(pa, H, TAKER).sum()) /
                                        max(cost_at_H(pa, H, TAKER).sum(), 1e-12))
                           for H in H_GRID},
        'roi_at_H_maker': {str(H): float((hit.sum() - cost_at_H(pa, H, MAKER).sum()) /
                                        max(cost_at_H(pa, H, MAKER).sum(), 1e-12))
                           for H in H_GRID},
    }
    cg = pa[:, None] / HC_GRID[None, :]
    cost_grid = cg + fee(cg, TAKER)
    for scheme, clusters, off in [('date', dates, 0), ('gid', gids, 17)]:
        codes, ncl, counts = cluster_counts(clusters, seed + off)
        S = np.column_stack([
            np.bincount(codes, weights=hit, minlength=ncl),
            np.bincount(codes, weights=cp, minlength=ncl),
            np.bincount(codes, weights=pp, minlength=ncl),
        ])
        T = counts @ S
        roi_b = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        L_b = T[:, 0] / np.maximum(T[:, 2], 1e-12)
        Scg = np.zeros((ncl, len(HC_GRID)))
        np.add.at(Scg, codes, cost_grid)
        Tcg = counts @ Scg
        hc_b = hcrit_from_costgrid(Tcg, T[:, 0])
        hc_b = hc_b[np.isfinite(hc_b)]
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                    float(np.percentile(roi_b, 97.5))]
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'h_crit_taker_{scheme}_ci'] = (
            [float(np.percentile(hc_b, 2.5)), float(np.percentile(hc_b, 97.5))]
            if len(hc_b) else None)
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def eval_compare(rowsA, rowsB, coef=TAKER, seed=SEED):
    nA, nB = len(rowsA), len(rowsB)
    if nA < MIN_N or nB < MIN_N:
        return {'sufficient': False, 'n_A': int(nA), 'n_B': int(nB)}
    A, Bg = rows_arrays(rowsA), rows_arrays(rowsB)
    out = {'sufficient': True, 'n_A': int(nA), 'n_B': int(nB)}

    def point(D):
        cp = cost_at_H(D['prod_ask'], H_PRIMARY, coef)
        roi = float((D['hit'].sum() - cp.sum()) / max(cp.sum(), 1e-12))
        hc = hcrit_point(D['prod_ask'], D['hit'], coef)
        L = float(D['hit'].mean() / max(D['prod_p'].mean(), 1e-12))
        return roi, hc, L

    roiA, hcA, LA = point(A)
    roiB, hcB, LB = point(Bg)
    out.update({
        'A_roi': roiA, 'B_roi': roiB, 'diff_roi': float(roiA - roiB),
        'A_hcrit': hcA, 'B_hcrit': hcB,
        'diff_hcrit': None if (hcA is None or hcB is None) else float(hcA - hcB),
        'A_L': LA, 'B_L': LB, 'diff_L': float(LA - LB),
        'A_P_joint': float(A['hit'].mean()),
        'B_P_joint': float(Bg['hit'].mean()),
        'A_baseline': float(A['prod_p'].mean()),
        'B_baseline': float(Bg['prod_p'].mean()),
    })
    isA = np.concatenate([np.ones(nA, bool), np.zeros(nB, bool)])
    hit = np.concatenate([A['hit'], Bg['hit']]).astype(float)
    pp = np.concatenate([A['prod_p'], Bg['prod_p']]).astype(float)
    pa = np.concatenate([A['prod_ask'], Bg['prod_ask']]).astype(float)
    cp = cost_at_H(pa, H_PRIMARY, coef)
    cg = pa[:, None] / HC_GRID[None, :]
    cost_grid = cg + fee(cg, TAKER)
    m = isA.astype(float)
    mb = (~isA).astype(float)
    for scheme, clA, clB, off in [('date', A['dates'], Bg['dates'], 0),
                                  ('gid', A['gids'], Bg['gids'], 23)]:
        all_cl = np.concatenate([clA.astype(str), clB.astype(str)])
        codes, ncl, counts = cluster_counts(all_cl, seed + off)
        S = np.column_stack([
            np.bincount(codes, weights=hit * m, minlength=ncl),
            np.bincount(codes, weights=cp * m, minlength=ncl),
            np.bincount(codes, weights=pp * m, minlength=ncl),
            np.bincount(codes, weights=hit * mb, minlength=ncl),
            np.bincount(codes, weights=cp * mb, minlength=ncl),
            np.bincount(codes, weights=pp * mb, minlength=ncl),
        ])
        T = counts @ S
        roiA_b = (T[:, 0] - T[:, 1]) / np.maximum(T[:, 1], 1e-12)
        roiB_b = (T[:, 3] - T[:, 4]) / np.maximum(T[:, 4], 1e-12)
        d_roi = roiA_b - roiB_b
        LA_b = T[:, 0] / np.maximum(T[:, 2], 1e-12)
        LB_b = T[:, 3] / np.maximum(T[:, 5], 1e-12)
        d_L = LA_b - LB_b
        ScgA = np.zeros((ncl, len(HC_GRID)))
        ScgB = np.zeros((ncl, len(HC_GRID)))
        np.add.at(ScgA, codes, cost_grid * m[:, None])
        np.add.at(ScgB, codes, cost_grid * mb[:, None])
        TcgA = counts @ ScgA
        TcgB = counts @ ScgB
        hcA_b = hcrit_from_costgrid(TcgA, T[:, 0])
        hcB_b = hcrit_from_costgrid(TcgB, T[:, 3])
        d_hc = hcA_b - hcB_b
        for key, dd in [('roi', d_roi), ('hcrit', d_hc), ('L', d_L)]:
            dd = dd[np.isfinite(dd)]
            if len(dd) == 0:
                out[f'diff_{key}_{scheme}_ci'] = None
                out[f'p_{scheme}_{key}'] = 1.0
                continue
            out[f'diff_{key}_{scheme}_ci'] = [
                float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]
            if key == 'hcrit':
                out[f'p_{scheme}_{key}'] = float((1.0 + np.sum(dd >= 0)) / (len(dd) + 1.0))
            else:
                out[f'p_{scheme}_{key}'] = float((1.0 + np.sum(dd <= 0)) / (len(dd) + 1.0))
        out[f'n_clusters_{scheme}'] = int(ncl)
    for key in ['roi', 'hcrit', 'L']:
        out[f'p_max_{key}'] = float(max(out.get(f'p_date_{key}', 1.0),
                                        out.get(f'p_gid_{key}', 1.0)))
        dv = out[f'diff_{key}']
        ci_d = out.get(f'diff_{key}_date_ci')
        ci_g = out.get(f'diff_{key}_gid_ci')
        if key == 'hcrit':
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv < 0 and ci_d is not None and ci_g is not None
                and ci_d[1] < 0 and ci_g[1] < 0)
        else:
            out[f'beats_ci_both_{key}'] = bool(
                dv is not None and dv > 0 and ci_d is not None and ci_g is not None
                and ci_d[0] > 0 and ci_g[0] > 0)
    return out


def load_hist():
    legs = pd.read_parquet(HERE / 'fs_parlay_legs.parquet')
    nba = legs[(legs.sport == 'NBA') & (legs.alt_dist == 0) &
               (legs.side == 'NO') &
               legs.market.isin(['pts', 'reb', 'ast', 'tpm'])].copy()
    nba['gid'] = nba.gid.astype(str)
    nba['date'] = nba.date.astype(str)
    nba['player_l'] = nba.entity.str.strip().str.lower()
    nba['mmdd'] = nba.date.str[5:10]
    n_before = len(nba)
    nba = nba[~nba.mmdd.isin(BAD_MMDD)].copy()
    n_excl = n_before - len(nba)
    nba = nba[np.isfinite(nba.fair) & np.isfinite(nba.ask) &
              np.isfinite(nba.hit) & np.isfinite(nba.actual)].copy()

    base = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    base['gid'] = base.gid.astype(str)
    base['player_l'] = base.player.str.strip().str.lower()
    base_u = base.drop_duplicates(['gid', 'player_l'])[
        ['gid', 'player_l', 'team', 'opp', 'pace_game']]
    dvp = base[base.stat == 'tpm'][['gid', 'player_l', 'dvp_posg_tpm']].drop_duplicates(
        ['gid', 'player_l'])
    m = nba.merge(base_u, on=['gid', 'player_l'], how='left')
    m = m.merge(dvp, on=['gid', 'player_l'], how='left')
    n_unmatched = int(m.team.isna().sum())
    assert n_unmatched == 0, f'unmatched historical legs: {n_unmatched}'

    idxcols = ['gid', 'player_l', 'date', 'season', 'team', 'opp',
               'pace_game', 'dvp_posg_tpm']
    pv = m.pivot_table(index=idxcols, columns='market', values='fair',
                       aggfunc='first').add_prefix('p_')
    av = m.pivot_table(index=idxcols, columns='market', values='ask',
                       aggfunc='first').add_prefix('a_')
    hv = m.pivot_table(index=idxcols, columns='market', values='hit',
                       aggfunc='first').add_prefix('h_')
    act = m.pivot_table(index=['gid', 'player_l', 'date', 'season', 'team'],
                        columns='market', values='actual', aggfunc='first').reset_index()
    g = (act.groupby(['player_l', 'date'], as_index=False)
         .agg(pts=('pts', 'sum'), tpm=('tpm', 'sum'), ast=('ast', 'sum'),
              gid=('gid', 'first'), team=('team', 'first'),
              season=('season', 'first'))
         .sort_values(['player_l', 'date']).reset_index(drop=True))
    for c in ['pts', 'tpm', 'ast']:
        g['c_' + c] = g.groupby('player_l')[c].cumsum() - g[c]
    g['nprior'] = g.groupby('player_l').cumcount()
    g['share'] = 3.0 * g['c_tpm'] / g['c_pts'].clip(lower=1.0)
    g['astpg'] = g['c_ast'] / g['nprior'].replace(0, np.nan)
    g.loc[g.nprior < 5, ['share', 'astpg']] = np.nan
    latest = g.sort_values(['player_l', 'date']).groupby('player_l').tail(1)
    last_share = latest.set_index('player_l')['share'].to_dict()
    last_astpg = latest.set_index('player_l')['astpg'].to_dict()
    last_team = (base.sort_values('date_et').groupby('player_l').tail(1)
                 .set_index('player_l')['team'].to_dict())

    pf = pd.concat([pv, av, hv], axis=1).reset_index()
    pf = pf.merge(g[['gid', 'player_l', 'share', 'astpg', 'nprior']],
                  on=['gid', 'player_l'], how='left')
    dvp_act = base[base.stat == 'tpm'][['season', 'dvp_posg_tpm', 'actual']].dropna().copy()
    dvp_act['actual3pm'] = pd.to_numeric(dvp_act.actual, errors='coerce')
    dvp_act = dvp_act.dropna(subset=['dvp_posg_tpm', 'actual3pm'])
    dvp_corr = {
        str(sn): {'n': int(len(gr)), 'corr_dvp_vs_actual_tpm':
                  float(gr.dvp_posg_tpm.corr(gr.actual3pm))}
        for sn, gr in dvp_act.groupby('season')
    }
    dvp_corr['pooled'] = {
        'n': int(len(dvp_act)),
        'corr_dvp_vs_actual_tpm': float(dvp_act.dvp_posg_tpm.corr(dvp_act.actual3pm)),
    }
    return {
        'legs_raw_rows': int(len(legs)),
        'rows_after_filters': int(len(m)),
        'nov28_29_excluded': int(n_excl),
        'n_player_games': int(len(pf)),
        'seasons': {str(k): int(v) for k, v in pd.Series(m.season).value_counts().items()},
        'dvp_posg_tpm_actual_tpm_corr': dvp_corr,
        'last_share': last_share,
        'last_astpg': last_astpg,
        'last_team': last_team,
        'player_game_causal': g,
    }, pf


def tercile_edges(g, train_seasons):
    x = g.loc[g.season.isin(train_seasons) & g.share.notna(), 'share'].to_numpy(float)
    e1, e2 = np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])
    return float(e1), float(e2)


def assign_tercile(share, e1, e2):
    out = np.full(len(share), None, dtype=object)
    ok = np.isfinite(share)
    out[ok & (share <= e1)] = 'T1_low'
    out[ok & (share > e1) & (share <= e2)] = 'T2_mid'
    out[ok & (share > e2)] = 'T3_high'
    return out


def pack_ticket(j, pcols, acols, hcols, date_col):
    P = j[pcols].to_numpy(float)
    A = j[acols].to_numpy(float)
    H = j[hcols].to_numpy(float)
    ok = np.isfinite(P).all(1) & np.isfinite(A).all(1) & np.isfinite(H).all(1)
    rows = []
    hit = np.prod(H[ok], axis=1)
    pp = np.prod(P[ok], axis=1)
    pa = np.prod(A[ok], axis=1)
    dates = j[date_col].astype(str).to_numpy()[ok]
    gids = j['gid'].astype(str).to_numpy()[ok]
    for i in range(len(hit)):
        rows.append({
            'hit': float(hit[i]), 'prod_p': float(pp[i]),
            'prod_ask': float(pa[i]), 'date': str(dates[i]),
            'gid': str(gids[i]),
        })
    return rows


def build_fold_tickets(pf, g, fold, e1, e2, pace_cut, dvp_cut):
    test_season = FOLDS[fold]['test']
    te = pf[pf.season == test_season].copy()
    te['terc'] = assign_tercile(te.share.to_numpy(float), e1, e2)
    prim = (te[te.p_ast.notna() & np.isfinite(te.astpg)]
            .sort_values(['gid', 'team', 'astpg', 'player_l'],
                         ascending=[True, True, False, True])
            .groupby(['gid', 'team']).head(1))
    pm = prim.set_index(['gid', 'team'])['player_l'].to_dict()
    te['is_pg'] = [pm.get((gi, ti)) == p
                   for gi, ti, p in zip(te.gid, te.team, te.player_l)]
    wcols = ['gid', 'date', 'team', 'player_l', 'terc', 'pace_game',
             'dvp_posg_tpm', 'p_pts', 'p_tpm', 'a_pts', 'a_tpm',
             'h_pts', 'h_tpm']
    pgcols = ['gid', 'team', 'player_l', 'p_ast', 'a_ast', 'h_ast']
    pg = te[te.is_pg & te.p_ast.notna()][pgcols].copy()

    def wings(tname):
        return te[te.terc == tname][wcols].copy()

    def pair_a(w, stat):
        j = w.merge(pg, on=['gid', 'team'], suffixes=('_w', '_pg'))
        j = j[j.player_l_w != j.player_l_pg]
        return pack_ticket(j,
                           ['p_' + stat, 'p_ast'],
                           ['a_' + stat, 'a_ast'],
                           ['h_' + stat, 'h_ast'], 'date')

    def pair_a_coupled(w):
        j = w.merge(pg, on=['gid', 'team'], suffixes=('_w', '_pg'))
        j = j[j.player_l_w != j.player_l_pg]
        return pack_ticket(j,
                           ['p_pts', 'p_tpm', 'p_ast'],
                           ['a_pts', 'a_tpm', 'a_ast'],
                           ['h_pts', 'h_tpm', 'h_ast'], 'date')

    def two_wings(w, cond=None):
        if cond is not None:
            w = w[cond(w)]
        j = w.merge(w, on=['gid', 'team'], suffixes=('_1', '_2'))
        j = j[j.player_l_1 < j.player_l_2]
        return j

    def pair_b(j, pcols, acols=None, hcols=None):
        acols = acols or [c.replace('p_', 'a_', 1) for c in pcols]
        hcols = hcols or [c.replace('p_', 'h_', 1) for c in pcols]
        return pack_ticket(j, pcols, acols, hcols, 'date_1')

    def bundle_c(w, stats):
        j = w.merge(w, on=['gid', 'team'], suffixes=('_1', '_2'))
        j = j[j.player_l_1 < j.player_l_2]
        j = j.merge(pg, on=['gid', 'team'])
        j = j[(j.player_l != j.player_l_1) & (j.player_l != j.player_l_2)]
        if stats == 'pts3':
            pcols = ['p_pts_1', 'p_pts_2', 'p_ast']
        elif stats == 'tpm3':
            pcols = ['p_tpm_1', 'p_tpm_2', 'p_ast']
        elif stats == 'ext5':
            pcols = ['p_pts_1', 'p_tpm_1', 'p_pts_2', 'p_tpm_2', 'p_ast']
        else:
            raise ValueError(stats)
        acols = [c.replace('p_', 'a_', 1) for c in pcols]
        hcols = [c.replace('p_', 'h_', 1) for c in pcols]
        return pack_ticket(j, pcols, acols, hcols, 'date_1')

    wh = wings('T3_high')
    wl = wings('T1_low')
    fams = {}
    fams['A_pts_T3'] = (2, pair_a(wh, 'pts'))
    fams['A_tpm_T3'] = (2, pair_a(wh, 'tpm'))
    fams['A_cpl_T3'] = (3, pair_a_coupled(wh))
    jb_pts_h = two_wings(wh)
    jb_tpm_h = two_wings(wh)
    jb_b4_h = two_wings(wh)
    fams['B_pts_T3'] = (2, pair_b(jb_pts_h, ['p_pts_1', 'p_pts_2']))
    fams['B_tpm_T3'] = (2, pair_b(jb_tpm_h, ['p_tpm_1', 'p_tpm_2']))
    b4_pcols = ['p_pts_1', 'p_tpm_1', 'p_pts_2', 'p_tpm_2']
    fams['B4_T3'] = (4, pair_b(jb_b4_h, b4_pcols))
    fams['C_pts3_T3'] = (3, bundle_c(wh, 'pts3'))
    fams['C_tpm3_T3'] = (3, bundle_c(wh, 'tpm3'))
    fams['C_ext5_T3'] = (5, bundle_c(wh, 'ext5'))
    jb_lowpace = two_wings(wh, lambda w: w.pace_game <= pace_cut)
    fams['B4_T3_lowpace'] = (4, pair_b(jb_lowpace, b4_pcols))
    jj = two_wings(wh)
    jj_tough = jj[(0.5 * (jj.dvp_posg_tpm_1 + jj.dvp_posg_tpm_2)) <= dvp_cut]
    fams['B4_T3_tough3'] = (4, pair_b(jj_tough, b4_pcols))
    jj_lp_tough = jj[(jj.pace_game_1 <= pace_cut) |
                     (0.5 * (jj.dvp_posg_tpm_1 + jj.dvp_posg_tpm_2) <= dvp_cut)]
    fams['B4_T3_union'] = (4, pair_b(jj_lp_tough, b4_pcols))
    jb_low = two_wings(wl)
    fams['B4_T1'] = (4, pair_b(jb_low, b4_pcols))
    fams['C_ext5_T1'] = (5, bundle_c(wl, 'ext5'))
    return te, fams, prim


def sample_stacks(rows, C, n_per_date, seed):
    rng = np.random.default_rng(seed)
    by_date = {}
    for i, r in enumerate(rows):
        by_date.setdefault(r['date'], {}).setdefault(r['gid'], []).append(i)
    out = []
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
            pick_g = rng.choice(len(gids), size=C, replace=False)
            picks = sorted(int(rng.choice(groups[gids[g]])) for g in pick_g)
            key = tuple(picks)
            if key in seen:
                continue
            seen.add(key)
            sel = [rows[j] for j in picks]
            out.append({
                'gid': str(min(r['gid'] for r in sel)),
                'date': d,
                'hit': float(np.prod([r['hit'] for r in sel])),
                'prod_p': float(np.prod([r['prod_p'] for r in sel])),
                'prod_ask': float(np.prod([r['prod_ask'] for r in sel])),
            })
            got += 1
    return out


def calibrate_haircut():
    path = ROOT / 'data' / 'real_kalshi_combos.jsonl'
    recs = []
    n_lines = 0
    if not path.exists():
        return {'available': False, 'note': 'file missing'}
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
                asks, players, games = [], [], []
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
                    gm = lg.get('game') or lg.get('event') or lg.get('gid')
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
                single = bool(game_known and len(set(games)) == 1)
                recs.append({
                    'tag': o.get('tag'), 'source': o.get('source'),
                    'n_legs': len(lg_list), 'price': float(price),
                    'prod_ask': float(prod), 'H': float(prod / price),
                    'known_players': bool(known), 'same_player': same,
                    'game_known': bool(game_known), 'single_game': single,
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
    cross_same_game = [r for r in cross if r['single_game']]
    cross_cross_game = [r for r in cross if r['game_known'] and not r['single_game']]
    cross_game_unknown = [r for r in cross if not r['game_known']]
    return {
        'available': True,
        'source': 'data/real_kalshi_combos.jsonl (read-only) + referenced legs files',
        'n_jsonl_lines': int(n_lines),
        'n_usable_combo_records': int(len(recs)),
        'haircut_definition': 'H = product(side leg ask prices) / combo fill price; cost = prod_ask / H + fee',
        'same_player_empirical': stats_of(same),
        'cross_player_empirical': stats_of(cross),
        'unknown_player_classification': stats_of(unknown),
        'cross_player_same_game': stats_of(cross_same_game),
        'cross_player_cross_game': stats_of(cross_cross_game),
        'cross_player_game_unknown': stats_of(cross_game_unknown),
        'single_game_all_players': stats_of([r for r in recs if r['single_game']]),
        'cross_game_all_players': stats_of([r for r in recs if r['game_known'] and not r['single_game']]),
        'same_player_fill_count': int(len(same)),
        'note': ('No same-player multi-leg fills are present in the real Kalshi fill ledger. '
                 'Cross-player fills include only one same-game record (H=0.9973, 4 legs) and '
                 'the rest are cross-game or game-unknown, so the same-game cross-player H '
                 'distribution is thin; the empirical cross-player median H~0.618 is the '
                 'reference haircut.'),
    }


def parse_gid_teams(gid):
    s = str(gid)
    tail = s[7:]
    for i in range(2, len(tail) - 1):
        a, b = tail[:i], tail[i:]
        if a in KALSHI_CODES and b in KALSHI_CODES:
            return a, b
    return None


def build_f3(meta_hist, f2_edges):
    f = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet')
    f['date'] = f.date.astype(str)
    f['gid'] = f.gid.astype(str)
    f = f[~f.date.str[5:10].isin(BAD_MMDD)].copy()
    nba = f[(f.sport == 'NBA') & (f.date >= '2026-12-01') &
            (f.alt_dist == 0) & (f.side == 'NO') &
            f.market.isin(list(FWD_MAP.keys()))].copy()
    nba['stat'] = nba.market.map(FWD_MAP)
    nba['player_l'] = nba.player_key.astype(str).str.strip().str.lower()
    nba = nba[np.isfinite(nba.ask) & np.isfinite(nba.f_p_model) &
              np.isfinite(nba.hit)].copy()
    nba['team_inf'] = None
    last_team = meta_hist['last_team']
    for i, r in nba.iterrows():
        parsed = parse_gid_teams(r.gid)
        if parsed is None:
            continue
        tcode = BASE2KALSHI.get(last_team.get(r.player_l))
        if tcode in parsed:
            nba.at[i, 'team_inf'] = tcode
    nba['share'] = nba.player_l.map(meta_hist['last_share'])
    nba['astpg'] = nba.player_l.map(meta_hist['last_astpg'])
    e1, e2 = f2_edges
    nba['terc'] = assign_tercile(nba.share.to_numpy(float), e1, e2)
    prim = (nba[nba.stat == 'ast'].dropna(subset=['team_inf'])
            .loc[lambda d: np.isfinite(d.astpg)]
            .sort_values(['gid', 'team_inf', 'astpg', 'player_l'],
                         ascending=[True, True, False, True])
            .groupby(['gid', 'team_inf']).head(1))
    pm = prim.set_index(['gid', 'team_inf'])['player_l'].to_dict()
    nba['is_pg'] = [pm.get((gi, ti)) == p
                    for gi, ti, p in zip(nba.gid, nba.team_inf, nba.player_l)]
    d = nba.sort_values(['gid', 'player_l', 'stat']).copy()
    pv = d.pivot_table(index=['gid', 'player_l', 'date', 'team_inf', 'terc', 'is_pg'],
                       columns='stat', values='f_p_model', aggfunc='first').add_prefix('p_')
    av = d.pivot_table(index=['gid', 'player_l', 'date', 'team_inf', 'terc', 'is_pg'],
                       columns='stat', values='ask', aggfunc='first').add_prefix('a_')
    hv = d.pivot_table(index=['gid', 'player_l', 'date', 'team_inf', 'terc', 'is_pg'],
                       columns='stat', values='hit', aggfunc='first').add_prefix('h_')
    pf = pd.concat([pv, av, hv], axis=1).reset_index()
    pf = pf.rename(columns={'team_inf': 'team'})
    pf['player_l'] = pf.player_l
    te = pf.copy()
    wcols = ['gid', 'date', 'team', 'player_l', 'terc',
             'p_pts', 'p_tpm', 'a_pts', 'a_tpm', 'h_pts', 'h_tpm']
    pg = te[te.is_pg & te.p_ast.notna()][
        ['gid', 'team', 'player_l', 'p_ast', 'a_ast', 'h_ast']].copy()
    wh = te[(te.terc == 'T3_high') & te.team.notna()][wcols].copy()
    out = {}

    def add(name, K, rows):
        out[name] = {'K': int(K), 'rows': rows}

    def pa(stat):
        j = wh.merge(pg, on=['gid', 'team'], suffixes=('_w', '_pg'))
        j = j[j.player_l_w != j.player_l_pg]
        return pack_ticket(j, ['p_' + stat, 'p_ast'],
                           ['a_' + stat, 'a_ast'],
                           ['h_' + stat, 'h_ast'], 'date')

    def pac():
        j = wh.merge(pg, on=['gid', 'team'], suffixes=('_w', '_pg'))
        j = j[j.player_l_w != j.player_l_pg]
        return pack_ticket(j, ['p_pts', 'p_tpm', 'p_ast'],
                           ['a_pts', 'a_tpm', 'a_ast'],
                           ['h_pts', 'h_tpm', 'h_ast'], 'date')

    def tw():
        j = wh.merge(wh, on=['gid', 'team'], suffixes=('_1', '_2'))
        return j[j.player_l_1 < j.player_l_2]

    jb = tw()
    b4cols = ['p_pts_1', 'p_tpm_1', 'p_pts_2', 'p_tpm_2']
    add('A_pts_T3', 2, pa('pts'))
    add('A_tpm_T3', 2, pa('tpm'))
    add('A_cpl_T3', 3, pac())
    add('B_pts_T3', 2, pack_ticket(jb, ['p_pts_1', 'p_pts_2'],
                                   ['a_pts_1', 'a_pts_2'],
                                   ['h_pts_1', 'h_pts_2'], 'date_1'))
    add('B_tpm_T3', 2, pack_ticket(jb, ['p_tpm_1', 'p_tpm_2'],
                                   ['a_tpm_1', 'a_tpm_2'],
                                   ['h_tpm_1', 'h_tpm_2'], 'date_1'))
    add('B4_T3', 4, pack_ticket(jb, b4cols,
                                ['a_pts_1', 'a_tpm_1', 'a_pts_2', 'a_tpm_2'],
                                ['h_pts_1', 'h_tpm_1', 'h_pts_2', 'h_tpm_2'], 'date_1'))

    def bundle(stats):
        j = tw().merge(pg, on=['gid', 'team'])
        j = j[(j.player_l != j.player_l_1) & (j.player_l != j.player_l_2)]
        if stats == 'pts3':
            pcols = ['p_pts_1', 'p_pts_2', 'p_ast']
        elif stats == 'tpm3':
            pcols = ['p_tpm_1', 'p_tpm_2', 'p_ast']
        elif stats == 'ext5':
            pcols = ['p_pts_1', 'p_tpm_1', 'p_pts_2', 'p_tpm_2', 'p_ast']
        else:
            raise ValueError(stats)
        return pack_ticket(j, pcols, [c.replace('p_', 'a_', 1) for c in pcols],
                           [c.replace('p_', 'h_', 1) for c in pcols], 'date_1')

    add('C_pts3_T3', 3, bundle('pts3'))
    add('C_tpm3_T3', 3, bundle('tpm3'))
    add('C_ext5_T3', 5, bundle('ext5'))
    f3_meta = {
        'source': 'fs_parlay_forward_legs.parquet NBA Dec 2026',
        'n_nba_rows': int((f.sport == 'NBA').sum()),
        'n_dec_alt0_no_rows': int(len(nba)),
        'n_team_assigned': int(nba.team_inf.notna().sum()),
        'n_share_assigned': int(np.isfinite(nba.share).sum()),
        'tercile_edges_f2_zero_refit': [float(e1), float(e2)],
        'f3_cells': [],
    }
    for name, obj in out.items():
        rows = obj['rows']
        rec = {'family': name, 'K': obj['K'], 'n': int(len(rows))}
        if len(rows) >= MIN_N:
            rec.update(eval_cell(rows, coef=TAKER, seed=SEED + 90000 + shash(name) % 997))
            rec['insufficient'] = False
        else:
            rec['insufficient'] = True
        f3_meta['f3_cells'].append(rec)
    return f3_meta


def main():
    log(f'{STUDY} start')
    meta_hist, pf = load_hist()
    log(f"hist rows={meta_hist['rows_after_filters']} excluded Nov28-29={meta_hist['nov28_29_excluded']} player_games={meta_hist['n_player_games']} seasons={meta_hist['seasons']}")
    haircut = calibrate_haircut()
    log(f"haircut same={haircut['same_player_fill_count']} cross={haircut['cross_player_empirical']['n']} cross_same_game={haircut['cross_player_same_game']['n']} cross_cross_game={haircut['cross_player_cross_game']['n']} H_median_cross={haircut['cross_player_empirical'].get('H_median')}")

    g = meta_hist['player_game_causal']
    fold_info = {}
    all_cells = []
    all_comparisons = []
    overlap_assertions = {}
    fold_tickets = {}

    for fold, fdef in FOLDS.items():
        train_seasons = fdef['train']
        test_season = fdef['test']
        e1, e2 = tercile_edges(g, train_seasons)
        tr_pf = pf[pf.season.isin(train_seasons)]
        pace_cut = float(tr_pf.drop_duplicates('gid').pace_game.quantile(1.0 / 3.0))
        dvp_cut = float(tr_pf[tr_pf.p_tpm.notna()].dvp_posg_tpm.quantile(1.0 / 3.0))
        tr_gids = set(pf.loc[pf.season.isin(train_seasons), 'gid'].astype(str))
        te_gids = set(pf.loc[pf.season == test_season, 'gid'].astype(str))
        overlap = tr_gids & te_gids
        overlap_assertions[fold] = {
            'train_seasons': train_seasons, 'test_season': test_season,
            'n_train_gids': int(len(tr_gids)), 'n_test_gids': int(len(te_gids)),
            'gid_overlap': int(len(overlap)),
        }
        assert len(overlap) == 0, f'{fold}: gid overlap {len(overlap)}'
        tr_dates = set(pf.loc[pf.season.isin(train_seasons), 'date'].astype(str))
        te_dates = set(pf.loc[pf.season == test_season, 'date'].astype(str))
        overlap_dates = tr_dates & te_dates
        overlap_assertions[fold]['date_overlap'] = int(len(overlap_dates))
        assert len(overlap_dates) == 0, f'{fold}: date overlap {len(overlap_dates)}'

        te, fams, prim = build_fold_tickets(pf, g, fold, e1, e2, pace_cut, dvp_cut)
        fold_info[fold] = {
            'train_seasons': train_seasons, 'test_season': test_season,
            'share_tercile_edges': [e1, e2],
            'pace_q33_train': pace_cut, 'dvp_tpm_q33_train': dvp_cut,
            'n_test_player_games': int(len(te)),
            'n_test_dates': int(te.date.nunique()),
            'n_test_gids': int(te.gid.nunique()),
            'n_primary_playmakers': int(prim.shape[0]),
        }
        log(f"{fold} edges=({e1:.4f},{e2:.4f}) pace_cut={pace_cut:.3f} dvp_cut={dvp_cut:.4f} test_rows={len(te)}")

        a_cpl_rows = fams['A_cpl_T3'][1]
        b4_rows = fams['B4_T3'][1]
        stack_rows = {
            'A_cpl_T3_stackC2': (6, sample_stacks(a_cpl_rows, 2, 40, SEED + 11000 + (0 if fold == 'F1' else 5000) + 1)),
            'A_cpl_T3_stackC3': (9, sample_stacks(a_cpl_rows, 3, 40, SEED + 11000 + (0 if fold == 'F1' else 5000) + 2)),
            'B4_T3_stackC2': (4 * 2, sample_stacks(b4_rows, 2, 40, SEED + 12000 + (0 if fold == 'F1' else 5000) + 1)),
            'B4_T3_stackC3': (4 * 3, sample_stacks(b4_rows, 3, 40, SEED + 12000 + (0 if fold == 'F1' else 5000) + 2)),
        }
        for k, (K, rows) in stack_rows.items():
            fams[k] = (K, rows)
        fold_tickets[fold] = fams

        primary_names = [
            'A_pts_T3', 'A_tpm_T3', 'A_cpl_T3', 'B_pts_T3', 'B_tpm_T3',
            'B4_T3', 'C_pts3_T3', 'C_tpm3_T3', 'C_ext5_T3',
            'B4_T3_lowpace', 'B4_T3_tough3', 'B4_T3_union',
            'A_cpl_T3_stackC2', 'A_cpl_T3_stackC3',
            'B4_T3_stackC2', 'B4_T3_stackC3',
        ]
        for name in primary_names:
            K, rows = fams[name]
            seed = SEED + 1000 * (0 if fold == 'F1' else 1) + \
                (shash(name) % 997) + {'F1': 3, 'F2': 7}[fold]
            res = eval_cell(rows, coef=TAKER, seed=seed)
            rec = {
                'fold': fold, 'test_season': test_season, 'family': name,
                'K': int(K), 'H_primary': H_PRIMARY, 'coef_taker': TAKER,
            }
            rec.update(res)
            all_cells.append(rec)
            log(f"  {fold} {name:20s} n={res.get('n',0):5d} ROI={res.get('roi', float('nan'))*100:+.2f}% hcrit={res.get('h_crit_taker')}")

        comps = []
        res_hl = eval_compare(b4_rows, fams['B4_T1'][1], seed=SEED + 20000 + (0 if fold == 'F1' else 5000) + 1)
        comps.append(('B4_T3_vs_T1', 'high_wings_vs_low_wings', res_hl, ['roi', 'hcrit', 'L']))
        for cname, key in [('B4_T3_lowpace', 'lowpace'), ('B4_T3_tough3', 'tough3'),
                           ('B4_T3_union', 'union')]:
            rc = eval_compare(fams[cname][1], b4_rows,
                              seed=SEED + 21000 + (0 if fold == 'F1' else 5000) +
                              shash(cname) % 97)
            comps.append((f'{cname}_vs_B4_T3', 'conditioned_vs_unconditioned', rc, ['roi']))
        for stack_name in ['B4_T3_stackC2', 'B4_T3_stackC3']:
            rc = eval_compare(fams[stack_name][1], b4_rows,
                              seed=SEED + 22000 + (0 if fold == 'F1' else 5000) +
                              shash(stack_name) % 97)
            comps.append((f'{stack_name}_vs_B4_T3', 'stack_vs_single', rc, ['roi']))
        for cname, ctype, res, metrics in comps:
            res = dict(res)
            res.update({'fold': fold, 'test_season': test_season,
                        'comparison': cname, 'comparison_type': ctype})
            all_comparisons.append({'metrics': metrics, 'res': res})
            log(f"  {fold} CMP {cname:26s} dROI={res.get('diff_roi')}")

    family = []
    for c in all_cells:
        if not c.get('insufficient'):
            family.append(('cell', c, None, c['p_max']))
    for item in all_comparisons:
        res = item['res']
        if not res.get('sufficient'):
            continue
        for metric in item['metrics']:
            family.append(('compare_' + metric, res, item['metrics'], res[f'p_max_{metric}']))
    p_full = np.array([x[3] for x in family], float)
    qbh = bh_adjust(p_full)
    qholm = holm_adjust(p_full)
    for (typ, obj, _, _), qb, qh in zip(family, qbh, qholm):
        obj[f'q_bh_full_{typ}'] = float(qb)
        obj[f'q_holm_full_{typ}'] = float(qh)
    eval_cells = [c for c in all_cells if not c.get('insufficient')]
    if eval_cells:
        pc = np.array([c['p_max'] for c in eval_cells], float)
        qbc, qhc = bh_adjust(pc), holm_adjust(pc)
        for c, a, b in zip(eval_cells, qbc, qhc):
            c['q_bh_cells'] = float(a)
            c['q_holm_cells'] = float(b)

    def cell_edge_ok(c):
        return bool((not c.get('insufficient')) and c['roi'] > 0 and
                    c['roi_date_ci'][0] > 0 and c['roi_gid_ci'][0] > 0 and
                    c.get('q_bh_full_cell', 1.0) <= 0.05)

    by_fam = {}
    for c in eval_cells:
        by_fam.setdefault(c['family'], {})[c['fold']] = c
    gate_rows = []
    for fam, fr in sorted(by_fam.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        gate_rows.append({
            'family': fam,
            'F1_roi': f1['roi'], 'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_hcrit': f1['h_crit_taker'],
            'F1_q_bh_full': f1.get('q_bh_full_cell'),
            'F2_roi': f2['roi'], 'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_hcrit': f2['h_crit_taker'],
            'F2_q_bh_full': f2.get('q_bh_full_cell'),
            'edge_pass_both': bool(cell_edge_ok(f1) and cell_edge_ok(f2)),
        })
    edge_gate = bool(any(r['edge_pass_both'] for r in gate_rows))

    cmp_by_key = {}
    for item in all_comparisons:
        res = item['res']
        if not res.get('sufficient'):
            continue
        k = (res['comparison_type'], res['comparison'])
        cmp_by_key.setdefault(k, {})[res['fold']] = res
    cmp_gate_rows = []
    for k, fr in sorted(cmp_by_key.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        def beat_both(d, metric):
            return bool(d is not None and d.get(f'beats_ci_both_{metric}') and
                        d.get(f'q_bh_full_compare_{metric}', 1.0) <= 0.05)
        roi_both = bool(beat_both(f1, 'roi') and beat_both(f2, 'roi'))
        hc_both = bool(beat_both(f1, 'hcrit') and beat_both(f2, 'hcrit'))
        cmp_gate_rows.append({
            'comparison_type': k[0], 'comparison': k[1],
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
            'roi_beats_baseline_both': roi_both,
            'hcrit_beats_baseline_both': hc_both,
        })
    deployable_gate = bool(any(r['roi_beats_baseline_both'] for r in cmp_gate_rows))

    f3_meta = build_f3(meta_hist, fold_info['F2']['share_tercile_edges'])
    f3_eval = [c for c in f3_meta['f3_cells'] if not c.get('insufficient')]
    if f3_eval:
        pf3 = np.array([c['p_max'] for c in f3_eval], float)
        qf3 = bh_adjust(pf3)
        for c, qv in zip(f3_eval, qf3):
            c['q_bh_f3'] = float(qv)

    summary = {
        'study': STUDY,
        'title': 'Cross-Player Teammate-Spillover Substitutes for FBQ-308/310 Shooting-NO Clusters vs Kalshi RFQ Cross-Player Haircut',
        'verdict': {
            'EDGE': edge_gate,
            'DEPLOYABLE_FIX': deployable_gate,
            'EDGE_label': 'EDGE' if edge_gate else 'NO EDGE',
            'DEPLOYABLE_FIX_label': 'DEPLOYABLE FIX' if deployable_gate else 'NO DEPLOYABLE FIX',
        },
        'protocol': {
            'H_primary': H_PRIMARY,
            'H_grid': H_GRID,
            'B_bootstrap': B,
            'taker_fee_coef': TAKER,
            'maker_fee_coef': MAKER,
            'fee_formula': 'ceil(coef*p*(1-p)*100)/100',
            'min_n': MIN_N,
            'nov28_29_excluded': True,
            'read_only_inputs': [
                'research/freebuff_runs/fs_parlay_legs.parquet',
                'research/freebuff_runs/fs_nba_base.parquet',
                'research/freebuff_runs/fs_parlay_forward_legs.parquet',
                'data/real_kalshi_combos.jsonl (read-only) + referenced legs_file JSON',
            ],
            'historical_leg_definition': 'NBA alt_dist==0 main-line NO legs from fs_parlay_legs; fair/ask/hit used directly; dates Nov 28-29 excluded',
            'causal_features': 'Prior-date cumulative player stats only: 3PM-share=3*sum_prior_tpm/max(sum_prior_pts,1), min 5 prior games; trailing AST/game=sum_prior_ast/nprior, min 5 prior games; tercile edges fit on train seasons only; primary playmaker = same-team player with ast leg and highest trailing AST/game.',
            'cross_player_rule': 'Every ticket uses strictly distinct players (same-team teammates), never all legs same player.',
            'rfq_haircut': 'cost = prod_ask / H + fee(prod_ask / H); lower H is harsher; h_crit = smallest H with mean cost <= mean hit; profitable for H >= h_crit.',
        },
        'historical_data': {
            'legs_raw_rows': meta_hist['legs_raw_rows'],
            'rows_after_filters': meta_hist['rows_after_filters'],
            'nov28_29_excluded': meta_hist['nov28_29_excluded'],
            'n_player_games': meta_hist['n_player_games'],
            'seasons': meta_hist['seasons'],
            'dvp_posg_tpm_actual_tpm_corr': meta_hist['dvp_posg_tpm_actual_tpm_corr'],
            'dvp_proxy_note': ('dvp_posg_tpm has near-zero/pooled +0.023 correlation with same-season actual 3PM and flips sign across seasons; tough3 cells are a low-dvp split, not a validated defensive causal effect.'),
        },
        'rfq_haircut_calibration': haircut,
        'folds': fold_info,
        'overlap_assertions': overlap_assertions,
        'gate_definitions': {
            'EDGE': 'cell with post-fee taker ROI>0 at H_primary=0.618, date- and gid-clustered 95% CI > 0 in BOTH F1 and F2, full-family BH q<=0.05',
            'DEPLOYABLE_FIX': 'structural comparison beats baseline on post-fee taker ROI at H_primary=0.618 in BOTH F1 and F2, both clustered 95% CI > 0, full-family BH q<=0.05',
        },
        'cells': all_cells,
        'comparisons': [x['res'] for x in all_comparisons],
        'gate_rows_cells': gate_rows,
        'gate_rows_comparisons': cmp_gate_rows,
        'multiplicity': {
            'full_family_size': int(len(p_full)),
            'bh_q_le_0_05': int(np.sum(qbh <= 0.05)),
            'holm_q_le_0_05': int(np.sum(qholm <= 0.05)),
            'min_bh_q': float(np.min(qbh)) if len(qbh) else None,
            'min_holm_q': float(np.min(qholm)) if len(qholm) else None,
            'min_raw_p': float(np.min(p_full)) if len(p_full) else None,
        },
        'f3_dec2026_zero_refit': f3_meta,
        'benchmark_comparison': {
            'fbq308_same_player_k4_T3_high_hcrit_F1_F2': [0.476, 0.479],
            'kalshi_observed_cross_player_median_H': haircut['cross_player_empirical'].get('H_median'),
            'kalshi_observed_cross_player_same_game_median_H': haircut['cross_player_same_game'].get('H_median'),
            'kalshi_observed_cross_player_cross_game_median_H': haircut['cross_player_cross_game'].get('H_median'),
        },
    }
    summary = sanitize(summary)
    out_json = HERE / 'fbq330_shooting_no_cross_player_rfq_substitutes.json'
    with open(out_json, 'w') as fh:
        json.dump(summary, fh, indent=2)
    log(f'wrote {out_json}')
    log(f"VERDICT EDGE={edge_gate} DEPLOYABLE_FIX={deployable_gate}; family={len(p_full)} BH<=0.05={summary['multiplicity']['bh_q_le_0_05']} Holm<=0.05={summary['multiplicity']['holm_q_le_0_05']} minBH={summary['multiplicity']['min_bh_q']}")


if __name__ == '__main__':
    main()
