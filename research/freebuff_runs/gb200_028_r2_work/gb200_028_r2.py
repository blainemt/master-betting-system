#!/usr/bin/env python3
"""GB200-028-R2 NFL D_correlation refill pass 2.

New variants + red-team of GB200-028 pass 1:
 A. FS historical ALT lines (alt_dist>0) pair correlation vs real-vig fair product,
    main-vs-alt difference-in-difference, nested monotone checks.
 B. FS historical main-line 3-leg triples.
 C. Kalshi 85-95 red-team splits on same-player same-stat same-side, nested baseline,
    3-leg triples, nested Brier, and new correlation-partner per-leg rules.
 D. real_legs_preholdout.jsonl (Dec 6-27 NFL tickets; not used in pass 1) pair + leg rules.
 E. real_distinct band 80-95 new colleague splits (holdout scored once for qualified only).
 F. Combo receipts: new pricing regressions + frozen pass-1 rules scored once on the new
    2026-12-29 holdout receipts (reported separately).

NFL only. Derived extracts, read-only. No bets/orders/DB writes. No synthetic-ask ROI claims.
"""
import json, math, re, time
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm, t as tdist

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_r2_work'
OUT = WORK / 'out'
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = '2026-12-28'
T0 = time.time()

def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

# ---------------------------------------------------------------- utilities
def cluster_ratio(n_g, s_g):
    n_g = np.asarray(n_g, float); s_g = np.asarray(s_g, float)
    n = n_g.sum()
    if n <= 0 or len(n_g) < 2:
        return (np.nan, np.nan, np.nan, np.nan)
    mean = s_g.sum() / n
    resid = s_g - mean * n_g
    G = len(n_g)
    var = (G / (G - 1.0)) * np.sum(resid ** 2) / (n * n)
    se = math.sqrt(max(var, 1e-30))
    z = mean / se if se > 0 else np.nan
    p = 2 * (1 - norm.cdf(abs(z))) if np.isfinite(z) else np.nan
    return mean, se, z, p

def bh(pvals, q=0.10):
    p = np.asarray(pvals, float)
    out = np.zeros(len(p), dtype=bool)
    finite_idx = np.where(np.isfinite(p))[0]
    m = len(finite_idx)
    if m == 0:
        return out
    order = finite_idx[np.argsort(p[finite_idx])]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    if k > 0:
        out[order[:k]] = True
    return out

def phi_from_sums(n, n11, s1, s2):
    n10 = s1 - n11; n01 = s2 - n11; n00 = n - n11 - n10 - n01
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    if den <= 0:
        return np.nan
    return (n11 * n00 - n01 * n10) / math.sqrt(den)

def date_folds_center(dates, nfold=3):
    s = pd.Series(list(dates))
    vc = s.value_counts().sort_index()
    total = vc.sum()
    cum = vc.cumsum() - vc / 2.0
    return {d: min(nfold - 1, int((c / max(total, 1)) * nfold)) for d, c in cum.items()}

def ols_t(X, y):
    X = np.column_stack([np.ones(len(y)), X]); y = np.asarray(y, float)
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta; n, k = X.shape
    s2 = (resid @ resid) / max(n - k, 1)
    cov = s2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-30))
    tstat = beta / se
    p = 2 * (1 - tdist.cdf(np.abs(tstat), max(n - k, 1)))
    return beta, se, p

# ---------------------------------------------------------------- accumulators
PAIR_KEYS = ['n', 'both', 'h1', 'h2', 'aprod', 'fprod',
             'harder_p', 'both_minus_harder_p', 'harder_hit', 'both_minus_harder_hit']

class PairStore:
    def __init__(self):
        self.rules = {}
    def add_vec(self, rule, cluster, n, both, h1, h2, aprod, fprod,
                harder_p=None, harder_hit=None):
        slots = self.rules.setdefault(rule, {})
        a = np.array([
            n, both.sum(), h1.sum(), h2.sum(), aprod.sum(), fprod.sum(),
            0.0 if harder_p is None else float(np.sum(harder_p)),
            0.0 if harder_p is None else float(np.sum(both - harder_p)),
            0.0 if harder_hit is None else float(np.sum(harder_hit)),
            0.0 if harder_hit is None else float(np.sum(both - harder_hit)),
        ], float)
        old = slots.get(cluster)
        slots[cluster] = a if old is None else old + a

class TripStore:
    def __init__(self):
        self.rules = {}
    def add_vec(self, rule, cluster, n, all3, h1, h2, h3, aprod, fprod):
        slots = self.rules.setdefault(rule, {})
        a = np.array([n, all3.sum(), h1.sum(), h2.sum(), h3.sum(), aprod.sum(), fprod.sum()], float)
        old = slots.get(cluster)
        slots[cluster] = a if old is None else old + a

def finalize_pairs(store, universe, family, meta, cluster_fold_map, min_n=30, min_games=8,
                   min_fold_n=5, price_key='aprod', hypothesis='edge_vs_price_product',
                   min_log_n=10, note=''):
    rows = []
    for rule, cd in sorted(store.rules.items()):
        clusters = list(cd.keys())
        arr = np.stack([cd[c] for c in clusters])
        n = float(arr[:, 0].sum())
        if n < min_log_n:
            continue
        both = arr[:, 1].sum(); h1 = arr[:, 2].sum(); h2 = arr[:, 3].sum()
        ap = arr[:, 4].sum(); fp = arr[:, 5].sum()
        pk = 'harder' if 'nested_vs_harder' in rule else price_key
        if pk == 'aprod':
            p_sum = ap; dcol = arr[:, 1] - arr[:, 4]
        elif pk == 'fprod':
            p_sum = fp; dcol = arr[:, 1] - arr[:, 5]
        elif pk == 'harder':
            p_sum = arr[:, 6].sum(); dcol = arr[:, 7]
        else:
            raise ValueError(price_key)
        joint = both / n; price = p_sum / n; edge = joint - price
        phi = phi_from_sums(n, both, h1, h2)
        _, _, _, p = cluster_ratio(arr[:, 0], dcol)
        games = len(set(meta.get(c, (c, ''))[0] for c in clusters))
        dates = len(set(meta.get(c, (c, ''))[1] for c in clusters))
        fold_d = {}; fold_n = {}
        for c, r in zip(clusters, arr):
            f = cluster_fold_map.get(c, -1)
            fold_n[f] = fold_n.get(f, 0.0) + r[0]
            fold_d[f] = fold_d.get(f, 0.0) + (r[1] - (r[4] if pk == 'aprod' else (r[5] if pk == 'fprod' else r[6])))
        fe = {f: fold_d[f] / fold_n[f] for f in sorted(fold_n) if fold_n[f] > 0}
        valid = [f for f in fe if fold_n[f] >= min_fold_n and f >= 0]
        sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
        fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
        extra_note = note
        if pk == 'harder':
            extra_note = f"harder_leg_hit={arr[:,8].sum()/n:.4f}; nested_identity_gap={arr[:,9].sum()/n:.5f}"
        rows.append(dict(
            sport='NFL', universe=universe, family=family, rule=rule, hypothesis=hypothesis,
            n=int(n), n_games=int(games), n_dates=int(dates), joint=float(joint), hit=float(joint),
            price=float(price), edge=float(edge), phi=float(phi), p=p,
            fold_edges=json.dumps({int(k): round(v, 4) for k, v in fe.items()}),
            fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
            fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
            min_n=min_n, min_games=min_games, min_fold_n=min_fold_n,
            tested=bool(n >= min_n and games >= min_games), note=extra_note))
    return rows

def finalize_triples(store, universe, family, meta, cluster_fold_map, min_n=30, min_games=8,
                     min_fold_n=5, price_key='aprod', hypothesis='triple_joint_vs_price_product'):
    rows = []
    for rule, cd in sorted(store.rules.items()):
        clusters = list(cd.keys())
        arr = np.stack([cd[c] for c in clusters])
        n = float(arr[:, 0].sum())
        if n < 10:
            continue
        all3 = arr[:, 1].sum(); h1 = arr[:, 2].sum(); h2 = arr[:, 3].sum(); h3 = arr[:, 4].sum()
        ap = arr[:, 5].sum(); fp = arr[:, 6].sum()
        p_sum = ap if price_key == 'aprod' else fp
        dcol = arr[:, 1] - (arr[:, 5] if price_key == 'aprod' else arr[:, 6])
        joint = all3 / n; price = p_sum / n; edge = joint - price
        _, _, _, p = cluster_ratio(arr[:, 0], dcol)
        games = len(set(meta.get(c, (c, ''))[0] for c in clusters))
        dates = len(set(meta.get(c, (c, ''))[1] for c in clusters))
        fold_d = {}; fold_n = {}
        for c, r in zip(clusters, arr):
            f = cluster_fold_map.get(c, -1)
            fold_n[f] = fold_n.get(f, 0.0) + r[0]
            fold_d[f] = fold_d.get(f, 0.0) + (r[1] - (r[5] if price_key == 'aprod' else r[6]))
        fe = {f: fold_d[f] / fold_n[f] for f in sorted(fold_n) if fold_n[f] > 0}
        valid = [f for f in fe if fold_n[f] >= min_fold_n and f >= 0]
        sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
        fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
        rows.append(dict(
            sport='NFL', universe=universe, family=family, rule=rule, hypothesis=hypothesis,
            n=int(n), n_games=int(games), n_dates=int(dates), joint=float(joint), hit=float(joint),
            price=float(price), edge=float(edge), phi=np.nan, p=p,
            fold_edges=json.dumps({int(k): round(v, 4) for k, v in fe.items()}),
            fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
            fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
            min_n=min_n, min_games=min_games, min_fold_n=min_fold_n,
            tested=bool(n >= min_n and games >= min_games), note=''))
    return rows

