#!/usr/bin/env python3
"""FBQ-298: Player Foul-Rate (f_p_pf36) x Referee Crew Foul Tendency for
Same-Player K=2/K=3 NO Lift and Minutes Truncation.

Research only. Strictly read-only derived inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/ppa003_cache/ppa003_game_crew.parquet
  research/freebuff_runs/ppa003_cache/ppa003_officials.parquet (crew-size context)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (FBQ-215 NBA gap pool + F3 sanity)

No SQLite DB is opened. No writes outside research/freebuff_runs/.
No bets, RFQ/trading APIs, secrets, recorders, or running processes touched.
No raw row-level prediction dumps are written.
"""
from __future__ import annotations

import itertools
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
STUDY = 'FBQ-298'
SEED = 298
B = 1000
TAKER = 0.07
MAKER = 0.0175
H_GRID = [0.7705, 0.85, 0.90, 0.9660]
H_TAGS = {0.7705: '7705', 0.85: '8500', 0.90: '9000', 0.9660: '9660'}
H_PRIMARY = 0.7705
BAD_MMDD = {'11-28', '11-29'}
STATS = ['pts', 'reb', 'ast', 'tpm']
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
P_LEVELS = ['all', 'low', 'mid', 'high']
C_LEVELS = ['all', 'low', 'mid', 'high']
S_LEVELS = ['all', 'competitive']
Z_LEVELS = ['low', 'mid', 'high']
T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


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


def boot_cluster_sums(clusters, col_dict, seed, B=B):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    names = list(col_dict.keys())
    S = np.column_stack([
        np.bincount(codes, weights=np.asarray(col_dict[k], float), minlength=ncl)
        for k in names
    ])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    T = counts @ S
    return T, names, ncl


def h_crit_solve(prod_ask, hit, coef=TAKER, fee_included=True):
    """Break-even haircut H* where mean(cost(H)) = mean(hit)."""
    pa = np.asarray(prod_ask, float)
    h = np.asarray(hit, float)
    if len(pa) == 0 or h.mean() <= 0:
        return None

    def f(H):
        c = pa / H
        if fee_included:
            c = c + fee(c, coef)
        return float(c.mean() - h.mean())

    lo, hi = 0.02, 5.0
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


def eval_cell(hit_all, prod_p, prod_ask, cost_taker, cost_maker, dates, gids, seed):
    n = len(hit_all)
    if n < 30:
        return None
    out = {'n': int(n), 'n_games': int(pd.Series(gids).nunique()),
           'n_dates': int(pd.Series(dates).nunique())}
    lw = np.log1p(np.maximum(0.01 * (hit_all / np.maximum(cost_taker, 1e-12) - 1.0), -0.999999))
    base_cols = {'one': np.ones(n), 'hit': hit_all, 'cost': cost_taker, 'lw': lw,
                 'phit': hit_all, 'pprod': prod_p, 'ptrunc': trunc_flag}
    point_roi = float((hit_all.sum() - cost_taker.sum()) / max(cost_taker.sum(), 1e-12))
    point_L = float(hit_all.mean() / max(prod_p.mean(), 1e-12))
    out['roi'] = point_roi
    out['L'] = point_L
    out['h_crit'] = float(np.sum(prod_ask) / max(np.sum(hit_all), 1e-12))
    out['h_crit_fee'] = h_crit_solve(prod_ask, hit_all, TAKER, True)
    out['maker_roi'] = float((hit_all.sum() - cost_maker.sum()) / max(cost_maker.sum(), 1e-12))
    for scheme, clusters in [('date', dates), ('gid', gids)]:
        T, names, ncl = boot_cluster_sums(
            clusters, base_cols, seed + (0 if scheme == 'date' else 17))
        cnt = np.maximum(T[:, names.index('one')], 1.0)
        roi_b = (T[:, names.index('hit')] - T[:, names.index('cost')]) / np.maximum(
            T[:, names.index('cost')], 1e-12)
        L_b = T[:, names.index('phit')] / np.maximum(T[:, names.index('pprod')], 1e-12)
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                   float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'log_{scheme}_ci'] = [float(np.percentile(T[:, names.index('lw')] / cnt, 2.5)),
                                   float(np.percentile(T[:, names.index('lw')] / cnt, 97.5))]
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def eval_lift_diff(df, maskA, maskB, dates, gids, seed, extra_cols=None):
    hit = df['prod_hit'].to_numpy(float)
    p = df['prod_p'].to_numpy(float)
    mA = np.asarray(maskA, bool)
    mB = np.asarray(maskB, bool)
    if mA.sum() < 20 or mB.sum() < 20:
        return None
    LA = float(hit[mA].mean() / max(p[mA].mean(), 1e-12))
    LB = float(hit[mB].mean() / max(p[mB].mean(), 1e-12))
    out = {'L_A': LA, 'L_B': LB, 'diff': LA - LB,
           'n_A': int(mA.sum()), 'n_B': int(mB.sum()),
           'n_games_A': int(pd.Series(gids[mA]).nunique()),
           'n_games_B': int(pd.Series(gids[mB]).nunique()),
           'n_dates_A': int(pd.Series(dates[mA]).nunique()),
           'n_dates_B': int(pd.Series(dates[mB]).nunique())}
    cols = {'hA': np.where(mA, hit, 0.0), 'pA': np.where(mA, p, 0.0),
            'hB': np.where(mB, hit, 0.0), 'pB': np.where(mB, p, 0.0)}
    for scheme, clusters in [('date', dates), ('gid', gids)]:
        T, names, ncl = boot_cluster_sums(
            clusters, cols, seed + (0 if scheme == 'date' else 23))
        LA_b = T[:, names.index('hA')] / np.maximum(T[:, names.index('pA')], 1e-12)
        LB_b = T[:, names.index('hB')] / np.maximum(T[:, names.index('pB')], 1e-12)
        d_b = LA_b - LB_b
        out[f'diff_{scheme}_ci'] = [float(np.percentile(d_b, 2.5)),
                                    float(np.percentile(d_b, 97.5))]
        p_lo = (1.0 + np.sum(d_b <= 0)) / (B + 1.0)
        p_hi = (1.0 + np.sum(d_b >= 0)) / (B + 1.0)
        out[f'p_{scheme}'] = float(min(1.0, 2.0 * min(p_lo, p_hi)))
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['ci_excludes_zero_both'] = bool(
        (out['diff_date_ci'][0] > 0 and out['diff_gid_ci'][0] > 0) or
        (out['diff_date_ci'][1] < 0 and out['diff_gid_ci'][1] < 0))
    if extra_cols:
        trunc_raw = df['trunc_flag'].to_numpy(float)
        tvalid = np.isfinite(trunc_raw)
        mA_v = mA & tvalid
        mB_v = mB & tvalid
        out['trunc_A'] = float(trunc_raw[mA_v].mean()) if mA_v.sum() else None
        out['trunc_B'] = float(trunc_raw[mB_v].mean()) if mB_v.sum() else None
        out['trunc_diff'] = (out['trunc_A'] - out['trunc_B']
                             if out['trunc_A'] is not None and
                             out['trunc_B'] is not None else None)
        trunc = np.where(tvalid, trunc_raw, 0.0)
        tcol = {'tA': np.where(mA_v, trunc, 0.0), 'cA': np.where(mA_v, 1.0, 0.0),
                'tB': np.where(mB_v, trunc, 0.0), 'cB': np.where(mB_v, 1.0, 0.0)}
        for scheme, clusters in [('date', dates), ('gid', gids)]:
            T, names, ncl = boot_cluster_sums(
                clusters, tcol, seed + 300 + (0 if scheme == 'date' else 31))
            tA = T[:, names.index('tA')] / np.maximum(T[:, names.index('cA')], 1e-9)
            tB = T[:, names.index('tB')] / np.maximum(T[:, names.index('cB')], 1e-9)
            d = tA - tB
            out[f'trunc_{scheme}_ci'] = [float(np.percentile(d, 2.5)),
                                         float(np.percentile(d, 97.5))]
            out[f'trunc_p_{scheme}'] = float((1.0 + np.sum(d <= 0)) / (B + 1.0))
    return out


