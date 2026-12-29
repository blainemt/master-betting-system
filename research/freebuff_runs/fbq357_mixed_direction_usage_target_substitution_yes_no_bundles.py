#!/usr/bin/env python3
"""FBQ-357: Mixed-Direction (YES + NO) Teammate Usage & Target-Share
Substitution Bundles (NBA Assists/Rebounds/Points & NFL WR1-vs-WR2).

Research only. Read-only derived parquet inputs:
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_nfl_dataset.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 zero-refit NBA)
No SQLite DB is opened. No live models/daemons/recorders/APIs/bets/secrets are
touched. Outputs only inside research/freebuff_runs/. No raw prediction dumps.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = Path('/workspace/master-betting/research/freebuff_runs')
STUDY = 'FBQ-357'
SEED = 20261223
B = 1000
MIN_N = 30
MIN_N_F3 = 10
TAKER = 0.07
MAKER = 0.0175
H_GRID = [0.618, 0.7705, 0.90, 0.966]
H_PRIMARY = 0.618
K_SHRINK = 100.0
BAD_MMDD = {'11-28', '11-29'}
TIGHT_SPREAD = 4.0
MIN_PRIOR_NBA = 5
MIN_PRIOR_NFL = 3
FOLDS = [
    {'name': 'F1', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
BASE2KALSHI = {
    'ATL': 'ATL', 'BKN': 'BKN', 'BOS': 'BOS', 'CHA': 'CHA', 'CHI': 'CHI',
    'CLE': 'CLE', 'DAL': 'DAL', 'DEN': 'DEN', 'DET': 'DET', 'GS': 'GSW',
    'HOU': 'HOU', 'IND': 'IND', 'LAC': 'LAC', 'LAL': 'LAL', 'MEM': 'MEM',
    'MIA': 'MIA', 'MIL': 'MIL', 'MIN': 'MIN', 'NO': 'NOP', 'NY': 'NYK',
    'OKC': 'OKC', 'ORL': 'ORL', 'PHI': 'PHI', 'PHX': 'PHX', 'POR': 'POR',
    'SA': 'SAS', 'SAC': 'SAC', 'TOR': 'TOR', 'UTAH': 'UTA', 'WSH': 'WAS',
}
KALSHI_CODES = set(BASE2KALSHI.values()) | {'UTA', 'POR', 'GSW', 'NOP', 'NYK', 'SAS', 'WAS'}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast'}
FAMILIES = [
    'NBA_REB_TOP2',
    'NBA_AST_COPRIMARY',
    'NBA_PTS_TOP2_TIGHT',
    'NFL_WR1_WR2_YD',
    'NFL_WR1_TE_YD',
    'NFL_WR1_WR2_REC',
    'NFL_WR1_TE_REC',
]
T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


def load_parlay_main(sport):
    cols = ['sport', 'season', 'date', 'gid', 'player_key', 'market', 'side',
            'line', 'alt_dist', 'ask', 'fair', 'hit']
    df = pq.read_table(HERE / 'fs_parlay_legs.parquet', columns=cols).to_pandas()
    d = df[(df.sport == sport) & (df.alt_dist == 0)].copy()
    d['date'] = d.date.astype(str)
    d['gid'] = d.gid.astype(str)
    d['player_key'] = d.player_key.astype(str).str.strip().str.lower()
    d = d[~d.date.str[5:10].isin(BAD_MMDD)].copy()
    p = d.pivot_table(
        index=['gid', 'date', 'season', 'player_key', 'market'],
        columns='side', values=['ask', 'fair', 'hit'], aggfunc='first'
    ).reset_index()
    p.columns = ['_'.join([c for c in col if c]) if isinstance(col, tuple) else col
                 for col in p.columns]
    for c in ['ask_YES', 'ask_NO', 'fair_YES', 'fair_NO', 'hit_YES', 'hit_NO']:
        if c not in p.columns:
            p[c] = np.nan
    return p


def build_nba_wide():
    log('build NBA wide legs')
    p = load_parlay_main('NBA')
    p = p[p.market.isin(['pts', 'reb', 'ast'])].copy()

    b = pq.read_table(
        HERE / 'fs_nba_base.parquet',
        columns=['gid', 'date_et', 'season', 'player', 'team', 'stat',
                 'actual', 'posg_pf', 'spread_proxy_home']
    ).to_pandas()
    b['gid'] = b.gid.astype(str)
    b['player_key'] = b.player.astype(str).str.strip().str.lower()
    b = b.sort_values(['player_key', 'stat', 'date_et', 'gid']).reset_index(drop=True)
    b['trail'] = b.groupby(['player_key', 'stat'])['actual'].transform(
        lambda s: s.shift(1).expanding(min_periods=MIN_PRIOR_NBA).mean())
    b['last_season'] = b['season']

    meta = b.drop_duplicates(['gid', 'player_key'])[
        ['gid', 'player_key', 'team', 'posg_pf', 'spread_proxy_home']].copy()
    meta['spread_proxy_home'] = pd.to_numeric(meta['spread_proxy_home'], errors='coerce')
    tr = b[['gid', 'player_key', 'stat', 'trail']].drop_duplicates(
        ['gid', 'player_key', 'stat'])
    x = p.merge(meta, on=['gid', 'player_key'], how='left')
    x = x.merge(tr, left_on=['gid', 'player_key', 'market'],
                right_on=['gid', 'player_key', 'stat'], how='left')
    x = x.drop(columns=['stat'])
    log(f'NBA wide rows={len(x)} matched_trail={x.trail.notna().mean():.3f}')
    return x, b


def build_nfl_wide():
    log('build NFL wide legs')
    p = load_parlay_main('NFL')
    p = p[p.market.isin(['player_reception_yds', 'player_receptions'])].copy()

    nfl = pq.read_table(
        HERE / 'fs_nfl_dataset.parquet',
        columns=['gid', 'date', 'season', 'team', 'position', 'player_name',
                 'target_share']
    ).to_pandas()
    nfl['gid'] = nfl.gid.astype(str)
    nfl['player_key'] = nfl.player_name.astype(str).str.strip().str.lower()
    nfl = nfl.sort_values(['player_key', 'date', 'gid']).reset_index(drop=True)
    nfl['trail'] = nfl.groupby('player_key')['target_share'].transform(
        lambda s: s.shift(1).expanding(min_periods=MIN_PRIOR_NFL).mean())

    meta = nfl.drop_duplicates(['gid', 'player_key'])[
        ['gid', 'player_key', 'team', 'position', 'trail']]
    x = p.merge(meta, on=['gid', 'player_key'], how='left')
    log(f'NFL wide rows={len(x)} matched_team={x.team.notna().mean():.3f}')
    return x, nfl


def make_bundle(a, b, fam, extra=None):
    """a is YES leg for Player-A; b is NO leg for Player-B."""
    out = pd.DataFrame({
        'family': fam,
        'gid': a['gid'].astype(str).to_numpy(),
        'date': a['date'].astype(str).to_numpy(),
        'season': a['season'].astype(str).to_numpy(),
        'team': a['team'].astype(str).to_numpy(),
        'player_A': a['player_key'].astype(str).to_numpy(),
        'player_B': b['player_key'].astype(str).to_numpy(),
        'hit': (a['hit_YES'].to_numpy(float) * b['hit_NO'].to_numpy(float)),
        'p_ind': (a['fair_YES'].to_numpy(float) * b['fair_NO'].to_numpy(float)),
        'ask_prod': (a['ask_YES'].to_numpy(float) * b['ask_NO'].to_numpy(float)),
    })
    ok = (np.isfinite(out['hit']) & np.isfinite(out['p_ind']) &
          np.isfinite(out['ask_prod']) & (out['p_ind'] > 0) &
          (out['ask_prod'] > 0) & (out['player_A'] != out['player_B']))
    out = out[ok].copy()
    return out


def rank_top(x, stat, pos_ok, tight=False):
    y = x[(x.market == stat) & x.trail.notna() &
          x.posg_pf.isin(pos_ok) & x.team.notna()].copy()
    if tight:
        y = y[y.spread_proxy_home.abs() <= TIGHT_SPREAD].copy()
    y = y.sort_values(['gid', 'team', 'trail', 'player_key'],
                      ascending=[True, True, False, True]).reset_index(drop=True)
    y['rk'] = y.groupby(['gid', 'team']).cumcount() + 1
    return y


def pivot_rank_pair(y, fam):
    a = y[y.rk == 1].copy()
    b = y[y.rk == 2].copy()
    keys = ['gid', 'date', 'season', 'team']
    m = a.merge(b, on=keys, suffixes=('_A', '_B'))
    m['player_key'] = m['player_key_A']  # helper for make_bundle
    m['hit_YES'] = m['hit_YES_A']
    m['fair_YES'] = m['fair_YES_A']
    m['ask_YES'] = m['ask_YES_A']
    m['hit_NO'] = m['hit_NO_B']
    m['fair_NO'] = m['fair_NO_B']
    m['ask_NO'] = m['ask_NO_B']
    m['player_key'] = m['player_key_A']
    # make_bundle expects same df for a/b fields on columns; construct directly
    out = pd.DataFrame({
        'family': fam,
        'gid': m['gid'].astype(str),
        'date': m['date'].astype(str),
        'season': m['season'].astype(str),
        'team': m['team'].astype(str),
        'player_A': m['player_key_A'].astype(str),
        'player_B': m['player_key_B'].astype(str),
        'hit': (m['hit_YES_A'].to_numpy(float) * m['hit_NO_B'].to_numpy(float)),
        'p_ind': (m['fair_YES_A'].to_numpy(float) * m['fair_NO_B'].to_numpy(float)),
        'ask_prod': (m['ask_YES_A'].to_numpy(float) * m['ask_NO_B'].to_numpy(float)),
    })
    ok = (np.isfinite(out['hit']) & np.isfinite(out['p_ind']) &
          np.isfinite(out['ask_prod']) & (out['p_ind'] > 0) &
          (out['ask_prod'] > 0) & (out['player_A'] != out['player_B']))
    return out[ok].copy()


def build_nba_families(x):
    fams = {}
    y = rank_top(x, 'reb', {'F', 'C'}, tight=False)
    fams['NBA_REB_TOP2'] = pivot_rank_pair(y, 'NBA_REB_TOP2')
    y = rank_top(x, 'ast', {'G'}, tight=False)
    fams['NBA_AST_COPRIMARY'] = pivot_rank_pair(y, 'NBA_AST_COPRIMARY')
    y = rank_top(x, 'pts', {'G', 'F', 'C'}, tight=True)
    fams['NBA_PTS_TOP2_TIGHT'] = pivot_rank_pair(y, 'NBA_PTS_TOP2_TIGHT')
    for k, v in fams.items():
        log(f'family {k}: n={len(v)} seasons={v.season.value_counts().to_dict()}')
    return fams


def build_nfl_families(x):
    fams = {}
    for mkt, tag in [('player_reception_yds', 'YD'),
                     ('player_receptions', 'REC')]:
        z = x[(x.market == mkt) & x.trail.notna() & x.team.notna()].copy()
        wr = z[z.position == 'WR'].sort_values(
            ['gid', 'team', 'trail', 'player_key'],
            ascending=[True, True, False, True]).reset_index(drop=True)
        wr['rk'] = wr.groupby(['gid', 'team']).cumcount() + 1
        te = z[z.position == 'TE'].sort_values(
            ['gid', 'team', 'trail', 'player_key'],
            ascending=[True, True, False, True]).reset_index(drop=True)
        te['rk'] = te.groupby(['gid', 'team']).cumcount() + 1

        f_wrwr = f'NFL_WR1_WR2_{tag}'
        fams[f_wrwr] = pivot_rank_pair(wr, f_wrwr)

        f_wrte = f'NFL_WR1_TE_{tag}'
        a = wr[wr.rk == 1].copy()
        b = te[te.rk == 1].copy()
        keys = ['gid', 'date', 'season', 'team']
        m = a.merge(b, on=keys, suffixes=('_A', '_B'))
        out = pd.DataFrame({
            'family': f_wrte,
            'gid': m['gid'].astype(str),
            'date': m['date'].astype(str),
            'season': m['season'].astype(str),
            'team': m['team'].astype(str),
            'player_A': m['player_key_A'].astype(str),
            'player_B': m['player_key_B'].astype(str),
            'hit': (m['hit_YES_A'].to_numpy(float) * m['hit_NO_B'].to_numpy(float)),
            'p_ind': (m['fair_YES_A'].to_numpy(float) * m['fair_NO_B'].to_numpy(float)),
            'ask_prod': (m['ask_YES_A'].to_numpy(float) * m['ask_NO_B'].to_numpy(float)),
        })
        ok = (np.isfinite(out['hit']) & np.isfinite(out['p_ind']) &
              np.isfinite(out['ask_prod']) & (out['p_ind'] > 0) &
              (out['ask_prod'] > 0) & (out['player_A'] != out['player_B']))
        fams[f_wrte] = out[ok].copy()
    for k, v in fams.items():
        log(f'family {k}: n={len(v)} seasons={v.season.value_counts().to_dict()}')
    return fams


def cluster_boot_eval(df, l_shrunk, seed):
    """Paired date- and gid-clustered bootstrap for ROI(H,fee), lift, and
    Brier/log-loss delta vs independence. Returns dict keyed by cell."""
    y = df['hit'].to_numpy(float)
    p_ind = df['p_ind'].to_numpy(float)
    p_mod = np.clip(p_ind * l_shrunk, 0.001, 0.999)
    ask = df['ask_prod'].to_numpy(float)
    dates = df['date'].astype(str).to_numpy()
    gids = df['gid'].astype(str).to_numpy()
    n = len(df)
    if n < MIN_N:
        return {'sufficient': False, 'n': int(n)}
    l_point = float(y.sum() / max(p_ind.sum(), 1e-12))
    l_modeled = float(y.sum() / max(p_mod.sum(), 1e-12))
    brier_ind = (y - p_ind) ** 2
    brier_mod = (y - p_mod) ** 2
    eps = 1e-12
    ll_ind = -(y * np.log(np.clip(p_ind, eps, 1 - eps)) +
               (1 - y) * np.log(np.clip(1 - p_ind, eps, 1 - eps)))
    ll_mod = -(y * np.log(np.clip(p_mod, eps, 1 - eps)) +
               (1 - y) * np.log(np.clip(1 - p_mod, eps, 1 - eps)))

    combos = []
    cost_cols = []
    for H in H_GRID:
        price = np.clip(ask / H, 0.01, 0.98)
        for fee_name, fee_fn in [('taker', taker_fee), ('maker', maker_fee)]:
            combos.append((H, fee_name))
            cost_cols.append(price + fee_fn(price))
    cost_mat = np.column_stack(cost_cols)  # n x ncombos

    out = {
        'sufficient': True,
        'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'hit_rate': float(y.mean()),
        'mean_p_ind': float(p_ind.mean()),
        'mean_p_model': float(p_mod.mean()),
        'OOS_L': l_point,
        'modeled_L': l_modeled,
        'brier_ind': float(brier_ind.mean()),
        'brier_model': float(brier_mod.mean()),
        'delta_brier': float(brier_mod.mean() - brier_ind.mean()),
        'll_ind': float(ll_ind.mean()),
        'll_model': float(ll_mod.mean()),
        'delta_ll': float(ll_mod.mean() - ll_ind.mean()),
        'cells': {},
    }

    # base per-cluster sums shared across resamples
    for scheme, clusters, off in [('date', dates, 11), ('gid', gids, 29)]:
        codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
        ncl = len(uniq)
        rng = np.random.default_rng(seed + off)
        idx = rng.integers(0, ncl, size=(B, ncl))
        counts = np.zeros((B, ncl))
        rows = np.repeat(np.arange(B), ncl)
        np.add.at(counts, (rows, idx.ravel()), 1.0)
        S = np.column_stack([
            np.ones(ncl),
            np.bincount(codes, weights=y, minlength=ncl),
            np.bincount(codes, weights=p_ind, minlength=ncl),
            np.bincount(codes, weights=p_mod, minlength=ncl),
            np.bincount(codes, weights=brier_ind, minlength=ncl),
            np.bincount(codes, weights=brier_mod, minlength=ncl),
            np.bincount(codes, weights=ll_ind, minlength=ncl),
            np.bincount(codes, weights=ll_mod, minlength=ncl),
        ])
        T = counts @ S  # B x 8
        nb = np.maximum(T[:, 0], 1.0)
        L_b = T[:, 1] / np.maximum(T[:, 2], 1e-12)
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'p_lift_{scheme}'] = float((1.0 + np.sum(L_b <= 1.0)) / (B + 1.0))
        db_b = (T[:, 5] - T[:, 4]) / nb
        dl_b = (T[:, 7] - T[:, 6]) / nb
        out[f'delta_brier_{scheme}_ci'] = [float(np.percentile(db_b, 2.5)),
                                           float(np.percentile(db_b, 97.5))]
        out[f'p_brier_{scheme}'] = float((1.0 + np.sum(db_b >= 0.0)) / (B + 1.0))
        out[f'delta_ll_{scheme}_ci'] = [float(np.percentile(dl_b, 2.5)),
                                        float(np.percentile(dl_b, 97.5))]
        out[f'p_ll_{scheme}'] = float((1.0 + np.sum(dl_b >= 0.0)) / (B + 1.0))
        out[f'n_clusters_{scheme}'] = int(ncl)

        # costs aggregated per cluster for each combo
        Sc = np.column_stack([
            np.bincount(codes, weights=cost_mat[:, j], minlength=ncl)
            for j in range(cost_mat.shape[1])
        ])
        Tc = counts @ Sc  # B x ncombos
        for j, (H, fee_name) in enumerate(combos):
            roi_b = (T[:, 1] - Tc[:, j]) / np.maximum(Tc[:, j], 1e-12)
            key = f'H={H}|{fee_name}'
            cel = out['cells'].setdefault(key, {'H': H, 'fee': fee_name})
            cst_point = cost_mat[:, j]
            cel['roi'] = float((y.sum() - cst_point.sum()) /
                               max(cst_point.sum(), 1e-12))
            cel[f'roi_{scheme}_ci'] = [
                float(np.percentile(roi_b, 2.5)),
                float(np.percentile(roi_b, 97.5))]
            cel[f'p_roi_{scheme}'] = float(
                (1.0 + np.sum(roi_b <= 0.0)) / (B + 1.0))

    # finalize cells / p_max
    low = out['L_date_ci'][0]
    lowg = out['L_gid_ci'][0]
    out['p_lift_max'] = float(max(out['p_lift_date'], out['p_lift_gid']))
    out['lift_pass_both_ci'] = bool(low > 1.0 and lowg > 1.0)
    out['p_brier_max'] = float(max(out['p_brier_date'], out['p_brier_gid']))
    out['brier_pass_both_ci'] = bool(
        out['delta_brier_date_ci'][1] < 0 and out['delta_brier_gid_ci'][1] < 0)
    out['p_ll_max'] = float(max(out['p_ll_date'], out['p_ll_gid']))
    out['ll_pass_both_ci'] = bool(
        out['delta_ll_date_ci'][1] < 0 and out['delta_ll_gid_ci'][1] < 0)
    for key, cel in out['cells'].items():
        cel['p_roi_max'] = float(max(cel['p_roi_date'], cel['p_roi_gid']))
        cel['both_ci_pos'] = bool(
            cel['roi_date_ci'][0] > 0 and cel['roi_gid_ci'][0] > 0)
    return out


def fit_shrunk_lift(train_df):
    if len(train_df) == 0:
        return {'n_train': 0, 'L_train_raw': None, 'L_train_shrunk': 1.0}
    y = train_df['hit'].to_numpy(float)
    p = train_df['p_ind'].to_numpy(float)
    l_raw = float(y.sum() / max(p.sum(), 1e-12))
    w = len(train_df) / (len(train_df) + K_SHRINK)
    l_shr = 1.0 + w * (l_raw - 1.0)
    l_shr = float(np.clip(l_shr, 0.25, 4.0))
    return {'n_train': int(len(train_df)), 'L_train_raw': l_raw,
            'L_train_shrunk': l_shr, 'shrink_weight': float(w)}


def run_folds(fams):
    fold_res = {}
    split_checks = {}
    for fold in FOLDS:
        fn, tr_s, te_s = fold['name'], fold['train'], fold['test']
        fold_res[fn] = {}
        for fam in FAMILIES:
            df = fams[fam]
            tr = df[df.season.isin(tr_s)].copy()
            te = df[df.season == te_s].copy()
            ov_gid = len(set(tr.gid) & set(te.gid)) if len(tr) and len(te) else 0
            ov_date = len(set(tr.date) & set(te.date)) if len(tr) and len(te) else 0
            assert ov_gid == 0, f'{fam} {fn} gid overlap {ov_gid}'
            assert ov_date == 0, f'{fam} {fn} date overlap {ov_date}'
            key = f'{fn}|{fam}'
            split_checks[key] = {
                'train_seasons': tr_s, 'test_season': te_s,
                'n_train': int(len(tr)), 'n_test': int(len(te)),
                'gid_overlap': int(ov_gid), 'date_overlap': int(ov_date),
                'train_gids': int(tr.gid.nunique()) if len(tr) else 0,
                'test_gids': int(te.gid.nunique()) if len(te) else 0,
            }
            fit = fit_shrunk_lift(tr)
            if len(te) == 0:
                r = {'sufficient': False, 'n': 0, 'fit': fit}
            else:
                r = cluster_boot_eval(te, fit['L_train_shrunk'],
                                      SEED + 1000 * (0 if fn == 'F1' else 1))
                r['fit'] = fit
            fold_res[fn][fam] = r
            log(f'{fn} {fam} n_tr={len(tr)} n_te={len(te)} '
                f'L_tr={fit["L_train_raw"]} L_shr={fit["L_train_shrunk"]} '
                f'L_oos={r.get("OOS_L")} '
                f'roiH618={r.get("cells", {}).get("H=0.618|taker", {}).get("roi")}')
    return fold_res, split_checks


def apply_multiplicity(fold_res):
    """Primary full pre-registered family: 7 families x 2 folds x 3 endpoints
    (taker ROI at H_PRIMARY, OOS lift>1, Brier delta<0) = 42 tests."""
    recs = []
    for fn in ['F1', 'F2']:
        for fam in FAMILIES:
            r = fold_res[fn][fam]
            if not r.get('sufficient'):
                continue
            key = f'{fn}|{fam}'
            cel = r['cells'][f'H={H_PRIMARY}|taker']
            recs.append({'key': key, 'endpoint': 'roi_primary_taker',
                         'p': cel['p_roi_max'], 'value': cel['roi']})
            recs.append({'key': key, 'endpoint': 'lift',
                         'p': r['p_lift_max'], 'value': r['OOS_L']})
            recs.append({'key': key, 'endpoint': 'delta_brier',
                         'p': r['p_brier_max'], 'value': r['delta_brier']})
    p = np.array([r['p'] for r in recs], float) if recs else np.array([])
    qbh = bh_adjust(p) if len(p) else np.array([])
    qh = holm_adjust(p) if len(p) else np.array([])
    for r, qb, qo in zip(recs, qbh, qh):
        r['q_bh'] = float(qb)
        r['q_holm'] = float(qo)
    # attach back to fold_res
    for r in recs:
        fn, fam = r['key'].split('|')
        fold_res[fn][fam].setdefault('multiplicity', {})[r['endpoint']] = {
            'p_max_cluster': r['p'], 'value': r['value'],
            'q_bh': r['q_bh'], 'q_holm': r['q_holm']}
    # secondary grid multiplicity (diagnostic, not gating)
    sec = []
    for fn in ['F1', 'F2']:
        for fam in FAMILIES:
            r = fold_res[fn][fam]
            if not r.get('sufficient'):
                continue
            for ck, cel in r['cells'].items():
                sec.append({'key': f'{fn}|{fam}|{ck}', 'p': cel['p_roi_max'],
                            'roi': cel['roi'], 'H': cel['H'],
                            'fee': cel['fee']})
    sp = np.array([s['p'] for s in sec], float) if sec else np.array([])
    sqb = bh_adjust(sp) if len(sp) else np.array([])
    sqh = holm_adjust(sp) if len(sp) else np.array([])
    for s, qb, qo in zip(sec, sqb, sqh):
        s['q_bh'] = float(qb)
        s['q_holm'] = float(qo)
        parts = s['key'].split('|')
        if len(parts) == 4:
            fn, fam, ck = parts[0], parts[1], '|'.join(parts[2:])
            if ck in fold_res[fn][fam]['cells']:
                fold_res[fn][fam]['cells'][ck]['q_bh_grid'] = float(qb)
                fold_res[fn][fam]['cells'][ck]['q_holm_grid'] = float(qo)
    mult = {
        'primary_family': '7 families x 2 folds x 3 endpoints (taker ROI at H=0.618, OOS lift>1, Brier delta<0)',
        'primary_tests_total': int(len(recs)),
        'primary_min_p': float(np.min(p)) if len(p) else None,
        'primary_min_q_bh': float(np.min(qbh)) if len(qbh) else None,
        'primary_min_q_holm': float(np.min(qh)) if len(qh) else None,
        'primary_bh_le_0.05': int(np.sum(qbh <= 0.05)) if len(qbh) else 0,
        'primary_holm_le_0.05': int(np.sum(qh <= 0.05)) if len(qh) else 0,
        'grid_tests_total': int(len(sec)),
        'grid_min_p': float(np.min(sp)) if len(sp) else None,
        'grid_min_q_bh': float(np.min(sqb)) if len(sqb) else None,
        'grid_bh_le_0.05': int(np.sum(sqb <= 0.05)) if len(sqb) else 0,
        'grid_holm_le_0.05': int(np.sum(sqh <= 0.05)) if len(sqh) else 0,
        'tests': recs,
    }
    return mult


def parse_gid_teams(gid):
    s = str(gid)
    tail = s[7:]
    for i in range(2, len(tail) - 1):
        a, b = tail[:i], tail[i:]
        if a in KALSHI_CODES and b in KALSHI_CODES:
            return a, b
    return None


def build_f3_nba(b_base, nba_wide_train):
    """Zero-refit Dec-2026 NBA forward sanity check. Uses frozen trailing
    stats, team and posg_pf from all history up to 2025-26, and lowest-alt row
    per (gid,date,player_key,market,side) since forward file is mostly NO
    alt-line snapshots. Tight-spread family skipped (no spread in forward)."""
    f = pq.read_table(HERE / 'fs_parlay_forward_legs.parquet').to_pandas()
    f['date'] = f.date.astype(str)
    f['gid'] = f.gid.astype(str)
    f['player_key'] = f.player_key.astype(str).str.strip().str.lower()
    f = f[(f.sport == 'NBA') & (f.date >= '2026-12-01') &
          (~f.date.str[5:10].isin(BAD_MMDD)) & f.market.isin(FWD_MAP)].copy()
    f['stat'] = f.market.map(FWD_MAP)
    f['alt_dist'] = pd.to_numeric(f.alt_dist, errors='coerce').fillna(99.0)
    f = f.sort_values(['gid', 'date', 'player_key', 'stat', 'side', 'alt_dist'])
    f = f.drop_duplicates(['gid', 'date', 'player_key', 'stat', 'side'])
    f = f[['gid', 'date', 'player_key', 'stat', 'side', 'ask', 'fair', 'hit']].copy()
    for c in ['ask', 'fair', 'hit']:
        f[c] = pd.to_numeric(f[c], errors='coerce')
    fw = f.pivot_table(index=['gid', 'date', 'player_key', 'stat'],
                       columns='side', values=['ask', 'fair', 'hit'],
                       aggfunc='first').reset_index()
    fw.columns = ['_'.join([c for c in col if c]) if isinstance(col, tuple)
                  else col for col in fw.columns]
    for c in ['ask_YES', 'ask_NO', 'fair_YES', 'fair_NO', 'hit_YES', 'hit_NO']:
        if c not in fw.columns:
            fw[c] = np.nan

    # frozen meta: latest team, posg_pf, trailing stat per player/stat
    latest_meta = (b_base.sort_values(['date_et', 'gid'])
                   .groupby('player_key').tail(1)[['player_key', 'team', 'posg_pf']])
    frozen_trail = (b_base.sort_values(['date_et', 'gid'])
                    .groupby(['player_key', 'stat']).tail(1)[
                        ['player_key', 'stat', 'trail']])
    last_team = {r.player_key: BASE2KALSHI.get(r.team)
                 for r in latest_meta.itertuples(index=False)}
    te = {r.gid: parse_gid_teams(r.gid) for r in fw[['gid']].drop_duplicates().itertuples(index=False)}
    team_inf = []
    for g, pk in zip(fw.gid, fw.player_key):
        codes = te.get(g)
        code = last_team.get(pk)
        if codes is not None and code in codes:
            team_inf.append(code)
        else:
            team_inf.append(None)
    fw['team'] = team_inf
    fw = fw.merge(latest_meta[['player_key', 'posg_pf']],
                  on='player_key', how='left')
    fw = fw.merge(frozen_trail, on=['player_key', 'stat'], how='left')
    fw['season'] = '2026-27-Dec'
    fw['spread_proxy_home'] = np.nan

    fams = {}
    for fam, stat, pos, tight in [
            ('NBA_REB_TOP2', 'reb', {'F', 'C'}, False),
            ('NBA_AST_COPRIMARY', 'ast', {'G'}, False)]:
        y = fw[(fw.stat == stat) & fw.trail.notna() &
               fw.posg_pf.isin(pos) & fw.team.notna()].copy()
        if len(y) == 0:
            fams[fam] = pd.DataFrame()
            continue
        y = y.sort_values(['gid', 'team', 'trail', 'player_key'],
                          ascending=[True, True, False, True]).reset_index(drop=True)
        y['rk'] = y.groupby(['gid', 'team']).cumcount() + 1
        fams[fam] = pivot_rank_pair(y, fam)
    fams['NBA_PTS_TOP2_TIGHT'] = pd.DataFrame()
    return fams, int(len(fw)), int(fw.gid.nunique())


def compute_gates(fold_res, mult):
    edge_by_fam = {}
    deploy_by_fam = {}
    for fam in FAMILIES:
        ok_edge = True
        ok_dep = True
        detail_e = {}
        detail_d = {}
        for fn in ['F1', 'F2']:
            r = fold_res[fn][fam]
            if not r.get('sufficient'):
                ok_edge = False
                ok_dep = False
                detail_e[fn] = 'insufficient'
                detail_d[fn] = 'insufficient'
                continue
            cel = r['cells'][f'H={H_PRIMARY}|taker']
            m = r.get('multiplicity', {})
            q_roi = m.get('roi_primary_taker', {}).get('q_bh')
            e_pass = bool(cel['both_ci_pos'] and cel['roi'] > 0 and
                          q_roi is not None and q_roi <= 0.05)
            detail_e[fn] = {'roi': cel['roi'], 'both_ci_pos': cel['both_ci_pos'],
                            'q_bh': q_roi, 'pass': e_pass}
            ok_edge = ok_edge and e_pass
            q_b = m.get('delta_brier', {}).get('q_bh')
            d_pass = bool(r['brier_pass_both_ci'] and r['ll_pass_both_ci'] and
                          q_b is not None and q_b <= 0.05)
            detail_d[fn] = {'delta_brier': r['delta_brier'],
                            'delta_ll': r['delta_ll'],
                            'brier_both_ci': r['brier_pass_both_ci'],
                            'll_both_ci': r['ll_pass_both_ci'],
                            'q_bh': q_b, 'pass': d_pass}
            ok_dep = ok_dep and d_pass
        edge_by_fam[fam] = {'pass': bool(ok_edge), 'folds': detail_e}
        deploy_by_fam[fam] = {'pass': bool(ok_dep), 'folds': detail_d}
    EDGE = bool(any(v['pass'] for v in edge_by_fam.values()))
    DEPLOYABLE_FIX = bool(any(v['pass'] for v in deploy_by_fam.values()))
    return {
        'EDGE': EDGE,
        'DEPLOYABLE_FIX': DEPLOYABLE_FIX,
        'EDGE_by_family': edge_by_fam,
        'DEPLOYABLE_FIX_by_family': deploy_by_fam,
        'EDGE_gate': (f'family passes if taker ROI at H={H_PRIMARY} > 0 with '
                      'both date & gid 95% CI > 0 AND BH q<=0.05 in BOTH F1 and F2'),
        'DEPLOYABLE_FIX_gate': ('family passes if train-shrunk lift model beats '
                                'independence on Brier AND log-loss with both '
                                'date & gid 95% CI upper < 0 AND BH q<=0.05 '
                                'in BOTH F1 and F2'),
    }


def build_report(result):
    L = []
    L.append('# FBQ-357 — Mixed-Direction (YES + NO) Teammate Usage & Target-Share Substitution Bundles')
    L.append('')
    L.append(f"**Verdict: {'EDGE' if result['gates']['EDGE'] else 'NO EDGE'}** "
             f"(EDGE={result['gates']['EDGE']}, "
             f"DEPLOYABLE_FIX={result['gates']['DEPLOYABLE_FIX']}).")
    L.append('')
    L.append('Research only. Read-only derived parquet inputs; no SQLite opened, '
             'no bets/RFQs/APIs/live processes/secrets touched, no raw prediction '
             'dumps written, no git push.')
    L.append('')
    L.append('## Hypothesis and pre-registered design')
    L.append('- Zero-sum teammate usage competition implies mixed-direction '
             'bundle A=YES + B=NO should have lift '
             '`L = P(A=YES,B=NO)/(P(A=YES)P(B=NO)) > 1` if players compete for '
             'finite rebounds/assists/points/targets.')
    L.append(f'- Families: `NBA_REB_TOP2` (F/C top-2 trailing mean REB), '
             f'`NBA_AST_COPRIMARY` (G top-2 trailing mean AST), '
             f'`NBA_PTS_TOP2_TIGHT` (top-2 trailing mean PTS, '
             f'|spread_proxy_home|<={TIGHT_SPREAD}), '
             '`NFL_WR1_WR2_YD`, `NFL_WR1_TE_YD`, `NFL_WR1_WR2_REC`, '
             '`NFL_WR1_TE_REC` (WR/TE ranked by causal trailing target_share).')
    L.append(f'- Ranking is strictly pre-game: expanding mean of prior actuals, '
             f'shifted 1 game (NBA min {MIN_PRIOR_NBA} prior games, NFL min '
             f'{MIN_PRIOR_NFL}); no current-game information.')
    L.append(f'- Pricing: combo price proxy `clip(ask_YES_A * ask_NO_B / H, 0.01, 0.98)` '
             f'for H in {H_GRID}; exact fees taker '
             '`ceil(0.07*p*(1-p)*100)/100` and maker stress '
             '`ceil(0.0175*p*(1-p)*100)/100`. H=0.618 is the strict gate haircut.')
    L.append(f'- Walk-forward folds: F1 train 2023-24 -> test 2024-25; F2 train '
             f'2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit NBA forward. '
             'Nov 28-29 excluded; zero gid/date overlap asserted.')
    L.append(f'- Bootstrap: B={B} paired date-clustered and gid-clustered 95% CIs.')
    L.append(f'- Train-shrunk lift: `L_shrunk = 1 + w*(L_train-1)`, '
             f'`w = n_train/(n_train+{int(K_SHRINK)})`, clipped [0.25,4]; '
             'applied zero-refit to test.')
    L.append('')
    L.append('## Data census')
    for k, v in result['census'].items():
        L.append(f'- `{k}`: {json.dumps(v)}')
    L.append('')
    L.append('## F1 / F2 results (H=0.618 taker primary; H grid diagnostics in JSON)')
    L.append('| fold | family | n | n_train | L_train | L_shrunk | OOS L | L CI date | L CI gid | '
             'ROI H=.618 taker | ROI CI date | ROI CI gid | dBrier | '
             'qBH(ROI) | qBH(L) | qBH(dBrier) |')
    L.append('|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|')
    for fn in ['F1', 'F2']:
        for fam in FAMILIES:
            r = result['fold_results'][fn][fam]
            fit = r.get('fit', {})
            if not r.get('sufficient'):
                L.append(f'| {fn} | {fam} | {r.get("n", 0)} | {fit.get("n_train", 0)} | -- | -- | '
                         '-- | -- | -- | -- | -- | -- | -- | -- | -- | -- |')
                continue
            cel = r['cells'][f'H={H_PRIMARY}|taker']
            m = r.get('multiplicity', {})
            L.append(
                f'| {fn} | {fam} | {r["n"]} | {fit.get("n_train")} | '
                f'{fit.get("L_train_raw"):.3f} | {fit.get("L_train_shrunk"):.3f} | '
                f'{r["OOS_L"]:.3f} | [{r["L_date_ci"][0]:.3f}, {r["L_date_ci"][1]:.3f}] | '
                f'[{r["L_gid_ci"][0]:.3f}, {r["L_gid_ci"][1]:.3f}] | '
                f'{cel["roi"]:+.4f} | '
                f'[{cel["roi_date_ci"][0]:+.4f}, {cel["roi_date_ci"][1]:+.4f}] | '
                f'[{cel["roi_gid_ci"][0]:+.4f}, {cel["roi_gid_ci"][1]:+.4f}] | '
                f'{r["delta_brier"]:+.5f} | '
                f'{m.get("roi_primary_taker", {}).get("q_bh")} | '
                f'{m.get("lift", {}).get("q_bh")} | '
                f'{m.get("delta_brier", {}).get("q_bh")} |')
    L.append('')
    L.append('## H-grid ROI by family (taker; F1 / F2)')
    L.append('| family | H | maker/taker | F1 ROI | F2 ROI | F1 q_grid | F2 q_grid |')
    L.append('|---|---:|---|---:|---:|---:|---:|')
    for fam in FAMILIES:
        for H in H_GRID:
            for fee_name in ['taker', 'maker']:
                vals = []
                for fn in ['F1', 'F2']:
                    r = result['fold_results'][fn][fam]
                    if r.get('sufficient'):
                        cel = r['cells'].get(f'H={H}|{fee_name}')
                        if cel:
                            vals.append(f"{cel['roi']:+.4f}")
                        else:
                            vals.append('--')
                    else:
                        vals.append('--')
                qs = []
                for fn in ['F1', 'F2']:
                    r = result['fold_results'][fn][fam]
                    if r.get('sufficient'):
                        cel = r['cells'].get(f'H={H}|{fee_name}', {})
                        qs.append(str(cel.get('q_bh_grid')))
                    else:
                        qs.append('--')
                L.append(f'| {fam} | {H} | {fee_name} | {vals[0]} | {vals[1]} | '
                         f'{qs[0]} | {qs[1]} |')
    L.append('')
    L.append('## Multiplicity')
    mm = result['multiplicity']
    L.append(f"- Primary pre-registered family: {mm['primary_family']}.")
    L.append(f"- Primary tests={mm['primary_tests_total']}, "
             f"min p={mm['primary_min_p']}, min BH q={mm['primary_min_q_bh']}, "
             f"min Holm q={mm['primary_min_q_holm']}, "
             f"BH<=0.05={mm['primary_bh_le_0.05']}, "
             f"Holm<=0.05={mm['primary_holm_le_0.05']}.")
    L.append(f"- Secondary H-grid stress cells={mm['grid_tests_total']}, "
             f"min BH q={mm['grid_min_q_bh']}, "
             f"BH<=0.05={mm['grid_bh_le_0.05']}, "
             f"Holm<=0.05={mm['grid_holm_le_0.05']} (diagnostic only).")
    L.append('')
    L.append('## F3 Dec-2026 zero-refit NBA forward sanity')
    f3 = result['f3']
    L.append(f"- Forward NBA rows prepared={f3.get('n_rows')}, gids={f3.get('n_gids')}; "
             'NFL unavailable (no NFL rows in forward file); tight-spread family '
             'skipped (no spread field in forward file).')
    for fam, v in f3.get('families', {}).items():
        if not v.get('sufficient'):
            L.append(f'- `{fam}`: n={v.get("n", 0)} (insufficient, no claim).')
        else:
            L.append(f'- `{fam}`: n={v["n"]}, OOS L={v["OOS_L"]:.3f} '
                     f'CI date={v["L_date_ci"]}, CI gid={v["L_gid_ci"]}, '
                     f'ROI H=.618 taker={v["cells"]["H=0.618|taker"]["roi"]:+.4f}, '
                     f'CI date={v["cells"]["H=0.618|taker"]["roi_date_ci"]}, '
                     f'CI gid={v["cells"]["H=0.618|taker"]["roi_gid_ci"]}.')
    L.append('')
    L.append('## Gate verdicts')
    L.append(f"- **EDGE: {result['gates']['EDGE']}** — {result['gates']['EDGE_gate']}.")
    L.append(f"- **DEPLOYABLE_FIX: {result['gates']['DEPLOYABLE_FIX']}** — "
             f"{result['gates']['DEPLOYABLE_FIX_gate']}.")
    for fam in FAMILIES:
        L.append(f"- `{fam}`: EDGE={result['gates']['EDGE_by_family'][fam]['pass']}, "
                 f"DEPLOYABLE_FIX={result['gates']['DEPLOYABLE_FIX_by_family'][fam]['pass']}.")
    L.append('')
    L.append('## Limitations')
    L.append('- Historical combo ask is a proxy (product of single-leg ask '
             'proxies) with no observed multi-leg Kalshi quote; ROI is a '
             'translated-price calculation under the RFQ haircut H grid.')
    L.append('- NBA/NFL historical asks are sportsbook-consensus/translated '
             'proxies, not executable Kalshi order-book quotes.')
    L.append('- Forward F3 NBA file has sparse YES coverage and no team/spread '
             'fields; team and trailing stats are frozen from history, so F3 is '
             'sanity-only.')
    L.append('- Nov 28-29 dates excluded throughout.')
    L.append('')
    L.append('## Artifacts')
    L.append('- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.py`')
    L.append('- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.json`')
    L.append('- `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.md`')
    return '\n'.join(L) + '\n'


def main():
    log('start FBQ-357')
    nba_wide, b_base = build_nba_wide()
    nfl_wide, nfl_base = build_nfl_wide()
    fams = {}
    fams.update(build_nba_families(nba_wide))
    fams.update(build_nfl_families(nfl_wide))

    # census
    census = {
        'nba_main_leg_rows_wide': int(len(nba_wide)),
        'nfl_main_leg_rows_wide': int(len(nfl_wide)),
        'bundles_by_family': {k: int(len(v)) for k, v in fams.items()},
        'bundles_seasons_by_family': {
            k: {str(s): int(n) for s, n in v.season.value_counts().items()}
            for k, v in fams.items()},
        'detail': {
            'ranking_min_prior_nba': MIN_PRIOR_NBA,
            'ranking_min_prior_nfl': MIN_PRIOR_NFL,
            'tight_spread_cut': TIGHT_SPREAD,
            'nov28_29_excluded': True,
        },
    }

    log('run F1/F2 folds')
    fold_res, split_checks = run_folds(fams)
    mult = apply_multiplicity(fold_res)
    gates = compute_gates(fold_res, mult)

    log('F3 forward NBA')
    f3_fams, n_f3_rows, n_f3_gids = build_f3_nba(b_base, nba_wide)
    f3_res = {'n_rows': int(n_f3_rows), 'n_gids': int(n_f3_gids),
              'families': {}}
    # frozen lift from all historical seasons
    for fam in ['NBA_REB_TOP2', 'NBA_AST_COPRIMARY', 'NBA_PTS_TOP2_TIGHT']:
        hist = fams[fam]
        fit_all = fit_shrunk_lift(hist)
        df3 = f3_fams.get(fam, pd.DataFrame())
        if df3 is None or len(df3) < MIN_N_F3:
            f3_res['families'][fam] = {
                'sufficient': False, 'n': int(0 if df3 is None else len(df3)),
                'fit_all_history': fit_all}
        else:
            r3 = cluster_boot_eval(df3, fit_all['L_train_shrunk'], SEED + 777)
            r3['fit_all_history'] = fit_all
            f3_res['families'][fam] = r3
            log(f'F3 {fam} n={r3.get("n")} L={r3.get("OOS_L")} '
                f'roi={r3.get("cells", {}).get("H=0.618|taker", {}).get("roi")}')

    result = {
        'study': STUDY,
        'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'seed': SEED,
        'B': B,
        'design': {
            'families': FAMILIES,
            'folds': FOLDS,
            'h_grid': H_GRID,
            'h_primary': H_PRIMARY,
            'fees': {'taker': 'ceil(0.07*p*(1-p)*100)/100',
                     'maker': 'ceil(0.0175*p*(1-p)*100)/100'},
            'combo_price': 'clip(prod(leg asks)/H, 0.01, 0.98)',
            'lift_definition': 'P(A=YES,B=NO)/(P(A=YES)*P(B=NO)); baseline p_ind=fair_YES_A*fair_NO_B',
            'train_shrink_k': K_SHRINK,
            'bad_dates_excluded': sorted(BAD_MMDD),
        },
        'census': census,
        'split_checks': split_checks,
        'fold_results': fold_res,
        'multiplicity': mult,
        'gates': gates,
        'f3': f3_res,
    }
    result = sanitize(result)

    out_json = HERE / 'fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.json'
    with open(out_json, 'w') as fh:
        json.dump(result, fh, indent=2, allow_nan=False)
    log(f'wrote {out_json}')

    out_md = HERE / 'fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.md'
    out_md.write_text(build_report(result))
    log(f'wrote {out_md}')

    # 5-line verified summary appended to MASTER_FINDINGS.md
    best = None
    for fn in ['F1', 'F2']:
        for fam in FAMILIES:
            r = fold_res[fn][fam]
            if r.get('sufficient'):
                cel = r['cells']['H=0.618|taker']
                row = (fam, fn, r['n'], r['OOS_L'], cel['roi'],
                       r['L_date_ci'], r['L_gid_ci'])
                if best is None or cel['roi'] > best[4]:
                    best = row
    fams_pass_e = [f for f in FAMILIES if gates['EDGE_by_family'][f]['pass']]
    fams_pass_d = [f for f in FAMILIES if gates['DEPLOYABLE_FIX_by_family'][f]['pass']]
    lines = []
    lines.append(f"\n## FBQ-357 verified summary ({time.strftime('%Y-%m-%d')})\n")
    lines.append(
        f"1. **Verdict:** **{'EDGE' if gates['EDGE'] else 'NO EDGE'}** "
        f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"7 pre-registered mixed-direction (YES+NO) zero-sum teammate "
        f"substitution families (NBA REB top-2 F/C, AST co-primary G, PTS top-2 "
        f"tight-spread; NFL WR1/WR2 & WR1/TE receiving yards/receptions), F1/F2 "
        f"strict walk-forward, Nov 28-29 excluded, zero gid/date overlap asserted; "
        f"B={B} date+gid clustered bootstrap, exact Kalshi taker/maker fees, H grid "
        f"{H_GRID}.")
    if best is not None:
        lines.append(
            f"2. **Best cell:** {best[0]} {best[1]} n={best[2]} OOS L={best[3]:.3f} "
            f"CI date={best[5]} CI gid={best[6]}, taker ROI@H=0.618={best[4]:+.4f}; "
            f"all family/fold H-grid outcomes in JSON/MD.")
    else:
        lines.append("2. **Best cell:** none sufficient.")
    pf = {fn: {fam: fold_res[fn][fam].get('fit', {}).get('L_train_raw')
               for fam in FAMILIES} for fn in ['F1', 'F2']}
    lines.append(
        f"3. **Lift evidence:** train realized lifts by fold={pf}; "
        f"families passing EDGE gates={fams_pass_e}; families passing "
        f"DEPLOYABLE_FIX gates={fams_pass_d}; primary multiplicity tests="
        f"{mult['primary_tests_total']} min p={mult['primary_min_p']} "
        f"min BH q={mult['primary_min_q_bh']} min Holm q={mult['primary_min_q_holm']}, "
        f"BH<=0.05={mult['primary_bh_le_0.05']}, Holm<=0.05={mult['primary_holm_le_0.05']}.")
    f3bits = []
    for fam, v in f3_res['families'].items():
        if v.get('sufficient'):
            f3bits.append(f"{fam}:n={v['n']},L={v['OOS_L']:.3f},"
                          f"ROI618={v['cells']['H=0.618|taker']['roi']:+.4f}")
        else:
            f3bits.append(f"{fam}:n={v.get('n', 0)} insufficient")
    lines.append(
        f"4. **F3 Dec-2026 zero-refit NBA forward sanity:** forward rows="
        f"{n_f3_rows}, gids={n_f3_gids}; " + '; '.join(f3bits) +
        "; NFL forward unavailable; tight-spread family skipped (no forward spread).")
    lines.append(
        "5. **Artifacts:** `fbq357_mixed_direction_usage_target_substitution_yes_no_bundles.py/.json/.md`; "
        "read-only parquet inputs only, no SQLite opened, no raw prediction dumps "
        "retained, no bets/APIs/secrets/live processes touched, no git commit/push.")
    with open(HERE / 'MASTER_FINDINGS.md', 'a') as fh:
        fh.write('\n'.join(lines) + '\n')
    log('appended MASTER_FINDINGS.md')
    log('DONE')


if __name__ == '__main__':
    main()