def leg_row(mask, df, rule, universe, family, price_col='price', cluster_col='game_key',
            fold_col='fold', min_n=20, min_games=5, min_fold_n=3, note=''):
    x = df.loc[mask].copy()
    n = len(x)
    base = dict(sport='NFL', universe=universe, family=family, rule=rule,
                hypothesis='leg_hit_minus_price', min_n=min_n, min_games=min_games,
                min_fold_n=min_fold_n, note=note)
    if n == 0:
        base.update(dict(n=0, n_games=0, n_dates=0, hit=np.nan, price=np.nan, edge=np.nan,
                         p=np.nan, fold_pass='0/0', fold_valid=0, fold_pass_n=0,
                         fold_edges='{}', direction='', tested=False))
        return base
    hits = float(x['hit'].sum()); hit = hits / n
    price = float(x[price_col].mean()); edge = hit - price
    d = x['hit'].astype(float) - x[price_col].astype(float)
    g = d.groupby(x[cluster_col])
    _, _, _, p = cluster_ratio(g.size().values, g.sum().values)
    games = x[cluster_col].nunique()
    dates = x['date_key'].nunique() if 'date_key' in x.columns else np.nan
    fe = {}; fn = {}
    for f, gf in x.groupby(fold_col):
        nf = len(gf); fn[f] = nf
        fe[f] = float(gf['hit'].mean() - gf[price_col].mean())
    valid = [f for f in fe if fn[f] >= min_fold_n and f >= 0]
    sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
    fp_n = sum(1 for f in valid if (fe[f] > 0) == (sign > 0) and fe[f] != 0)
    base.update(dict(n=int(n), n_games=int(games), n_dates=int(dates) if dates == dates else 0,
                     hits=hits, hit=hit, price=price, edge=edge, p=p,
                     fold_edges=json.dumps({int(k) if str(k).lstrip('-').isdigit() else str(k): round(v, 4) for k, v in fe.items()}),
                     fold_pass=f'{fp_n}/{len(valid)}' if valid else '0/0', fold_valid=len(valid),
                     fold_pass_n=fp_n, direction='KEEP' if edge > 0 else 'AVOID',
                     tested=bool(n >= min_n and games >= min_games)))
    return base

ledger = []
log('start')

# ================================================================ A+B) FS historical (main + alt + triples)
log('loading fs_parlay_legs NFL')
h = pq.read_table(ROOT / 'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet',
                  columns=['season', 'date', 'gid', 'player_key', 'market', 'side', 'line',
                           'alt_dist', 'ask', 'fair', 'hit'],
                  filters=[('sport', '=', 'NFL')]).to_pandas()
h['hit'] = h['hit'].astype(float)
h['player_key'] = h['player_key'].fillna('').astype(str)
log('hist rows', len(h), 'main', int((h.alt_dist == 0).sum()), 'alt', int((h.alt_dist > 0).sum()))

pstore = PairStore()
tstore = TripStore()
# season fold map for hist
seasons = sorted(h['season'].unique())
season_fold = {s: i for i, s in enumerate(seasons)}
# meta: cluster=gid -> (game=gid, date=date)
gid_meta = h.groupby('gid')['date'].first().to_dict()
gid_season = h.groupby('gid')['season'].first().to_dict()
hist_meta = {g: (g, gid_meta.get(g, '')) for g in gid_meta}
hist_fold = {g: season_fold.get(gid_season.get(g, ''), -1) for g in gid_meta}

def hist_pair_rules(a, b, prefix):
    """Given aligned colony arrays for pair indices, return dict rule->mask."""
    same_p = (a['player_key'] != '') & (a['player_key'] == b['player_key'])
    same_m = a['market'] == b['market']
    same_s = a['side'] == b['side']
    same_l = a['line'] == b['line']
    ident = same_p & same_m & same_l & same_s
    r = {}
    pp = same_p & same_m
    r[f'{prefix}:same_player_same_stat_same_side'] = pp & same_s & ~ident
    r[f'{prefix}:same_player_same_stat_opp_side'] = pp & ~same_s
    r[f'{prefix}:same_player_diff_stat_same_side'] = same_p & ~same_m & same_s
    r[f'{prefix}:same_player_diff_stat_opp_side'] = same_p & ~same_m & ~same_s
    r[f'{prefix}:same_game_diff_player_same_side'] = ~same_p & same_s & ~ident
    r[f'{prefix}:same_game_diff_player_opp_side'] = ~same_p & ~same_s
    r[f'{prefix}:same_player_all'] = same_p & ~ident
    return r

log('hist pair loop')
for gid, g in h.groupby('gid', sort=False):
    rec = g.reset_index(drop=True)
    for subset_name, sub in [('main', rec[rec.alt_dist == 0].reset_index(drop=True)),
                             ('alt', rec[rec.alt_dist > 0].reset_index(drop=True))]:
        m = len(sub)
        if m < 2:
            continue
        ii, jj = np.triu_indices(m, 1)
        if len(ii) == 0:
            continue
        A = {c: sub[c].values for c in ['player_key', 'market', 'side', 'line', 'alt_dist']}
        h1 = sub['hit'].values[ii]; h2 = sub['hit'].values[jj]
        f1 = sub['fair'].values[ii]; f2 = sub['fair'].values[jj]
        a1 = sub['ask'].values[ii]; a2 = sub['ask'].values[jj]
        both = h1 * h2; fprod = f1 * f2; aprod = a1 * a2
        a = {c: A[c][ii] for c in A}; b = {c: A[c][jj] for c in A}
        rules = hist_pair_rules(a, b, subset_name)
        if subset_name == 'alt':
            # market-pair subcats for same-game diff-player same-side
            mkt_pair = np.where(a['market'] <= b['market'], a['market'] + '+' + b['market'], b['market'] + '+' + a['market'])
            base_sg = rules['alt:same_game_diff_player_same_side']
            for mp in ['player_reception_yds+player_reception_yds',
                       'player_reception_yds+player_rush_yds',
                       'player_reception_yds+player_receptions',
                       'player_rush_yds+player_rush_yds',
                       'player_receptions+player_receptions']:
                rules[f'alt:sg_diff_player_same_side|{mp}'] = base_sg & (mkt_pair == mp)
            # same-player same-stat same-side by market
            base_pp = rules['alt:same_player_same_stat_same_side']
            for mk in ['player_reception_yds', 'player_receptions', 'player_rush_yds']:
                rules[f'alt:spss|{mk}'] = base_pp & (a['market'] == mk)
            # adjacent rung within same player/market/side
            # rank lines within (player, market, side) inside this game
            key = sub['player_key'].astype(str) + '|' + sub['market'].astype(str) + '|' + sub['side'].astype(str)
            sub['_key'] = key.values
            sub['_rank'] = sub.groupby('_key')['line'].rank(method='dense').values
            rk = sub['_rank'].values
            adj = np.abs(rk[ii] - rk[jj]) == 1
            rules['alt:spss_adjacent_rung'] = base_pp & adj
            # nested harder leg: side yes -> higher line harder; side no -> lower line harder
            harder_idx = np.where(
                (a['side'] == 'YES') & (a['line'] >= b['line']),
                ii, np.where(
                    (b['side'] == 'YES') & (b['line'] > a['line']),
                    jj,
                    np.where((a['side'] == 'NO') & (a['line'] <= b['line']), ii, jj)))
            harder_fair = sub['fair'].values[harder_idx]
            harder_hit = sub['hit'].values[harder_idx]
            bs = base_pp
            if bs.any():
                pstore.add_vec('alt:spss_nested_vs_harder_fair', gid, int(bs.sum()),
                               both[bs], h1[bs], h2[bs], aprod[bs], fprod[bs],
                               harder_p=harder_fair[bs], harder_hit=harder_hit[bs])
        for rule, mask in rules.items():
            nn = int(mask.sum())
            if nn == 0:
                continue
            pstore.add_vec(rule, gid, nn, both[mask], h1[mask], h2[mask], aprod[mask], fprod[mask])
    # triples on main lines
    sub = rec[rec.alt_dist == 0].reset_index(drop=True)
    if len(sub) >= 3:
        for mkt_nm in ['player_reception_yds', 'player_rush_yds']:
            gm = sub[sub.market == mkt_nm].reset_index(drop=True)
            if len(gm) < 3:
                continue
            for side_val in ['YES', 'NO']:
                gs = gm[gm.side == side_val].reset_index(drop=True)
                # distinct players
                mm = len(gs)
                if mm < 3:
                    continue
                comb = np.array(list(combinations(range(mm), 3)))
                pl = gs['player_key'].values
                ok = (pl[comb[:, 0]] != pl[comb[:, 1]]) & (pl[comb[:, 0]] != pl[comb[:, 2]]) & (pl[comb[:, 1]] != pl[comb[:, 2]])
                comb = comb[ok]
                if len(comb) == 0:
                    continue
                hv = gs['hit'].values; fv = gs['fair'].values; av = gs['ask'].values
                h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                all3 = h1 * h2 * h3
                fprod = fv[comb[:, 0]] * fv[comb[:, 1]] * fv[comb[:, 2]]
                aprod = av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]]
                tstore.add_vec(f'tri:main:same_game_diff_player_same_side:{mkt_nm}:{side_val}',
                               gid, len(comb), all3, h1, h2, h3, aprod, fprod)
        # mixed-side triples rec_yds
        gm = sub[sub.market == 'player_reception_yds'].reset_index(drop=True)
        if len(gm) >= 3:
            mm = len(gm)
            comb = np.array(list(combinations(range(mm), 3)))
            pl = gm['player_key'].values; sd = gm['side'].values
            ok = (pl[comb[:, 0]] != pl[comb[:, 1]]) & (pl[comb[:, 0]] != pl[comb[:, 2]]) & (pl[comb[:, 1]] != pl[comb[:, 2]])
            mixed = ~((sd[comb[:, 0]] == sd[comb[:, 1]]) & (sd[comb[:, 0]] == sd[comb[:, 2]]))
            comb = comb[ok & mixed]
            if len(comb):
                hv = gm['hit'].values; fv = gm['fair'].values; av = gm['ask'].values
                h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                tstore.add_vec('tri:main:same_game_diff_player_rec_yds_mixed_side', gid, len(comb),
                               h1 * h2 * h3, h1, h2, h3,
                               av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]],
                               fv[comb[:, 0]] * fv[comb[:, 1]] * fv[comb[:, 2]])
        # same-player 3-market same-side triples
        for (plk, sdv), gp in sub.groupby(['player_key', 'side']):
            if len(gp) < 3:
                continue
            comb = np.array(list(combinations(range(len(gp)), 3)))
            mkts = gp['market'].values
            ok = (mkts[comb[:, 0]] != mkts[comb[:, 1]]) & (mkts[comb[:, 0]] != mkts[comb[:, 2]]) & (mkts[comb[:, 1]] != mkts[comb[:, 2]])
            comb = comb[ok]
            if len(comb) == 0:
                continue
            hv = gp['hit'].values; fv = gp['fair'].values; av = gp['ask'].values
            h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
            tstore.add_vec('tri:main:same_player_3market_same_side', gid, len(comb),
                           h1 * h2 * h3, h1, h2, h3,
                           av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]],
                           fv[comb[:, 0]] * fv[comb[:, 1]] * fv[comb[:, 2]])