# ---------------------------------------------------------------------------
# 1. Load data
# ---------------------------------------------------------------------------
def load_data():
    log('Loading fs_nba_base.parquet')
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'team', 'nv_over', 'over',
            'spread_proxy_home', 'pf_actual', 'min_actual']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['gid'] = b.gid.astype(str)
    b['pid'] = b.pid.astype(str)
    b['date'] = b.date_et.astype(str)
    b['mmdd'] = pd.to_datetime(b.date, errors='coerce').dt.strftime('%m-%d')
    b = b[~b.mmdd.isin(BAD_MMDD)].copy()
    b = b[b.stat.isin(STATS)].copy()

    # Strictly causal player-game features (shift 1, prior 10 games, min 3)
    pg = (b.sort_values(['date', 'gid'])
          .drop_duplicates(['gid', 'pid'])
          .loc[:, ['gid', 'pid', 'date', 'season', 'team', 'pf_actual',
                   'min_actual', 'spread_proxy_home']].copy())
    pg = pg.sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    pg['pf36'] = np.where(pg.min_actual > 0,
                          pg.pf_actual / pg.min_actual.replace(0, np.nan) * 36.0, np.nan)
    g = pg.groupby('pid', sort=False)
    pg['player_pf36'] = g['pf36'].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pg['prior_min_mean'] = g['min_actual'].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pg['trunc_flag'] = (pg.min_actual < 0.75 * pg.prior_min_mean).astype(float)
    pg.loc[pg.prior_min_mean.isna() | (pg.prior_min_mean <= 0), 'trunc_flag'] = np.nan

    # Game spread
    game = (pg.groupby('gid', as_index=False)
            .agg(date=('date', 'first'), season=('season', 'first'),
                 spread_proxy_home=('spread_proxy_home', 'first')))
    game['abs_spread'] = game.spread_proxy_home.abs()

    # Strictly lagged referee crew features (ppa003_prepare used shift(1) per ref-date)
    crew = pd.read_parquet(
        HERE / 'ppa003_cache/ppa003_game_crew.parquet',
        columns=['gid', 'date', 'season', 'crew_fouls100_e20', 'crew_fouls100_e10',
                 'crew_fouls100_e40', 'crew_fta100_e20', 'crew_n_prior_refs'])
    crew['gid'] = crew.gid.astype(str)
    crew = crew.drop_duplicates('gid')
    off = pd.read_parquet(HERE / 'ppa003_cache/ppa003_officials.parquet')
    off['gid'] = off.gid.astype(str)
    crew['crew_size'] = off.groupby('gid').ref.nunique().reindex(crew.gid).to_numpy()

    pg = pg.merge(
        crew[['gid', 'crew_fouls100_e20', 'crew_fouls100_e10', 'crew_fouls100_e40',
              'crew_fta100_e20', 'crew_n_prior_refs', 'crew_size']],
        on='gid', how='left')
    # attach game spread/date consistency for crew-merge sanity
    log(f'base rows after date/stat filter: {len(b)}; player-games {len(pg)}; '
        f'seasons {pg.season.value_counts().to_dict()}')
    log(f'player_pf36 nonnull {pg.player_pf36.notna().mean():.3f}; '
        f'crew_fouls100_e20 nonnull {pg.crew_fouls100_e20.notna().mean():.3f}; '
        f'trunc nonnull {pg.trunc_flag.notna().mean():.3f}')

    # FBQ-215 NBA real-ask gap pool from forward panel (Dec 2026)
    fwd = pd.read_parquet(
        HERE / 'fs_parlay_forward_legs.parquet',
        columns=['sport', 'season', 'date', 'gid', 'player_key', 'market', 'side',
                 'line', 'alt_dist', 'ask', 'fair', 'hit', 'f_p_model'])
    fwd['date'] = fwd.date.astype(str)
    fwd['gap'] = fwd['ask'] - fwd['f_p_model']
    nb = fwd[(fwd.sport == 'NBA') & np.isfinite(fwd.gap) & fwd.hit.isin([0, 1])]
    gap_pool = nb.gap.to_numpy(float)
    log(f'FBQ-215 NBA gap pool n={len(gap_pool)} mean={gap_pool.mean():.4f} '
        f'median={np.median(gap_pool):.4f}')
    return b, pg, game, crew, gap_pool, fwd


# ---------------------------------------------------------------------------
# 2. Same-player NO K=2,3 ticket rows
# ---------------------------------------------------------------------------
def build_no_tickets(b):
    all_rows = []
    for season in sorted(b.season.unique()):
        d = b[b.season == season].copy()
        pi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                           values='nv_over', aggfunc='first')
        hi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                           values='over', aggfunc='first')
        parts = []
        for K in [2, 3]:
            for comb in itertools.combinations(STATS, K):
                comb = list(comb)
                if not all(c in pi.columns for c in comb):
                    continue
                x = pi[comb].dropna()
                if len(x) == 0:
                    continue
                ii = x.index
                p_mat = 1.0 - x.to_numpy(float)
                h_mat = hi.loc[ii, comb].to_numpy(float)
                gids = ii.get_level_values('gid')
                pids = ii.get_level_values('pid')
                dates = ii.get_level_values('date').to_numpy()
                base = pd.DataFrame({
                    'gid': np.asarray(gids), 'pid': np.asarray(pids), 'date': dates,
                    'season': season, 'K': K, 'stat_tuple': '+'.join(comb)})
                for j in range(3):
                    if j < K:
                        base[f'leg_p{j}'] = p_mat[:, j]
                        base[f'leg_h{j}'] = 1.0 - h_mat[:, j]
                    else:
                        base[f'leg_p{j}'] = np.nan
                        base[f'leg_h{j}'] = np.nan
                base['prod_p'] = np.prod(p_mat, axis=1)
                base['prod_hit'] = np.prod(1.0 - h_mat, axis=1)
                parts.append(base)
        season_df = pd.concat(parts, ignore_index=True)
        log(f'  NO tickets season {season}: {len(season_df)} rows')
        all_rows.append(season_df)
    return pd.concat(all_rows, ignore_index=True)


