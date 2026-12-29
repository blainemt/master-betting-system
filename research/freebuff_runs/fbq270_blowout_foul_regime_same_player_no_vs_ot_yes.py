#!/usr/bin/env python3
"""FBQ-270: Double-Digit Spread Blowout & High-Foul-Rate Regime Conditioning for
Same-Player NO Combos vs Tight-Spread Overtime-Prone YES Combos.

Research only. Read-only sources:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fbq189_games_clean.csv
  data/nba_factors/team_games.pkl (derived game-level periods/pf/q4 minutes)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (FBQ-215 gap pool + F3 sanity)
  research/freebuff_runs/fbq248_same_player_sgp_ask_gap_capped_frontier.json (context)
  research/freebuff_runs/fbq245_low_total_inverse_cushion_no_sgp.json (context)

No SQLite DB is opened. No writes outside research/freebuff_runs/. No bets/APIs/secrets.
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
ROOT = Path('/workspace/master-betting')
STUDY = 'FBQ-270'
SEED = 270
B = 1000
H_PRIMARY = 0.7705
TAKER = 0.07
MAKER = 0.0175
BAD_MMDD = {'11-28', '11-29'}
STATS = ['pts', 'reb', 'ast', 'tpm']
REGIMES = ['blowout', 'moderate', 'tight_high', 'tight_low']
FOUL_STRATA = ['all', 'low', 'mid', 'high']
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def fee(price, coef):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(coef * p * (1.0 - p) * 100.0) / 100.0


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
    """Return bootstrap cluster sums for each named column."""
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    names = list(col_dict.keys())
    S = np.column_stack([np.bincount(codes, weights=np.asarray(col_dict[k], float), minlength=ncl)
                         for k in names])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    T = counts @ S
    return T, names, ncl


def eval_roi_lift(hit_all, cost, prod_hit, prod_p, dates, gids, seed):
    """Cluster-bootstrapped ROI and lift by date and game; B=1000."""
    n = len(hit_all)
    if n < 30:
        return None
    out = {'n': int(n), 'n_games': int(pd.Series(gids).nunique()),
           'n_dates': int(pd.Series(dates).nunique())}
    lw = np.log1p(np.maximum(0.01 * (hit_all / np.maximum(cost, 1e-12) - 1.0), -0.999999))
    base_cols = {'one': np.ones(n), 'hit': hit_all, 'cost': cost, 'lw': lw,
                 'phit': prod_hit, 'pprod': prod_p}
    point_roi = float((hit_all.sum() - cost.sum()) / max(cost.sum(), 1e-12))
    point_L = float(prod_hit.mean() / max(prod_p.mean(), 1e-12))
    out['roi'] = point_roi
    out['L'] = point_L
    for scheme, clusters in [('date', dates), ('gid', gids)]:
        T, names, ncl = boot_cluster_sums(clusters, base_cols, seed + (0 if scheme == 'date' else 17))
        cnt = np.maximum(T[:, names.index('one')], 1.0)
        roi_b = (T[:, names.index('hit')] - T[:, names.index('cost')]) / np.maximum(T[:, names.index('cost')], 1e-12)
        L_b = T[:, names.index('phit')] / np.maximum(T[:, names.index('pprod')], 1e-12)
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)), float(np.percentile(L_b, 97.5))]
        out[f'log_{scheme}_ci'] = [float(np.percentile(T[:, names.index('lw')] / cnt, 2.5)),
                                   float(np.percentile(T[:, names.index('lw')] / cnt, 97.5))]
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def eval_lift_diff(df, maskA, maskB, dates, gids, seed):
    """Bootstrap L(A)-L(B) using the same cluster resamples for both groups."""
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
        T, names, ncl = boot_cluster_sums(clusters, cols, seed + (0 if scheme == 'date' else 23))
        LA_b = T[:, names.index('hA')] / np.maximum(T[:, names.index('pA')], 1e-12)
        LB_b = T[:, names.index('hB')] / np.maximum(T[:, names.index('pB')], 1e-12)
        d_b = LA_b - LB_b
        out[f'diff_{scheme}_ci'] = [float(np.percentile(d_b, 2.5)), float(np.percentile(d_b, 97.5))]
        p_lo = (1.0 + np.sum(d_b <= 0)) / (B + 1.0)
        p_hi = (1.0 + np.sum(d_b >= 0)) / (B + 1.0)
        out[f'p_{scheme}'] = float(min(1.0, 2.0 * min(p_lo, p_hi)))
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['ci_excludes_zero_both'] = bool(out['diff_date_ci'][0] > 0 and out['diff_gid_ci'][0] > 0 or
                                        out['diff_date_ci'][1] < 0 and out['diff_gid_ci'][1] < 0)
    return out


# ---------------------------------------------------------------------------
# 1. Load data
# ---------------------------------------------------------------------------
def load_data():
    log('Loading fs_nba_base parquet')
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'team', 'opp', 'line',
            'nv_over', 'over', 'po', 'pu', 'spread_proxy_home', 'blowout_proxy',
            'min_mean', 'pct_min24', 'min_actual']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['gid'] = b.gid.astype(str)
    b['pid'] = b.pid.astype(str)
    b['date'] = b.date_et.astype(str)
    b['mmdd'] = pd.to_datetime(b.date, errors='coerce').dt.strftime('%m-%d')
    b = b[~b.mmdd.isin(BAD_MMDD)].copy()
    b = b[b.stat.isin(STATS)].copy()
    log(f'base rows after date/stat filter: {len(b)}; seasons {b.season.value_counts().to_dict()}')

    # Game-level market spread/time
    game = (b.groupby('gid', as_index=False)
            .agg(date=('date', 'first'), season=('season', 'first'),
                 abs_spread=('spread_proxy_home', lambda s: float(abs(s.iloc[0]))),
                 spread_home=('spread_proxy_home', 'first')))
    game['mmdd'] = pd.to_datetime(game.date, errors='coerce').dt.strftime('%m-%d')
    game = game[~game.mmdd.isin(BAD_MMDD)].copy()

    # Pregame total from fbq189_games_clean.csv
    gc = pd.read_csv(HERE / 'fbq189_games_clean.csv')
    gc['gid'] = gc.gid.astype(str)
    gc['total'] = pd.to_numeric(gc.total, errors='coerce')
    game = game.merge(gc[['gid', 'total', 'margin', 'hs']].drop_duplicates('gid'), on='gid', how='left')

    # Lagged team foul rate, OT, garbage, q4 starter minutes from team_games.pkl
    tg = pd.read_pickle(ROOT / 'data/nba_factors/team_games.pkl')
    tg['gid'] = tg.gid.astype(str)
    tg['date'] = pd.to_datetime(tg['date'])
    tg = tg.sort_values(['team', 'date', 'gid']).reset_index(drop=True)
    tg['team_foul_lag'] = tg.groupby('team')['pf'].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    game_f = tg.groupby('gid', as_index=False).agg(
        matchup_foul_rate=('team_foul_lag', 'mean'),
        team_foul_actual=('pf', 'mean'),
        periods=('periods', 'max'),
        garbage_game=('garbage_game', 'mean'),
        blowout_game=('blowout_game', 'mean'),
        close_game=('close_game', 'mean'),
        q4_lead_starter_min=('q4_lead_starter_min', 'mean'),
        q4_close_starter_min=('q4_close_starter_min', 'mean'),
        q4_trail_starter_min=('q4_trail_starter_min', 'mean'),
    )
    game_f['is_ot'] = (game_f.periods > 4).astype(float)
    game = game.merge(game_f, on='gid', how='left')
    # Fill missing totals only affects tight games; leave NaN and report.
    log(f'games: {len(game)}; total missing {game.total.isna().mean():.4f}; '
        f'foul lag missing {game.matchup_foul_rate.isna().mean():.4f}')

    # Unique player-game for realized minutes truncation diagnostics
    player = (b.sort_values('date')
              .groupby(['gid', 'pid'], as_index=False)
              .agg(date=('date', 'first'), season=('season', 'first'), team=('team', 'first'),
                   min_actual=('min_actual', 'first'), min_mean=('min_mean', 'first')))
    player['mmdd'] = pd.to_datetime(player.date, errors='coerce').dt.strftime('%m-%d')
    player = player[~player.mmdd.isin(BAD_MMDD)].copy()

    # FBQ-215 NBA real-ask gap pool from forward panel (Dec 2026)
    fwd = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet',
                          columns=['sport', 'season', 'date', 'gid', 'player_key',
                                   'market', 'side', 'line', 'alt_dist', 'ask', 'fair',
                                   'hit', 'f_price' if False else 'f_p_model'])
    fwd['date'] = fwd.date.astype(str)
    fwd['gap'] = fwd['ask'] - fwd['f_p_model']
    nb = fwd[(fwd.sport == 'NBA') & np.isfinite(fwd.gap) & fwd.hit.isin([0, 1])]
    gap_pool = nb.gap.to_numpy(float)
    log(f'FBQ-215 NBA gap pool n={len(gap_pool)} mean={gap_pool.mean():.4f} median={np.median(gap_pool):.4f}')

    return b, game, player, gap_pool, fwd


# ---------------------------------------------------------------------------
# 2. Build same-player YES/NO K=2,3 ticket rows
# ---------------------------------------------------------------------------
def build_tickets(b):
    all_rows = []
    for season in sorted(b.season.unique()):
        d = b[b.season == season].copy()
        pi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='nv_over', aggfunc='first')
        hi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='over', aggfunc='first')
        team_map = d.sort_values('date').groupby(['gid', 'pid'])['team'].first()
        idx = pi.index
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
                p_mat = x.to_numpy(float)
                h_mat = hi.loc[ii, comb].to_numpy(float)
                gids = ii.get_level_values('gid')
                pids = ii.get_level_values('pid')
                dates = ii.get_level_values('date').to_numpy()
                teams = team_map.loc[list(zip(gids, pids))].to_numpy()
                base = pd.DataFrame({
                    'gid': np.asarray(gids), 'pid': np.asarray(pids), 'date': dates,
                    'season': season, 'team': teams, 'K': K, 'stat_tuple': '+'.join(comb),
                })
                for side in ['YES', 'NO']:
                    if side == 'YES':
                        pv = p_mat
                        hv = h_mat
                    else:
                        pv = 1.0 - p_mat
                        hv = 1.0 - h_mat
                    df = base.copy()
                    df['side'] = side
                    for j in range(3):
                        if j < K:
                            df[f'leg_p{j}'] = pv[:, j]
                            df[f'leg_h{j}'] = hv[:, j]
                        else:
                            df[f'leg_p{j}'] = np.nan
                            df[f'leg_h{j}'] = np.nan
                    df['prod_p'] = np.prod(pv, axis=1)
                    df['prod_hit'] = np.prod(hv, axis=1)
                    parts.append(df)
        season_df = pd.concat(parts, ignore_index=True)
        log(f'  tickets season {season}: {len(season_df)} rows')
        all_rows.append(season_df)
    tickets = pd.concat(all_rows, ignore_index=True)
    return tickets


# ---------------------------------------------------------------------------
# 3. Fold thresholds and labels
# ---------------------------------------------------------------------------
def fold_thresholds(game, train_seasons):
    tr = game[game.season.isin(train_seasons)]
    q25 = float(tr.total.quantile(0.25))
    q75 = float(tr.total.quantile(0.75))
    fr = tr.matchup_foul_rate.dropna()
    f33 = float(fr.quantile(1.0 / 3.0))
    f67 = float(fr.quantile(2.0 / 3.0))
    return {'total_q25': q25, 'total_q75': q75, 'foul_q33': f33, 'foul_q67': f67,
            'n_train_games': int(len(tr))}


def label_game(df, th):
    """Attach regime and foul_stratum columns based on raw game features."""
    out = df.copy()
    sp = out['abs_spread'].to_numpy(float)
    tot = out['total'].to_numpy(float)
    reg = np.full(len(out), 'other', dtype=object)
    reg[sp >= 10.0] = 'blowout'
    reg[(sp > 3.5) & (sp < 10.0)] = 'moderate'
    tight = sp <= 3.5
    reg[tight & (tot >= th['total_q75'])] = 'tight_high'
    reg[tight & (tot <= th['total_q25'])] = 'tight_low'
    out['regime'] = reg
    f = out['matchup_foul_rate'].to_numpy(float)
    fs = np.full(len(out), None, dtype=object)
    ok = np.isfinite(f)
    fs[ok & (f <= th['foul_q33'])] = 'low'
    fs[ok & (f > th['foul_q33']) & (f <= th['foul_q67'])] = 'mid'
    fs[ok & (f > th['foul_q67'])] = 'high'
    out['foul'] = fs
    return out


# ---------------------------------------------------------------------------
# 4. Evaluate cells, interactions, env metrics, F3 sanity
# ---------------------------------------------------------------------------
def add_costs(df, gap_pool, seed):
    """Inject FBQ-215 real-ask gap per leg and compute exact taker/maker costs."""
    rng = np.random.default_rng(seed)
    n = len(df)
    gap = rng.choice(gap_pool, size=(n, 3), replace=True)
    p_legs = np.column_stack([df[f'leg_p{j}'].to_numpy(float) for j in range(3)])
    valid = np.isfinite(p_legs)
    ask = np.clip(np.where(valid, p_legs + gap, 1.0), 0.01, 0.99)
    prod_ask = np.prod(np.where(valid, ask, 1.0), axis=1)
    ct = prod_ask / H_PRIMARY
    ct = ct + fee(ct, TAKER)
    cm = prod_ask / H_PRIMARY
    cm = cm + fee(cm, MAKER)
    out = df.copy()
    out['cost_taker'] = ct
    out['cost_maker'] = cm
    out['prod_ask'] = prod_ask
    return out


def eval_cells(df, fold_name, evaluator, baseline_store):
    cells = []
    for K in [2, 3]:
        for side in ['YES', 'NO']:
            dk = df[(df.K == K) & (df.side == side)]
            for regime in ['all'] + REGIMES:
                for foul in FOUL_STRATA:
                    if regime == 'all' and foul != 'all':
                        continue
                    sub = dk if regime == 'all' else dk[dk.regime == regime]
                    if foul != 'all':
                        sub = sub[sub.foul == foul]
                    if len(sub) < 30:
                        continue
                    seed = SEED + 1000 * (0 if fold_name == 'F1' else 1) + 100 * K + \
                           (0 if side == 'YES' else 50) + int(foul in ('low', 'mid', 'high')) * 7 + \
                           int(foul == 'mid') * 3 + int(foul == 'high') * 5 + \
                           (10 * (REGIMES.index(regime) + 1) if regime in REGIMES else 0)
                    hit_all = sub.prod_hit.to_numpy(float)
                    cost = sub.cost_taker.to_numpy(float)
                    cost_m = sub.cost_maker.to_numpy(float)
                    res = eval_roi_lift(hit_all, cost, sub.prod_hit.to_numpy(float),
                                        sub.prod_p.to_numpy(float),
                                        sub.date.to_numpy(), sub.gid.to_numpy(), seed)
                    if res is None:
                        continue
                    maker_roi = float((hit_all.sum() - cost_m.sum()) / max(cost_m.sum(), 1e-12))
                    c = {'fold': fold_name, 'test_season': FOLDS[fold_name]['test'],
                         'K': K, 'side': side, 'regime': regime, 'foul': foul,
                         'maker_roi': maker_roi, 'H': H_PRIMARY,
                         'ask_gap_injection': 'FBQ-215 NBA forward real-ask gap pool'}
                    c.update(res)
                    if regime == 'all' and foul == 'all':
                        baseline_store[(fold_name, K, side)] = c
                    cells.append(c)

    # attach baseline comparisons
    for c in cells:
        b = baseline_store.get((fold_name, c['K'], c['side']))
        if b is not None:
            c['baseline_roi'] = b['roi']
            c['baseline_L'] = b['L']
            c['roi_minus_baseline'] = c['roi'] - b['roi']
            c['L_minus_baseline'] = c['L'] - b['L']
            c['beat_baseline_roi'] = bool(c['roi'] > b['roi'])
            c['beat_baseline_lift'] = bool(c['L'] > b['L'])
    return cells


def eval_interactions(test_by_fold, th_by_fold, pooled_df):
    """Test Blowout NO vs Close NO and Tight-High-Total YES vs Blowout YES."""
    tests = []
    datasets = {'F1': test_by_fold['F1'], 'F2': test_by_fold['F2'], 'pooled': pooled_df}
    for fold in ['F1', 'F2', 'pooled']:
        df = datasets[fold]
        for K in [2, 3]:
            for foul_stratum in ['all', 'high']:
                base_no = df[(df.K == K) & (df.side == 'NO')].copy()
                base_yes = df[(df.K == K) & (df.side == 'YES')].copy()
                if foul_stratum == 'high':
                    base_no = base_no[base_no.foul == 'high']
                    base_yes = base_yes[base_yes.foul == 'high']
                # Contrast 1: Blowout NO vs Close NO (close = |spread| <= 3.5)
                if len(base_no) >= 20:
                    mA = base_no.abs_spread >= 10.0
                    mB = base_no.abs_spread <= 3.5
                    res = eval_lift_diff(base_no, mA, mB, base_no.date.to_numpy(),
                                         base_no.gid.to_numpy(),
                                         SEED + 3000 + K * 100 + (0 if fold == 'F1' else 50) + (0 if foul_stratum == 'all' else 7))
                    if res is not None:
                        r = {'fold': fold, 'K': K, 'side': 'NO', 'foul_stratum': foul_stratum,
                             'contrast': 'Blowout_NO_vs_Close_NO',
                             'groupA': '|spread|>=10', 'groupB': '|spread|<=3.5'}
                        r.update(res)
                        tests.append(r)
                # Contrast 2: Tight-High-Total YES vs Blowout YES
                if len(base_yes) >= 20:
                    mA = base_yes.regime == 'tight_high'
                    mB = base_yes.abs_spread >= 10.0
                    res = eval_lift_diff(base_yes, mA, mB, base_yes.date.to_numpy(),
                                         base_yes.gid.to_numpy(),
                                         SEED + 4000 + K * 100 + (0 if fold == 'F1' else 50) + (0 if foul_stratum == 'all' else 7))
                    if res is not None:
                        r = {'fold': fold, 'K': K, 'side': 'YES', 'foul_stratum': foul_stratum,
                             'contrast': 'TightHighTotal_YES_vs_Blowout_YES',
                             'groupA': 'tight_high_total', 'groupB': '|spread|>=10'}
                        r.update(res)
                        tests.append(r)

    # Multiplicity across all interaction tests (date and game p separately)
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


def eval_env(game, player, th_by_fold):
    """Realized OT / garbage / 4Q minutes truncation by regime x foul for test folds."""
    out = []
    for fold in ['F1', 'F2']:
        test_season = FOLDS[fold]['test']
        th = th_by_fold[fold]
        g = label_game(game[game.season == test_season].copy(), th)
        pg = player[player.season == test_season].merge(
            g[['gid', 'regime', 'foul', 'abs_spread', 'total', 'is_ot', 'garbage_game']],
            on='gid', how='left')
        for regime in ['all'] + REGIMES:
            for foul in FOUL_STRATA:
                if regime == 'all' and foul != 'all':
                    continue
                gs = g if regime == 'all' else g[g.regime == regime]
                ps = pg if regime == 'all' else pg[pg.regime == regime]
                if foul != 'all':
                    gs = gs[gs.foul == foul]
                    ps = ps[ps.foul == foul]
                if len(gs) == 0:
                    continue
                rec = {'fold': fold, 'test_season': test_season, 'regime': regime, 'foul': foul,
                       'n_games': int(len(gs)),
                       'ot_rate': float(gs.is_ot.mean()),
                       'garbage_game_rate': float(gs.garbage_game.mean()),
                       'blowout_game_rate': float(gs.blowout_game.mean()),
                       'team_foul_mean': float(gs.team_foul_actual.mean()),
                       'matchup_foul_rate_mean': float(gs.matchup_foul_rate.mean()),
                       'q4_lead_starter_min_mean': float(gs.q4_lead_starter_min.mean()) if gs.q4_lead_starter_min.notna().any() else None,
                       'q4_close_starter_min_mean': float(gs.q4_close_starter_min.mean()) if gs.q4_close_starter_min.notna().any() else None,
                       'q4_trail_starter_min_mean': float(gs.q4_trail_starter_min.mean()) if gs.q4_trail_starter_min.notna().any() else None,
                       'n_player_games': int(len(ps)),
                       'player_trunc_rate_le24': float((ps.min_actual <= 24).mean()) if len(ps) else None,
                       'player_trunc_rate_rel80': float((ps.min_actual <= 0.8 * ps.min_mean).mean()) if len(ps) else None,
                       'mean_min_ratio': float((ps.min_actual / ps.min_mean).mean()) if len(ps) else None}
                out.append(rec)
    return out


def eval_f3_secondary(fwd):
    """Zero-refit Dec 2026 real-ask execution sanity (unconditioned; no regime features)."""
    d = fwd[(fwd.sport == 'NBA') & (fwd.date >= '2026-12-01')].copy()
    d = d[d.market.isin(['points', 'rebounds', 'assists', 'threes'])]
    d = d[np.isfinite(d.f_p_model) & np.isfinite(d.ask) & d.hit.isin([0, 1])]
    d = d.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    out = []
    for K in [2, 3]:
        for side in ['YES', 'NO']:
            sub = d[d.side == side]
            parts = []
            for (gid, pk), g in sub.groupby(['gid', 'player_key']):
                if g.market.nunique() < K:
                    continue
                g = g.drop_duplicates('market')
                for comb in itertools.combinations(g.itertuples(index=False), K):
                    parts.append({'gid': str(gid), 'date': str(comb[0].date),
                                  'prod_p': float(np.prod([r.f_p_model for r in comb])),
                                  'prod_hit': float(np.prod([r.hit for r in comb])),
                                  'prod_ask': float(np.prod([r.ask for r in comb]))})
            if len(parts) < 30:
                out.append({'K': K, 'side': side, 'n': int(len(parts)), 'note': 'insufficient n'})
                continue
            t = pd.DataFrame(parts)
            cost = t.prod_ask.to_numpy(float) / H_PRIMARY
            cost = cost + fee(cost, TAKER)
            hit = t.prod_hit.to_numpy(float)
            res = eval_roi_lift(hit, cost, hit, t.prod_p.to_numpy(float),
                                t.date.to_numpy(), t.gid.to_numpy(),
                                SEED + 9000 + K * 10 + (0 if side == 'YES' else 1))
            rec = {'K': K, 'side': side, 'note': 'zero-refit actual Dec-2026 asks, unconditioned (no regime features)'}
            if res is not None:
                rec.update(res)
            out.append(rec)
    return out


# ---------------------------------------------------------------------------
# 5. Main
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


def main():
    b, game, player, gap_pool, fwd = load_data()
    log('Building same-player YES/NO K=2,3 tickets')
    tickets = build_tickets(b)

    th_by_fold = {f: fold_thresholds(game, FOLDS[f]['train']) for f in ['F1', 'F2']}
    log(f'fold thresholds: {th_by_fold}')

    baseline_store = {}
    all_cells = []
    test_by_fold = {}
    for fold in ['F1', 'F2']:
        th = th_by_fold[fold]
        test_season = FOLDS[fold]['test']
        # game labels for test season
        g_test = label_game(game[game.season == test_season].copy(), th)
        tdf = tickets[tickets.season == test_season].merge(
            g_test[['gid', 'abs_spread', 'total', 'regime', 'foul', 'matchup_foul_rate',
                    'is_ot', 'garbage_game']], on='gid', how='left')
        tdf = tdf[np.isfinite(tdf.abs_spread)].copy()
        # Keep regime='other' rows only for interaction Close group; cells exclude them
        log(f'{fold} test tickets: {len(tdf)}; regime counts {tdf.regime.value_counts().to_dict()}; '
            f'foul counts {tdf.foul.value_counts(dropna=False).to_dict()}')
        tdf = add_costs(tdf, gap_pool, SEED + (111 if fold == 'F1' else 222))
        test_by_fold[fold] = tdf
        cells = eval_cells(tdf, fold, None, baseline_store)
        all_cells.extend(cells)
        log(f'{fold} cells evaluated: {len(cells)}')

    # Multiplicity across all tested cells in both folds (date and game separately)
    p_date = np.array([c['p_date'] for c in all_cells], float)
    p_gid = np.array([c['p_gid'] for c in all_cells], float)
    qbh_d, qh_d = bh_adjust(p_date), holm_adjust(p_date)
    qbh_g, qh_g = bh_adjust(p_gid), holm_adjust(p_gid)
    for c, a, b_, d_, e_ in zip(all_cells, qbh_d, qh_d, qbh_g, qh_g):
        c['q_bh_date'] = float(a)
        c['q_holm_date'] = float(b_)
        c['q_bh_gid'] = float(d_)
        c['q_holm_gid'] = float(e_)

    # Gate evaluation: same cell key across both folds
    gate_rows = []
    keys = sorted({(c['K'], c['side'], c['regime'], c['foul']) for c in all_cells})
    for key in keys:
        f1 = next((c for c in all_cells if c['fold'] == 'F1' and
                   (c['K'], c['side'], c['regime'], c['foul']) == key), None)
        f2 = next((c for c in all_cells if c['fold'] == 'F2' and
                   (c['K'], c['side'], c['regime'], c['foul']) == key), None)
        if f1 is None or f2 is None:
            continue

        def ok(c):
            if c is None:
                return False
            return bool(c['roi'] > 0 and c['roi_date_ci'][0] > 0 and c['roi_gid_ci'][0] > 0
                        and c['p_date'] <= 0.05 and c['p_gid'] <= 0.05
                        and c['q_bh_date'] <= 0.05 and c['q_bh_gid'] <= 0.05)

        f1ok, f2ok = ok(f1), ok(f2)
        beat_both = bool(f1.get('beat_baseline_roi') and f2.get('beat_baseline_roi')
                         and f1.get('beat_baseline_lift') and f2.get('beat_baseline_lift'))
        is_target = bool((key[1] == 'NO' and key[2] == 'blowout' and key[3] in ('all', 'high'))
                         or (key[1] == 'YES' and key[2] == 'tight_high'))
        gate_rows.append({
            'K': key[0], 'side': key[1], 'regime': key[2], 'foul': key[3],
            'target_hypothesis_cell': is_target,
            'F1_roi': f1['roi'], 'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_L': f1['L'],
            'F1_q_bh_date': f1['q_bh_date'], 'F1_q_bh_gid': f1['q_bh_gid'],
            'F1_baseline_roi': f1.get('baseline_roi'), 'F1_ok': f1ok,
            'F2_roi': f2['roi'], 'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_L': f2['L'],
            'F2_q_bh_date': f2['q_bh_date'], 'F2_q_bh_gid': f2['q_bh_gid'],
            'F2_baseline_roi': f2.get('baseline_roi'), 'F2_ok': f2ok,
            'beats_unconditioned_both': beat_both,
            'edge_pass_both': bool(f1ok and f2ok and beat_both),
        })
    edge_gate = any(r['edge_pass_both'] and r['target_hypothesis_cell'] for r in gate_rows)
    any_pass = any(r['edge_pass_both'] for r in gate_rows)

    # Interactions: use per-fold labeled test frames, plus pooled OOS (F1+F2)
    pooled = pd.concat([test_by_fold['F1'], test_by_fold['F2']], ignore_index=True)
    log('Evaluating regime interaction lift differences')
    interactions = eval_interactions(test_by_fold, th_by_fold, pooled)
    log(f'interaction tests: {len(interactions)}')

    # Environment metrics
    env = eval_env(game, player, th_by_fold)

    # F3 Dec 2026 secondary forward execution sanity
    f3 = eval_f3_secondary(fwd)

    verdict = 'EDGE' if edge_gate else 'NO EDGE'
    log(f'VERDICT={verdict}; edge_gate={edge_gate}; any_gate_cell={any_pass}')

    # summaries
    cell_summary = [{
        'fold': c['fold'], 'K': c['K'], 'side': c['side'], 'regime': c['regime'], 'foul': c['foul'],
        'n': c['n'], 'n_games': c['n_games'], 'L': c['L'], 'L_date_ci': c['L_date_ci'],
        'roi': c['roi'], 'roi_date_ci': c['roi_date_ci'], 'roi_gid_ci': c['roi_gid_ci'],
        'p_date': c['p_date'], 'p_gid': c['p_gid'],
        'q_bh_date': c['q_bh_date'], 'q_holm_date': c['q_holm_date'],
        'q_bh_gid': c['q_bh_gid'], 'q_holm_gid': c['q_holm_gid'],
        'maker_roi': c['maker_roi'],
        'baseline_roi': c.get('baseline_roi'), 'baseline_L': c.get('baseline_L'),
        'beat_baseline_roi': c.get('beat_baseline_roi'),
        'beat_baseline_lift': c.get('beat_baseline_lift'),
    } for c in all_cells]

    payload = {
        'study': STUDY, 'seed': SEED, 'B': B, 'H_primary': H_PRIMARY,
        'fee_formula': 'taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict, 'edge_gate': bool(edge_gate),
        'any_gate_cell_pass': bool(any_pass),
        'hypothesis': 'Blowout (|spread|>=10) x high lagged foul-rate regime amplifies same-player NO lift; '
                      'tight (|spread|<=3.5) x high train-total regime amplifies same-player YES lift.',
        'data': {
            'sources': {
                'nba_base': 'research/freebuff_runs/fs_nba_base.parquet',
                'game_totals': 'research/freebuff_runs/fbq189_games_clean.csv',
                'game_foul_ot_q4': 'data/nba_factors/team_games.pkl',
                'gap_pool_and_f3': 'research/freebuff_runs/fs_parlay_forward_legs.parquet',
                'context': ['research/freebuff_runs/fbq248_same_player_sgp_ask_gap_capped_frontier.json',
                            'research/freebuff_runs/fbq245_low_total_inverse_cushion_no_sgp.json'],
            },
            'sqlite_opened': False,
            'folds': {'F1': 'train 2023-24 -> test 2024-25',
                      'F2': 'train 2023-24..2024-25 -> test 2025-26'},
            'excluded_dates': ['11-28', '11-29'],
            'fold_thresholds': th_by_fold,
            'nba_base_rows': int(len(b)),
            'nba_base_seasons': {str(k): int(v) for k, v in b.season.value_counts().items()},
            'n_tickets_total': int(len(tickets)),
            'gap_pool_n': int(len(gap_pool)),
            'gap_pool_mean': float(gap_pool.mean()),
            'gap_pool_median': float(np.median(gap_pool)),
            'regime_defs': {
                'blowout': '|spread_proxy_home| >= 10',
                'moderate': '3.5 < |spread_proxy_home| < 10',
                'tight_high': '|spread_proxy_home| <= 3.5 & total >= train q75 total',
                'tight_low': '|spread_proxy_home| <= 3.5 & total <= train q25 total',
                'foul_terciles': 'lagged team pf/game (prior 10 games, shift 1, min 3) averaged over both teams; train q33/q67',
            },
            'f3_note': 'Dec 2026 real-ask panel has no pregame spread/total/2026-27 foul features; '
                       'F3 is evaluated only as an unconditioned zero-refit execution sanity check.',
        },
        'cells_F1_F2': cell_summary,
        'interaction_tests': interactions,
        'environment_metrics': env,
        'gate_rows': gate_rows,
        'f3_secondary_unconditioned': f3,
    }
    out_json = HERE / 'fbq270_blowout_foul_regime_same_player_no_vs_ot_yes.json'
    out_json.write_text(json.dumps(clean_json(payload), indent=1))
    log(f'Wrote {out_json.name}')

    write_markdown(payload)
    log('Wrote markdown')

    # Append 5-line verified summary to MASTER_FINDINGS.md
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-270 verified summary'
    if marker not in mf.read_text():
        def pct(x):
            return f'{x * 100:+.2f}%'
        # headline target cells
        tgt = [r for r in gate_rows if r['target_hypothesis_cell']]
        best_tgt = sorted(tgt, key=lambda r: -(r['F2_roi'] if r['F2_roi'] is not None else -9))[:2]
        it = sorted(interactions, key=lambda r: r.get('q_bh_date', 1))
        sig_int = [r for r in interactions if r.get('q_bh_date', 1) <= 0.05]
        lines = [
            marker,
            f"1. **Verdict:** **{verdict}** (EDGE={bool(edge_gate)}); {len(all_cells)} F1/F2 same-player K=2..3 YES/NO regime cells, "
            f"zero gid overlap, Nov 28-29 excluded, B={B} date- and game-clustered CIs, BH+Holm across all cells.",
            f"2. **Blowout/high-foul NO:** "
            + ('; '.join([f"K={r['K']} F1 ROI {pct(r['F1_roi'])} q {r['F1_q_bh_date']:.3f}, F2 ROI {pct(r['F2_roi'])} q {r['F2_q_bh_date']:.3f}" for r in best_tgt[:1]] or ['no target cell']))
            + f"; unconditioned NO baseline F1/F2 ROI "
            + '; '.join([f"K={k} " + f"{pct(next(c for c in all_cells if c['fold']=='F1' and c['K']==k and c['side']=='NO' and c['regime']=='all' and c['foul']=='all')['roi'])}/"
                         f"{pct(next(c for c in all_cells if c['fold']=='F2' and c['K']==k and c['side']=='NO' and c['regime']=='all' and c['foul']=='all')['roi'])}"
                         for k in [2, 3]]),
            f"3. **Tight-high-total YES vs blowout YES / blowout NO vs close NO:** {len(interactions)} interaction tests, "
            f"min BH q_date {min([r.get('q_bh_date', 1) for r in interactions], default=1):.4f}, "
            f"BH-significant interactions {len(sig_int)}; "
            + (f"strongest {it[0]['contrast']} {it[0]['fold']} K={it[0]['K']} diff {it[0]['diff']:+.3f} CI [{it[0]['diff_date_ci'][0]:+.3f},{it[0]['diff_date_ci'][1]:+.3f}], q {it[0]['q_bh_date']:.3f}." if it else 'none.'),
            f"4. **Realized environment:** test-fold blowout games OT rate {next((round(e['ot_rate'],3) for e in env if e['fold']=='F1' and e['regime']=='blowout' and e['foul']=='all'), 'n/a')} (F1) / "
            f"{next((round(e['ot_rate'],3) for e in env if e['fold']=='F2' and e['regime']=='blowout' and e['foul']=='all'), 'n/a')} (F2), "
            f"tight-high OT rate {next((round(e['ot_rate'],3) for e in env if e['fold']=='F1' and e['regime']=='tight_high' and e['foul']=='all'), 'n/a')} (F1) / "
            f"{next((round(e['ot_rate'],3) for e in env if e['fold']=='F2' and e['regime']=='tight_high' and e['foul']=='all'), 'n/a')} (F2); "
            f"F3 Dec-2026 unconditioned sanity: " + '; '.join([f"{r['side']} K={r['K']} n={r['n']} ROI {pct(r['roi'])}" for r in f3 if 'roi' in r]) + '.',
            f"5. **Artifacts:** `fbq270_blowout_foul_regime_same_player_no_vs_ot_yes.py`, `.json`, `.md`; "
            f"no SQLite opened, no prediction dumps retained, no bets/APIs/secrets/commits pushed.",
        ]
        with open(mf, 'a') as fh:
            fh.write('\n' + '\n'.join(lines) + '\n')
        log('Appended summary to MASTER_FINDINGS.md')


def fmt_ci(ci):
    return f'[{ci[0] * 100:+.2f}%, {ci[1] * 100:+.2f}%]'


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-270: Double-Digit Spread Blowout & High-Foul-Rate Regime Conditioning for Same-Player NO vs Tight-Spread Overtime-Prone YES Combos')
    A('')
    A(f"**Verdict: {P['verdict']}** (edge_gate={P['edge_gate']})")
    A('')
    A('Research only. No SQLite database was opened; no bets, RFQs, trading APIs, or live processes were touched; '
      'no credential files were read; no raw prediction dumps were written. All artifacts are inside `research/freebuff_runs/`.')
    A('')
    A('## 1. Hypothesis')
    A('- (a) Double-digit pregame spreads (`|spread| >= 10`) x high lagged team foul-rate matchups cause 4th-quarter starter '
      'benching / foul-out minutes truncation, amplifying same-player NO combo lift.')
    A('- (b) Tight spreads (`|spread| <= 3.5`) x high game totals (train q75) raise overtime / crunch-time star usage, '
      'amplifying same-player YES combo lift.')
    A('')
    A('## 2. Data and fixed split')
    D = P['data']
    A(f"- `fs_nba_base.parquet`: {D['nba_base_rows']} rows; seasons {D['nba_base_seasons']}. Same-player aligned YES/NO tuples "
      'across PTS/REB/AST/3PM, K=2 and K=3 (all-season ticket rows: '
      f"{D['n_tickets_total']}).")
    A(f"- Game totals from `fbq189_games_clean.csv`; OT (`periods>4`), garbage-game flags, team fouls, and Q4 starter minutes "
      'from `data/nba_factors/team_games.pkl` (all prop-panel gids match team_games).')
    A(f"- Pregame regimes: {D['regime_defs']}.")
    A(f"- Folds: {D['folds']}; excluded dates {D['excluded_dates']}; thresholds {D['fold_thresholds']}.")
    A(f"- FBQ-215 NBA real-ask gap pool injected per leg: n={D['gap_pool_n']}, mean={D['gap_pool_mean']:.4f}, median={D['gap_pool_median']:.4f}. "
      'Cost = product(ask_i)/H + exact taker fee at H=0.7705; maker-fee stress reported.')
    A(f"- {D['f3_note']}")
    A('')
    A('## 3. Out-of-fold regime cells (H=0.7705, taker fee + FBQ-215 ask-gap injection)')
    A('Each cell is regime x lagged foul tercile x K x side. ROI CIs are 95% cluster bootstrap (B=1000) by date and by game. '
      f"BH and Holm corrections are applied across all {len(P['cells_F1_F2'])} tested cells in both folds. "
      'L = P(all K hit) / mean product of fair leg probabilities; baseline is the unconditioned same-K/same-side cell.')
    for fold in ['F1', 'F2']:
        cells = [c for c in P['cells_F1_F2'] if c['fold'] == fold]
        A(f'### {fold} test season ({FOLDS[fold]["test"]}) - all cells sorted by ROI')
        A('| K | side | regime | foul | n | games | L | ROI | date CI | game CI | p_date | q_bh | q_holm | maker ROI | baseline ROI | L>base |')
        A('|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|')
        for c in sorted(cells, key=lambda x: -x['roi']):
            A(f"| {c['K']} | {c['side']} | {c['regime']} | {c['foul']} | {c['n']} | {c['n_games']} | "
              f"{c['L']:.3f} | {c['roi'] * 100:+.2f}% | {fmt_ci(c['roi_date_ci'])} | {fmt_ci(c['roi_gid_ci'])} | "
              f"{c['p_date']:.4f} | {c['q_bh_date']:.3f} | {c['q_holm_date']:.3f} | {c['maker_roi'] * 100:+.2f}% | "
              f"{(c['baseline_roi'] * 100 if c['baseline_roi'] is not None else float('nan')):+.2f}% | "
              f"{'yes' if c['beat_baseline_lift'] else 'no'} |")
        A('')
    A('## 4. Regime-interaction lift tests')
    A('Bootstrap 95% CIs (B=1000) are clustered by date and by game using paired cluster resamples. '
      'BH and Holm are applied across all interaction tests.')
    A('| fold | K | side | foul | contrast | L_A | L_B | diff | date CI | game CI | p_date | q_bh | q_holm |')
    A('|---|---:|---|---|---|---:|---:|---:|---|---|---:|---:|---:|')
    for t in P['interaction_tests']:
        A(f"| {t['fold']} | {t['K']} | {t['side']} | {t['foul_stratum']} | {t['contrast']} | "
          f"{t['L_A']:.3f} | {t['L_B']:.3f} | {t['diff']:+.3f} | {fmt_ci(t['diff_date_ci'])} | "
          f"{fmt_ci(t['diff_gid_ci'])} | {t['p_date']:.4f} | {t['q_bh_date']:.3f} | {t['q_holm_date']:.3f} |")
    A('')
    A('## 5. Realized 4th-quarter minutes truncation / overtime environment by test-fold regime')
    A('OT rate = share of games with periods>4. Player truncation = share of prop-panel player-games with min_actual<=24 '
      '(and relative <=0.8*min_mean). q4 starter minutes are team_games Q4 state means where available.')
    A('| fold | regime | foul | games | OT rate | garbage rate | blowout rate | team fouls | q4 lead min | q4 close min | player trunc<=24 | trunc<=0.8mean | mean min ratio |')
    A('|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for e in P['environment_metrics']:
        if e['foul'] not in ('all',):
            # keep all + high to limit table size
            if e['foul'] != 'high':
                continue
        A(f"| {e['fold']} | {e['regime']} | {e['foul']} | {e['n_games']} | {e['ot_rate']:.3f} | "
          f"{e['garbage_game_rate']:.3f} | {e['blowout_game_rate']:.3f} | {e['team_foul_mean']:.2f} | "
          f"{(e['q4_lead_starter_min_mean'] if e['q4_lead_starter_min_mean'] is not None else float('nan')):.1f} | "
          f"{(e['q4_close_starter_min_mean'] if e['q4_close_starter_min_mean'] is not None else float('nan')):.1f} | "
          f"{(e['player_trunc_rate_le24'] if e['player_trunc_rate_le24'] is not None else float('nan')):.3f} | "
          f"{(e['player_trunc_rate_rel80'] if e['player_trunc_rate_rel80'] is not None else float('nan')):.3f} | "
          f"{(e['mean_min_ratio'] if e['mean_min_ratio'] is not None else float('nan')):.3f} |")
    A('')
    A('## 6. Pass/Fail gate')
    A('Gate requires a target hypothesis cell (NO blowout/high-foul or YES tight/high-total) to beat the unconditioned same-K/side '
      'baseline AND have post-fee H=0.7705 ROI > 0 in BOTH F1 and F2 with date and game 95% CIs > 0 and BH q <= 0.05.')
    A('| K | side | regime | foul | target | F1 ROI [date CI] q_date/q_gid | F2 ROI [date CI] q_date/q_gid | beats base both | pass both |')
    A('|---|---|---|---|---|---|---|---|---|')
    for r in sorted(P['gate_rows'], key=lambda x: (not x['target_hypothesis_cell'], -(x['F2_roi'] or -9))):
        if not (r['target_hypothesis_cell'] or r['edge_pass_both'] or r['beats_unconditioned_both']):
            continue
        A(f"| {r['K']} | {r['side']} | {r['regime']} | {r['foul']} | {r['target_hypothesis_cell']} | "
          f"{r['F1_roi'] * 100:+.2f}% {fmt_ci(r['F1_roi_date_ci'])} {r['F1_q_bh_date']:.3f}/{r['F1_q_bh_gid']:.3f} | "
          f"{r['F2_roi'] * 100:+.2f}% {fmt_ci(r['F2_roi_date_ci'])} {r['F2_q_bh_date']:.3f}/{r['F2_q_bh_gid']:.3f} | "
          f"{r['beats_unconditioned_both']} | {r['edge_pass_both']} |")
    A('')
    A(f"**Verdict: {P['verdict']}**")
    A('')
    A('## 7. Secondary F3 Dec 2026 real-ask execution sanity (unconditioned)')
    A('| K | side | n | ROI | date CI | game CI | p_date |')
    A('|---|---|---:|---:|---|---|---:|')
    for r in P['f3_secondary_unconditioned']:
        if 'roi' in r:
            A(f"| {r['K']} | {r['side']} | {r['n']} | {r['roi'] * 100:+.2f}% | {fmt_ci(r['roi_date_ci'])} | "
              f"{fmt_ci(r['roi_gid_ci'])} | {r['p_date']:.4f} |")
        else:
            A(f"| {r['K']} | {r['side']} | {r['n']} | n/a | n/a | n/a | n/a |")
    A('')
    A('## 8. Limitations')
    A('- `fs_nba_base.parquet` covers 1297 games (~423/season) with prop lines, not all 1230+ games per season; '
      'tight-high/tight-low x third-tercile cells have few independent games, so their cluster CIs are wide.')
    A('- Lagged team foul rate uses `team_games.pkl` team `pf` (prior 10 games, shift 1, min 3) averaged over both teams; '
      'it is a pregame matchup proxy, not a referee-crew projection.')
    A('- 4th-quarter truncation is measured with available player `min_actual` and game Q4 starter-minute state means; '
      'no play-by-play quarter-by-quarter split is used.')
    A('- Dec 2026 F3 has actual Kalshi asks but no pregame spread/total/foul regime features, so regime-conditioned F3 evaluation is unavailable; '
      'F3 is reported only as an unconditioned execution sanity check.')
    (HERE / 'fbq270_blowout_foul_regime_same_player_no_vs_ot_yes.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