log('hist pair/triple finalize')
h_pair_rows = finalize_pairs(pstore, 'hist_altmain', 'pair', hist_meta, hist_fold,
                             min_n=30, min_games=8, min_fold_n=10,
                             price_key='fprod', hypothesis='lift_vs_fair_product')
# main rows also kept for DiD and reported if new? main rules already in pass1; mark note and exclude from BH family

h_pair_rows = [r for r in h_pair_rows if not r['rule'].startswith('main:')]
ledger.extend(h_pair_rows)
h_tri_rows = finalize_triples(tstore, 'hist_main_triples', 'triple', hist_meta, hist_fold,
                              min_n=30, min_games=8, min_fold_n=10, price_key='fprod',
                              hypothesis='triple_joint_vs_fair_product')
ledger.extend(h_tri_rows)

# DiD alt vs main for key pair rules (same-player same-stat same-side; same-game diff-player same-side)
def two_sample_cluster_diff(store_a, store_b, rule, meta):
    cd_a = store_a.rules.get(rule); cd_m = store_b.rules.get('main' + rule[len('alt'):])
    if not cd_a or not cd_m:
        return None
    clusters = sorted(set(cd_a) | set(cd_m))
    Na = Ma = Nm = Mm = 0.0
    Ia = {}; Im = {}
    Da = 0.0; Dm = 0.0
    for c in clusters:
        ra = cd_a.get(c); rm = cd_m.get(c)
        na = ra[0] if ra is not None else 0.0; da = (ra[1] - ra[5]) if ra is not None else 0.0
        nm = rm[0] if rm is not None else 0.0; dm = (rm[1] - rm[5]) if rm is not None else 0.0
        Na += na; Da += da; Nm += nm; Dm += dm
    if Na < 30 or Nm < 30:
        return None
    ma = Da / Na; mm = Dm / Nm
    diff = ma - mm
    var = 0.0
    for c in clusters:
        ra = cd_a.get(c); rm = cd_m.get(c)
        na = ra[0] if ra is not None else 0.0; da = (ra[1] - ra[5]) if ra is not None else 0.0
        nm = rm[0] if rm is not None else 0.0; dm = (rm[1] - rm[5]) if rm is not None else 0.0
        infl = ((da - ma * na) / Na) - ((dm - mm * nm) / Nm)
        var += infl ** 2
    G = len(meta)
    var *= G / max(G - 1, 1)
    se = math.sqrt(max(var, 1e-30))
    z = diff / se
    p = 2 * (1 - norm.cdf(abs(z)))
    return dict(diff=diff, p=p, n_alt=int(Na), n_main=int(Nm), se=se)

for rule in ['alt:same_player_diff_stat_same_side', 'alt:same_game_diff_player_same_side']:
    did = two_sample_cluster_diff(pstore, pstore, rule, hist_meta)
    log('DID', rule, did)
    if did:
        ledger.append(dict(sport='NFL', universe='hist_altmain', family='did_pair', rule=f'DID_alt_minus_main:{rule.replace("alt:", "")}',
                           hypothesis='alt_minus_main_joint_minus_fair', n=did['n_alt'], n_games=len(hist_meta),
                           n_dates=len(gid_meta), joint=np.nan, hit=np.nan, price=np.nan, edge=did['diff'],
                           phi=np.nan, p=did['p'], fold_edges='{}', fold_pass='n/a', fold_valid=0, fold_pass_n=0,
                           direction='ALT_HIGHER' if did['diff'] > 0 else 'ALT_LOWER', min_n=30, min_games=8,
                           min_fold_n=10, tested=True, note=f"n_main={did['n_main']}"))
log('hist done')