# ---------------------------------------------------------------------------
# 3. Fold thresholds (train-only) and labels
# ---------------------------------------------------------------------------
def fold_thresholds(pg, train_seasons):
    rows = pg[pg.season.isin(train_seasons)]
    pv = rows.player_pf36.dropna().to_numpy(float)
    cv = rows.crew_fouls100_e20.dropna().to_numpy(float)
    # hazard z params on rows with both
    both = rows.dropna(subset=['player_pf36', 'crew_fouls100_e20'])
    p_mu, p_sd = float(both.player_pf36.mean()), float(both.player_pf36.std())
    c_mu, c_sd = float(both.crew_fouls100_e20.mean()), float(both.crew_fouls100_e20.std())
    hz = ((both.player_pf36 - p_mu) / max(p_sd, 1e-9) +
          (both.crew_fouls100_e20 - c_mu) / max(c_sd, 1e-9)).to_numpy(float)
    p_terc = np.quantile(pv, [1.0 / 3.0, 2.0 / 3.0]) if len(pv) else [np.nan, np.nan]
    c_terc = np.quantile(cv, [1.0 / 3.0, 2.0 / 3.0]) if len(cv) else [np.nan, np.nan]
    h_terc = np.quantile(hz, [1.0 / 3.0, 2.0 / 3.0]) if len(hz) else [np.nan, np.nan]
    return {
        'p_mu': p_mu, 'p_sd': p_sd, 'c_mu': c_mu, 'c_sd': c_sd,
        'p_q33': float(p_terc[0]), 'p_q67': float(p_terc[1]),
        'c_q33': float(c_terc[0]), 'c_q67': float(c_terc[1]),
        'h_q33': float(h_terc[0]), 'h_q67': float(h_terc[1]),
        'n_train_player_games': int(len(rows)),
        'n_train_dates': int(rows.date.nunique()),
        'train_date_min': str(rows.date.min()), 'train_date_max': str(rows.date.max()),
    }


def label_tickets(tdf, th):
    out = tdf.copy()
    pp = out.player_pf36.to_numpy(float)
    cc = out.crew_fouls100_e20.to_numpy(float)
    out['p_terc'] = None
    out['c_terc'] = None
    out['z_terc'] = None
    okp = np.isfinite(pp)
    pc = np.full(len(out), None, dtype=object)
    pc[okp & (pp <= th['p_q33'])] = 'low'
    pc[okp & (pp > th['p_q33']) & (pp <= th['p_q67'])] = 'mid'
    pc[okp & (pp > th['p_q67'])] = 'high'
    out['p_terc'] = pc
    okc = np.isfinite(cc)
    ccl = np.full(len(out), None, dtype=object)
    ccl[okc & (cc <= th['c_q33'])] = 'low'
    ccl[okc & (cc > th['c_q33']) & (cc <= th['c_q67'])] = 'mid'
    ccl[okc & (cc > th['c_q67'])] = 'high'
    out['c_terc'] = ccl
    zp = (pp - th['p_mu']) / max(th['p_sd'], 1e-9)
    zc = (cc - th['c_mu']) / max(th['c_sd'], 1e-9)
    zh = zp + zc
    out['z_hazard'] = zh
    okz = np.isfinite(zh)
    zc_l = np.full(len(out), None, dtype=object)
    zc_l[okz & (zh <= th['h_q33'])] = 'low'
    zc_l[okz & (zh > th['h_q33']) & (zh <= th['h_q67'])] = 'mid'
    zc_l[okz & (zh > th['h_q67'])] = 'high'
    out['z_terc'] = zc_l
    sp = out.abs_spread.to_numpy(float)
    out['competitive'] = np.isfinite(sp) & (sp < 10.0)
    out['blowout_spread'] = np.isfinite(sp) & (sp >= 10.0)
    return out


def add_costs(df, gap_pool, seed):
    rng = np.random.default_rng(seed)
    n = len(df)
    gap = rng.choice(gap_pool, size=(n, 3), replace=True)
    p_legs = np.column_stack([df[f'leg_p{j}'].to_numpy(float) for j in range(3)])
    valid = np.isfinite(p_legs)
    ask = np.clip(np.where(valid, p_legs + gap, 1.0), 0.01, 0.99)
    prod_ask = np.prod(np.where(valid, ask, 1.0), axis=1)
    out = df.copy()
    out['prod_ask'] = prod_ask
    for H in H_GRID:
        tag = H_TAGS[H]
        ct = prod_ask / H
        out[f'cost_taker_{tag}'] = ct + fee(ct, TAKER)
        cm = prod_ask / H
        out[f'cost_maker_{tag}'] = cm + fee(cm, MAKER)
    return out


# ---------------------------------------------------------------------------
# 4. Cells
# ---------------------------------------------------------------------------
def build_cell_specs():
    specs = []
    # 3x3 player x crew tercile grid with margins, x spread filter
    for K in [2, 3]:
        for p in P_LEVELS:
            for c in C_LEVELS:
                for s in S_LEVELS:
                    specs.append({'K': K, 'family': 'grid', 'p_terc': p,
                                  'c_terc': c, 'z_terc': 'all', 'spread_filter': s})
        # z-hazard score terciles (baseline excluded; equals grid all/all/all)
        for z in Z_LEVELS:
            for s in S_LEVELS:
                specs.append({'K': K, 'family': 'score', 'p_terc': 'all',
                              'c_terc': 'all', 'z_terc': z, 'spread_filter': s})
    return specs


def select_cell(df, spec):
    sub = df[df.K == spec['K']]
    if spec['family'] == 'grid':
        if spec['p_terc'] != 'all':
            sub = sub[sub.p_terc == spec['p_terc']]
        if spec['c_terc'] != 'all':
            sub = sub[sub.c_terc == spec['c_terc']]
    else:
        sub = sub[sub.z_terc == spec['z_terc']]
    if spec['spread_filter'] == 'competitive':
        sub = sub[sub.competitive]
    return sub


def cell_key(spec):
    return (spec['K'], spec['family'], spec['p_terc'], spec['c_terc'],
            spec['z_terc'], spec['spread_filter'])


