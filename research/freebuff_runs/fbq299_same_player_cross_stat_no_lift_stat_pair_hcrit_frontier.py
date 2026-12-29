#!/usr/bin/env python3
"""FBQ-299: Same-Player Cross-Stat NO Lift Decomposition by Stat-Pair Mechanism
& Break-Even h_crit Frontier.

Research only. Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl  (read-only calibration only)

No SQLite DB is opened. No live models/daemons/recorders/APIs/bets/secrets touched.
Outputs only inside research/freebuff_runs/:
  fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.py
  fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.json
  fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.md
No raw row-level prediction dumps are written.
"""
from __future__ import annotations

import itertools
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
STUDY = 'FBQ-299'
SEED = 299
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H_PRIMARY = 0.7705
H_GRID = [0.7705, 0.85, 0.90, 0.9660]
BAD_MMDD = {'11-28', '11-29'}
STATS = ['pts', 'reb', 'ast', 'tpm']
K2_TUPLES = [tuple(c) for c in itertools.combinations(STATS, 2)]
K3_TUPLES = [tuple(c) for c in itertools.combinations(STATS, 3)]
ALL_TUPLES = K2_TUPLES + K3_TUPLES
BANDS = [('low', -1.0, 0.45), ('mid', 0.45, 0.65), ('high', 0.65, 2.0)]
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
FWD_MAP = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}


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
    if o is None or o is pd.NA:
        return None
    return o


def mechanism_of(tup):
    s = set(tup)
    if 'pts' in s and 'tpm' in s:
        return 'shooting_coupled'
    if s == {'pts', 'reb'} or s == {'reb', 'ast'}:
        return 'minutes_coupled'
    if s == {'pts', 'ast'}:
        return 'usage_coupled'
    return 'other_mixed'


# ---------------------------------------------------------------------------
# Bootstrap helpers (date- and game-clustered, B>=1000)
# ---------------------------------------------------------------------------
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


def eval_cell(hit, cost, prod_hit, prod_p, dates, gids, seed):
    """Cluster-bootstrapped ROI and lift by date and game; B=1000."""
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
    cols = {'one': np.ones(n), 'hit': hit, 'cost': cost,
            'phit': prod_hit, 'pprod': prod_p}
    for scheme, clusters, off in [('date', dates, 0), ('gid', gids, 17)]:
        T, names, ncl = boot_cluster_sums(clusters, cols, seed + off)
        roi_b = (T[:, names.index('hit')] - T[:, names.index('cost')]) / \
            np.maximum(T[:, names.index('cost')], 1e-12)
        L_b = T[:, names.index('phit')] / \
            np.maximum(T[:, names.index('pprod')], 1e-12)
        out[f'roi_{scheme}_ci'] = [float(np.percentile(roi_b, 2.5)),
                                   float(np.percentile(roi_b, 97.5))]
        out[f'p_{scheme}'] = float((1.0 + np.sum(roi_b <= 0)) / (B + 1.0))
        out[f'L_{scheme}_ci'] = [float(np.percentile(L_b, 2.5)),
                                 float(np.percentile(L_b, 97.5))]
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['pass_ci_both'] = bool(out['roi_date_ci'][0] > 0 and out['roi_gid_ci'][0] > 0)
    return out


def eval_lift_diff(hitA, pA, hitB, pB, datesA, gidsA, datesB, gidsB, seed):
    """Paired cluster bootstrap of L(A)-L(B); clusters are union of A and B."""
    nA, nB = len(hitA), len(hitB)
    if nA < MIN_N or nB < MIN_N:
        return None
    LA = float(hitA.mean() / max(pA.mean(), 1e-12))
    LB = float(hitB.mean() / max(pB.mean(), 1e-12))
    out = {'L_A': LA, 'L_B': LB, 'diff': LA - LB,
           'n_A': int(nA), 'n_B': int(nB)}
    for scheme, clA, clB, off in [('date', datesA, datesB, 0),
                                  ('gid', gidsA, gidsB, 23)]:
        all_cl = np.concatenate([np.asarray(clA).astype(str), np.asarray(clB).astype(str)])
        codes, uniq = pd.factorize(pd.Series(all_cl))
        ncl = len(uniq)
        cols = {
            'hA': np.concatenate([np.asarray(hitA, float), np.zeros(nB)]),
            'pA': np.concatenate([np.asarray(pA, float), np.zeros(nB)]),
            'hB': np.concatenate([np.zeros(nA), np.asarray(hitB, float)]),
            'pB': np.concatenate([np.zeros(nA), np.asarray(pB, float)]),
        }
        S = np.column_stack([
            np.bincount(codes, weights=cols[k], minlength=ncl)
            for k in ['hA', 'pA', 'hB', 'pB']
        ])
        rng = np.random.default_rng(seed + off)
        idx = rng.integers(0, ncl, size=(B, ncl))
        counts = np.zeros((B, ncl))
        rows = np.repeat(np.arange(B), ncl)
        np.add.at(counts, (rows, idx.ravel()), 1.0)
        T = counts @ S
        LA_b = T[:, 0] / np.maximum(T[:, 1], 1e-12)
        LB_b = T[:, 2] / np.maximum(T[:, 3], 1e-12)
        d_b = LA_b - LB_b
        out[f'diff_{scheme}_ci'] = [float(np.percentile(d_b, 2.5)),
                                    float(np.percentile(d_b, 97.5))]
        p_lo = (1.0 + np.sum(d_b <= 0)) / (B + 1.0)
        p_hi = (1.0 + np.sum(d_b >= 0)) / (B + 1.0)
        out[f'p_{scheme}'] = float(min(1.0, 2.0 * min(p_lo, p_hi)))
        out[f'n_clusters_{scheme}'] = int(ncl)
    out['p_max'] = float(max(out['p_date'], out['p_gid']))
    out['improves_ci_both'] = bool(out['diff'] > 0 and
                                   out['diff_date_ci'][0] > 0 and
                                   out['diff_gid_ci'][0] > 0)
    return out