# ================================================================ C) Kalshi 85-95 red-team / new
log('loading kalshi 85-95 NFL')
k = pd.read_csv(ROOT / 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
k = k[k.sport == 'NFL'].copy().reset_index(drop=True)
k['hit'] = k['outcome_hit'].astype(float)
k['_line'] = pd.to_numeric(k['kalshi_ticker'].str.split('-').str[-1], errors='coerce')
k['_series'] = k['kalshi_ticker'].astype(str).str.split('-').str[0]
k['date_key'] = k['date']; k['game_key'] = k['game']
k_fold_map = date_folds_center(k['date'].values, 3)  # date -> fold
k_meta_game = {g: (g, gd) for g, gd in k.groupby('game')['date'].first().items()}
k_game_fold = {g: k_fold_map.get(gd, -1) for g, gd in k.groupby('game')['date'].first().items()}
log('kalshi rows', len(k), 'games', k['game'].nunique(), 'dates', k['date'].nunique())

kp = PairStore(); kt = TripStore()
for game, g in k.groupby('game', sort=False):
    rec = g.reset_index(drop=True)
    m = len(rec)
    if m >= 2:
        ii, jj = np.triu_indices(m, 1)
        same_tick = rec['kalshi_ticker'].values[ii] == rec['kalshi_ticker'].values[jj]
        same_p = (rec['player'].notna().values[ii] & (rec['player'].values[ii] == rec['player'].values[jj]))
        same_stat = rec['stat_family'].values[ii] == rec['stat_family'].values[jj]
        same_series = rec['_series'].values[ii] == rec['_series'].values[jj]
        same_side = rec['side'].values[ii] == rec['side'].values[jj]
        ask1 = rec['ask'].values[ii].astype(float); ask2 = rec['ask'].values[jj].astype(float)
        p1 = rec['bid'].values[ii].astype(float)  # not used as price
        h1 = rec['hit'].values[ii]; h2 = rec['hit'].values[jj]
        both = h1 * h2; aprod = ask1 * ask2
        base_spss_nested = same_p & same_series & same_side & ~same_tick
        base_spss_cross = same_p & same_stat & ~same_series & same_side & ~same_tick
        base_spss_pass1 = same_p & same_stat & same_side & ~same_tick
        ask_lo = (ask1 <= 0.90) & (ask2 <= 0.90)
        ask_hi = (ask1 > 0.90) & (ask2 > 0.90)
        rules = {
            'k85:spss_85_90': base_spss_nested & ask_lo,
            'k85:spss_90_95': base_spss_nested & ask_hi,
            'k85:spss_side_no': base_spss_nested & (rec['side'].values[ii] == 'no'),
            'k85:spss_side_yes': base_spss_nested & (rec['side'].values[ii] == 'yes'),
            'k85:spss_stat_Receiving': base_spss_nested & (rec['stat_family'].values[ii] == 'Receiving'),
            'k85:spss_stat_Rushing': base_spss_nested & (rec['stat_family'].values[ii] == 'Rushing'),
            'k85:spss_stat_Passing': base_spss_nested & (rec['stat_family'].values[ii] == 'Passing'),
            'k85:spss_adjacent_rung': base_spss_nested & (np.abs(rec['_line'].values[ii] - rec['_line'].values[jj]) <= 25),
            'k85:spss_cross_series_same_stat': base_spss_cross,
            'k85:spss_pass1_statfamily_anchor': base_spss_pass1,
        }
        base_spss = base_spss_nested
        # nested harder leg price (same-player same-stat same-side; side no -> lower line harder; yes -> higher line harder)
        l1 = rec['_line'].values[ii]; l2 = rec['_line'].values[jj]
        side_v = rec['side'].values[ii]
        harder_is_i = np.where(side_v == 'yes', l1 >= l2, l1 <= l2)
        harder_ask = np.where(harder_is_i, ask1, ask2)
        harder_hit = np.where(harder_is_i, h1, h2)
        for rule, mask in rules.items():
            nn = int(mask.sum())
            if nn:
                kp.add_vec(rule, game, nn, both[mask], h1[mask], h2[mask], aprod[mask],
                           np.zeros(int(mask.sum())))
        if base_spss.any():
            kp.add_vec('k85:spss_nested_vs_harder_ask', game, int(base_spss.sum()),
                       both[base_spss], h1[base_spss], h2[base_spss], aprod[base_spss],
                       np.zeros(int(base_spss.sum())), harder_p=harder_ask[base_spss],
                       harder_hit=harder_hit[base_spss])
        # nested Brier gain on base_spss: harder ask vs product ask
        if base_spss.sum() >= 10:
            bs = base_spss
            brier_harder = ((harder_ask[bs] - both[bs]) ** 2).sum()
            brier_prod = ((aprod[bs] - both[bs]) ** 2).sum()
            gain_sum = brier_prod - brier_harder  # >0 means harder-leg prediction better
            kp.add_vec('k85:spss_brier_gain_harder_vs_product', game, int(bs.sum()),
                       np.array([gain_sum]), np.zeros(1), np.zeros(1), np.zeros(1), np.zeros(1))
    # triples
    if m >= 3:
        # same-player same-series (strict nested) same-side triples
        for (pl, ser, sd), gp in rec.groupby(['player', '_series', 'side']):
            if len(gp) >= 3:
                comb = np.array(list(combinations(range(len(gp)), 3)))
                hv = gp['hit'].values; av = gp['ask'].values
                h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                kt.add_vec('k85:tri_same_player_same_series_same_side', game, len(comb),
                           h1 * h2 * h3, h1, h2, h3,
                           av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]], np.zeros(len(comb)))
        # same-player same-stat-family mixed-series same-side triples (non-nested)
        for (pl, st, sd), gp in rec.groupby(['player', 'stat_family', 'side']):
            if len(gp) >= 3:
                comb = np.array(list(combinations(range(len(gp)), 3)))
                ser = gp['_series'].values
                mixed = ~((ser[comb[:, 0]] == ser[comb[:, 1]]) & (ser[comb[:, 0]] == ser[comb[:, 2]]))
                comb = comb[mixed]
                if len(comb):
                    hv = gp['hit'].values; av = gp['ask'].values
                    h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                    kt.add_vec('k85:tri_same_player_same_statfamily_mixed_series', game, len(comb),
                               h1 * h2 * h3, h1, h2, h3,
                               av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]], np.zeros(len(comb)))
        # same-player diff-stat same-side triples
        for (pl, sd), gp in rec.groupby(['player', 'side']):
            gp = gp[gp['player'].notna()]
            if len(gp) >= 3:
                comb = np.array(list(combinations(range(len(gp)), 3)))
                st = gp['stat_family'].values
                # require at least 2 distinct stats and distinct tickers
                tk = gp['kalshi_ticker'].values
                ok = (tk[comb[:, 0]] != tk[comb[:, 1]]) & (tk[comb[:, 0]] != tk[comb[:, 2]]) & (tk[comb[:, 1]] != tk[comb[:, 2]])
                comb = comb[ok]
                if len(comb):
                    hv = gp['hit'].values; av = gp['ask'].values
                    h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                    kt.add_vec('k85:tri_same_player_same_side', game, len(comb),
                               h1 * h2 * h3, h1, h2, h3,
                               av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]], np.zeros(len(comb)))
        # same-team diff-player same-side triples (player props)
        for (tm, sd), gp in rec.groupby(['team', 'side']):
            gp = gp[gp['player'].notna()]
            if len(gp) >= 3:
                comb = np.array(list(combinations(range(len(gp)), 3)))
                pl = gp['player'].values
                ok = (pl[comb[:, 0]] != pl[comb[:, 1]]) & (pl[comb[:, 0]] != pl[comb[:, 2]]) & (pl[comb[:, 1]] != pl[comb[:, 2]])
                comb = comb[ok]
                if len(comb):
                    hv = gp['hit'].values; av = gp['ask'].values
                    h1 = hv[comb[:, 0]]; h2 = hv[comb[:, 1]]; h3 = hv[comb[:, 2]]
                    kt.add_vec('k85:tri_same_team_diff_player_same_side', game, len(comb),
                               h1 * h2 * h3, h1, h2, h3,
                               av[comb[:, 0]] * av[comb[:, 1]] * av[comb[:, 2]], np.zeros(len(comb)))
        # same-game diff-player same-side triples (all legs incl game lines; distinct players or empty-player legs distinct tickers)
        for sd, gp in rec.groupby('side'):
            if len(gp) >= 3:
                comb = np.array(list(combinations(range(len(gp)), 3)))
                # chunk to save memory
                hv = gp['hit'].values; av = gp['ask'].values
                pl = gp['player'].values; tk = gp['kalshi_ticker'].values
                step = 50000
                for s0 in range(0, len(comb), step):
                    cc = comb[s0:s0 + step]
                    ok = (tk[cc[:, 0]] != tk[cc[:, 1]]) & (tk[cc[:, 0]] != tk[cc[:, 2]]) & (tk[cc[:, 1]] != tk[cc[:, 2]])
                    # distinct players when both nonnull
                    p01 = ~(pd.notna(pl[cc[:, 0]]) & pd.notna(pl[cc[:, 1]]) & (pl[cc[:, 0]] == pl[cc[:, 1]]))
                    p02 = ~(pd.notna(pl[cc[:, 0]]) & pd.notna(pl[cc[:, 2]]) & (pl[cc[:, 0]] == pl[cc[:, 2]]))
                    p12 = ~(pd.notna(pl[cc[:, 1]]) & pd.notna(pl[cc[:, 2]]) & (pl[cc[:, 1]] == pl[cc[:, 2]]))
                    cc = cc[ok & p01 & p02 & p12]
                    if len(cc) == 0:
                        continue
                    h1 = hv[cc[:, 0]]; h2 = hv[cc[:, 1]]; h3 = hv[cc[:, 2]]
                    kt.add_vec('k85:tri_same_game_diff_player_same_side', game, len(cc),
                               h1 * h2 * h3, h1, h2, h3,
                               av[cc[:, 0]] * av[cc[:, 1]] * av[cc[:, 2]], np.zeros(len(cc)))
        # same-game mixed-side triples - approximate via all combos is 2M; do on player-prop legs only to keep light
        pp_rec = rec[rec['player'].notna()].reset_index(drop=True)
        if 3 <= len(pp_rec):
            # limit: only triples within same team to bound combos, mixed side
            for tm, gp in pp_rec.groupby('team'):
                if len(gp) >= 3:
                    comb = np.array(list(combinations(range(len(gp)), 3)))
                    if len(comb) > 60000:
                        # deterministic subsample stride
                        comb = comb[::max(1, len(comb) // 60000)]
                    sd = gp['side'].values; pl = gp['player'].values; tk = gp['kalshi_ticker'].values
                    mixed = ~((sd[comb[:, 0]] == sd[comb[:, 1]]) & (sd[comb[:, 0]] == sd[comb[:, 2]]))
                    ok = mixed & (tk[comb[:, 0]] != tk[comb[:, 1]]) & (tk[comb[:, 0]] != tk[comb[:, 2]]) & (tk[comb[:, 1]] != tk[comb[:, 2]])
                    cc = comb[ok]
                    if len(cc):
                        hv = gp['hit'].values; av = gp['ask'].values
                        h1 = hv[cc[:, 0]]; h2 = hv[cc[:, 1]]; h3 = hv[cc[:, 2]]
                        kt.add_vec('k85:tri_same_team_mixed_side', game, len(cc),
                                   h1 * h2 * h3, h1, h2, h3,
                                   av[cc[:, 0]] * av[cc[:, 1]] * av[cc[:, 2]], np.zeros(len(cc)))

log('kalshi pair/triple finalize')
k_pair_rows = finalize_pairs(kp, 'kalshi85', 'pair', k_meta_game, k_game_fold,
                             min_n=30, min_games=8, min_fold_n=10, price_key='aprod',
                             hypothesis='edge_vs_price_product')
for r in k_pair_rows:
    if 'brier_gain' in r['rule']:
        r['hypothesis'] = 'brier_gain_harder_leg_vs_product'
    if 'nested_vs_harder' in r['rule']:
        r['hypothesis'] = 'nested_joint_vs_harder_leg_ask'
    if 'pass1_statfamily_anchor' in r['rule']:
        r['tested'] = False
        r['note'] = 'pass-1 rule replication anchor (not a new variant)'
# fix brier row (stored in slot 'both' = gain_sum)
for r in k_pair_rows:
    if 'brier_gain' in r['rule']:
        nb = r['n']; r['edge'] = r['joint']; r['joint'] = np.nan; r['hit'] = np.nan; r['price'] = np.nan
        r['direction'] = 'HARDER_BETTER' if r['edge'] > 0 else 'PRODUCT_BETTER'
        # recompute p: cluster_ratio(n, gain_sum) already used dcol arr[:,1]-arr[:,4] = gain - 0 since aprod 0
ledger.extend(k_pair_rows)
k_tri_rows = finalize_triples(kt, 'kalshi85', 'triple', k_meta_game, k_game_fold,
                              min_n=30, min_games=8, min_fold_n=10, price_key='aprod',
                              hypothesis='triple_joint_vs_price_product')
ledger.extend(k_tri_rows)

# --- Kalshi new correlation-partner per-leg rules
log('kalshi per-leg variants')
k2 = k.copy()
# partner features
k2['has_sp_same_stat_side_partner'] = False
k2['easier_leg'] = False
k2['harder_leg'] = False
k2['has_same_player_diff_stat_partner'] = False
k2['has_same_game_diff_player_partner'] = False
k2['has_same_team_diff_player_partner'] = False
k2['has_same_game_partner_same_side'] = False
k2['has_same_game_partner_opp_side'] = False
for game, g in k2.groupby('game', sort=False):
    idx = g.index.values
    gg = k2.loc[idx]
    m = len(g)
    if m < 2:
        continue
    # same-player same-series same-side groups (strict nested ladders)
    for (pl, st, sd), gsub in gg.groupby(['player', '_series', 'side']):
        if pd.isna(pl):
            continue
        ids = gsub.index.values
        if len(ids) >= 2:
            k2.loc[ids, 'has_sp_same_stat_side_partner'] = True
            lines = k2.loc[ids, '_line'].values
            if sd == 'no':
                # under: higher line = easiest, lower line = hardest
                easier = ids[lines == np.nanmax(lines)]
                harder = ids[lines == np.nanmin(lines)]
            else:
                # over: lower line = easiest, higher line = hardest
                easier = ids[lines == np.nanmin(lines)]
                harder = ids[lines == np.nanmax(lines)]
            k2.loc[easier, 'easier_leg'] = True
            k2.loc[harder, 'harder_leg'] = True
    # same player diff stat
    for pl, gsub in gg.groupby('player'):
        if pd.isna(pl) or len(gsub) < 2:
            continue
        for i in gsub.index.values:
            others = gsub[gsub.index != i]
            if (others['stat_family'] != k2.at[i, 'stat_family']).any():
                k2.at[i, 'has_same_player_diff_stat_partner'] = True
    # same game diff player / team / side
    for i in idx:
        me = k2.loc[i]
        others = gg.drop(index=i)
        # diff player (or game-level legs): non-empty distinct players
        if pd.notna(me['player']):
            op = others[(others['player'].notna()) & (others['player'] != me['player'])]
            same_g_dp = len(op) > 0
            k2.at[i, 'has_same_game_diff_player_partner'] = bool(same_g_dp)
            if pd.notna(me['team']):
                tm = others[(others['player'].notna()) & (others['player'] != me['player']) & (others['team'] == me['team'])]
                k2.at[i, 'has_same_team_diff_player_partner'] = len(tm) > 0
        else:
            k2.at[i, 'has_same_game_diff_player_partner'] = len(others) > 0
        same_side_o = others[others['side'] == me['side']]
        opp_side_o = others[others['side'] != me['side']]
        k2.at[i, 'has_same_game_partner_same_side'] = len(same_side_o) > 0
        k2.at[i, 'has_same_game_partner_opp_side'] = len(opp_side_o) > 0
k2['no_same_game_partner'] = ~(k2['has_same_game_diff_player_partner'] | k2['has_same_game_partner_same_side'] | k2['has_same_game_partner_opp_side'] | k2['has_same_player_diff_stat_partner'] | k2['has_sp_same_stat_side_partner'])
# actually no_same_game_partner = no other leg in game at all
cnt_game = k2.groupby('game')['kalshi_ticker'].transform('count')
k2['no_same_game_partner'] = cnt_game == 1
k2['fold'] = k2['date'].map(k_fold_map).fillna(-1).astype(int)
k2['game_key'] = k2['game']; k2['date_key'] = k2['date']; k2['price'] = k2['ask']
for rule, mask in [
    ('k85leg:spss_easier_leg', k2['easier_leg']),
    ('k85leg:spss_harder_leg', k2['harder_leg']),
    ('k85leg:same_player_diff_stat_partner', k2['has_same_player_diff_stat_partner']),
    ('k85leg:same_game_diff_player_partner', k2['has_same_game_diff_player_partner']),
    ('k85leg:same_team_diff_player_partner', k2['has_same_team_diff_player_partner']),
    ('k85leg:same_game_partner_same_side', k2['has_same_game_partner_same_side']),
    ('k85leg:same_game_partner_opp_side', k2['has_same_game_partner_opp_side']),
    ('k85leg:no_same_game_partner', k2['no_same_game_partner']),
]:
    ledger.append(leg_row(mask, k2, rule, 'kalshi85', 'per_leg', price_col='price',
                          cluster_col='game_key', fold_col='fold', min_n=30, min_games=8, min_fold_n=10))
log('kalshi done')

# ================================================================ D) real_legs_preholdout NFL tickets
log('loading real_legs_preholdout NFL')
rows = []
with open(ROOT / 'research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl') as f:
    for line in f:
        d = json.loads(line)
        if str(d.get('sport', '')).lower() == 'nfl':
            rows.append(d)
P = pd.DataFrame(rows)
P['ask_n'] = pd.to_numeric(P['ask'], errors='coerce')
P['hit'] = (P['result'].astype(str) == 'hit').astype(float)
tok = P['ticker'].astype(str).str.split('-')
P['_ev'] = tok.str[1]
P['_series'] = tok.str[0]
P['_tok2'] = tok.str[2]
prop_ser = P['_series'].str.contains('REC|RSH|PASS|TD|RECEPT', regex=True)
P['_player'] = np.where(prop_ser & P['_tok2'].notna(), P['_tok2'], '')
P['_player'] = P['_player'].fillna('')
P['_team'] = P['_tok2'].fillna('').str[:3]
P['date_key'] = P['slate_date'].astype(str)
P['game_key'] = P['_ev']
P['slate_fold'] = P['date_key'].map(date_folds_center(P['date_key'].values, 3)).fillna(-1).astype(int)
pre = P[(P['date_key'] < HOLDOUT_START)].copy()
log('preholdout NFL legs', len(pre), 'tickets', pre['tag'].nunique(), 'dates', pre['date_key'].min(), pre['date_key'].max())
pre_meta = {e: (e, gd) for e, gd in pre.groupby('game_key')['date_key'].first().items()}
pre_fold = {e: date_folds_center(pre['date_key'].values, 3).get(gd, -1) for e, gd in pre.groupby('game_key')['date_key'].first().items()}

pre_store = PairStore()
for tag, g in pre.groupby('tag', sort=False):
    rec = g.reset_index(drop=True)
    m = len(rec)
    if m < 2:
        continue
    ii, jj = np.triu_indices(m, 1)
    tk = rec['ticker'].values
    same_tick = tk[ii] == tk[jj]
    same_p = (rec['_player'].values[ii] != '') & (rec['_player'].values[ii] == rec['_player'].values[jj])
    same_g = rec['_ev'].values[ii] == rec['_ev'].values[jj]
    same_t = (rec['_team'].values[ii] != '') & (rec['_team'].values[ii] == rec['_team'].values[jj])
    same_s = rec['side'].values[ii] == rec['side'].values[jj]
    ask1 = rec['ask_n'].values[ii]; ask2 = rec['ask_n'].values[jj]
    ok_ask = np.isfinite(ask1) & np.isfinite(ask2)
    h1 = rec['hit'].values[ii]; h2 = rec['hit'].values[jj]
    both = h1 * h2; aprod = ask1 * ask2
    rules = {
        'pre:same_player_same_side': same_p & same_s & ~same_tick,
        'pre:same_player_opp_side': same_p & ~same_s & ~same_tick,
        'pre:same_game_diff_player_same_side': same_g & ~same_p & same_s & ~same_tick,
        'pre:same_game_diff_player_opp_side': same_g & ~same_p & ~same_s & ~same_tick,
        'pre:same_game_diff_player_all': same_g & ~same_p & ~same_tick,
        'pre:cross_game_same_side': ~same_g & same_s & ~same_tick,
        'pre:cross_game_all': ~same_g & ~same_tick,
        'pre:same_team_diff_player_same_side': same_g & same_t & ~same_p & same_s & ~same_tick,
        'pre:all_within_ticket_same_game_same_side': same_g & same_s & ~same_tick,
    }
    # cluster: event (game) for same-game pairs; ticket for cross-game pairs
    ev_arr = rec['_ev'].values[ii]
    for rule, mask in rules.items():
        mask = mask & ok_ask
        nn = int(mask.sum())
        if nn == 0:
            continue
        if rule.startswith('pre:cross_game'):
            key = 'T:' + str(tag)
        else:
            key = str(ev_arr[mask][0])
        pre_store.add_vec(rule, key, nn, both[mask], h1[mask], h2[mask], aprod[mask], np.zeros(nn))
# cluster meta: event keys + ticket keys
tag_meta = dict(pre_meta)
for t, g in pre.groupby('tag'):
    tag_meta['T:' + str(t)] = (str(g['_ev'].iloc[0]), str(g['date_key'].iloc[0]))
tag_fold = dict(pre_fold)
for t, g in pre.groupby('tag'):
    tag_fold['T:' + str(t)] = date_folds_center(pre['date_key'].values, 3).get(str(g['date_key'].iloc[0]), -1)
pre_pair_rows = finalize_pairs(pre_store, 'real_preholdout', 'pair', tag_meta, tag_fold,
                               min_n=30, min_games=8, min_fold_n=5, price_key='aprod',
                               hypothesis='edge_vs_price_product')
ledger.extend(pre_pair_rows)

# preholdout leg rules (80-95 band)
# partner features per ticket (computed on pre, then restrict to band)
for col in ['has_same_game_partner', 'has_same_game_diff_player', 'has_same_player_partner',
            'has_same_team_partner', 'has_same_game_partner_same_side', 'has_same_game_partner_opp_side']:
    pre[col] = False
for tag, g in pre.groupby('tag', sort=False):
    for i in g.index.values:
        me = pre.loc[i]
        others = g[g.index != i]
        if len(others) == 0:
            continue
        same_g = others[others['_ev'] == me['_ev']]
        if len(same_g) > 0:
            pre.at[i, 'has_same_game_partner'] = True
            dp = same_g[(same_g['_player'] != '') & (same_g['_player'] != me['_player'])]
            pre.at[i, 'has_same_game_diff_player'] = len(dp) > 0
            if me['_player'] != '':
                sp = same_g[same_g['_player'] == me['_player']]
                pre.at[i, 'has_same_player_partner'] = len(sp) > 0
            tm = same_g[(same_g['_team'] != '') & (same_g['_team'] == me['_team']) & (same_g['_player'] != me['_player'])]
            pre.at[i, 'has_same_team_partner'] = len(tm) > 0
            pre.at[i, 'has_same_game_partner_same_side'] = len(same_g[same_g['side'] == me['side']]) > 0
            pre.at[i, 'has_same_game_partner_opp_side'] = len(same_g[same_g['side'] != me['side']]) > 0
pre_band = pre[(pre['ask_n'] >= 0.80) & (pre['ask_n'] <= 0.95)].copy()
pre_band['price'] = pre_band['ask_n']
pre_band['fold'] = pre_band['date_key'].map(date_folds_center(pre_band['date_key'].values, 3)).fillna(-1).astype(int)
pre_band['game_key'] = pre_band['_ev']
for rule, mask in [
    ('preleg:band_same_game_partner', pre_band['has_same_game_partner']),
    ('preleg:band_no_same_game_partner', ~pre_band['has_same_game_partner']),
    ('preleg:band_same_player_partner', pre_band['has_same_player_partner']),
    ('preleg:band_same_team_partner', pre_band['has_same_team_partner']),
    ('preleg:band_same_game_partner_same_side', pre_band['has_same_game_partner_same_side']),
    ('preleg:band_same_game_partner_opp_side', pre_band['has_same_game_partner_opp_side']),
    ('preleg:band_same_game_diff_player', pre_band['has_same_game_diff_player']),
    ('preleg:band_same_game_partner_price85', pre_band['has_same_game_partner'] & (pre_band['ask_n'] >= 0.85)),
]:
    ledger.append(leg_row(mask, pre_band, rule, 'real_preholdout', 'per_leg', price_col='price',
                          cluster_col='game_key', fold_col='fold', min_n=20, min_games=5, min_fold_n=3))
log('preholdout done')

# ================================================================ E) real_distinct band 80-95 new colleague rules
log('loading real_distinct NFL')
r = pq.read_table(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet',
                  filters=[('sport', '=', 'nfl')]).to_pandas()
r['hit'] = r['hit'].astype(float)
r['price'] = r['price'].astype(float)
r['placed_date'] = r['placed_date'].astype(str)
# derive team from ticker tokens (subject_team column is 100% null in this extract)
_parts = r['market_ticker'].astype(str).str.split('-')
r['_ev'] = _parts.str[1].fillna('')
r['_tok2'] = _parts.str[2].fillna('')
def _parse_team(tok2, ev):
    tok2 = str(tok2); ev = str(ev)
    body = ev[7:] if len(ev) > 7 else ev
    pts = [body[:3], body[3:], body[:2], body[2:]]
    for c in sorted(set([p for p in pts if p]), key=len, reverse=True):
        if tok2.startswith(c):
            return c
    m = re.match(r'^[A-Z]{2,3}', tok2)
    return m.group(0) if m else ''
r['_team'] = [_parse_team(t2, ev) for t2, ev in zip(r['_tok2'], r['_ev'])]
r_band = r[(r['price'] >= 0.80) & (r['price'] <= 0.95)].copy()
r_fold_map = date_folds_center(r_band[r_band['placed_date'] < HOLDOUT_START]['placed_date'].values, 3)
r_band['fold'] = r_band['placed_date'].map(r_fold_map).fillna(-1).astype(int)
r_band['date_key'] = r_band['placed_date']
# colleague features from full NFL ticket legs (keep original index)
for col in ['n_colleagues', 'has_colleague', 'has_teammate', 'has_opponent', 'has_same_player_col',
            'has_diff_player_same_side', 'has_same_stat_col', 'has_diff_player_colleague']:
    r_band[col] = 0
band_idx = set(r_band.index)
for ticket, g in r.groupby('ticket', sort=False):
    idxs = [i for i in g.index if i in band_idx]
    for i in idxs:
        me = r.loc[i]
        others = g[g.index != i]
        same_g = others[(others['game_key'].astype(str) == str(me['game_key'])) & (others['market_ticker'] != me['market_ticker'])]
        r_band.at[i, 'n_colleagues'] = len(same_g)
        r_band.at[i, 'has_colleague'] = int(len(same_g) > 0)
        if len(same_g):
            mytm = str(me['_team']) if str(me['_team']) else ''
            tm = same_g[(same_g['_team'].astype(str) == mytm)] if mytm else same_g.iloc[0:0]
            r_band.at[i, 'has_teammate'] = int(len(tm) > 0)
            op = same_g[(same_g['_team'].astype(str) != '') & (same_g['_team'].astype(str) != mytm)] if mytm else same_g[same_g['_team'].astype(str) != '']
            r_band.at[i, 'has_opponent'] = int(len(op) > 0)
            sp = same_g[(same_g['player'].notna()) & (str(me['player']) != '') & (same_g['player'] == me['player'])]
            r_band.at[i, 'has_same_player_col'] = int(len(sp) > 0)
            dp = same_g[(same_g['player'].notna()) & (str(me['player']) != '') & (same_g['player'] != me['player'])]
            r_band.at[i, 'has_diff_player_colleague'] = int(len(dp) > 0)
            dss = dp[dp['side'] == me['side']]
            r_band.at[i, 'has_diff_player_same_side'] = int(len(dss) > 0)
            ss = same_g[same_g['mtype'] == me['mtype']]
            r_band.at[i, 'has_same_stat_col'] = int(len(ss) > 0)
r_disc = r_band[r_band['placed_date'] < HOLDOUT_START].copy()
r_hold = r_band[r_band['placed_date'] >= HOLDOUT_START].copy()
log('real band disc', len(r_disc), 'hold', len(r_hold), 'games disc', r_disc['game_key'].nunique())
real_masks = {
    'r2:band_colleague_teammate': r_disc['has_teammate'] == 1,
    'r2:band_colleague_opponent': r_disc['has_opponent'] == 1,
    'r2:band_colleague_pregame_only': (r_disc['has_colleague'] == 1) & (~r_disc['live'].astype(bool)),
    'r2:band_colleague_not_prot': (r_disc['has_colleague'] == 1) & (~r_disc['prot'].astype(bool)),
    'r2:band_colleague_diff_player_same_side_price90': (r_disc['has_diff_player_same_side'] == 1) & (r_disc['price'] >= 0.90),
    'r2:band_colleague_ge3': r_disc['n_colleagues'] >= 3,
    'r2:band_colleague_props_only': (r_disc['has_colleague'] == 1) & (r_disc['mtype2'].astype(str).str.startswith('prop')),
    'r2:band_no_colleague_pregame_not_prot': (r_disc['has_colleague'] == 0) & (~r_disc['live'].astype(bool)) & (~r_disc['prot'].astype(bool)),
    'r2:band_colleague_side_no': (r_disc['has_colleague'] == 1) & (r_disc['side'].astype(str).str.lower() == 'no'),
    'r2:band_colleague_side_yes': (r_disc['has_colleague'] == 1) & (r_disc['side'].astype(str).str.lower() == 'yes'),
    'r2:band_colleague_same_stat': r_disc['has_same_stat_col'] == 1,
    'r2:band_colleague_same_player_same_side': (r_disc['has_same_player_col'] == 1),
}
real_hold_masks = {}
for rule, mask in real_masks.items():
    ledger.append(leg_row(mask, r_disc, rule, 'real_distinct', 'per_leg', price_col='price',
                          cluster_col='game_key', fold_col='fold', min_n=20, min_games=5, min_fold_n=3))
    # holdout mask computed only if needed later
log('real distinct done')

# ================================================================ F) Combo receipts
log('parsing real_kalshi_combos receipts')
MONTHS = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7, 'AUG': 8, 'SEP': 9,
          'OCT': 10, 'NOV': 11, 'DEC': 12}
def pdate_from_ticker(t):
    m = re.search(r'-(\d{2})([A-Z]{3})(\d{2})[A-Z0-9]+-', str(t))
    if not m:
        return None
    try:
        return f'20{m.group(1)}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}'
    except Exception:
        return None
def leg_sport(l):
    s = str(l.get('sport') or '').lower()
    if s:
        return s
    t = str(l.get('ticker') or l.get('market_ticker') or l.get('event_ticker') or '').upper()
    return 'nfl' if 'NFL' in t else 'other'
def leg_ask_any(l):
    for k in ('side_ask', 'yes_ask', 'ask', 'live_ask', 'price'):
        v = l.get(k)
        if v is not None:
            try:
                v = float(v)
                if 0 < v < 1:
                    return v
            except Exception:
                pass
    if str(l.get('side', 'yes')).lower() == 'no':
        vb = l.get('yes_bid')
        if vb is not None:
            try:
                v = 1 - float(vb)
                if 0 < v < 1:
                    return v
            except Exception:
                pass
    return None
def leg_event(l):
    for key in ('event_ticker', 'game_key', 'game', 'event'):
        v = l.get(key)
        if v:
            return str(v)
    t = str(l.get('market_ticker') or l.get('ticker') or '')
    p = t.split('-')
    return p[1] if len(p) > 1 else t
def leg_player_code(l):
    for key in ('player', 'name'):
        v = l.get(key)
        if v:
            return str(v).strip().lower()
    p = str(l.get('market_ticker') or l.get('ticker') or '').split('-')
    if len(p) >= 3 and any(x in p[0].upper() for x in ['REC', 'RSH', 'PASS', 'TD', 'RUSH', 'RECEPT']):
        return p[2].upper()
    return ''
with open(ROOT / 'data/real_kalshi_combos.jsonl') as f:
    combo_recs = [json.loads(l) for l in f]
receipts = []
posted_checks = []
for d in combo_recs:
    if d.get('row_type') == 'leg_grades':
        continue
    legs = d.get('legs')
    if not isinstance(legs, list) or d.get('posted_mult') is None:
        continue
    legs = [l for l in legs if isinstance(l, dict)]
    if len(legs) < 2:
        continue
    sp = [leg_sport(l) for l in legs]
    if 'nfl' not in sp:
        continue
    sd = d.get('slate_date')
    pd_ = d.get('placed_at') or d.get('placed') or d.get('ts_pt')
    pd_ = str(pd_)[:10] if pd_ and str(pd_)[:4].isdigit() else None
    td = [pdate_from_ticker(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs]
    td = [x for x in td if x]
    row_date = str(sd) if sd else (pd_ or (max(td) if td else None))
    hold = bool(row_date and row_date >= HOLDOUT_START)
    nfl_legs = [l for l, s in zip(legs, sp) if s == 'nfl']
    payout = d.get('payout') or d.get('max_payout') or d.get('contracts')
    cost = d.get('cost'); fee = d.get('fee')
    if cost is None and d.get('stake') is not None:
        fee_sum = None
        if isinstance(d.get('fills'), list) and d['fills']:
            try:
                fee_sum = sum(float(f.get('fee_cost') or 0) for f in d['fills'] if isinstance(f, dict))
            except Exception:
                fee_sum = None
        fee_use = fee if fee is not None else fee_sum
        if fee_use is not None:
            try:
                cost = float(d['stake']) - float(fee_use)
            except Exception:
                cost = None
    fill_mult = None
    try:
        if payout is not None and cost is not None and float(cost) > 0:
            fill_mult = float(payout) / float(cost)
        elif d.get('yes_price') is not None and float(d['yes_price']) > 0:
            fill_mult = 1.0 / float(d['yes_price'])
    except Exception:
        fill_mult = None
    pm = float(d['posted_mult'])
    ratio = fill_mult / pm if fill_mult else np.nan
    ev = [leg_event(l) for l in nfl_legs]
    pl = [leg_player_code(l) for l in nfl_legs]
    sg_pairs = sum(1 for i in range(len(ev)) for j in range(i + 1, len(ev)) if ev[i] and ev[i] == ev[j])
    sp_pairs = sum(1 for i in range(len(pl)) for j in range(i + 1, len(pl)) if pl[i] and pl[i] == pl[j])
    npairs = len(nfl_legs) * (len(nfl_legs) - 1) // 2
    receipts.append(dict(ticket=str(d.get('id') or d.get('rfq_id')), row_date=row_date, holdout=hold,
                         n_legs=len(legs), n_nfl=len(nfl_legs), all_nfl=all(s == 'nfl' for s in sp),
                         posted_mult=pm, fill_mult=fill_mult, ratio_raw=ratio,
                         has_same_game=bool(sg_pairs > 0), has_same_player=bool(sp_pairs > 0),
                         sg_pairs=sg_pairs, sp_pairs=sp_pairs, npairs=npairs,
                         sg_share=sg_pairs / npairs if npairs else 0.0,
                         sp_share=sp_pairs / npairs if npairs else 0.0))
    # posted product check
    asks = [leg_ask_any(l) for l in legs]
    if all(x is not None for x in asks):
        prod = np.prod(asks)
        if prod > 0:
            posted_checks.append(pm * prod)
dfR = pd.DataFrame(receipts)
log('receipts NFL', len(dfR), 'dates', dfR['row_date'].nunique(),
    'disc', int((~dfR.holdout).sum()), 'hold', int(dfR.holdout.sum()),
    'dec29', int((dfR.row_date == '2026-12-29').sum()))
R_disc = dfR[~dfR.holdout & dfR.ratio_raw.notna()].copy()
R_dec29 = dfR[(dfR.row_date == '2026-12-29') & dfR.ratio_raw.notna()].copy()
R_dec28 = dfR[(dfR.row_date == '2026-12-28') & dfR.ratio_raw.notna()].copy()
R_hold_all = dfR[dfR.holdout & dfR.ratio_raw.notna()].copy()

if posted_checks:
    pc = np.array(posted_checks)
    ledger.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_descriptive',
                       rule='posted_mult_times_prod_side_ask_equals_1',
                       hypothesis='posted_pricing_is_independent_product',
                       n=len(pc), n_games=int(dfR[dfR.ticket.isin([])].shape[0]),
                       n_dates=dfR['row_date'].nunique(), joint=np.nan, hit=np.nan, price=np.nan,
                       edge=float(np.median(pc)), phi=np.nan, p=np.nan,
                       fold_edges='{}', fold_pass='n/a', fold_valid=0, fold_pass_n=0,
                       direction='EXACT_INDEPENDENT_PRODUCT',
                       min_n=0, min_games=0, min_fold_n=0, tested=False,
                       note=f'median={np.median(pc):.8f}; max_abs_dev={np.max(np.abs(pc-1)):.2e}; n={len(pc)}'))

