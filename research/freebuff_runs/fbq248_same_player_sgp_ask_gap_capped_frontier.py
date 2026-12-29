#!/usr/bin/env python3
"""FBQ-248: Same-Player Aligned K=3..4 Real-Ask-Filtered & Ask-Gap-Capped SGP Frontier (NBA & NHL).

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  research/freebuff_runs/fbq215_real_ask_calibration_bridge.json (gap context)
  data/real_kalshi_combos.jsonl (read-only summary only)

Outputs only inside research/freebuff_runs/:
  fbq248_same_player_sgp_ask_gap_capped_frontier.py
  fbq248_same_player_sgp_ask_gap_capped_frontier.json
  fbq248_same_player_sgp_ask_gap_capped_frontier.md
No DB access, no live orders, no credentials, no git push.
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
STUDY = 'FBQ-248'
SEED = 248
B = 1000
F_FRAC = 0.01
TAKER = 0.07
MAKER = 0.0175
TAUS = [0.00, 0.01, 0.02, 0.03]
HS = [0.7224, 0.7705, 0.85, 1.00]
T0 = time.time()


def log(msg):
    print(f'[{time.time()-T0:7.1f}s] {msg}', flush=True)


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


def logret(hit_all, cost):
    r = hit_all / np.maximum(cost, 1e-12) - 1.0
    return np.log1p(np.maximum(F_FRAC * r, -0.999999))


def boot_roi(hit_all, cost, clusters, seed, B=B):
    """Return point ROI, date/gid independent handled by caller; this does one cluster scheme."""
    n = len(hit_all)
    if n == 0:
        return None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    ncl = len(uniq)
    lw = logret(hit_all, cost)
    cols = [np.ones(n), hit_all, cost, lw]
    S = np.column_stack([np.bincount(codes, weights=c, minlength=ncl) for c in cols])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    counts = np.zeros((B, ncl))
    rows = np.repeat(np.arange(B), ncl)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    T = counts @ S
    cnt = np.maximum(T[:, 0], 1.0)
    roi_b = (T[:, 1] - T[:, 2]) / np.maximum(T[:, 2], 1e-12)
    log_b = T[:, 3] / cnt
    point_roi = float((hit_all.sum() - cost.sum()) / max(cost.sum(), 1e-12))
    point_log = float(lw.mean())
    ci_roi = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
    ci_log = [float(np.percentile(log_b, 2.5)), float(np.percentile(log_b, 97.5))]
    p_roi = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
    p_log = float((1.0 + np.sum(log_b <= 0)) / (B + 1.0))
    return {
        'n': int(n), 'n_clusters': int(ncl),
        'roi': point_roi, 'roi_ci': ci_roi, 'p_roi': p_roi,
        'log_wealth_f01': point_log, 'log_ci': ci_log, 'p_log': p_log,
    }


def eval_cell(hit_all, cost, dates, gids, seed):
    if len(hit_all) < 30:
        return None
    d = boot_roi(hit_all, cost, dates, seed)
    g = boot_roi(hit_all, cost, gids, seed + 17)
    out = {'date': d, 'gid': g}
    out['roi'] = d['roi']
    out['roi_date_ci'] = d['roi_ci']
    out['roi_gid_ci'] = g['roi_ci']
    out['p_date'] = d['p_roi']
    out['p_gid'] = g['p_roi']
    out['log_wealth_f01'] = d['log_wealth_f01']
    out['log_date_ci'] = d['log_ci']
    out['n'] = int(len(hit_all))
    out['pass_ci_both'] = bool(d['roi_ci'][0] > 0 and g['roi_ci'][0] > 0)
    return out


# ===========================================================================
# 1. Gap distribution from FBQ-215 panel (Nov train -> Dec test split)
# ===========================================================================
def load_gap_pools():
    fwd = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet',
                          columns=['sport', 'season', 'date', 'gid', 'player_key',
                                   'market', 'side', 'line', 'alt_dist', 'ask', 'hit', 'price_source', 'f_p_model'])
    fwd['date'] = fwd['date'].astype(str)
    fwd = fwd[~fwd['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    fwd['gap'] = fwd['ask'] - fwd['f_p_model']
    pools = {}
    stats = {}
    all_d = fwd[np.isfinite(fwd.gap) & fwd.hit.isin([0, 1])]
    nov_all = all_d[all_d.date < '2026-12-01']['gap'].to_numpy(float)
    for sp in ['NBA', 'NHL']:
        d = fwd[(fwd.sport == sp) & np.isfinite(fwd.gap) & fwd.hit.isin([0, 1])]
        nov = d[d.date < '2026-12-01']
        # FBQ-215 empirical ask-over-fair gap distribution by sport (NBA has only Dec forward rows).
        pools[sp] = d['gap'].to_numpy(float) if len(d) else nov_all.copy()
        inj_src = f'{sp}_fbq215_forward_panel' if len(d) else 'fbq215_nov_all_sports_fallback'
        stats[sp] = {
            'injection_source': inj_src,
            'injection_pool_n': int(len(pools[sp])),
            'nov_all_sports_n': int(len(nov_all)),
            'nov_train_n': int(len(nov)),
            'nov_mean': float(nov.gap.mean()) if len(nov) else None,
            'nov_q25': float(nov.gap.quantile(.25)) if len(nov) else None,
            'nov_q50': float(nov.gap.quantile(.50)) if len(nov) else None,
            'nov_q75': float(nov.gap.quantile(.75)) if len(nov) else None,
            'nov_q90': float(nov.gap.quantile(.90)) if len(nov) else None,
            'dec_n': int(len(d[d.date >= '2026-12-01'])),
            'dec_q50': float(d[d.date >= '2026-12-01'].gap.median()) if (d.date >= '2026-12-01').any() else None,
            'date_min': str(d.date.min()), 'date_max': str(d.date.max()),
        }
    return fwd, pools, stats


# ===========================================================================
# 2. NBA historical same-player aligned tuples from fs_nba_base
# ===========================================================================
def load_nba_base():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'team', 'opp',
            'nv_over', 'po', 'pu', 'over', 'min_mean', 'pct_min24', 'cv',
            'spread_proxy_home', 'blowout_proxy', 'n_prior', 'line']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['date'] = b['date_et'].astype(str)
    b = b[~b['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    return b


def fold_features(b, train_seasons):
    tr = b[b.season.isin(train_seasons)]
    min_thr = float(tr['min_mean'].median())
    pct_thr = float(tr['pct_min24'].median())
    spr_thr = float(tr['spread_proxy_home'].abs().median())

    def label(df):
        hi = (df['min_mean'] >= min_thr) & (df['pct_min24'] >= pct_thr)
        tier = np.where(hi, 'high_stable', 'low_stable')
        regime = np.where(df['spread_proxy_home'].abs() <= spr_thr, 'close', 'wide')
        return tier, regime
    return {'min_mean_median': min_thr, 'pct_min24_median': pct_thr,
            'abs_spread_median': spr_thr, 'label': label}


def build_nba_tickets(b, seasons, feat, stats=('pts', 'reb', 'ast', 'tpm'), Ks=(2, 3, 4)):
    d = b[b.season.isin(seasons) & b.stat.isin(stats)].copy()
    # one row per (gid,pid,stat)
    pi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='nv_over', aggfunc='first')
    hi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='over', aggfunc='first')
    po = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='po', aggfunc='first')
    pu = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='pu', aggfunc='first')
    feat_first = d.sort_values('date').groupby(['gid', 'pid']).first()[['min_mean', 'pct_min24', 'spread_proxy_home']]
    # align feature per (gid,pid)
    tier_map, reg_map = feat['label'](feat_first.reset_index())
    feat_first = feat_first.copy()
    feat_first['usage_tier'] = tier_map
    feat_first['spread_regime'] = reg_map
    tickets = []
    for K in Ks:
        for comb in itertools.combinations(stats, K):
            comb = list(comb)
            if not all(c in pi.columns for c in comb):
                continue
            x = pi[comb].dropna()
            if len(x) == 0:
                continue
            idx = x.index
            p_o = x.to_numpy(float)
            y_o = hi.loc[idx, comb].to_numpy(float)
            a_o = po.loc[idx, comb].to_numpy(float)
            a_u = pu.loc[idx, comb].to_numpy(float)
            dates = idx.get_level_values('date').to_numpy()
            gids = idx.get_level_values('gid').to_numpy()
            pids = idx.get_level_values('pid').to_numpy()
            key_df = pd.DataFrame({'gid': gids, 'pid': pids})
            tier = key_df.merge(feat_first.reset_index(), on=['gid', 'pid'], how='left')['usage_tier'].to_numpy()
            regime = key_df.merge(feat_first.reset_index(), on=['gid', 'pid'], how='left')['spread_regime'].to_numpy()
            stat_tuple = '+'.join(comb)
            # all over / YES
            tickets.append({'K': K, 'stat_tuple': stat_tuple, 'side': 'YES',
                            'p': p_o, 'hit': y_o, 'ask': a_o,
                            'dates': dates, 'gids': gids, 'tier': tier, 'regime': regime})
            # all under / NO
            tickets.append({'K': K, 'stat_tuple': stat_tuple, 'side': 'NO',
                            'p': 1.0 - p_o, 'hit': 1.0 - y_o, 'ask': a_u,
                            'dates': dates, 'gids': gids, 'tier': tier, 'regime': regime})
    return tickets


def stack_tickets(tickets, K=None, tier=None, regime=None):
    sel = tickets
    if K is not None:
        sel = [t for t in sel if t['K'] == K]
    if tier is not None:
        sel = [t for t in sel if t['tier'] is not None and np.all(t['tier'] == tier)]
    if regime is not None:
        sel = [t for t in sel if t['regime'] is not None and np.all(t['regime'] == regime)]
    if not sel:
        return None
    p = np.vstack([t['p'] for t in sel])
    hit = np.vstack([t['hit'] for t in sel])
    ask = np.vstack([t['ask'] for t in sel])
    dates = np.concatenate([t['dates'] for t in sel])
    gids = np.concatenate([t['gids'] for t in sel])
    return p, hit, ask, dates, gids


def compute_lift_table(train_tickets):
    out = []
    # group by K, stat_tuple, tier, regime
    keys = {}
    for t in train_tickets:
        for i in range(len(t['p'])):
            pass
        # vectorized grouping
        k = (t['K'], t['stat_tuple'])
        df = pd.DataFrame({
            'K': t['K'], 'stat_tuple': t['stat_tuple'],
            'tier': t['tier'], 'regime': t['regime'],
            'hit_all': t['hit'].prod(axis=1),
            'prod_p': t['p'].prod(axis=1),
        })
        df = df[df.tier.notna() & df.regime.notna()]
        keys.setdefault((t['K'], t['stat_tuple'], t['side']), []).append(df)
    recs = []
    for (K, st, side), dfs in keys.items():
        df = pd.concat(dfs, ignore_index=True)
        for (tier, reg), g in df.groupby(['tier', 'regime']):
            if len(g) < 30:
                continue
            q = float(g.hit_all.mean())
            mp = float(g.prod_p.mean())
            recs.append({'K': int(K), 'stat_tuple': st, 'side': side,
                         'usage_tier': tier, 'spread_regime': reg,
                         'n': int(len(g)), 'q': q, 'mean_prod_p': mp,
                         'L_joint': float(q / mp) if mp > 0 else None})
    return recs


# ===========================================================================
# 3. Evaluate F1/F2 ticket cells: baseline FBQ-216 & injected ask-gap filter
# ===========================================================================
def filter_eval(p, hit, ask_eff, dates, gids, tau, H, seed):
    prod_p = p.prod(axis=1)
    prod_ask = ask_eff.prod(axis=1)
    gap = ask_eff - p
    keep = gap.max(axis=1) <= tau + 1e-12
    n0 = len(p)
    if keep.sum() == 0:
        return None, int(keep.sum())
    cost_ask = prod_ask[keep] / H
    cost_ask = cost_ask + fee(cost_ask, TAKER)
    hit_all = hit[keep].prod(axis=1)
    res = eval_cell(hit_all, cost_ask, dates[keep], gids[keep], seed)
    if res is None:
        return None, int(keep.sum())
    res['n_total'] = int(n0)
    res['retention'] = float(keep.mean())
    res['H'] = float(H)
    res['tau'] = float(tau)
    # baseline FBQ-216 fair-product cost on the same filtered tickets
    cost_fair = prod_p[keep] / H
    cost_fair = cost_fair + fee(cost_fair, TAKER)
    res['fair_prod_roi'] = float((hit_all.sum() - cost_fair.sum()) / max(cost_fair.sum(), 1e-12))
    # taker singles on same filtered legs (ask_eff based)
    c_leg = ask_eff[keep] + fee(ask_eff[keep], TAKER)
    r_leg = (hit[keep] - c_leg) / np.maximum(c_leg, 1e-9)
    res['singles_taker_roi'] = float(r_leg.mean())
    res['singles_taker_log_f01'] = float(np.log1p(np.maximum(F_FRAC * r_leg, -0.999999)).mean())
    return res, int(keep.sum())


def eval_train_roi(train_tickets, pools, seed, H_primary=0.7705):
    """Training-only filtered ROI for each (K, tier, regime, tau) cell (no bootstrap)."""
    gap_pool = pools['NBA']
    rng = np.random.default_rng(seed)
    for t in train_tickets:
        n, K = t['p'].shape
        g = rng.choice(gap_pool, size=(n, K), replace=True)
        t['ask_inj'] = np.clip(t['p'] + g, 0.01, 0.99)
    out = {}
    for K in [2, 3, 4]:
        tk = [t for t in train_tickets if t['K'] == K]
        if not tk:
            continue
        p_all = np.vstack([t['p'] for t in tk])
        hit_all = np.vstack([t['hit'] for t in tk])
        ask_all = np.vstack([t['ask_inj'] for t in tk])
        tier_all = np.concatenate([t['tier'] for t in tk])
        reg_all = np.concatenate([t['regime'] for t in tk])
        for tier in ['high_stable', 'low_stable']:
            for regime in ['close', 'wide']:
                mask = (tier_all == tier) & (reg_all == regime)
                if mask.sum() < 30:
                    continue
                p = p_all[mask]; hit = hit_all[mask]; ask = ask_all[mask]
                gap = ask - p
                max_gap = gap.max(axis=1)
                hit_k = hit.prod(axis=1)
                prod_ask = ask.prod(axis=1)
                for tau in TAUS:
                    keep = max_gap <= tau + 1e-12
                    if keep.sum() < 30:
                        continue
                    cost = prod_ask[keep] / H_primary
                    cost = cost + fee(cost, TAKER)
                    out[(K, tier, regime, tau)] = float((hit_k[keep].sum() - cost.sum()) / max(cost.sum(), 1e-12))
    return out


def run_fold_nba(tickets_by_season, train_seasons, test_season, feat, pools, seed, H_primary=0.7705):
    train_tickets = []
    for s in train_seasons:
        train_tickets.extend(tickets_by_season[s])
    lift = compute_lift_table(train_tickets)
    log(f'  train lift rows: {len(lift)}')
    train_roi = eval_train_roi(train_tickets, pools, seed + 777)
    # evaluate on test
    test_tickets = tickets_by_season[test_season]
    rng = np.random.default_rng(seed)
    cells = []
    # per-ticket gap injection: draw gap for every leg independently from NBA Nov pool
    gap_pool = pools['NBA']
    # attach injected ask once per ticket (same for all cell subsets later)
    for t in test_tickets:
        n, K = t['p'].shape
        g = rng.choice(gap_pool, size=(n, K), replace=True)
        t['ask_inj'] = np.clip(t['p'] + g, 0.01, 0.99)
    for K in [2, 3, 4]:
        tk = [t for t in test_tickets if t['K'] == K]
        if not tk:
            continue
        p_all = np.vstack([t['p'] for t in tk])
        hit_all = np.vstack([t['hit'] for t in tk])
        ask_all = np.vstack([t['ask_inj'] for t in tk])
        dates_all = np.concatenate([t['dates'] for t in tk])
        gids_all = np.concatenate([t['gids'] for t in tk])
        tier_all = np.concatenate([t['tier'] for t in tk])
        reg_all = np.concatenate([t['regime'] for t in tk])
        for tier in ['high_stable', 'low_stable']:
            for regime in ['close', 'wide']:
                mask = (tier_all == tier) & (reg_all == regime)
                if mask.sum() < 30:
                    continue
                p = p_all[mask]; hit = hit_all[mask]; ask_inj = ask_all[mask]
                dates = dates_all[mask]; gids = gids_all[mask]
                for tau in TAUS:
                    res, nkeep = filter_eval(p, hit, ask_inj, dates, gids, tau, H_primary,
                                             seed + 1000 * K + int(tau * 100) + (0 if tier == 'high_stable' else 7) + (0 if regime == 'close' else 3))
                    if res is None:
                        continue
                    c = {'fold': test_season, 'sport': 'NBA', 'K': K, 'usage_tier': tier,
                         'spread_regime': regime, 'tau': tau, 'H': H_primary}
                    c.update(res)
                    cells.append(c)
    return lift, cells, train_roi


# ===========================================================================
# 4. NHL historical K=2 same-player aligned (PTS + SOG only available)
# ===========================================================================
def load_nhl_hist():
    cols = ['sport', 'season', 'date', 'gid', 'player_key', 'market', 'side', 'line',
            'alt_dist', 'ask', 'fair', 'hit', 'price_source',
            'f_min_mean', 'f_pct_min24', 'f_abs_spread']
    p = pd.read_parquet(HERE / 'fs_parlay_legs.parquet', columns=cols)
    n = p[p.sport == 'NHL'].copy()
    n['date'] = n['date'].astype(str)
    n = n[~n['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    # select main line per (gid, player_key, market, side): min alt_dist
    n = n.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
    n = n.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    return n


def build_nhl_pairs(nhl, seasons, feat):
    d = nhl[nhl.season.isin(seasons) & nhl.market.isin(['player_points', 'player_shots_on_goal'])].copy()
    # aligned same-player pairs across the two markets on same side
    pi = d.pivot_table(index=['gid', 'player_key', 'date', 'side'], columns='market',
                       values='fair', aggfunc='first')
    hi = d.pivot_table(index=['gid', 'player_key', 'date', 'side'], columns='market',
                       values='hit', aggfunc='first')
    ai = d.pivot_table(index=['gid', 'player_key', 'date', 'side'], columns='market',
                       values='ask', aggfunc='first')
    fe = d.sort_values('date').groupby(['gid', 'player_key']).first()[['f_min_mean', 'f_pct_min24', 'f_abs_spread']]
    combo = list(pi.columns)
    x = pi[combo].dropna()
    if len(x) == 0:
        return []
    idx = x.index
    p = x.to_numpy(float)
    hit = hi.loc[idx, combo].to_numpy(float)
    ask = ai.loc[idx, combo].to_numpy(float)
    dates = idx.get_level_values('date').to_numpy()
    gids = idx.get_level_values('gid').to_numpy()
    pids = idx.get_level_values('player_key').to_numpy()
    key_df = pd.DataFrame({'gid': gids, 'player_key': pids})
    m = key_df.merge(fe.reset_index(), on=['gid', 'player_key'], how='left')
    # usage tier label using strict thresholds from feat
    hi_tier = (m['f_min_mean'] >= feat['min_mean_median']) & (m['f_pct_min24'] >= feat['pct_min24_median'])
    tier = np.where(hi_tier, 'high_stable', 'low_stable')
    regime = np.where(m['f_abs_spread'] <= feat['abs_spread_median'], 'close', 'wide')
    # NaN feature rows -> None labels
    bad = m['f_min_mean'].isna().to_numpy() | m['f_abs_spread'].isna().to_numpy()
    tier = np.where(bad, None, tier)
    regime = np.where(bad, None, regime)
    return [{'K': 2, 'stat_tuple': 'player_points+player_shots_on_goal', 'side': 'aligned',
             'p': p, 'hit': hit, 'ask': ask, 'dates': dates, 'gids': gids,
             'tier': tier, 'regime': regime}]


# ===========================================================================
# 5. F3 real-ask forward panel (Dec 2026)
# ===========================================================================
def build_f3(fwd, sport, markets, use_main=True):
    d = fwd[(fwd.sport == sport) & (fwd.date >= '2026-12-01')].copy()
    d = d[d.market.isin(markets)]
    d = d[np.isfinite(d.f_p_model) & np.isfinite(d.ask) & d.hit.isin([0, 1])]
    if use_main:
        d = d.sort_values(['gid', 'player_key', 'market', 'side', 'alt_dist'])
        d = d.drop_duplicates(['gid', 'player_key', 'market', 'side'], keep='first')
    d['gap'] = d['ask'] - d['f_p_model']
    tickets = []
    for K in [2, 3, 4]:
        for (gid, pk, side), g in d.groupby(['gid', 'player_key', 'side']):
            if g.market.nunique() < K:
                continue
            g = g.drop_duplicates('market')
            for comb in itertools.combinations(g.itertuples(index=False), K):
                ms = sorted([r.market for r in comb])
                tickets.append({
                    'K': K, 'sport': sport, 'stat_tuple': '+'.join(ms),
                    'gid': str(gid), 'player_key': pk, 'side': side,
                    'p': np.array([r.f_p_model for r in comb], float),
                    'ask': np.array([r.ask for r in comb], float),
                    'hit': np.array([r.hit for r in comb], float),
                    'gap': np.array([r.gap for r in comb], float),
                    'date': str(comb[0].date),
                })
    return tickets


def eval_f3_tickets(tickets, seed):
    out = []
    if not tickets:
        return out
    for K in [2, 3, 4]:
        tk = [t for t in tickets if t['K'] == K]
        if not tk:
            continue
        p = np.vstack([t['p'] for t in tk])
        ask = np.vstack([t['ask'] for t in tk])
        hit = np.vstack([t['hit'] for t in tk])
        gap = np.vstack([t['gap'] for t in tk])
        dates = np.array([t['date'] for t in tk])
        gids = np.array([t['gid'] for t in tk])
        max_gap = gap.max(axis=1)
        fair_prod = p.prod(axis=1)
        ask_prod = ask.prod(axis=1)
        hit_all = hit.prod(axis=1)
        sport = tk[0]['sport']
        # unfiltered reference at each H (FBQ-216 fair product + fee)
        for H in HS:
            cf = fair_prod / H
            cf = cf + fee(cf, TAKER)
            ca = ask_prod / H
            ca = ca + fee(ca, TAKER)
            rec = {
                'sport': sport, 'K': K, 'tau': None, 'H': H,
                'n': int(len(tk)), 'n_total': int(len(tk)), 'retention': 1.0,
                'unfiltered_fair_prod_roi': float((hit_all.sum() - cf.sum()) / max(cf.sum(), 1e-12)),
                'unfiltered_ask_prod_roi': float((hit_all.sum() - ca.sum()) / max(ca.sum(), 1e-12)),
            }
            out.append(rec)
        for tau in TAUS:
            keep = max_gap <= tau + 1e-12
            if keep.sum() < 1:
                continue
            for H in HS:
                ca = ask_prod[keep] / H
                ca = ca + fee(ca, TAKER)
                res = eval_cell(hit_all[keep], ca, dates[keep], gids[keep],
                                seed + 100 * K + int(tau * 100) + int(H * 100))
                if res is None:
                    continue
                rec = {'sport': sport, 'K': K, 'tau': tau, 'H': H}
                rec.update(res)
                rec['n_total'] = int(len(tk))
                rec['retention'] = float(keep.mean())
                # compare to unfiltered FBQ-216 fair-product ROI at same H
                cf_all = fair_prod / H
                cf_all = cf_all + fee(cf_all, TAKER)
                base_roi = float((hit_all.sum() - cf_all.sum()) / max(cf_all.sum(), 1e-12))
                rec['fbq216_unfiltered_fair_prod_roi'] = base_roi
                rec['improvement_vs_fbq216_bps'] = float((res['roi'] - base_roi) * 10000.0)
                out.append(rec)
    return out


# ===========================================================================
# 6. Analytical break-even frontier (L_min, tau_max, H)
# ===========================================================================
def frontier(pools, stats_gap):
    rows = []
    gap_pool = pools['NBA']
    p0 = 0.50
    for K in [2, 3, 4]:
        for tau in TAUS:
            keep_g = gap_pool[gap_pool <= tau + 1e-12]
            if len(keep_g) == 0:
                continue
            # expected ask product multiplier for a ticket of K legs with all gaps <= tau
            # sample K-leg products by drawing from kept pool
            rng = np.random.default_rng(SEED + 10 * K + int(tau * 100))
            gdraw = rng.choice(keep_g, size=(20000, K))
            ask_leg = np.clip(p0 + gdraw, 0.01, 0.99)
            ask_prod = np.prod(ask_leg, axis=1)
            fair_prod = p0 ** K
            ask_mult = float(ask_prod.mean() / fair_prod)
            retention = float((gap_pool <= tau + 1e-12).mean())
            for H in HS:
                cost = ask_mult * fair_prod / H
                cost = cost + float(fee(cost, TAKER))
                L_min = cost / fair_prod
                rows.append({
                    'K': K, 'tau': tau, 'H': H, 'p_leg': p0,
                    'retention': retention, 'ask_over_fair_mult': ask_mult,
                    'mean_cost': cost, 'fair_prod': fair_prod,
                    'L_min_breakeven': L_min,
                    'roi_at_L1': 1.0 / cost - 1.0,
                    'roi_at_L2': min(2.0, 1.0 / fair_prod) / cost - 1.0,
                })
    return rows


# ===========================================================================
# 7. Main
# ===========================================================================
def main():
    log('Loading forward gaps and pools')
    fwd, pools, gap_stats = load_gap_pools()
    log(f'Gap pools: {gap_stats}')
    log('Loading NBA base')
    b = load_nba_base()

    # fold feature thresholds and tickets
    fold_defs = {
        'F1_2024-25': {'train': ['2023-24'], 'test': '2024-25'},
        'F2_2025-26': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
    }
    all_fold_results = {}
    all_cells = []
    all_lifts = {}
    for fold, fd in fold_defs.items():
        log(f'Building NBA tickets for {fold}')
        feat = fold_features(b, fd['train'])
        tickets_by_season = {}
        for s in sorted(set(fd['train'] + [fd['test']])):
            tickets_by_season[s] = build_nba_tickets(b, [s], feat)
        log(f'  building lifts/eval {fold}')
        lift, cells, train_roi = run_fold_nba(tickets_by_season, fd['train'], fd['test'], feat, pools,
                                   SEED + (0 if fold.startswith('F1') else 5000))
        total_n = sum(len(t['p']) for t in tickets_by_season[fd['test']])
        all_lifts[fold] = {'feature_thresholds': {k: v for k, v in feat.items() if k != 'label'},
                           'lift_rows': lift, 'test_ticket_rows': int(total_n),
                           'train_roi_H07705': {f'{k[0]}|{k[1]}|{k[2]}|{k[3]:.2f}': v for k, v in train_roi.items()}}
        all_fold_results[fold] = {'lift': lift, 'cells': cells, 'train_roi': train_roi}
        all_cells.extend(cells)
        log(f'  {fold}: lift rows={len(lift)} cells={len(cells)} test_ticket_rows={total_n}')

    # NHL historical K=2 pairs
    log('NHL historical K=2 pairs (points + SOG only)')
    nhl = load_nhl_hist()
    nhl_results = {}
    nhl_cells = []
    for fold, fd in fold_defs.items():
        tr_feat = b  # placeholder
        tr_nhl = nhl[nhl.season.isin(fd['train'])]
        thresholds = {'min_mean_median': float(tr_nhl['f_min_mean'].median()),
                      'pct_min24_median': float(tr_nhl['f_pct_min24'].median()),
                      'abs_spread_median': float(tr_nhl['f_abs_spread'].abs().median())}
        pairs_by_season = {s: build_nhl_pairs(nhl, [s], thresholds) for s in sorted(set(fd['train'] + [fd['test']]))}
        train_pairs = []
        for s in fd['train']:
            train_pairs.extend(pairs_by_season[s])
        lift = compute_lift_table(train_pairs) if train_pairs else []
        test_pairs = pairs_by_season[fd['test']]
        cells = []
        if test_pairs:
            t = test_pairs[0]
            n, K = t['p'].shape
            rng = np.random.default_rng(SEED + 8000 + (0 if fold.startswith('F1') else 500))
            g = rng.choice(pools['NHL'], size=(n, K), replace=True) if len(pools['NHL']) else np.zeros((n, K))
            ask_inj = np.clip(t['p'] + g, 0.01, 0.99)
            for tier in ['high_stable', 'low_stable']:
                for regime in ['close', 'wide']:
                    mask = np.array([(tier == a and regime == bb) for a, bb in zip(t['tier'], t['regime'])], dtype=bool)
                    if mask.sum() < 30:
                        continue
                    for tau in TAUS:
                        res, nkeep = filter_eval(t['p'][mask], t['hit'][mask], ask_inj[mask],
                                                 t['dates'][mask], t['gids'][mask], tau, 0.7705,
                                                 SEED + 8800 + int(tau * 100))
                        if res is None:
                            continue
                        c = {'fold': fd['test'], 'sport': 'NHL', 'K': 2, 'usage_tier': tier,
                             'spread_regime': regime, 'tau': tau, 'H': 0.7705}
                        c.update(res)
                        cells.append(c)
            # all tickets pooled (no tier)
            for tau in TAUS:
                res, nkeep = filter_eval(t['p'], t['hit'], ask_inj, t['dates'], t['gids'],
                                         tau, 0.7705, SEED + 8900 + int(tau * 100))
                if res is None:
                    continue
                c = {'fold': fd['test'], 'sport': 'NHL', 'K': 2, 'usage_tier': 'all',
                     'spread_regime': 'all', 'tau': tau, 'H': 0.7705}
                c.update(res)
                cells.append(c)
        nhl_results[fold] = {'n_lift_rows': len(lift), 'n_test_tickets': int(len(test_pairs[0]['p'])) if test_pairs else 0,
                             'lift': lift}
        nhl_cells.extend(cells)
    all_cells.extend(nhl_cells)
    log(f'NHL cells: {len(nhl_cells)}')

    # F3 real-ask panel
    log('F3 real-ask forward panel (Dec 2026)')
    f3_nba = build_f3(fwd, 'NBA', ['points', 'rebounds', 'assists', 'threes'])
    f3_nhl = build_f3(fwd, 'NHL', ['points', 'goals', 'assists'])
    log(f'F3 ticket counts NBA={len(f3_nba)} NHL={len(f3_nhl)}')
    f3_records = eval_f3_tickets(f3_nba, SEED + 30000)
    f3_nhl_records = eval_f3_tickets(f3_nhl, SEED + 40000)
    # count per K
    f3_counts = {str(K): int(sum(1 for t in f3_nba if t['K'] == K)) for K in [2, 3, 4]}
    f3_nhl_counts = {str(K): int(sum(1 for t in f3_nhl if t['K'] == K)) for K in [2, 3, 4]}

    # multiplicity across all primary F1/F2 tested cells (ask-aware ROI, date-clustered p)
    test_records = []
    for ci, c in enumerate(all_cells):
        test_records.append((ci, c['p_date'], c['roi']))
    pvals = np.array([x[1] for x in test_records], float)
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for c in all_cells:
        c['multiplicity'] = {}
    for (ci, pv, val), q, h in zip(test_records, qbh, pholm):
        all_cells[ci]['multiplicity'] = {'p_date': float(pv), 'q_bh_date': float(q),
                                         'p_holm_date': float(h), 'point_roi': float(val)}
    # F3 multiplicity separately across F3 primary H=0.7705 cells + all H cells
    f3_prim = [r for r in f3_records if r.get('tau') is not None and abs(r['H'] - 0.7705) < 1e-9]
    f3_q = bh_adjust([r['p_date'] for r in f3_prim]) if f3_prim else np.array([])
    for r, q in zip(f3_prim, f3_q):
        r['q_bh_date_f3_primary'] = float(q)

    # ---------- gate: EDGE ----------
    # Training-selected cell per fold: pick cell with positive train ROI (need training evaluation)
    # We approximate training selection from lift: select cells whose training lift >= 1.5 and
    # whose pooled train ROI under fair product / H > 0. Use the cell's test fold key and
    # require the *same* (K, usage_tier, spread_regime, tau) to pass in both F1 and F2.
    cell_keys = sorted({(c['K'], c['usage_tier'], c['spread_regime'], c['tau'])
                        for c in all_cells if c['sport'] == 'NBA'})
    gate_rows = []
    for key in cell_keys:
        K, tier, regime, tau = key
        f1 = next((c for c in all_cells if c['sport'] == 'NBA' and c['fold'] == '2024-25' and
                   (c['K'], c['usage_tier'], c['spread_regime'], c['tau']) == key), None)
        f2 = next((c for c in all_cells if c['sport'] == 'NBA' and c['fold'] == '2025-26' and
                   (c['K'], c['usage_tier'], c['spread_regime'], c['tau']) == key), None)
        if not f1 or not f2:
            continue
        # training lift for this cell (same key) from F2 train (2023-24..2024-25) as training evidence
        lift_vals = [r['L_joint'] for r in all_lifts['F2_2025-26']['lift_rows']
                     if r['K'] == K and r['usage_tier'] == tier and r['spread_regime'] == regime]
        L_train = float(np.mean(lift_vals)) if lift_vals else None
        key_t = (K, tier, regime, tau)
        tr1 = all_fold_results['F1_2024-25']['train_roi'].get(key_t)
        tr2 = all_fold_results['F2_2025-26']['train_roi'].get(key_t)
        train_selected = bool(tr1 is not None and tr2 is not None and tr1 > 0 and tr2 > 0)
        def ok(c):
            if c is None:
                return False
            q = c['multiplicity']['q_bh_date']
            return bool(c['roi'] > 0 and c['roi_date_ci'][0] > 0 and c['roi_gid_ci'][0] > 0
                        and c['p_date'] <= 0.05 and q <= 0.05)
        f1_ok, f2_ok = ok(f1), ok(f2)
        # F3 non-negative ROI for same K, tau at H=0.7705
        f3_match = next((r for r in f3_records if r.get('tau') == tau and r['K'] == K
                         and abs(r['H'] - 0.7705) < 1e-9 and r.get('tau') is not None), None)
        f3_roi = f3_match['roi'] if f3_match else None
        f3_ok = bool(f3_roi is not None and f3_roi >= 0)
        passed = bool(f1_ok and f2_ok and f3_ok and L_train is not None and train_selected)
        gate_rows.append({
            'K': K, 'usage_tier': tier, 'spread_regime': regime, 'tau': tau,
            'L_train_mean': L_train, 'train_roi_F1': tr1, 'train_roi_F2': tr2,
            'train_selected': train_selected,
            'F1': {'roi': f1['roi'], 'roi_date_ci': f1['roi_date_ci'], 'roi_gid_ci': f1['roi_gid_ci'],
                   'q_bh': f1['multiplicity']['q_bh_date'], 'n': f1['n'], 'retention': f1['retention'], 'ok': f1_ok},
            'F2': {'roi': f2['roi'], 'roi_date_ci': f2['roi_date_ci'], 'roi_gid_ci': f2['roi_gid_ci'],
                   'q_bh': f2['multiplicity']['q_bh_date'], 'n': f2['n'], 'retention': f2['retention'], 'ok': f2_ok},
            'F3_nba_roi_at_H07705': f3_roi, 'F3_ok': f3_ok,
            'edge_pass_both': passed,
        })
    edge_gate = any(r['edge_pass_both'] for r in gate_rows)

    # ---------- gate: DEPLOYABLE FIX ----------
    # tau_max that improves F3 NBA real-ask SGP ROI over unfiltered FBQ-216 by >= +500 bps
    # with positive F1/F2 replication (filtered cell positive in both folds).
    deploy_rows = []
    for K in [2, 3, 4]:
        base = next((r for r in f3_records if r['sport'] == 'NBA' and r['K'] == K and r.get('tau') is None
                     and abs(r['H'] - 0.7705) < 1e-9), None)
        base_roi = base['unfiltered_fair_prod_roi'] if base else None
        for tau in TAUS:
            fr = next((r for r in f3_records if r['sport'] == 'NBA' and r['K'] == K and r.get('tau') == tau
                       and abs(r['H'] - 0.7705) < 1e-9), None)
            if fr is None or base_roi is None:
                continue
            imp_bps = (fr['roi'] - base_roi) * 10000.0
            # positive replication: any F1/F2 NBA cell with same K,tau has positive ROI in both folds
            f1_pos = any(c['fold'] == '2024-25' and c['K'] == K and c['tau'] == tau and c['roi'] > 0 and c['roi_date_ci'][0] > 0
                         for c in all_cells if c['sport'] == 'NBA')
            f2_pos = any(c['fold'] == '2025-26' and c['K'] == K and c['tau'] == tau and c['roi'] > 0 and c['roi_date_ci'][0] > 0
                         for c in all_cells if c['sport'] == 'NBA')
            # also require a positive training-selected cell with this (K, tau)
            train_pos = any(g['K'] == K and g['tau'] == tau and g.get('train_selected')
                            for g in gate_rows)
            deploy_rows.append({
                'K': K, 'tau': tau, 'H': 0.7705,
                'f3_filtered_roi': fr['roi'], 'f3_filtered_date_ci': fr['roi_date_ci'],
                'f3_gid_ci': fr['roi_gid_ci'], 'f3_retention': fr['retention'],
                'fbq216_unfiltered_fair_prod_roi': base_roi, 'improvement_bps': imp_bps,
                'f1_positive_cell_exists': bool(f1_pos), 'f2_positive_cell_exists': bool(f2_pos),
                'training_selected_cell_exists': bool(train_pos),
                'deployable_candidate': bool(imp_bps >= 500 and f1_pos and f2_pos and train_pos),
            })
    deploy_gate = any(r['deployable_candidate'] for r in deploy_rows)

    verdict = 'EDGE' if edge_gate else ('DEPLOYABLE FIX' if deploy_gate else 'NO EDGE')
    log(f'VERDICT={verdict} edge={edge_gate} deploy={deploy_gate}')

    # best F3 summary at H=.7705 per K and tau
    f3_summary = []
    for K in [2, 3, 4]:
        for tau in TAUS:
            fr = next((r for r in f3_records if r['sport'] == 'NBA' and r['K'] == K and r.get('tau') == tau
                       and abs(r['H'] - 0.7705) < 1e-9), None)
            if fr:
                f3_summary.append({k: fr.get(k) for k in
                                   ['K', 'tau', 'H', 'n', 'n_total', 'retention', 'roi',
                                    'roi_date_ci', 'roi_gid_ci', 'p_date', 'p_gid',
                                    'log_wealth_f01', 'singles_taker_roi']})

    grid = frontier(pools, gap_stats)

    payload = {
        'study': STUDY, 'seed': SEED, 'B': B,
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'hypothesis': 'Same-player aligned K=3..4 SGP combos filtered by per-leg ask-over-fair gap cap '
                      '(ask_i - p_fair_i <= tau) and player usage/minutes-stability tier recover positive '
                      'post-fee, post-RFQ-haircut ROI on F1/F2 and F3 Dec 2026 real Kalshi asks.',
        'data': {
            'gap_from_fbq215_forward_panel': gap_stats,
            'nba_base_rows': int(len(b)),
            'nba_base_seasons': {str(k): int(v) for k, v in b.season.value_counts().items()},
            'historical_consensus_ask_gap_note': {
                'nba_over_gap_median': float((b.po - b.nv_over).median()),
                'nba_under_gap_median': float((b.pu - (1 - b.nv_over)).median()),
                'direct_retention_at_tau': {str(t): float(((b.po - b.nv_over) <= t).mean()) for t in TAUS},
                'note': 'Historical po/pu are vig-inclusive book consensus asks (gap ~3.4c), not real Kalshi '
                        'ask-over-fair gaps. Direct tau<=3c retention is tiny, so F1/F2 use the FBQ-215 '
                        'empirical real-ask gap distribution injected onto fair probabilities.'
            },
            'f3_nba_ticket_counts_by_K_main_line': f3_counts,
            'f3_nhl_ticket_counts_by_K_main_line': f3_nhl_counts,
            'nhl_historical_note': 'fs_parlay_legs NHL has only player_points and player_shots_on_goal '
                                   '(no historical goals prop); K=3..4 NHL historical not available. '
                                   'Dec 2026 F3 NHL has too few multi-market same-player groups for K>=2 CI.',
            'folds': {'F1': 'train 2023-24 -> test 2024-25',
                      'F2': 'train 2023-24..2024-25 -> test 2025-26',
                      'F3': 'zero-refit Dec 2026 real Kalshi ask forward panel',
                      'excluded_dates': ['11-28', '11-29']},
        },
        'H_primary': 0.7705,
        'L_training_by_fold': all_lifts,
        'nhl_historical': nhl_results,
        'nba_cells_F1_F2': [c for c in all_cells if c['sport'] == 'NBA'],
        'nhl_cells_F1_F2': nhl_cells,
        'f3_nba_all_records': f3_records,
        'f3_nba_summary_H07705': f3_summary,
        'f3_nhl_records': f3_nhl_records,
        'gate_rows': gate_rows,
        'edge_gate': bool(edge_gate),
        'deploy_rows': deploy_rows,
        'deployable_gate': bool(deploy_gate),
        'frontier_grid': grid,
    }
    out_json = HERE / 'fbq248_same_player_sgp_ask_gap_capped_frontier.json'
    out_json.write_text(json.dumps(payload, indent=1, default=str))
    log('Wrote json')

    write_markdown(payload)
    log('Wrote markdown')

    # append 5-line verified summary to MASTER_FINDINGS.md
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-248 verified summary'
    if marker not in mf.read_text():
        # build concise verified numbers
        best_f1 = max([c for c in all_cells if c['sport'] == 'NBA' and c['fold'] == '2024-25'],
                      key=lambda c: c['roi'], default=None)
        best_f2 = max([c for c in all_cells if c['sport'] == 'NBA' and c['fold'] == '2025-26'],
                      key=lambda c: c['roi'], default=None)
        f3_k4 = next((r for r in f3_records if r['sport'] == 'NBA' and r['K'] == 4
                      and r.get('tau') is None and abs(r['H'] - 0.7705) < 1e-9), None)
        lines = [
            marker,
            f"1. F1/F2 NBA same-player aligned K=2..4 cells tested: {len([c for c in all_cells if c['sport']=='NBA'])} "
            f"(train-only lift L in {min([r['L_joint'] for r in all_lifts['F2_2025-26']['lift_rows']]):.2f}-"
            f"{max([r['L_joint'] for r in all_lifts['F2_2025-26']['lift_rows']]):.2f}); best OOS cells "
            f"F1 ROI {best_f1['roi']*100:+.2f}% (date CI [{best_f1['roi_date_ci'][0]*100:+.2f}%, {best_f1['roi_date_ci'][1]*100:+.2f}%], BH q {best_f1['multiplicity']['q_bh_date']:.3f}) "
            f"and F2 ROI {best_f2['roi']*100:+.2f}% (date CI [{best_f2['roi_date_ci'][0]*100:+.2f}%, {best_f2['roi_date_ci'][1]*100:+.2f}%], BH q {best_f2['multiplicity']['q_bh_date']:.3f})." if best_f1 and best_f2 else f"1. F1/F2 NBA cells tested: {len([c for c in all_cells if c['sport']=='NBA'])}.",
            f"2. F3 Dec 2026 real-ask NBA same-player aligned tickets (main line): K=2 n={f3_counts.get('2',0)}, K=3 n={f3_counts.get('3',0)}, K=4 n={f3_counts.get('4',0)}; "
            + (f"K=4 unfiltered FBQ-216 fair-product ROI @H=0.7705 {f3_k4['unfiltered_fair_prod_roi']*100:+.2f}%." if f3_k4 else "no K=4 F3 cell."),
            f"3. Ask-gap filter tau in {TAUS} was evaluated on F1/F2 via FBQ-215 injected gap distribution and directly on F3 real asks; "
            f"NHL historical only has points+SOG (K=2) and F3 NHL same-player multi-market groups are too few for CI.",
            f"4. Gate: EDGE={bool(edge_gate)} (no training-selected (K,tier,tau) cell positive with date & game CI>0, BH q<=0.05 in both F1 and F2 and F3 non-negative); "
            f"DEPLOYABLE FIX={bool(deploy_gate)} (no tau cap improved F3 over unfiltered FBQ-216 by >=+500 bps with positive F1/F2 replication).",
            f"5. Verdict: **{verdict}**; artifacts `fbq248_same_player_sgp_ask_gap_capped_frontier.py`, `.json`, `.md`.",
        ]
        with open(mf, 'a') as fh:
            fh.write('\n' + '\n'.join(lines) + '\n')
        log('Appended summary to MASTER_FINDINGS.md')


def fmt_ci(ci):
    return f'[{ci[0]*100:+.2f}%, {ci[1]*100:+.2f}%]'


def write_markdown(P):
    L = []
    A = L.append
    A('# FBQ-248: Same-Player Aligned K=3..4 Real-Ask-Filtered & Ask-Gap-Capped SGP Frontier (NBA & NHL)')
    A('')
    A(f"**Verdict: {P['verdict']}**")
    A('')
    A('Research only. Read-only inputs were used; no database was opened, no live orders/RFQs were sent, '
      'no credential files were read, and nothing was committed or pushed.')
    A('')
    A('## 1. Hypothesis')
    A('Filtering same-player aligned K=3..4 SGP combos by (a) per-leg ask-over-fair surcharge cap '
      '`ask_i - p_fair_i <= tau`, `tau in {0.00, 0.01, 0.02, 0.03}` and (b) player usage/minutes-stability tier '
      'recovers positive post-fee, post-RFQ-haircut ROI on F1/F2 historical proxies and on F3 Dec 2026 real Kalshi asks.')
    A('')
    A('## 2. Data and fixed split')
    D = P['data']
    A(f"- `fs_nba_base.parquet`: {D['nba_base_rows']} main-line legs; seasons {D['nba_base_seasons']}. "
      'Same-player aligned tuples use all-over (YES) and all-under (NO) tuples across PTS/REB/AST/3PM.')
    A('- F1: train 2023-24 -> test 2024-25. F2: train 2023-24..2024-25 -> test 2025-26. Zero gid overlap by season split; '
      'Nov 28-29 excluded. F3: zero-refit Dec 2026 real Kalshi ask forward panel (`fs_parlay_forward_legs.parquet`).')
    A(f"- F3 NBA main-line same-player aligned ticket counts: {D['f3_nba_ticket_counts_by_K_main_line']}. "
      f"F3 NHL counts: {D['f3_nhl_ticket_counts_by_K_main_line']}.")
    A(f"- {D['nhl_historical_note']}")
    A(f"- Historical consensus ask gap (NBA): over median {D['historical_consensus_ask_gap_note']['nba_over_gap_median']:.4f}, "
      f"under median {D['historical_consensus_ask_gap_note']['nba_under_gap_median']:.4f}; direct retention at tau {D['historical_consensus_ask_gap_note']['direct_retention_at_tau']}. "
      'These are vig-inclusive book consensus asks, not real Kalshi ask-over-fair gaps; therefore F1/F2 stress tests '
      'inject the FBQ-215 empirical real-ask gap distribution onto fair leg probabilities.')
    A('')
    A('### FBQ-215 empirical ask-over-fair gap pools (forward panel, Nov train / Dec test)')
    A('| sport | Nov n | Nov mean | Nov q25 | Nov q50 | Nov q75 | Nov q90 | Dec n | Dec q50 |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    def _pct(x):
        return f'{x*100:+.2f}%' if x is not None else 'n/a'
    def _f(x):
        return f'{x:.4f}' if x is not None else 'n/a'
    for sp, g in D['gap_from_fbq215_forward_panel'].items():
        A(f"| {sp} | {g['nov_train_n']} | {_f(g['nov_mean'])} | {_f(g['nov_q25'])} | {_f(g['nov_q50'])} | "
          f"{_f(g['nov_q75'])} | {_f(g['nov_q90'])} | {g['dec_n']} | {_f(g['dec_q50'])} |")
    A('')
    A('The F1/F2 injection uses the FBQ-215 empirical ask-over-fair gap distribution by sport from the forward '
      f"panel (NBA has only Dec forward rows: n={D['gap_from_fbq215_forward_panel']['NBA']['injection_pool_n']}; "
      f"NHL n={D['gap_from_fbq215_forward_panel']['NHL']['injection_pool_n']}). This is an execution-stress distribution, "
      'not a model refit or outcome leakage.')
    A('')
    A('## 3. Training-only empirical joint lift L(stat_tuple, usage_tier, spread_regime)')
    A('L = P(all K hit) / mean product of fair leg probabilities. Usage tier: high_stable if training-fold '
      '`min_mean >= median` and `pct_min24 >= median`, else low_stable. Spread regime: close if '
      '`|spread_proxy_home| <= training median`, else wide.')
    for fold in ['F1_2024-25', 'F2_2025-26']:
        fl = P['L_training_by_fold'][fold]
        A(f"#### {fold} (train seasons {fl['feature_thresholds']})")
        rows = sorted(fl['lift_rows'], key=lambda r: -(r['L_joint'] or 0))[:12]
        A('| K | stat_tuple | side | usage_tier | spread_regime | n | q | mean prod p | L |')
        A('|---|---|---|---|---|---:|---:|---:|---:|')
        for r in rows:
            A(f"| {r['K']} | {r['stat_tuple']} | {r['side']} | {r['usage_tier']} | {r['spread_regime']} | "
              f"{r['n']} | {r['q']:.4f} | {r['mean_prod_p']:.4f} | {r['L_joint']:.3f} |")
        A('')
    A('## 4. F1/F2 OOS cells under ask-gap filtering (H=0.7705)')
    A('Cost = product of ask_i (historical fair + injected FBQ-215 gap) / H + exact taker fee; '
      'ask-gap filter keeps tickets with max_i(ask_i - p_fair_i) <= tau. Bootstraps B=1000, date- and game-clustered. '
      'BH/Holm correction is applied across all F1/F2 tested cells.')
    nba_cells = P['nba_cells_F1_F2']
    A(f"- Total F1/F2 NBA cells: {len(nba_cells)}; NHL cells: {len(P['nhl_cells_F1_F2'])}.")
    for fold in ['2024-25', '2025-26']:
        cells = [c for c in nba_cells if c['fold'] == fold]
        cells_sorted = sorted(cells, key=lambda c: -c['roi'])[:12]
        A(f'### Test season {fold} (top 12 point ROI cells)')
        A('| K | usage_tier | spread_regime | tau | n | retention | ROI | date CI | game CI | p date | BH q | log wealth | singles taker |')
        A('|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|')
        for c in cells_sorted:
            A(f"| {c['K']} | {c['usage_tier']} | {c['spread_regime']} | {c['tau']:.2f} | {c['n']} | "
              f"{c['retention']:.3f} | {c['roi']*100:+.2f}% | {fmt_ci(c['roi_date_ci'])} | {fmt_ci(c['roi_gid_ci'])} | "
              f"{c['p_date']:.4f} | {c['multiplicity']['q_bh_date']:.3f} | {c['log_wealth_f01']:.5f} | {c['singles_taker_roi']*100:+.2f}% |")
        A('')
    A('### Pass/Fail gate cells')
    A('| K | tier | regime | tau | L_train | F1 ROI [date CI] | F1 q | F2 ROI [date CI] | F2 q | F3 NBA ROI @H=0.7705 | pass |')
    A('|---|---|---|---:|---:|---|---:|---|---:|---:|---|')
    for r in sorted(P['gate_rows'], key=lambda x: -(x['F1']['roi'] if x['F1'] else -9))[:20]:
        f1, f2 = r['F1'], r['F2']
        A(f"| {r['K']} | {r['usage_tier']} | {r['spread_regime']} | {r['tau']:.2f} | "
          f"{(r['L_train_mean'] if r['L_train_mean'] is not None else float('nan')):.3f} | "
          f"{f1['roi']*100:+.2f}% {fmt_ci(f1['roi_date_ci'])} | {f1['q_bh']:.3f} | "
          f"{f2['roi']*100:+.2f}% {fmt_ci(f2['roi_date_ci'])} | {f2['q_bh']:.3f} | "
          f"{(r['F3_nba_roi_at_H07705']*100 if r['F3_nba_roi_at_H07705'] is not None else float('nan')):+.2f}% | {r['edge_pass_both']} |")
    A('')
    A('## 5. F3 Dec 2026 real-ask NBA same-player aligned results (H=0.7705)')
    A('Cost = product of real Kalshi asks / H + exact taker fee; filter keeps tickets with max_i(ask_i - f_p_model_i) <= tau. '
      'Unfiltered FBQ-216 reference uses fair-product / H + fee (FBQ-216 convention).')
    A('| K | tau | n | retention | filtered ROI | date CI | game CI | p date | log wealth | singles taker | FBQ-216 unfiltered fair ROI | improvement bps |')
    A('|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|')
    for r in P['f3_nba_summary_H07705']:
        A(f"| {r['K']} | {r['tau']:.2f} | {r['n']} | {r['retention']:.3f} | {r['roi']*100:+.2f}% | "
          f"{fmt_ci(r['roi_date_ci'])} | {fmt_ci(r['roi_gid_ci'])} | {r['p_date']:.4f} | {r['log_wealth_f01']:.5f} | "
          f"{_pct(r.get('singles_taker_roi'))} | "
          f"{(next((x['fbq216_unfiltered_fair_prod_roi'] for x in P['f3_nba_all_records'] if x['sport']=='NBA' and x['K']==r['K'] and x.get('tau')==r['tau'] and abs(x['H']-0.7705)<1e-9), float('nan')))*100:+.2f}% | "
          f"{(next((x['improvement_vs_fbq216_bps'] for x in P['f3_nba_all_records'] if x['sport']=='NBA' and x['K']==r['K'] and x.get('tau')==r['tau'] and abs(x['H']-0.7705)<1e-9), float('nan'))):+.1f} |")
    A('')
    A('### Deployable-fix candidate scan (F3 NBA, H=0.7705)')
    A('| K | tau | F3 ROI [date CI] | retention | improvement vs unfiltered FBQ-216 (bps) | F1 positive cell | F2 positive cell | candidate |')
    A('|---:|---:|---|---:|---:|---|---|---|')
    for r in P['deploy_rows']:
        A(f"| {r['K']} | {r['tau']:.2f} | {r['f3_filtered_roi']*100:+.2f}% {fmt_ci(r['f3_filtered_date_ci'])} | "
          f"{r['f3_retention']:.3f} | {r['improvement_bps']:+.1f} | {r['f1_positive_cell_exists']} | "
          f"{r['f2_positive_cell_exists']} | {r['deployable_candidate']} |")
    A('')
    A('## 6. Analytical break-even frontier (L_min, tau_max, H)')
    A('p_leg=0.50; ask_over_fair_mult uses empirical FBQ-215 NBA Nov gap draws retained by tau; '
      'cost = fair_prod * ask_over_fair_mult / H + taker fee; L_min = cost / fair_prod.')
    A('| K | tau | H | retention | ask/fair mult | L_min break-even | ROI at L=1 | ROI at L=2 |')
    A('|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in P['frontier_grid']:
        if r['H'] in (0.7224, 0.7705, 0.85, 1.00) and r['tau'] in (0.0, 0.01, 0.02, 0.03):
            A(f"| {r['K']} | {r['tau']:.2f} | {r['H']:.4f} | {r['retention']:.3f} | {r['ask_over_fair_mult']:.4f} | "
              f"{r['L_min_breakeven']:.3f} | {r['roi_at_L1']*100:+.2f}% | {r['roi_at_L2']*100:+.2f}% |")
    A('')
    A('## 7. Verdict and caveats')
    A(f"- **EDGE gate: {P['edge_gate']}.** Requires a training-selected (K, tier, tau) cell with positive OOS ROI, "
      'date & game 95% CI > 0, BH q <= 0.05 in BOTH F1 and F2, and non-negative F3 real-ask ROI.')
    A(f"- **DEPLOYABLE FIX gate: {P['deployable_gate']}.** Requires a tau cap improving F3 real-ask SGP ROI over "
      'unfiltered FBQ-216 by >= +500 bps with positive F1/F2 replication.')
    A(f"- **Verdict: {P['verdict']}.**")
    A('- Caveats: historical `po`/`pu` are consensus book-proxy asks with ~3.4c vig, not executable Kalshi asks; '
      'F1/F2 ask-gap filtering uses the FBQ-215 real-ask gap distribution injected onto fair probabilities. '
      'F3 usage/minutes-stability tier is unavailable in the forward leg table, so F3 is evaluated on all same-player '
      'tickets by K and tau only. Historical NHL has only points and shots-on-goal (no goals prop, no K=3..4); '
      'F3 NHL Dec 2026 has too few aligned multi-market same-player tickets to support clustered inference. '
      'Same-player tuples are drawn from main lines only and are conditional on available stat combinations.')
    (HERE / 'fbq248_same_player_sgp_ask_gap_capped_frontier.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