def eval_cells(tdf, fold, specs, baseline_store):
    global trunc_flag
    cells = []
    for idx, spec in enumerate(specs):
        sub = select_cell(tdf, spec)
        if len(sub) < 30:
            continue
        trunc_flag = sub.trunc_flag.to_numpy(float)
        if not np.isfinite(trunc_flag).all():
            # fill missing trunc as 0 only for bootstrap col; report masked rate
            tf_boot = np.where(np.isfinite(trunc_flag), trunc_flag, 0.0)
            trunc_flag = tf_boot
        seed = SEED + (0 if fold == 'F1' else 50000) + idx * 37
        hit = sub.prod_hit.to_numpy(float)
        prod_p = sub.prod_p.to_numpy(float)
        prod_ask = sub.prod_ask.to_numpy(float)
        ct = sub[f'cost_taker_{H_TAGS[H_PRIMARY]}'].to_numpy(float)
        cm = sub[f'cost_maker_{H_TAGS[H_PRIMARY]}'].to_numpy(float)
        res = eval_cell(hit, prod_p, prod_ask, ct, cm,
                        sub.date.to_numpy(), sub.gid.to_numpy(), seed)
        if res is None:
            continue
        rec = {'fold': fold, 'test_season': FOLDS[fold]['test']}
        rec.update(spec)
        rec['cell_key'] = list(cell_key(spec))
        rec['H'] = H_PRIMARY
        rec['ask_gap_injection'] = 'FBQ-215 NBA forward real-ask gap pool'
        rec.update(res)
        # ROI/maker across H grid
        roi_by_h = {}
        for H in H_GRID:
            tag = H_TAGS[H]
            cth = sub[f'cost_taker_{tag}'].to_numpy(float)
            cmh = sub[f'cost_maker_{tag}'].to_numpy(float)
            roi_by_h[str(H)] = {
                'taker_roi': float((hit.sum() - cth.sum()) / max(cth.sum(), 1e-12)),
                'maker_roi': float((hit.sum() - cmh.sum()) / max(cmh.sum(), 1e-12)),
            }
        rec['roi_by_H'] = roi_by_h
        rec['trunc_rate'] = float(np.nanmean(sub.trunc_flag.to_numpy(float))) \
            if sub.trunc_flag.notna().any() else None
        rec['mean_player_pf36'] = float(sub.player_pf36.mean())
        rec['mean_crew_fouls100'] = float(sub.crew_fouls100_e20.mean())
        rec['mean_abs_spread'] = float(sub.abs_spread.mean())
        if spec['family'] == 'grid' and spec['p_terc'] == 'all' and \
                spec['c_terc'] == 'all' and spec['spread_filter'] == 'all':
            rec['is_baseline'] = True
            baseline_store[(fold, spec['K'])] = rec
        else:
            rec['is_baseline'] = False
        cells.append(rec)
    for c in cells:
        b = baseline_store.get((fold, c['K']))
        if b is not None:
            c['baseline_roi'] = b['roi']
            c['baseline_L'] = b['L']
            c['roi_minus_baseline'] = c['roi'] - b['roi']
            c['L_minus_baseline'] = c['L'] - b['L']
            c['beat_baseline_roi'] = bool(c['roi'] > b['roi'])
            c['beat_baseline_lift'] = bool(c['L'] > b['L'])
    return cells


# ---------------------------------------------------------------------------
# 5. Interaction contrasts (strictly beats unconditioned same-player NO)
# ---------------------------------------------------------------------------
def eval_contrasts(test_by_fold):
    global trunc_flag
    tests = []
    for fold in ['F1', 'F2']:
        df = test_by_fold[fold]
        for K in [2, 3]:
            dk = df[df.K == K].copy()
            base = np.ones(len(dk), bool)
            hi = ((dk.p_terc == 'high') & (dk.c_terc == 'high')).to_numpy()
            comp = dk.competitive.to_numpy(bool)
            blow = dk.blowout_spread.to_numpy(bool)
            zhi = (dk.z_terc == 'high').to_numpy()
            zlo = (dk.z_terc == 'low').to_numpy()
            defs = [
                ('highP_highC_comp_vs_uncond',
                 hi & comp, base),
                ('highP_highC_all_vs_uncond',
                 hi, base),
                ('highP_highC_comp_vs_blowout',
                 hi & comp, hi & blow),
                ('zHazard_high_comp_vs_uncond',
                 zhi & comp, base),
                ('zHazard_high_all_vs_uncond',
                 zhi, base),
                ('zHazard_high_comp_vs_low_comp',
                 zhi & comp, zlo & comp),
            ]
            for name, mA, mB in defs:
                if mA.sum() < 20 or mB.sum() < 20:
                    continue
                trunc_flag = dk.trunc_flag.to_numpy(float)
                # temporarily pass trunc separately via eval_lift_diff extra_cols
                res = eval_lift_diff(dk, mA, mB, dk.date.to_numpy(),
                                     dk.gid.to_numpy(),
                                     SEED + 70000 + (0 if fold == 'F1' else 5000) +
                                     K * 500 + len(tests) * 13,
                                     extra_cols=True)
                if res is None:
                    continue
                r = {'fold': fold, 'K': K, 'contrast': name,
                     'A': name.split('_vs_')[0], 'B': name.split('_vs_')[1]}
                r.update(res)
                tests.append(r)
    if tests:
        p_date = np.array([t['p_date'] for t in tests], float)
        p_gid = np.array([t['p_gid'] for t in tests], float)
        qbh_d, qh_d = bh_adjust(p_date), holm_adjust(p_date)
        qbh_g, qh_g = bh_adjust(p_gid), holm_adjust(p_gid)
        for t, a, b_, c, d_ in zip(tests, qbh_d, qh_d, qbh_g, qh_g):
            t['q_bh_date'] = float(a)
            t['q_holm_date'] = float(b_)
            t['q_bh_gid'] = float(c)
            t['q_holm_gid'] = float(d_)
    return tests


# ---------------------------------------------------------------------------
# 6. F3 Dec 2026 secondary sanity (unconditioned; schema lacks pf36/crew join)
# ---------------------------------------------------------------------------
def eval_f3_secondary(fwd):
    global trunc_flag
    d = fwd[(fwd.sport == 'NBA') & (fwd.date >= '2026-12-01')].copy()
    d = d[d.market.isin(['points', 'rebounds', 'assists', 'threes'])]
    d = d[np.isfinite(d.f_p_model) & np.isfinite(d.ask) & d.hit.isin([0, 1])]
    d = d[d.side == 'NO']
    d = d.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    out = []
    for K in [2, 3]:
        parts = []
        for (gid, pk), g in d.groupby(['gid', 'player_key']):
            if g.market.nunique() < K:
                continue
            g = g.drop_duplicates('market')
            for comb in itertools.combinations(g.itertuples(index=False), K):
                parts.append({'gid': str(gid), 'date': str(comb[0].date),
                              'prod_p': float(np.prod([r.f_p_model for r in comb])),
                              'prod_hit': float(np.prod([r.hit for r in comb])),
                              'prod_ask': float(np.prod([r.ask for r in comb]))})
        if len(parts) < 30:
            out.append({'K': K, 'side': 'NO', 'n': int(len(parts)),
                        'note': 'insufficient n'})
            continue
        t = pd.DataFrame(parts)
        cost = t.prod_ask.to_numpy(float) / H_PRIMARY
        cost = cost + fee(cost, TAKER)
        trunc_flag = np.zeros(len(t))
        res = eval_cell(t.prod_hit.to_numpy(float), t.prod_p.to_numpy(float),
                        t.prod_ask.to_numpy(float), cost,
                        t.prod_ask.to_numpy(float) / H_PRIMARY +
                        fee(t.prod_ask.to_numpy(float) / H_PRIMARY, MAKER),
                        t.date.to_numpy(), t.gid.to_numpy(),
                        SEED + 9000 + K * 10)
        rec = {'K': K, 'side': 'NO',
               'note': 'zero-refit Dec-2026 real asks, unconditioned; '
                       'no player_pf36 / crew join in forward schema'}
        if res is not None:
            rec.update(res)
        out.append(rec)
    return out


# ---------------------------------------------------------------------------
# 7. Main
# ---------------------------------------------------------------------------
def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if not np.isfinite(x) else x
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    return o


def pct(x):
    if x is None or not np.isfinite(x):
        return 'n/a'
    return f'{x * 100:+.2f}%'


def fmt_ci(ci):
    if ci is None:
        return 'n/a'
    return f'[{ci[0] * 100:+.2f}%, {ci[1] * 100:+.2f}%]'