# New discovery OLS pricing variants
def add_ols_row(rule, cols, df, note=''):
    y = np.log(df['ratio_raw'].values.astype(float))
    X = np.column_stack([df[c].values.astype(float) for c in cols])
    beta, se, pv = ols_t(X, y)
    # report last focal coef? keep beta for first col as edge & p for it; store all in note
    coef_txt = '; '.join(f'{c}={b:.3f}(se {s:.3f}, p {p:.3f})' for c, b, s, p in zip(cols, beta[1:], se[1:], pv[1:]))
    ledger.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_regression',
                       rule=rule, hypothesis='controlled_pricing_ratio',
                       n=len(df), n_games=int(df['row_date'].nunique()), n_dates=int(df['row_date'].nunique()),
                       joint=np.nan, hit=np.nan, price=np.nan, edge=float(beta[1]),
                       phi=np.nan, p=float(pv[1]), fold_edges='{}', fold_pass='n/a', fold_valid=0,
                       fold_pass_n=0, direction='NEG' if beta[1] < 0 else 'POS',
                       min_n=30, min_games=5, min_fold_n=0, tested=True, note=coef_txt + ('; ' + note if note else '')))

if len(R_disc) >= 15:
    R_disc = R_disc.copy()
    R_disc['log_n_legs'] = np.log(R_disc['n_legs'].astype(float))
    add_ols_row('OLS_log_ratio:log_n_legs+has_same_game+all_nfl',
                ['log_n_legs', 'has_same_game', 'all_nfl'], R_disc)
    add_ols_row('OLS_log_ratio:log_n_legs+sg_share',
                ['log_n_legs', 'sg_share'], R_disc)
    add_ols_row('OLS_log_ratio:log_n_legs+sp_share',
                ['log_n_legs', 'sp_share'], R_disc)
    add_ols_row('OLS_log_ratio:log_n_legs+has_same_player',
                ['log_n_legs', 'has_same_player'], R_disc)