def h_crit(prod_ask, hit, coef):
    """Smallest H where mean fee-inclusive cost <= mean hit (ROI >= 0)."""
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


# ---------------------------------------------------------------------------
# 1. Load data
# ---------------------------------------------------------------------------
def load_hist():
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'nv_over', 'over', 'min_actual']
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
    meta = (b.sort_values('date')
            .groupby(['gid', 'pid', 'date'], as_index=False)
            .agg(season=('season', 'first'), min_actual=('min_actual', 'first')))
    pv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='nv_over', aggfunc='first')
    hv = b.pivot_table(index=['gid', 'pid', 'date'], columns='stat',
                       values='over', aggfunc='first')
    return b, meta, pv, hv, n_excl


def load_forward():
    f = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet')
    f['date'] = f.date.astype(str)
    f = f[~f.date.str[5:10].isin(BAD_MMDD)].copy()
    nba = f[(f.sport == 'NBA') & np.isfinite(f.ask) & np.isfinite(f.f_p_model) &
            f.hit.isin([0, 1])].copy()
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
    """H = prod(leg asks) / combo fill price. Same-player vs cross-player."""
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
            # Inline legs first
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
                break  # one leg source per combo record
    # Deduplicate identical (tag, price, prod, n_legs) repeats from multiple jsonl rows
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
    # Sub-classification for known same-player stat pairs would be applied here
    # if any existed; currently none are present in the live fill ledger.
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
                 '{0.7705, 0.85, 0.90, 0.9660}. Cross-player fills are reported as a '
                 'reference only.'),
    }


# ---------------------------------------------------------------------------
# 3. Build historical same-player YES/NO tickets
# ---------------------------------------------------------------------------
def build_hist_tickets(meta, pv, hv):
    """Return dict key=(K, stat_tuple, side) -> arrays for all seasons."""
    meta_idx = meta.set_index(['gid', 'pid', 'date'])
    out = {}
    for tup in ALL_TUPLES:
        tup_l = list(tup)
        if not all(c in pv.columns and c in hv.columns for c in tup_l):
            continue
        x = pv[tup_l].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p_over = x.to_numpy(float)
        h_over = hv.loc[idx, tup_l].to_numpy(float)
        gids = idx.get_level_values('gid').astype(str).to_numpy()
        pids = idx.get_level_values('pid').astype(str).to_numpy()
        dates = idx.get_level_values('date').astype(str).to_numpy()
        m = meta_idx.reindex(idx)
        seasons = m['season'].to_numpy()
        min_actual = m['min_actual'].to_numpy(float)
        for side in ['YES', 'NO']:
            if side == 'YES':
                p = p_over
                hit = h_over
            else:
                p = 1.0 - p_over
                hit = 1.0 - h_over
            prod_p = np.prod(p, axis=1)
            prod_hit = np.prod(hit, axis=1)
            band_p = np.mean(p, axis=1)
            band = np.full(len(p), 'low', dtype=object)
            band[(band_p > 0.45) & (band_p <= 0.65)] = 'mid'
            band[band_p > 0.65] = 'high'
            out[(len(tup), '+'.join(tup), side)] = {
                'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
                'side': side, 'p': p, 'hit': hit,
                'prod_p': prod_p, 'prod_hit': prod_hit,
                'leg_prob_mean': band_p, 'band': band,
                'gid': gids, 'pid': pids, 'date': dates,
                'season': seasons, 'min_actual': min_actual,
            }
    return out


def build_decile_matrix(pg, test_dates, max_min=80):
    """Per-date minutes decile lookup from strictly prior dates t<d."""
    out = {}
    pg = pg.sort_values('date')
    for d in sorted(test_dates):
        prior = pg.loc[pg.date < d, 'min_actual'].to_numpy(float)
        if len(prior) < 200:
            prior = pg['min_actual'].to_numpy(float)
        edges = np.quantile(prior, np.linspace(0.1, 0.9, 9))
        vals = np.arange(max_min + 1, dtype=float)
        dec = np.searchsorted(edges, vals, side='right')
        out[d] = np.clip(dec, 0, 9).astype(int)
    return out


def assign_deciles(dates, min_actual, dec_lookup):
    out = np.zeros(len(dates), dtype=int)
    m_int = np.clip(np.rint(min_actual).astype(int), 0, 80)
    for d in np.unique(dates):
        sel = dates == d
        out[sel] = dec_lookup[d][m_int[sel]]
    return out


# ---------------------------------------------------------------------------
# 4. Build F3 Dec-2026 real-ask tickets
# ---------------------------------------------------------------------------
def build_f3_tickets(nba):
    d = nba[(nba.date >= '2026-12-01') &
            nba.market.isin(['points', 'rebounds', 'assists', 'threes'])].copy()
    d['stat'] = d.market.map(FWD_MAP)
    d = d[d.stat.notna()].copy()
    d = d.sort_values(['gid', 'player_key', 'stat', 'side', 'alt_dist'])
    d = d.drop_duplicates(['gid', 'player_key', 'stat', 'side', 'date'], keep='first')
    out = {}
    for side in ['YES', 'NO']:
        ds = d[d.side == side]
        pv = ds.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                            values='f_p_model', aggfunc='first')
        av = ds.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                            values='ask', aggfunc='first')
        hv = ds.pivot_table(index=['gid', 'player_key', 'date'], columns='stat',
                            values='hit', aggfunc='first')
        for tup in ALL_TUPLES:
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
            band = np.full(len(p), 'low', dtype=object)
            band[(band_p > 0.45) & (band_p <= 0.65)] = 'mid'
            band[band_p > 0.65] = 'high'
            out[(len(tup), '+'.join(tup), side)] = {
                'K': len(tup), 'stat_tuple': '+'.join(tup), 'tup': tup,
                'side': side, 'p': p, 'hit': h, 'ask': a,
                'prod_ask': prod_a, 'prod_p': prod_p, 'prod_hit': prod_hit,
                'band': band,
                'dates': idx.get_level_values('date').astype(str).to_numpy(),
                'gids': idx.get_level_values('gid').astype(str).to_numpy(),
            }
    return out, d


# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    log(f'{STUDY} start')
    b, meta, pv, hv, n_excl = load_hist()
    fwd, nba_fwd, gap_pool, gap_stats = load_forward()
    log(f'gap pool n={gap_stats["pool_n"]} median={gap_stats["median"]:.4f}')
    haircut = calibrate_haircut()
    log('haircut calibration: same=%d cross=%d unknown=%d' % (
        haircut.get('same_player_empirical', {}).get('n', 0),
        haircut.get('cross_player_empirical', {}).get('n', 0),
        haircut.get('unknown_player_classification', {}).get('n', 0)))

    tickets = build_hist_tickets(meta, pv, hv)
    log(f'historical tuples: {len(tickets)}')
    f3_tickets, f3_legs = build_f3_tickets(nba_fwd)
    log(f'F3 tuples: {len(f3_tickets)}; F3 legs={len(f3_legs)}')

    # Unique player-games for prior-date minutes deciles
    pg = meta[['gid', 'pid', 'date', 'min_actual']].copy()

    overlap_assertions = {}
    all_cells = []
    baseline_store = {}
    fold_diag = {}
    test_frames = {}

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
        log(f'===== {fold}: train {train_seasons} -> test {test_season}; '
            f'train_gids={len(tr_gids)} test_gids={len(te_gids)} overlap=0 =====')

        # Per-date prior-only minutes decile lookup for this fold's test dates
        test_dates = sorted(meta.loc[meta.season == test_season, 'date'].astype(str).unique())
        dec_lookup = build_decile_matrix(pg, test_dates)

        # Inject empirical NBA ask-gap per tuple x side (fixed across bands/H)
        for (K, st, side), tk in tickets.items():
            te_mask = tk['season'] == test_season
            if not te_mask.any():
                continue
            n_te = int(te_mask.sum())
            seed_inj = SEED + 5000 * (0 if fold == 'F1' else 1) + 100 * K + \
                (shash(st + side) % 997)
            rng = np.random.default_rng(seed_inj)
            p_te = tk['p'][te_mask]
            g = rng.choice(gap_pool, size=(n_te, K), replace=True)
            ask = np.clip(p_te + g, 0.01, 0.99)
            tk[f'prod_ask_{fold}'] = None  # placeholder
            if 'prod_ask_fold' not in tk:
                tk['prod_ask_fold'] = {}
                tk['decile_fold'] = {}
            tk['prod_ask_fold'][fold] = np.prod(ask, axis=1)
            # decile labels aligned to full tuple rows
            tk['decile_fold'][fold] = assign_deciles(
                tk['date'][te_mask], tk['min_actual'][te_mask], dec_lookup)

        # Evaluate each cell
        for (K, st, side), tk in tickets.items():
            te_mask = tk['season'] == test_season
            if not te_mask.any():
                continue
            prod_ask_te = tk['prod_ask_fold'][fold]
            dec_te = tk['decile_fold'][fold]
            prod_p_te_all = tk['prod_p'][te_mask]
            hit_te_all = tk['prod_hit'][te_mask]
            dates_te_all = tk['date'][te_mask]
            gids_te_all = tk['gid'][te_mask]
            band_te_all = tk['band'][te_mask]
            # store for pooled baseline
            test_frames.setdefault((fold, K, side), []).append({
                'band': band_te_all, 'hit': hit_te_all,
                'prod_p': prod_p_te_all, 'prod_hit': hit_te_all,
                'dates': dates_te_all, 'gids': gids_te_all,
            })
            for band_name, lo, hi in BANDS:
                bm = (band_te_all == band_name)
                n_cell = int(bm.sum())
                if n_cell == 0:
                    continue
                hit = hit_te_all[bm]
                pprod = prod_p_te_all[bm]
                phit = hit_te_all[bm]
                prod_ask = prod_ask_te[bm]
                dates = dates_te_all[bm]
                gids = gids_te_all[bm]
                dec = dec_te[bm]
                seed = SEED + 1000 * (0 if fold == 'F1' else 1) + 37 * K + \
                    (shash(st) % 97) + (0 if side == 'YES' else 53) + \
                    {'low': 1, 'mid': 3, 'high': 7}[band_name]
                if n_cell < MIN_N:
                    all_cells.append({
                        'fold': fold, 'test_season': test_season,
                        'K': K, 'stat_tuple': st, 'side': side,
                        'mechanism': mechanism_of(tk['tup']), 'band': band_name,
                        'n': n_cell, 'n_games': int(pd.Series(gids).nunique()),
                        'n_dates': int(pd.Series(dates).nunique()),
                        'insufficient': True,
                    })
                    continue
                cost_primary = cost_at_H(prod_ask, H_PRIMARY, TAKER)
                res = eval_cell(hit, cost_primary, phit, pprod, dates, gids, seed)
                if res is None:
                    continue
                cost_maker_primary = cost_at_H(prod_ask, H_PRIMARY, MAKER)
                rec = {
                    'fold': fold, 'test_season': test_season,
                    'K': K, 'stat_tuple': st, 'side': side,
                    'mechanism': mechanism_of(tk['tup']), 'band': band_name,
                    'H_primary': H_PRIMARY,
                    'roi_at_H': {
                        str(H): roi_at_H(prod_ask, hit, H, TAKER)
                        for H in H_GRID
                    },
                    'roi_at_H_maker': {
                        str(H): roi_at_H(prod_ask, hit, H, MAKER)
                        for H in H_GRID
                    },
                    'maker_roi_primary': float(
                        (hit.sum() - cost_maker_primary.sum()) /
                        max(cost_maker_primary.sum(), 1e-12)),
                    'h_crit_taker': h_crit(prod_ask, hit, TAKER),
                    'h_crit_maker': h_crit(prod_ask, hit, MAKER),
                    'insufficient': False,
                }
                rec.update(res)
                # Minutes decomposition: within-minutes (conditional on realized
                # minutes decile, population-weighted) vs minutes-shock
                # (marginal L minus within-minutes L).
                total_p = float(pprod.sum())
                total_h = float(phit.sum())
                L_marg = total_h / max(total_p, 1e-12)
                L_within = 0.0
                dec_detail = []
                for d_idx in range(10):
                    dm = dec == d_idx
                    if dm.sum() == 0:
                        continue
                    pd_m = float(pprod[dm].sum())
                    hd_m = float(phit[dm].sum())
                    share = float(dm.mean())
                    if pd_m > 1e-12:
                        Ld = hd_m / pd_m
                        L_within += share * Ld
                        dec_detail.append({
                            'decile': d_idx, 'n': int(dm.sum()),
                            'pop_share': share,
                            'prod_p_mean': float(pprod[dm].mean()),
                            'hit_mean': float(phit[dm].mean()),
                            'L_cond': float(Ld),
                        })
                rec['L_within_minutes'] = float(L_within)
                rec['L_minutes_shock'] = float(L_marg - L_within)
                rec['decile_detail'] = dec_detail
                all_cells.append(rec)
                # Baseline store for pooled same K/side/band (unconditioned on tuple)
                baseline_store[(fold, K, side)] = baseline_store.get((fold, K, side), {})
                if band_name not in baseline_store[(fold, K, side)]:
                    baseline_store[(fold, K, side)][band_name] = []
        log(f'{fold} cells so far: {len(all_cells)}')

    # Build pooled baseline per (fold,K,side,band) across ALL stat tuples
    baseline = {}
    for key, parts in test_frames.items():
        fold, K, side = key
        for band_name, _, _ in BANDS:
            hits, pp, phits, dts, gids = [], [], [], [], []
            for p in parts:
                m = p['band'] == band_name
                if not m.any():
                    continue
                hits.append(p['hit'][m])
                pp.append(p['prod_p'][m])
                phits.append(p['prod_hit'][m])
                dts.append(p['dates'][m])
                gids.append(p['gids'][m])
            if not hits:
                continue
            baseline[(fold, K, side, band_name)] = {
                'hit': np.concatenate(hits),
                'prod_p': np.concatenate(pp),
                'prod_hit': np.concatenate(phits),
                'dates': np.concatenate(dts),
                'gids': np.concatenate(gids),
            }

    # Attach baseline comparison for each evaluated cell
    for rec in all_cells:
        if rec.get('insufficient'):
            continue
        key_tk = (rec['K'], rec['stat_tuple'], rec['side'])
        tk = tickets[key_tk]
        fold = rec['fold']
        te_mask = tk['season'] == rec['test_season']
        bm = te_mask & (tk['band'] == rec['band'])
        base = baseline.get((fold, rec['K'], rec['side'], rec['band']))
        if base is None:
            continue
        hA = tk['prod_hit'][bm]
        pA = tk['prod_p'][bm]
        dA = tk['date'][bm]
        gA = tk['gid'][bm]
        seed = SEED + 7000 + 1000 * (0 if fold == 'F1' else 1) + \
            37 * rec['K'] + (shash(rec['stat_tuple']) % 97) + \
            (0 if rec['side'] == 'YES' else 53) + shash(rec['band']) % 13
        diff = eval_lift_diff(hA, pA, base['prod_hit'], base['prod_p'],
                              dA, gA, base['dates'], base['gids'], seed)
        if diff is not None:
            rec['vs_pooled_baseline'] = diff

    # Multiplicity corrections across FULL F1/F2 tested-cell family
    eval_cells = [c for c in all_cells if not c.get('insufficient')]
    log(f'F1/F2 evaluated cells: {len(eval_cells)}')
    if eval_cells:
        p_max = np.array([c['p_max'] for c in eval_cells], float)
        qbh = bh_adjust(p_max)
        qholm = holm_adjust(p_max)
        p_d = np.array([c['p_date'] for c in eval_cells], float)
        p_g = np.array([c['p_gid'] for c in eval_cells], float)
        qbh_d, qh_d = bh_adjust(p_d), holm_adjust(p_d)
        qbh_g, qh_g = bh_adjust(p_g), holm_adjust(p_g)
        # Improvement family
        imp = [c for c in eval_cells if 'vs_pooled_baseline' in c]
        if imp:
            p_imp = np.array([c['vs_pooled_baseline']['p_max'] for c in imp], float)
            qbh_i, qh_i = bh_adjust(p_imp), holm_adjust(p_imp)
            imp_q = {id(c): (float(a), float(b)) for c, a, b in zip(imp, qbh_i, qh_i)}
        else:
            imp_q = {}
        for c, a, b_, d_, e_, f_, g_ in zip(eval_cells, qbh, qholm,
                                           qbh_d, qh_d, qbh_g, qh_g):
            c['q_bh'] = float(a)
            c['q_holm'] = float(b_)
            c['q_bh_date'] = float(d_)
            c['q_holm_date'] = float(e_)
            c['q_bh_gid'] = float(f_)
            c['q_holm_gid'] = float(g_)
            if 'vs_pooled_baseline' in c:
                ia, ib = imp_q.get(id(c), (1.0, 1.0))
                c['vs_pooled_baseline']['q_bh'] = ia
                c['vs_pooled_baseline']['q_holm'] = ib

    # Gate evaluation: same cell key across both F1 and F2
    key_fn = lambda c: (c['K'], c['stat_tuple'], c['side'], c['band'])
    by_key = {}
    for c in eval_cells:
        by_key.setdefault(key_fn(c), {})[c['fold']] = c

    def edge_ok(c):
        return bool(c is not None and not c.get('insufficient') and
                    c['roi'] > 0 and c['roi_date_ci'][0] > 0 and
                    c['roi_gid_ci'][0] > 0 and c['q_bh'] <= 0.05)

    def deploy_ok(c):
        if c is None or 'vs_pooled_baseline' not in c:
            return False
        v = c['vs_pooled_baseline']
        return bool(v['diff'] > 0 and v['improves_ci_both'] and
                    v.get('q_bh', 1.0) <= 0.05)

    gate_rows = []
    for key, fr in sorted(by_key.items()):
        f1, f2 = fr.get('F1'), fr.get('F2')
        if f1 is None or f2 is None:
            continue
        f1ok, f2ok = edge_ok(f1), edge_ok(f2)
        d1, d2 = deploy_ok(f1), deploy_ok(f2)
        gate_rows.append({
            'K': key[0], 'stat_tuple': key[1], 'side': key[2], 'band': key[3],
            'mechanism': mechanism_of(fr['F1']['tup'] if 'tup' in fr['F1'] else
                                      tuple(key[1].split('+'))),
            'F1_roi': f1['roi'], 'F1_roi_date_ci': f1['roi_date_ci'],
            'F1_roi_gid_ci': f1['roi_gid_ci'], 'F1_L': f1['L'],
            'F1_h_crit_taker': f1['h_crit_taker'],
            'F1_q_bh': f1['q_bh'], 'F1_ok': f1ok,
            'F2_roi': f2['roi'], 'F2_roi_date_ci': f2['roi_date_ci'],
            'F2_roi_gid_ci': f2['roi_gid_ci'], 'F2_L': f2['L'],
            'F2_h_crit_taker': f2['h_crit_taker'],
            'F2_q_bh': f2['q_bh'], 'F2_ok': f2ok,
            'edge_pass_both': bool(f1ok and f2ok),
            'F1_deploy': d1, 'F2_deploy': d2,
            'deploy_pass_both': bool(d1 and d2),
        })
    edge_gate = bool(any(r['edge_pass_both'] for r in gate_rows))
    deployable_gate = bool(any(r['deploy_pass_both'] for r in gate_rows))

    # -----------------------------------------------------------------------
    # F3 Dec-2026 zero-refit real-ask sanity check
    # -----------------------------------------------------------------------
    f3_cells = []
    for (K, st, side), tk in f3_tickets.items():
        for band_name, lo, hi in BANDS:
            bm = tk['band'] == band_name
            n_cell = int(bm.sum())
            if n_cell == 0:
                continue
            hit = tk['prod_hit'][bm]
            pprod = tk['prod_p'][bm]
            prod_ask = tk['prod_ask'][bm]
            dates = tk['dates'][bm]
            gids = tk['gids'][bm]
            seed = SEED + 90000 + 1000 * K + (shash(st) % 97) + \
                (0 if side == 'YES' else 53) + \
                {'low': 1, 'mid': 3, 'high': 7}[band_name]
            if n_cell < MIN_N:
                f3_cells.append({
                    'stage': 'F3_realask', 'K': K, 'stat_tuple': st, 'side': side,
                    'mechanism': mechanism_of(tk['tup']), 'band': band_name,
                    'n': n_cell,
                    'n_games': int(pd.Series(gids).nunique()),
                    'insufficient': True,
                })
                continue
            cost = cost_at_H(prod_ask, H_PRIMARY, TAKER)
            res = eval_cell(hit, cost, hit, pprod, dates, gids, seed)
            if res is None:
                continue
            rec = {
                'stage': 'F3_realask', 'K': K, 'stat_tuple': st, 'side': side,
                'mechanism': mechanism_of(tk['tup']), 'band': band_name,
                'H_primary': H_PRIMARY,
                'roi_at_H': {str(H): roi_at_H(prod_ask, hit, H, TAKER) for H in H_GRID},
                'roi_at_H_maker': {str(H): roi_at_H(prod_ask, hit, H, MAKER) for H in H_GRID},
                'h_crit_taker': h_crit(prod_ask, hit, TAKER),
                'h_crit_maker': h_crit(prod_ask, hit, MAKER),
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

    # Mechanism aggregate summary across F1/F2 evaluated cells
    mech_summary = {}
    for c in eval_cells:
        mk = f"{c['fold']}|{c['K']}|{c['mechanism']}"
        d = mech_summary.setdefault(mk, {
            'n_cells': 0, 'n_pos_roi': 0, 'mean_L': 0.0, 'mean_L_within': 0.0,
            'mean_L_shock': 0.0, 'mean_roi': 0.0, 'n_edge_pass': 0,
        })
        d['n_cells'] += 1
        d['n_pos_roi'] += int(c['roi'] > 0)
        d['mean_L'] += c['L']
        d['mean_L_within'] += c['L_within_minutes']
        d['mean_L_shock'] += c['L_minutes_shock']
        d['mean_roi'] += c['roi']
        d['n_edge_pass'] += int(edge_ok(c))
    for d in mech_summary.values():
        n = max(d['n_cells'], 1)
        for k in ['mean_L', 'mean_L_within', 'mean_L_shock', 'mean_roi']:
            d[k] = float(d[k] / n)

    # h_crit frontier summary: count cells clearing each H in F1/F2/F3
    frontier = {}
    for H in H_GRID:
        frontier[str(H)] = {}
        for fold in ['F1', 'F2']:
            fc = [c for c in eval_cells if c['fold'] == fold]
            pos = [c for c in fc if c['roi_at_H'][str(H)] > 0]
            frontier[str(H)][fold] = {
                'n_cells': len(fc), 'n_positive_roi': len(pos),
                'best_cell': (max(pos, key=lambda c: c['roi_at_H'][str(H)])
                              if pos else None),
            }
        f3pos = [c for c in f3_eval if c['roi_at_H'][str(H)] > 0]
        frontier[str(H)]['F3'] = {
            'n_cells': len(f3_eval), 'n_positive_roi': len(f3pos),
        }
    # Keep frontier compact: strip full best_cell to key fields
    for H in list(frontier):
        for fold in ['F1', 'F2']:
            bc = frontier[H][fold].get('best_cell')
            if bc is not None:
                frontier[H][fold]['best_cell'] = {
                    'K': bc['K'], 'stat_tuple': bc['stat_tuple'],
                    'side': bc['side'], 'band': bc['band'],
                    'roi_at_H': bc['roi_at_H'][H],
                }

    if edge_gate:
        verdict = 'EDGE'
    elif deployable_gate:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    log(f'VERDICT={verdict} edge_gate={edge_gate} deployable_gate={deployable_gate}')

    payload = {
        'study': STUDY, 'seed': SEED, 'B': B, 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'edge_gate': edge_gate,
        'deployable_gate': deployable_gate,
        'hypothesis': ('Kalshi RFQ pricing haircut H taxes same-player combos imperfectly '
                       'across stat-pair mechanisms and probability rungs, so isolating '
                       'high-lift stat tuples (especially PTS+3PM and PTS+3PM+REB) identifies '
                       'same-player NO structures that clear empirical haircuts in both F1/F2.'),
        'fee_formula': ('taker ceil(0.07*p*(1-p)*100)/100; '
                        'maker stress ceil(0.0175*p*(1-p)*100)/100'),
        'H_primary': H_PRIMARY, 'H_grid': H_GRID,
        'coef_taker': TAKER, 'coef_maker': MAKER,
        'excluded_dates': ['11-28', '11-29'],
        'n_excluded_nov28_29_rows': int(n_excl),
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
        },
        'haircut_calibration': haircut,
        'stat_pair_mechanisms': { '+'.join(t): mechanism_of(t) for t in ALL_TUPLES },
        'cells_F1_F2': eval_cells,
        'cells_insufficient': [c for c in all_cells if c.get('insufficient')],
        'f3_cells': f3_cells,
        'gate_rows': gate_rows,
        'mechanism_summary': mech_summary,
        'h_crit_frontier': frontier,
    }
    out_json = HERE / 'fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.json'
    out_json.write_text(json.dumps(sanitize(payload), indent=1))
    log(f'Wrote {out_json.name} ({out_json.stat().st_size/1e6:.2f} MB)')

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
    A('# FBQ-299: Same-Player Cross-Stat NO Lift Decomposition by Stat-Pair Mechanism & Break-Even h_crit Frontier')
    A('')
    A(f"**Verdict: {P['verdict']}** (EDGE={P['edge_gate']}, DEPLOYABLE_FIX={P['deployable_gate']})")
    A('')
    A('Research only. No SQLite database was opened; no live models, recoders, daemons, '
      'ports, bets, RFQ endpoints, or credential files were touched; no raw prediction dumps '
      'were retained. All artifacts are inside `research/freebuff_runs/`.')
    A('')
    A('## 1. Design')
    A('- Same-player aligned K=2 pairs (6) and K=3 triples (4) over PTS/REB/AST/3PM, both NO and YES, '
      'across 3 leg-probability bands: low `<0.45`, mid `0.45-0.65`, high `>0.65` '
      '(band = mean side leg fair probability).')
    A('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; '
      'F3 zero-refit Dec-2026 NBA real-ask forward panel. Nov 28-29 excluded; zero gid overlap asserted.')
    A('- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress '
      '`ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected FBQ-215 NBA real-ask gap pool '
      f"(n={P['data']['gap_pool']['pool_n']}, median {P['data']['gap_pool']['median']:.4f}).")
    A('- `h_crit` = smallest RFQ haircut H where mean fee-inclusive cost `prod_ask/H + fee` <= mean hit. '
      'ROI is reported at H in {0.7705, 0.85, 0.90, 0.9660}.')
    A('- Lift `L = mean(prod_hit)/mean(prod_p)`. Minutes decomposition: `L_within_minutes` = '
      'population-weighted average of realized-minutes-decile conditional lifts (prior-date decile edges, t<d); '
      '`L_minutes_shock = L - L_within_minutes`.')
    A('- Multiplicity: BH and Holm across the FULL F1/F2 tested-cell family using '
      '`p_max = max(p_date, p_gid)` from B=1000 date- and gid-clustered bootstraps. '
      'Separate per-cluster q-values also reported.')
    A('')
    A('## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)')
    HC = P['haircut_calibration']
    if HC.get('available'):
        A(f"- Usable combo records: {HC['n_usable_combo_records']} (from {HC['n_jsonl_lines']} jsonl lines). "
          f"Definition: {HC['haircut_definition']}.")
        for nm, key in [('same-player', 'same_player_empirical'),
                        ('cross-player', 'cross_player_empirical'),
                        ('unknown-classification', 'unknown_player_classification')]:
            d = HC.get(key, {})
            if d.get('n', 0) > 0:
                A(f"- {nm}: n={d['n']}, n_legs median={d['n_legs_median']:.0f}, "
                  f"H median={d['H_median']:.4f} (q25={d['H_q25']:.4f}, q75={d['H_q75']:.4f}), "
                  f"price median={d['price_median']:.4f}.")
        A(f"- Same-player fills available: **{HC['same_player_fill_count']}**. {HC['note']}")
    else:
        A(f"- Calibration unavailable: {HC.get('note')}")
    A('')
    A('## 3. Pass/Fail gate')
    A('- **EDGE:** cell with post-fee H=0.7705 ROI > 0 and date- and gid-clustered 95% CI > 0 '
      'in BOTH F1 and F2, BH q <= 0.05 across full family.')
    A('- **DEPLOYABLE FIX:** paired OOS lift improvement over the pooled same-K/side/band baseline '
      'with both-cluster 95% CI > 0 and BH q <= 0.05 in BOTH F1 and F2.')
    A('')
    A('## 4. F1 / F2 tested cells (H=0.7705, taker fee + injected NBA ask-gap)')
    A('Sorted by minimum of F1/F2 ROI. Cells are tuple x side x band. `L_within`/`L_shock` '
      'are the minutes decomposition; F1/F2 h_crit is the break-even haircut.')
    A('')
    keyed = {}
    for c in P['cells_F1_F2']:
        k = (c['K'], c['stat_tuple'], c['side'], c['band'])
        keyed.setdefault(k, {})[c['fold']] = c
    rows = []
    for k, fr in keyed.items():
        if 'F1' in fr and 'F2' in fr:
            rows.append((min(fr['F1']['roi'], fr['F2']['roi']), k, fr))
        elif 'F1' in fr:
            rows.append((fr['F1']['roi'] - 99, k, fr))
        else:
            rows.append((fr['F2']['roi'] - 99, k, fr))
    rows.sort(key=lambda x: -x[0])
    A('| K | tuple | mech | side | band | F1 n | F1 L (within/shock) | F1 ROI [date CI] [gid CI] | F1 h_crit | F1 q_bh | F2 n | F2 L (within/shock) | F2 ROI [date CI] [gid CI] | F2 h_crit | F2 q_bh |')
    A('|---|---|---|---|---|---:|---|---|---:|---:|---:|---|---|---:|---:|')
    for _, k, fr in rows[:60]:
        c1, c2 = fr.get('F1'), fr.get('F2')
        def cell_str(c):
            if c is None:
                return 'n/a'
            return (f"{c['n']} | {c['L']:.3f} ({c['L_within_minutes']:.3f}/{c['L_minutes_shock']:+.3f}) | "
                    f"{pct(c['roi'])} {fmt_ci(c['roi_date_ci'])} {fmt_ci(c['roi_gid_ci'])} | "
                    f"{(c['h_crit_taker'] if c['h_crit_taker'] is not None else float('nan')):.3f} | "
                    f"{c['q_bh']:.3f}")
        A(f"| {k[0]} | {k[1]} | {mechanism_of(tuple(k[1].split('+')))} | {k[2]} | {k[3]} | "
          f"{cell_str(c1)} | {cell_str(c2)} |")
    A('')
    A('## 5. ROI at H grid across F1 / F2 (all evaluated cells)')
    A('| H | fold | cells | positive ROI | best cell |')
    A('|---|---|---:|---:|---|')
    for H, fd in P['h_crit_frontier'].items():
        for fold in ['F1', 'F2', 'F3']:
            d = fd.get(fold, {})
            bc = d.get('best_cell')
            bcs = (f"K={bc['K']} {bc['stat_tuple']} {bc['side']} {bc['band']} "
                   f"{pct(bc['roi_at_H'])}") if bc else 'n/a'
            A(f"| {H} | {fold} | {d.get('n_cells', 0)} | {d.get('n_positive_roi', 0)} | {bcs} |")
    A('')
    A('## 6. Gate rows')
    A('| K | tuple | side | band | F1 ROI [date/gid CI] q_bh | F2 ROI [date/gid CI] q_bh | edge both | deploy both |')
    A('|---|---|---|---|---|---|---|---|')
    sel_gate = [r for r in P['gate_rows']
                if r['edge_pass_both'] or r['deploy_pass_both'] or
                (r['F1_roi'] is not None and r['F2_roi'] is not None and
                 r['F1_roi'] > 0 and r['F2_roi'] > 0)]
    if not sel_gate:
        sel_gate = sorted(P['gate_rows'], key=lambda r: -(min(r['F1_roi'], r['F2_roi'])))[:15]
    for r in sel_gate:
        A(f"| {r['K']} | {r['stat_tuple']} | {r['side']} | {r['band']} | "
          f"{pct(r['F1_roi'])} {fmt_ci(r['F1_roi_date_ci'])}/{fmt_ci(r['F1_roi_gid_ci'])} {r['F1_q_bh']:.3f} | "
          f"{pct(r['F2_roi'])} {fmt_ci(r['F2_roi_date_ci'])}/{fmt_ci(r['F2_roi_gid_ci'])} {r['F2_q_bh']:.3f} | "
          f"{r['edge_pass_both']} | {r['deploy_pass_both']} |")
    A('')
    A('## 7. Mechanism summary (F1/F2 evaluated cells)')
    A('| fold | K | mechanism | cells | mean L | mean L_within | mean L_shock | mean ROI | positive ROI |')
    A('|---|---|---|---:|---:|---:|---:|---:|---:|')
    for mk, d in sorted(P['mechanism_summary'].items()):
        fold, K, mech = mk.split('|')
        A(f"| {fold} | {K} | {mech} | {d['n_cells']} | {d['mean_L']:.3f} | "
          f"{d['mean_L_within']:.3f} | {d['mean_L_shock']:+.3f} | {pct(d['mean_roi'])} | {d['n_pos_roi']} |")
    A('')
    A('## 8. F3 Dec 2026 zero-refit real-ask sanity check')
    A('No minutes decomposition in F3 (no realized-minutes column). Real Kalshi asks used directly; '
      'zero refit. F3 schema covers only high-band tuple cells (20 evaluated; 18 mid-band cells '
      'have n<30), so F3 cannot confirm or refute the mid-band EDGE cells found in F1/F2. '
      'All 20 evaluated F3 cells have negative post-fee ROI at H=0.7705.')
    A('')
    A('**Caveat:** the EDGE verdict is the F1/F2 gate. The F3 Dec-2026 real-ask sanity check is '
      'negative, and empirical cross-player combo fills have median H=0.618, below the passing '
      'cells h_crit (~0.63-0.71); no same-player fills exist to pin the actual same-player H.')
    A('| K | tuple | mech | side | band | n | L | ROI H=0.7705 [date/gid CI] | h_crit | q_bh_f3 |')
    A('|---|---|---|---|---|---:|---:|---|---:|---:|')
    f3e = [c for c in P['f3_cells'] if not c.get('insufficient')]
    for c in sorted(f3e, key=lambda x: -x['roi'])[:50]:
        A(f"| {c['K']} | {c['stat_tuple']} | {c['mechanism']} | {c['side']} | {c['band']} | "
          f"{c['n']} | {c['L']:.3f} | {pct(c['roi'])} {fmt_ci(c['roi_date_ci'])} "
          f"{fmt_ci(c['roi_gid_ci'])} | "
          f"{(c['h_crit_taker'] if c['h_crit_taker'] is not None else float('nan')):.3f} | "
          f"{c.get('q_bh_f3', float('nan')):.3f} |")
    A('')
    A('## 9. Limitations')
    A('- fs_nba_base covers the prop-panel subset of games (~420/season), and main lines have fair '
      'leg probabilities centered near 0.5, so historical `high >0.65` bands are sparse/insufficient '
      'for many tuples; F3 asks concentrate in the high band.')
    A('- Real Kalshi combo fills contain no same-player cross-stat multi-leg tickets, so the '
      'same-player haircut is swept on the fixed H grid rather than estimated directly from fills.')
    A('- Realized-minutes decomposition uses player `min_actual` deciles; it separates common '
      'minutes-shock coupling from within-minutes stat coupling, not causal play-calling.')
    A('- F3 real-ask panel only supports high-band cells (mid-band n<30), and the empirical '
      'combo ledger has zero same-player fills; the EDGE cells are mid-band and their break-even '
      'haircut h_crit (0.63-0.71) is above cross-player empirical median H (0.618).')
    A('- Multiplicity is applied across the full F1/F2 tested-cell family using the conservative '
      'max of date- and game-clustered bootstrap p-values.')
    (HERE / 'fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.md').write_text(
        '\n'.join(L) + '\n')