def main():
    b, pg, game, crew, gap_pool, fwd = load_data()
    log('Building same-player NO K=2,3 tickets')
    tickets = build_no_tickets(b)

    # Fold thresholds, zero-gid-overlap assertions, and labeled test frames
    th_by_fold = {}
    test_by_fold = {}
    overlap_checks = {}
    spec_list = build_cell_specs()
    baseline_store = {}
    all_cells = []

    for fold in ['F1', 'F2']:
        tr_seasons = FOLDS[fold]['train']
        te_season = FOLDS[fold]['test']
        th = fold_thresholds(pg, tr_seasons)
        th_by_fold[fold] = th
        tr_gids = set(b.loc[b.season.isin(tr_seasons), 'gid'].unique())
        te_gids = set(b.loc[b.season == te_season, 'gid'].unique())
        overlap = tr_gids & te_gids
        tr_max = str(b.loc[b.season.isin(tr_seasons), 'date'].max())
        te_min = str(b.loc[b.season == te_season, 'date'].min())
        overlap_checks[fold] = {
            'n_train_gids': len(tr_gids), 'n_test_gids': len(te_gids),
            'gid_overlap': len(overlap),
            'train_date_max': tr_max, 'test_date_min': te_min,
            'chronological': bool(tr_max < te_min),
        }
        assert len(overlap) == 0, f'{fold}: gid overlap {len(overlap)}'
        assert tr_max < te_min, f'{fold}: non-chronological dates'

        tdf = tickets[tickets.season == te_season].merge(
            pg[['gid', 'pid', 'player_pf36', 'crew_fouls100_e20', 'crew_fta100_e20',
                'crew_n_prior_refs', 'prior_min_mean', 'min_actual', 'trunc_flag',
                'spread_proxy_home']],
            on=['gid', 'pid'], how='left')
        tdf['abs_spread'] = tdf.spread_proxy_home.abs()
        tdf = label_tickets(tdf, th)
        tdf = tdf[np.isfinite(tdf.abs_spread)].copy()
        # Keep only rows with both condition features for the grid family? Keep all;
        # cells filter by tercile labels that are None when missing.
        tdf = add_costs(tdf, gap_pool, SEED + (111 if fold == 'F1' else 222))
        test_by_fold[fold] = tdf
        log(f'{fold}: train dates {tr_max} -> test starts {te_min}; test tickets {len(tdf)}; '
            f'p_terc {tdf.p_terc.value_counts(dropna=False).to_dict()}; '
            f'c_terc {tdf.c_terc.value_counts(dropna=False).to_dict()}')
        cells = eval_cells(tdf, fold, spec_list, baseline_store)
        all_cells.extend(cells)
        log(f'{fold}: cells evaluated {len(cells)}')

    # Multiplicity across ALL tested cells both folds
    p_date = np.array([c['p_date'] for c in all_cells], float)
    p_gid = np.array([c['p_gid'] for c in all_cells], float)
    qbh_d, qh_d = bh_adjust(p_date), holm_adjust(p_date)
    qbh_g, qh_g = bh_adjust(p_gid), holm_adjust(p_gid)
    for c, a, b_, d_, e_ in zip(all_cells, qbh_d, qh_d, qbh_g, qh_g):
        c['q_bh_date'] = float(a)
        c['q_holm_date'] = float(b_)
        c['q_bh_gid'] = float(d_)
        c['q_holm_gid'] = float(e_)

    # Interaction contrasts
    log('Evaluating player x crew x spread interaction contrasts')
    contrasts = eval_contrasts(test_by_fold)
    log(f'contrasts: {len(contrasts)}')

    # Gate rows: pair same cell key across F1 and F2
    gate_rows = []
    keys = sorted({tuple(c['cell_key']) for c in all_cells})
    for key in keys:
        f1 = next((c for c in all_cells if c['fold'] == 'F1' and
                   tuple(c['cell_key']) == key), None)
        f2 = next((c for c in all_cells if c['fold'] == 'F2' and
                   tuple(c['cell_key']) == key), None)
        if f1 is None or f2 is None:
            continue
        K, family, p_terc, c_terc, z_terc, sp = key
        is_target = bool(
            family == 'grid' and p_terc == 'high' and c_terc == 'high' and
            sp in ('all', 'competitive'))
        is_score_target = bool(family == 'score' and z_terc == 'high' and
                               sp in ('all', 'competitive'))

        def ok(c):
            if c is None:
                return False
            return bool(c['roi'] > 0 and c['roi_date_ci'][0] > 0 and
                        c['roi_gid_ci'][0] > 0 and c['p_date'] <= 0.05 and
                        c['p_gid'] <= 0.05 and c['q_bh_date'] <= 0.05 and
                        c['q_bh_gid'] <= 0.05)

        f1ok, f2ok = ok(f1), ok(f2)
        beat_both = bool(f1.get('beat_baseline_roi') and f2.get('beat_baseline_roi')
                         and f1.get('beat_baseline_lift') and f2.get('beat_baseline_lift'))
        # matching contrast result (target high/high cells)
        cont_name = None
        if family == 'grid' and p_terc == 'high' and c_terc == 'high':
            cont_name = ('highP_highC_comp_vs_uncond' if sp == 'competitive'
                         else 'highP_highC_all_vs_uncond')
        elif family == 'score' and z_terc == 'high':
            cont_name = ('zHazard_high_comp_vs_uncond' if sp == 'competitive'
                         else 'zHazard_high_all_vs_uncond')
        c1 = next((t for t in contrasts if t['fold'] == 'F1' and t['K'] == K and
                   t['contrast'] == cont_name), None)
        c2 = next((t for t in contrasts if t['fold'] == 'F2' and t['K'] == K and
                   t['contrast'] == cont_name), None)

        def cont_sig(t):
            if t is None:
                return False
            return bool(t['diff_date_ci'][0] > 0 and t['diff_gid_ci'][0] > 0 and
                        t['q_bh_date'] <= 0.05 and t['q_bh_gid'] <= 0.05)

        gate_rows.append({
            'K': K, 'family': family, 'p_terc': p_terc, 'c_terc': c_terc,
            'z_terc': z_terc, 'spread_filter': sp,
            'target_hypothesis_cell': is_target,
            'score_target_cell': is_score_target,
            'F1_roi': f1['roi'], 'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_L': f1['L'],
            'F1_trunc_rate': f1.get('trunc_rate'),
            'F1_q_bh_date': f1['q_bh_date'], 'F1_q_bh_gid': f1['q_bh_gid'],
            'F1_baseline_roi': f1.get('baseline_roi'),
            'F1_baseline_L': f1.get('baseline_L'),
            'F1_ok': f1ok,
            'F2_roi': f2['roi'], 'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_L': f2['L'],
            'F2_trunc_rate': f2.get('trunc_rate'),
            'F2_q_bh_date': f2['q_bh_date'], 'F2_q_bh_gid': f2['q_bh_gid'],
            'F2_baseline_roi': f2.get('baseline_roi'),
            'F2_baseline_L': f2.get('baseline_L'),
            'F2_ok': f2ok,
            'beats_unconditioned_both': beat_both,
            'F1_contrast_sig': cont_sig(c1),
            'F2_contrast_sig': cont_sig(c2),
            'edge_pass_both': bool(f1ok and f2ok and beat_both and
                                   cont_sig(c1) and cont_sig(c2)),
        })

    edge_gate = any(r['edge_pass_both'] and r['target_hypothesis_cell']
                    for r in gate_rows)
    any_target_pass = any(r['edge_pass_both'] and r['target_hypothesis_cell']
                          for r in gate_rows)
    # DEPLOYABLE FIX: any contrast improvement over unconditioned baseline on the
    # full test universe (selected bucket vs full fold) significant in both folds.
    def contrast_gate(name):
        ok_both = True
        for fold in ['F1', 'F2']:
            for K in [2, 3]:
                t = next((x for x in contrasts if x['fold'] == fold and
                          x['K'] == K and x['contrast'] == name), None)
                if t is None or not (t['diff_date_ci'][0] > 0 and
                                     t['diff_gid_ci'][0] > 0 and
                                     t['q_bh_date'] <= 0.05 and
                                     t['q_bh_gid'] <= 0.05):
                    ok_both = False
        return ok_both

    deploy_names = [n for n in ['highP_highC_comp_vs_uncond',
                                'highP_highC_all_vs_uncond',
                                'zHazard_high_comp_vs_uncond',
                                'zHazard_high_all_vs_uncond']
                    if contrast_gate(n)]
    deploy_gate = bool(deploy_names)
    verdict = 'EDGE' if edge_gate else ('DEPLOYABLE FIX' if deploy_gate else 'NO EDGE')
    log(f'VERDICT={verdict}; edge_gate={edge_gate}; deploy_gate={deploy_gate}')

    # Truncation summaries
    trunc_summary = []
    for fold in ['F1', 'F2']:
        tdf = test_by_fold[fold]
        rec = {'fold': fold, 'test_season': FOLDS[fold]['test'],
               'n_tickets': int(len(tdf)),
               'trunc_rate_all': float(np.nanmean(tdf.trunc_flag.to_numpy(float))),
               'n_player_games': int(pg[(pg.season == FOLDS[fold]['test'])].shape[0])}
        for label, mask in [
            ('baseline_all', np.ones(len(tdf), bool)),
            ('highP_highC_comp',
             (tdf.p_terc == 'high').to_numpy() &
             (tdf.c_terc == 'high').to_numpy() &
             tdf.competitive.to_numpy(bool)),
            ('highP_highC_all',
             (tdf.p_terc == 'high').to_numpy() &
             (tdf.c_terc == 'high').to_numpy()),
            ('zHazard_high_comp',
             (tdf.z_terc == 'high').to_numpy() & tdf.competitive.to_numpy(bool)),
            ('zHazard_low_comp',
             (tdf.z_terc == 'low').to_numpy() & tdf.competitive.to_numpy(bool)),
        ]:
            if mask.sum() == 0:
                continue
            rec[label] = {
                'n_tickets': int(mask.sum()),
                'trunc_rate': float(np.nanmean(tdf.trunc_flag.to_numpy(float)[mask])),
            }
        trunc_summary.append(rec)

    # Handoff scores for high-ticket priority (highP_highC_comp)
    payload = {
        'study': STUDY, 'seed': SEED, 'B': B, 'H_primary': H_PRIMARY,
        'H_grid': H_GRID,
        'fee_formula': 'taker ceil(0.07*p*(1-p)*100)/100; '
                       'maker stress ceil(0.0175*p*(1-p)*100)/100',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'edge_gate': bool(edge_gate),
        'deployable_fix_gate': deploy_gate,
        'deployable_fix_contrasts': deploy_names,
        'hypothesis': 'High individual lagged player fouls per 36 (player_pf36) x '
                      'high lagged referee crew foul rate (crew_fouls100_e20), '
                      'especially in competitive games (|spread|<10), raises '
                      'same-player K=2/K=3 NO combo lift L via unexpected minutes '
                      'truncation and clears Kalshi RFQ haircuts after fees.',
        'data': {
            'sources': {
                'nba_base': 'research/freebuff_runs/fs_nba_base.parquet',
                'crew_features': 'research/freebuff_runs/ppa003_cache/ppa003_game_crew.parquet',
                'officials': 'research/freebuff_runs/ppa003_cache/ppa003_officials.parquet',
                'gap_pool_and_f3': 'research/freebuff_runs/fs_parlay_forward_legs.parquet',
            },
            'sqlite_opened': False,
            'folds': {'F1': 'train 2023-24 -> test 2024-25',
                      'F2': 'train 2023-24..2024-25 -> test 2025-26'},
            'excluded_dates': ['11-28', '11-29'],
            'overlap_checks': overlap_checks,
            'fold_thresholds': th_by_fold,
            'n_tickets_total': int(len(tickets)),
            'gap_pool_n': int(len(gap_pool)),
            'gap_pool_mean': float(gap_pool.mean()),
            'gap_pool_median': float(np.median(gap_pool)),
            'feature_defs': {
                'player_pf36': 'per-player pf/min*36, prior 10 games rolling mean, '
                               'shift(1), min 3; strictly t<game_date',
                'crew_fouls100': 'ppa003 crew_fouls100_e20 = crew mean of each '
                                 'referee prior-date ewm(span=20) fouls/100pos '
                                 '(shift(1) per referee, strictly prior dates)',
                'foul_hazard': 'z(player_pf36)+z(crew_fouls100) using train-only mean/sd',
                'terciles': 'low<=train q33, mid<=train q67, high>train q67 '
                            '(player, crew, and hazard score separately)',
                'competitive': '|spread_proxy_home| < 10',
            },
            'f3_note': 'Dec-2026 forward panel has actual Kalshi asks but no '
                       'player_pf36 or joinable numeric-gid crew features; F3 is '
                       'only an unconditioned zero-refit execution sanity check.',
        },
        'cells_F1_F2': all_cells,
        'interaction_contrasts': contrasts,
        'truncation_summary': trunc_summary,
        'gate_rows': gate_rows,
        'f3_secondary_unconditioned': eval_f3_secondary(fwd),
    }
    out_json = HERE / 'fbq298_player_pf36_referee_crew_same_player_no_minutes_truncation.json'
    out_json.write_text(json.dumps(clean_json(payload), indent=1))
    log(f'Wrote {out_json.name}')

    write_markdown(payload)
    log('Wrote markdown')

    append_master_findings(payload)