# Frozen pass-1 rules scored once on the new 2026-12-29 holdout rows (and combined holdout)
holdout_ext = {'n_dec29': int(len(R_dec29)), 'n_dec28': int(len(R_dec28)),
               'n_hold_combined': int(len(R_hold_all))}
if len(R_dec29) > 0:
    lr = np.log(R_dec29['ratio_raw'].values.astype(float))
    _, _, _, p = cluster_ratio(np.ones(len(lr)), lr)
    holdout_ext['dec29_mean_log_ratio'] = float(lr.mean())
    holdout_ext['dec29_p_below_zero'] = float(p)
    holdout_ext['dec29_median_ratio'] = float(np.median(R_dec29['ratio_raw']))
    holdout_ext['dec29_frac_below_1'] = float((R_dec29['ratio_raw'] < 1).mean())
    # frozen OLS: log_ratio ~ log_n_legs + has_same_game
    y = lr; X = np.column_stack([np.ones(len(lr)),
                                 np.log(R_dec29['n_legs'].astype(float).values),
                                 R_dec29['has_same_game'].astype(float).values])
    beta, se, pv = ols_t(X[:, 1:], y)
    holdout_ext['dec29_ols_log_n_legs'] = float(beta[1])
    holdout_ext['dec29_ols_log_n_legs_p'] = float(pv[1])
    holdout_ext['dec29_ols_has_same_game'] = float(beta[2])
    holdout_ext['dec29_ols_has_same_game_p'] = float(pv[2])
    # combined Dec28 + Dec29
    lr2 = np.log(R_hold_all['ratio_raw'].values.astype(float))
    _, _, _, p2 = cluster_ratio(np.ones(len(lr2)), lr2)
    holdout_ext['hold_combined_mean_log_ratio'] = float(lr2.mean())
    holdout_ext['hold_combined_p_below_zero'] = float(p2)
    holdout_ext['hold_combined_median_ratio'] = float(np.median(R_hold_all['ratio_raw']))
    holdout_ext['hold_combined_frac_below_1'] = float((R_hold_all['ratio_raw'] < 1).mean())
    X2 = np.column_stack([np.log(R_hold_all['n_legs'].astype(float).values),
                          R_hold_all['has_same_game'].astype(float).values])
    beta2, se2, pv2 = ols_t(X2, lr2)
    holdout_ext['hold_combined_ols_log_n_legs'] = float(beta2[1])
    holdout_ext['hold_combined_ols_log_n_legs_p'] = float(pv2[1])
    holdout_ext['hold_combined_ols_has_same_game'] = float(beta2[2])
    holdout_ext['hold_combined_ols_has_same_game_p'] = float(pv2[2])
    # posted product check on Dec29 receipts
    holdout_ext['dec29_same_game_frac'] = float(R_dec29['has_same_game'].mean())