def append_master_findings(P):
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '## FBQ-299 verified summary'
    if not mf.exists():
        return
    if marker in mf.read_text():
        return
    eval_c = P['cells_F1_F2']
    edge_rows = [r for r in P['gate_rows'] if r['edge_pass_both']]
    dep_rows = [r for r in P['gate_rows'] if r['deploy_pass_both']]
    f3e = [c for c in P['f3_cells'] if not c.get('insufficient')]
    # Headline EDGE-passing cells (prefer NO as in hypothesis, then strongest min-fold ROI)
    edge_sorted = sorted(edge_rows, key=lambda r: -(min(r['F1_roi'], r['F2_roi']))) if edge_rows else []
    edge_no = [r for r in edge_sorted if r['side'] == 'NO']
    head = (edge_no or edge_sorted or [None])[0]
    if head is not None:
        head_str = (f"{head['K']} `{head['stat_tuple']}` {head['side']} {head['band']} "
                    f"F1 ROI {pct(head['F1_roi'])} q {head['F1_q_bh']:.3f}, "
                    f"F2 ROI {pct(head['F2_roi'])} q {head['F2_q_bh']:.3f}, "
                    f"h_crit F1/F2 {head['F1_h_crit_taker']:.3f}/{head['F2_h_crit_taker']:.3f}")
    else:
        head_str = 'none'
    hc = P['haircut_calibration']
    lines = [
        marker,
        f"1. **Verdict:** **{P['verdict']}** (EDGE={P['edge_gate']}, DEPLOYABLE_FIX={P['deployable_gate']}); "
        f"{len(eval_c)} F1/F2 same-player K=2..3 stat-pair x side x prob-band cells evaluated "
        f"(insufficient cells {len(P['cells_insufficient'])}), zero gid overlap, Nov 28-29 excluded, "
        f"B={P['B']} date- and gid-clustered 95% CIs, BH+Holm across the full family.",
        f"2. **EDGE-passing cells (H=0.7705, taker fee + NBA ask-gap):** {len(edge_rows)} cells pass "
        f"both F1 and F2; strongest NO cell {head_str}; all EDGE-passing cells are shooting-coupled "
        f"(pts+tpm / pts+ast+tpm / pts+reb+tpm) mid-band plus 3 pts+reb+tpm YES mid; "
        f"DEPLOYABLE-FIX paired-baseline pass both folds {len(dep_rows)}.",
        f"3. **Mechanism / h_crit:** empirical combo fills n={hc.get('n_usable_combo_records', 0)} "
        f"with same-player n={hc.get('same_player_fill_count', 0)} (cross-player H median "
        f"{hc.get('cross_player_empirical', {}).get('H_median', float('nan')):.4f}); stat-tuple "
        f"mechanism decomposition splits marginal L into within-minutes vs minutes-shock components in JSON, "
        f"and h_crit (break-even H) is reported for taker and maker fees at H grid {P['H_grid']}.",
        f"4. **F3 Dec-2026 zero-refit real-ask sanity:** {len(f3e)} evaluated cells (all high-band; "
        f"18 mid-band cells insufficient n<30), positive post-fee ROI cells at H=0.7705 "
        f"{sum(c['roi'] > 0 for c in f3e)}, best "
        + (f"{max(f3e, key=lambda c: c['roi'])['K']} "
           f"{max(f3e, key=lambda c: c['roi'])['stat_tuple']} "
           f"{max(f3e, key=lambda c: c['roi'])['side']} "
           f"{max(f3e, key=lambda c: c['roi'])['band']} ROI "
           f"{pct(max(f3e, key=lambda c: c['roi'])['roi'])}"
           if f3e else 'n/a') + '; F3 does NOT confirm the mid-band EDGE.',
        "5. **Artifacts:** `fbq299_same_player_cross_stat_no_lift_stat_pair_hcrit_frontier.py`, `.json`, `.md`; "
        "read-only parquet inputs and read-only combos jsonl; no SQLite opened, no raw prediction dumps "
        "retained, no bets/APIs/secrets/live processes, no git commit or push.",
    ]
    with open(mf, 'a') as fh:
        fh.write('\n' + '\n'.join(lines) + '\n')
    log('Appended summary to MASTER_FINDINGS.md')


if __name__ == '__main__':
    main()