def append_master_findings(P):
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-298 verified summary'
    try:
        txt = mf.read_text() if mf.exists() else ''
    except Exception:
        txt = ''
    if marker in txt:
        return
    cells = P['cells_F1_F2']
    def find(fold, K, p, c, sp, fam='grid', z='all'):
        return next((x for x in cells if x['fold'] == fold and x['K'] == K and
                     x['family'] == fam and x['p_terc'] == p and
                     x['c_terc'] == c and x['z_terc'] == z and
                     x['spread_filter'] == sp), None)
    tgt = []
    for K in [2, 3]:
        for sp in ['competitive', 'all']:
            f1 = find('F1', K, 'high', 'high', sp)
            f2 = find('F2', K, 'high', 'high', sp)
            if f1 and f2:
                tgt.append(f'K={K} {sp}: F1 ROI {pct(f1["roi"])} '
                           f'q {f1["q_bh_date"]:.3f}, F2 ROI {pct(f2["roi"])} '
                           f'q {f2["q_bh_date"]:.3f}')
    base = []
    for K in [2, 3]:
        b1 = find('F1', K, 'all', 'all', 'all')
        b2 = find('F2', K, 'all', 'all', 'all')
        if b1 and b2:
            base.append(f'K={K} F1 {pct(b1["roi"])} (L {b1["L"]:.3f}) / '
                        f'F2 {pct(b2["roi"])} (L {b2["L"]:.3f})')
    contrasts = P['interaction_contrasts']
    sig_c = [t for t in contrasts if t.get('q_bh_date', 1) <= 0.05]
    trunc = P['truncation_summary']
    tr_line = '; '.join([
        f"{t['fold']} all {t['trunc_rate_all']:.3f}"
        + (f", highP/highC/comp {t['highP_highC_comp']['trunc_rate']:.3f}"
           if 'highP_highC_comp' in t else '')
        for t in trunc])
    lines = [
        marker,
        f"1. **Verdict:** **{P['verdict']}** (EDGE={P['edge_gate']}, "
        f"DEPLOYABLE FIX={P['deployable_fix_gate']}); {len(cells)} F1/F2 same-player "
        f"K=2..3 NO player-pf36 x referee-crew x spread cells, zero gid overlap, "
        f"Nov 28-29 excluded, B={B} date- and gid-clustered CIs, BH+Holm across all cells.",
        f"2. **Unconditioned same-player NO baseline:** " + '; '.join(base) + '.',
        f"3. **High player pf36 x high crew foul target:** " + '; '.join(tgt) + '.',
        f"4. **Interaction contrasts / truncation:** {len(contrasts)} contrasts, "
        f"BH-significant {len(sig_c)} (min q_date "
        f"{min([t.get('q_bh_date', 1) for t in contrasts], default=1):.4f}); "
        f"OOS minutes-truncation (min < 0.75*prior mean) rates: {tr_line}.",
        f"5. **Artifacts:** `fbq298_player_pf36_referee_crew_same_player_no_minutes_"
        f"truncation.py`, `.json`, `.md`; no SQLite opened, no raw prediction dumps, "
        f"no bets/APIs/secrets, no git commits or pushes.",
    ]
    with open(mf, 'a') as fh:
        fh.write('\n' + '\n'.join(lines) + '\n')
    log('Appended 5-line summary to MASTER_FINDINGS.md')


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-298: Player Foul-Rate (`f_p_pf36`) x Referee Crew Foul Tendency for '
      'Same-Player K=2/K=3 NO Lift and Minutes Truncation')
    A('')
    A(f"**Verdict: {P['verdict']}** "
      f"(EDGE={P['edge_gate']}, DEPLOYABLE FIX={P['deployable_fix_gate']})")
    A('')
    A('Research only. No SQLite database was opened; no bets, RFQs, trading APIs, '
      'recorders, or live processes were touched; no credential files were read; '
      'no row-level prediction dumps were written. All artifacts are inside '
      '`research/freebuff_runs/`.')
    A('')
    A('## 1. Hypothesis and design')
    A('- Mechanism: unexpected foul-trouble minutes truncation (2 fouls in Q1 / '
      '3 in Q2 -> benching) creates simultaneous PTS+REB+AST+3PM NO hits. In '
      'competitive games (`|spread| < 10`) this truncation is underpriced, unlike '
      'pregame blowouts.')
    A('- Strictly causal features: `player_pf36` = each player\'s `pf/min*36` '
      'prior-10-game rolling mean with `shift(1)` (min 3 games); '
      '`crew_fouls100` = `ppa003_game_crew.crew_fouls100_e20` (per-referee '
      'prior-date `shift(1)` ewm(span=20) of fouls per 100 possessions, averaged '
      'over the assigned crew). Both use only dates `t < game_date`.')
    A('- Interaction score: `foul_hazard = z(player_pf36) + z(crew_fouls100)` with '
      'train-only mean/sd. Also 3x3 player-tercile x crew-tercile grid and hazard '
      'score terciles, each crossed with `|spread| < 10` competitive filter.')
    A('- Empirical combo lift `L = mean(prod_hit) / mean(prod_p)`; '
      '`h_crit` = break-even haircut with and without taker fee; post-fee ROI at '
      '`H in {0.7705, 0.85, 0.90, 0.9660}` with FBQ-215 NBA real-ask gap injection '
      'per leg, exact taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress '
      '`ceil(0.0175*p*(1-p)*100)/100`.')
    D = P['data']
    A(f"- Folds: {D['folds']}; excluded dates {D['excluded_dates']}; "
      f"thresholds and overlap checks: {D['fold_thresholds']}; "
      f"{D['overlap_checks']}.")
    A(f"- `fs_nba_base.parquet`: {D['n_tickets_total']} same-player K=2/3 NO ticket "
      f"rows; FBQ-215 NBA gap pool n={D['gap_pool_n']}, mean={D['gap_pool_mean']:.4f}, "
      f"median={D['gap_pool_median']:.4f}.")
    A(f"- {D['f3_note']}")
    A('')
    A('## 2. Pass/fail gate')
    A('- **EDGE** requires a target cell (high player pf36 x high crew foul, '
      'competitive or all spread) to have post-fee H=0.7705 ROI > 0 in both F1 and '
      'F2 with date- and gid-clustered 95% CI > 0, BH q <= 0.05, AND to strictly '
      'beat the unconditioned same-K NO baseline in L both folds with a significant '
      'paired L-difference contrast in both folds.')
    A('- **DEPLOYABLE FIX** requires a contrast showing a statistically significant '
      'OOS improvement over the unconditioned baseline across the full test fold in '
      'both folds with BH q <= 0.05.')
    A('- **Multiplicity:** BH and Holm applied across ALL tested cells in both folds '
      f"({len(P['cells_F1_F2'])} cells), and separately across all "
      f"{len(P['interaction_contrasts'])} interaction contrasts (declared families).")
    A('')
    A('## 3. Out-of-fold cells (H=0.7705 primary, taker fee + FBQ-215 ask gap)')
    A('Top 12 cells per fold by ROI (full grid in JSON). CI is 95% cluster bootstrap '
      '(B=1000) by date. `q_bh`/`q_holm` are over all cells in both folds.')
    for fold in ['F1', 'F2']:
        cells = [c for c in P['cells_F1_F2'] if c['fold'] == fold]
        A(f'### {fold} test season ({FOLDS[fold]["test"]}), n={len(cells)} cells')
        A('| K | family | p_terc | c_terc | z_terc | spread | n | games | L | ROI | '
          'date CI | game CI | q_bh | q_holm | trunc |')
        A('|---|---|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|')
        for c in sorted(cells, key=lambda x: -x['roi'])[:12]:
            A(f"| {c['K']} | {c['family']} | {c['p_terc']} | {c['c_terc']} | "
              f"{c['z_terc']} | {c['spread_filter']} | {c['n']} | {c['n_games']} | "
              f"{c['L']:.3f} | {pct(c['roi'])} | {fmt_ci(c['roi_date_ci'])} | "
              f"{fmt_ci(c['roi_gid_ci'])} | {c['q_bh_date']:.3f} | "
              f"{c['q_holm_date']:.3f} | "
              f"{(c['trunc_rate'] if c['trunc_rate'] is not None else float('nan')):.3f} |")
        A('')
    A('## 4. Target grid cells: high/mid/low player pf36 x high/mid/low crew foul '
      '(competitive |spread|<10 and all spread)')
    tgt_rows = []
    for fold in ['F1', 'F2']:
        for K in [2, 3]:
            for p in P_LEVELS:
                for c_ in C_LEVELS:
                    for sp in ['competitive', 'all']:
                        x = next((q for q in P['cells_F1_F2']
                                  if q['fold'] == fold and q['K'] == K and
                                  q['family'] == 'grid' and q['p_terc'] == p and
                                  q['c_terc'] == c_ and q['spread_filter'] == sp), None)
                        if x is not None:
                            tgt_rows.append(x)
    A('| fold | K | p_terc | c_terc | spread | n | L | ROI | date CI | game CI | '
      'q_bh | trunc |')
    A('|---|---:|---|---|---|---:|---:|---:|---|---|---:|---:|')
    for c in tgt_rows:
        A(f"| {c['fold']} | {c['K']} | {c['p_terc']} | {c['c_terc']} | "
          f"{c['spread_filter']} | {c['n']} | {c['L']:.3f} | {pct(c['roi'])} | "
          f"{fmt_ci(c['roi_date_ci'])} | {fmt_ci(c['roi_gid_ci'])} | "
          f"{c['q_bh_date']:.3f} | "
          f"{(c['trunc_rate'] if c['trunc_rate'] is not None else float('nan')):.3f} |")
    A('')
    A('## 5. Interaction contrasts (L difference vs baseline)')
    A('| fold | K | contrast | L_A | L_B | diff | date CI | game CI | p_date | '
      'q_bh | q_holm | trunc A/B |')
    A('|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|---|')
    for t in P['interaction_contrasts']:
        A(f"| {t['fold']} | {t['K']} | {t['contrast']} | {t['L_A']:.3f} | "
          f"{t['L_B']:.3f} | {t['diff']:+.3f} | {fmt_ci(t['diff_date_ci'])} | "
          f"{fmt_ci(t['diff_gid_ci'])} | {t['p_date']:.4f} | "
          f"{t['q_bh_date']:.3f} | {t['q_holm_date']:.3f} | "
          f"{t.get('trunc_A', float('nan')):.3f}/{t.get('trunc_B', float('nan')):.3f} |")
    A('')
    A('## 6. ROI across Kalshi haircuts and fee stress (target high/high cells)')
    A('| fold | K | spread | H | taker ROI | maker ROI | h_crit | h_crit_fee |')
    A('|---|---:|---|---:|---:|---:|---:|---:|')
    for fold in ['F1', 'F2']:
        for K in [2, 3]:
            for sp in ['competitive', 'all']:
                c = next((q for q in P['cells_F1_F2']
                          if q['fold'] == fold and q['K'] == K and
                          q['family'] == 'grid' and q['p_terc'] == 'high' and
                          q['c_terc'] == 'high' and q['spread_filter'] == sp), None)
                if c is None:
                    continue
                for H in P['H_grid']:
                    hb = c['roi_by_H'][str(H)]
                    A(f"| {fold} | {K} | {sp} | {H:.4f} | {pct(hb['taker_roi'])} | "
                      f"{pct(hb['maker_roi'])} | "
                      f"{(c['h_crit'] if c['h_crit'] is not None else float('nan')):.3f} | "
                      f"{(c['h_crit_fee'] if c['h_crit_fee'] is not None else float('nan')):.3f} |")
    A('')
    A('## 7. OOS minutes truncation (min_actual < 0.75 * prior_min_mean)')
    A('| fold | universe | n_tickets | trunc rate |')
    A('|---|---|---:|---:|')
    for t in P['truncation_summary']:
        for k in ['all', 'highP_highC_comp', 'highP_highC_all',
                  'zHazard_high_comp', 'zHazard_low_comp']:
            if k == 'all':
                A(f"| {t['fold']} | baseline_all | {t['n_tickets']} | "
                  f"{t['trunc_rate_all']:.3f} |")
            elif k in t:
                A(f"| {t['fold']} | {k} | {t[k]['n_tickets']} | "
                  f"{t[k]['trunc_rate']:.3f} |")
    A('')
    A('## 8. Gate table (target and passing cells)')
    A('| K | family | p | c | z | spread | F1 ROI [date CI] q_date/q_gid | '
      'F2 ROI [date CI] q_date/q_gid | beats base both | F1/F2 contrast sig | '
      'pass both |')
    A('|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sorted(P['gate_rows'],
                    key=lambda x: (not x['target_hypothesis_cell'],
                                   -(x['F2_roi'] if x['F2_roi'] is not None else -9))):
        if not (r['target_hypothesis_cell'] or r['edge_pass_both']):
            continue
        A(f"| {r['K']} | {r['family']} | {r['p_terc']} | {r['c_terc']} | "
          f"{r['z_terc']} | {r['spread_filter']} | {pct(r['F1_roi'])} "
          f"{fmt_ci(r['F1_roi_date_ci'])} {r['F1_q_bh_date']:.3f}/{r['F1_q_bh_gid']:.3f} | "
          f"{pct(r['F2_roi'])} {fmt_ci(r['F2_roi_date_ci'])} "
          f"{r['F2_q_bh_date']:.3f}/{r['F2_q_bh_gid']:.3f} | "
          f"{r['beats_unconditioned_both']} | "
          f"{r['F1_contrast_sig']}/{r['F2_contrast_sig']} | "
          f"{r['edge_pass_both']} |")
    A('')
    A(f"**Verdict: {P['verdict']}**")
    A('')
    A('## 9. Secondary F3 Dec-2026 real-ask sanity (unconditioned)')
    A('| K | side | n | ROI | date CI | game CI | p_date |')
    A('|---|---|---:|---:|---|---|---:|')
    for r in P['f3_secondary_unconditioned']:
        if 'roi' in r:
            A(f"| {r['K']} | {r['side']} | {r['n']} | {pct(r['roi'])} | "
              f"{fmt_ci(r['roi_date_ci'])} | {fmt_ci(r['roi_gid_ci'])} | "
              f"{r['p_date']:.4f} |")
        else:
            A(f"| {r['K']} | {r['side']} | {r['n']} | n/a | n/a | n/a | n/a |")
    A('')
    A('## 10. Limitations')
    A('- `fs_nba_base.parquet` covers 1,297 games (~423/season) with prop lines, '
      'not all games per season. High x high x competitive cells can have modest '
      'independent date counts; cluster CIs reflect that.')
    A('- `crew_fouls100_e20` is a pregame referee crew proxy from prior-date '
      'officiating history; exact assigned crew is used, but no in-game quarter '
      'foul split is available. Truncation is measured with `min_actual` vs the '
      'player\'s prior-10-game mean, which also captures injury/bench DNP-short '
      'games beyond foul trouble.')
    A('- Dec-2026 F3 has actual Kalshi asks but forward schema lacks player_pf36 and '
      'joinable numeric-gid crew rows; F3 is reported only as an unconditioned '
      'zero-refit execution sanity check.')
    A('- Historical asks are FBQ-215 gap-injected proxies, not realized combo fills.')
    (HERE / 'fbq298_player_pf36_referee_crew_same_player_no_minutes_truncation.md'
     ).write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