log('receipts done')

# ================================================================ holdout scoring for real_distinct qualified rules
L = pd.DataFrame(ledger)
# tests family: new tested variants with finite p
new_tested = L[(L['tested'] == True) & L['p'].notna()].copy()
pvals = new_tested['p'].values.astype(float)
bh_pass = bh(pvals, q=0.10)
m = len(pvals)
bonf10 = 0.10 / m if m else np.nan
bonf05 = 0.05 / m if m else np.nan
L['bh_pass'] = False
L['bonf_pass_10'] = False
L['bonf_pass_05'] = False
L.loc[new_tested.index, 'bh_pass'] = bh_pass
L.loc[new_tested.index, 'bonf_pass_10'] = new_tested['p'].values <= bonf10
L.loc[new_tested.index, 'bonf_pass_05'] = new_tested['p'].values <= bonf05
L['holdout_n'] = np.nan; L['holdout_hit'] = np.nan; L['holdout_price'] = np.nan
L['holdout_edge'] = np.nan; L['holdout_games'] = np.nan
L['verdict'] = ''; L['verdict_reason'] = ''

# score holdout for discovery-qualified real_distinct leg rules (only those)
real_qual = L[(L['universe'] == 'real_distinct') & (L['tested'] == True) & (L['bh_pass'] == True) &
              (L['fold_pass_n'] >= 2) & (L['rule'].isin(real_masks.keys()))]
for idx, row in real_qual.iterrows():
    rule = row['rule']
    # rebuild holdout mask by re-evaluating features on r_hold: recompute colleague features for holdout
    # use same logic on r_band (features computed on all r rows, r_hold sliced from r_band)
    hd = r_hold.copy()
    # features were computed before slicing; r_hold has them
    if rule == 'r2:band_colleague_teammate': mask = hd['has_teammate'] == 1
    elif rule == 'r2:band_colleague_opponent': mask = hd['has_opponent'] == 1
    elif rule == 'r2:band_colleague_pregame_only': mask = (hd['has_colleague'] == 1) & (~hd['live'].astype(bool))
    elif rule == 'r2:band_colleague_not_prot': mask = (hd['has_colleague'] == 1) & (~hd['prot'].astype(bool))
    elif rule == 'r2:band_colleague_diff_player_same_side_price90': mask = (hd['has_diff_player_same_side'] == 1) & (hd['price'] >= 0.90)
    elif rule == 'r2:band_colleague_ge3': mask = hd['n_colleagues'] >= 3
    elif rule == 'r2:band_colleague_props_only': mask = (hd['has_colleague'] == 1) & (hd['mtype2'].astype(str).str.startswith('prop'))
    elif rule == 'r2:band_no_colleague_pregame_not_prot': mask = (hd['has_colleague'] == 0) & (~hd['live'].astype(bool)) & (~hd['prot'].astype(bool))
    elif rule == 'r2:band_colleague_side_no': mask = (hd['has_colleague'] == 1) & (hd['side'].astype(str).str.lower() == 'no')
    elif rule == 'r2:band_colleague_side_yes': mask = (hd['has_colleague'] == 1) & (hd['side'].astype(str).str.lower() == 'yes')
    elif rule == 'r2:band_colleague_same_stat': mask = hd['has_same_stat_col'] == 1
    elif rule == 'r2:band_colleague_same_player_same_side': mask = (hd['has_same_player_col'] == 1) & hd['has_same_player_col'].notna()
    else: continue
    x = hd[mask]
    n = len(x)
    L.at[idx, 'holdout_n'] = n
    if n > 0:
        L.at[idx, 'holdout_hit'] = float(x['hit'].mean())
        L.at[idx, 'holdout_price'] = float(x['price'].mean())
        L.at[idx, 'holdout_edge'] = float(x['hit'].mean() - x['price'].mean())
        L.at[idx, 'holdout_games'] = int(x['game_key'].nunique())

# verdicts
for idx, row in L.iterrows():
    if not bool(row['tested']):
        if row['family'] == 'pricing_descriptive':
            L.at[idx, 'verdict'] = 'DESCRIPTIVE'
            L.at[idx, 'verdict_reason'] = 'not a hypothesis test'
        elif 'anchor' in str(row.get('note', '')):
            L.at[idx, 'verdict'] = 'INCONCLUSIVE'
            L.at[idx, 'verdict_reason'] = 'replication anchor; not a new test'
        else:
            L.at[idx, 'verdict'] = 'INCONCLUSIVE'
            L.at[idx, 'verdict_reason'] = 'small discovery n/games'
        continue
    if not (row['n'] >= row['min_n'] and row['n_games'] >= row['min_games']):
        L.at[idx, 'verdict'] = 'INCONCLUSIVE'
        L.at[idx, 'verdict_reason'] = 'small discovery n/games'
        continue
    if not bool(row['bh_pass']):
        L.at[idx, 'verdict'] = 'NOT CONFIRMED'
        L.at[idx, 'verdict_reason'] = 'discovery BH_fail'
        continue
    if row['fold_valid'] >= 2 and row['fold_pass_n'] < 2:
        L.at[idx, 'verdict'] = 'NOT CONFIRMED'
        L.at[idx, 'verdict_reason'] = 'fails fold replication'
        continue
    edge = row['edge']
    if row['universe'] == 'real_distinct':
        hn = row['holdout_n']
        if hn == hn and hn > 0:
            he = row['holdout_edge']
            if hn >= 20 and np.sign(he) == np.sign(edge) and he != 0:
                L.at[idx, 'verdict'] = 'CONFIRMED'
                L.at[idx, 'verdict_reason'] = f'sign only; holdout n={int(hn)}, games={int(row["holdout_games"])}'
            elif np.sign(he) != np.sign(edge) and he != 0:
                L.at[idx, 'verdict'] = 'NOT CONFIRMED'
                L.at[idx, 'verdict_reason'] = 'holdout sign flip'
            else:
                L.at[idx, 'verdict'] = 'INCONCLUSIVE'
                L.at[idx, 'verdict_reason'] = f'holdout n<20 (n={int(hn) if hn==hn else 0})'
        else:
            L.at[idx, 'verdict'] = 'INCONCLUSIVE'
            L.at[idx, 'verdict_reason'] = 'no holdout rows'
    else:
        L.at[idx, 'verdict'] = 'INCONCLUSIVE'
        L.at[idx, 'verdict_reason'] = 'qualified; no holdout coverage in extract'

# save ledgers
L.to_csv(OUT / 'gb200_028_r2_ledger.csv', index=False)
with open(OUT / 'gb200_028_r2_ledger.jsonl', 'w') as f:
    for rec in L.to_dict('records'):
        f.write(json.dumps(rec, default=str) + '\n')
with open(OUT / 'gb200_028_r2_holdout_ext.json', 'w') as f:
    json.dump(holdout_ext, f, indent=1, default=str)

summary = {
    'n_rows': int(len(L)),
    'n_tested_new': int(m),
    'bh_q10_pass': int(L['bh_pass'].sum()),
    'bonf_10_alpha': bonf10, 'bonf_05_alpha': bonf05,
    'bonf_10_pass': int(L['bonf_pass_10'].sum()), 'bonf_05_pass': int(L['bonf_pass_05'].sum()),
    'verdicts': L['verdict'].value_counts().to_dict(),
    'by_universe': L.groupby('universe').size().to_dict(),
    'holdout_ext': holdout_ext,
    'receipt_counts': {'total': int(len(dfR)), 'disc': int((~dfR.holdout).sum()),
                       'hold_dec28': int((dfR.row_date == '2026-12-28').sum()),
                       'hold_dec29': int((dfR.row_date == '2026-12-29').sum())},
    'hist_rows': int(len(h)), 'kalshi_rows': int(len(k)),
    'real_band_disc': int(len(r_disc)), 'real_band_hold': int(len(r_hold)),
    'preholdout_legs': int(len(pre)),
}
with open(OUT / 'gb200_028_r2_summary.json', 'w') as f:
    json.dump(summary, f, indent=1, default=str)
log('SUMMARY', json.dumps({k: v for k, v in summary.items() if k not in ('by_universe',)}, default=str))
log('DONE')
