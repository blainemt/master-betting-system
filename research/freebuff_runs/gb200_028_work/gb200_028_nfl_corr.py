#!/usr/bin/env python3
"""GB200-028 NFL D_correlation: same-game / same-player combo correlation vs independence,
and whether combo pricing treats correlated legs as independent.

Research only. Reads compact NFL extracts prepared under tmp/ (derived from
research/gb200_zero_miss/inputs/) plus the archived combo receipts/leg-grades JSONL.
Writes compact ledgers/JSON/markdown-support files under this work dir.
NFL only; holdout (placed/dated >= 2026-12-28) never used for tuning.
"""
import json, math, os, re, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_work'
TMP = WORK / 'tmp'
OUT = WORK / 'out'
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = '2026-12-28'
T0 = time.time()

def log(*a):
    print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)

# ---------------------------------------------------------------- utilities
def cluster_ratio(n_g, s_g):
    """Cluster-robust mean/se/z/p for ratio sum(s)/sum(n)."""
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
    m = np.sum(np.isfinite(p))
    out = np.zeros(len(p), dtype=bool)
    if m == 0:
        return out
    finite_idx = np.where(np.isfinite(p))[0]
    order = finite_idx[np.argsort(p[finite_idx])]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    if k > 0:
        out[order[:k]] = True
    return out

def phi_from_sums(n, n11, s1, s2):
    """exact binary phi from pair-level sums: n pairs, n11 both, s1=sum h1, s2=sum h2."""
    n10 = s1 - n11; n01 = s2 - n11; n00 = n - n11 - n10 - n01
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    if den <= 0:
        return np.nan
    return (n11 * n00 - n01 * n10) / math.sqrt(den)

def date_folds(dates, nfold=3):
    """Map each date to a chronological fold (0..nfold-1), balancing row counts."""
    s = pd.Series(list(dates))
    vc = s.value_counts().sort_index()
    total = vc.sum()
    cum = vc.cumsum() / max(total, 1)
    # fold boundary at 1/3 and 2/3 cumulative rows
    mp = {}
    for d, c in cum.items():
        f = min(nfold - 1, int(c * nfold - 1e-9)) if c < 1 else nfold - 1
        # cleaner: assign by (cum - own weight/2) center
        mp[d] = f
    return mp

def date_folds_center(dates, nfold=3):
    s = pd.Series(list(dates))
    vc = s.value_counts().sort_index()
    total = vc.sum()
    cum = vc.cumsum() - vc / 2.0
    mp = {}
    for d, c in cum.items():
        f = min(nfold - 1, int((c / max(total, 1)) * nfold))
        mp[d] = f
    return mp

# ---------------------------------------------------------------- pair accumulator
# metric slots: 0 n, 1 both, 2 h1, 3 h2, 4 aprod, 5 fprod, 6 aprod2, 7 both_aprod, 8 fprod2, 9 both_fprod
class PairAcc:
    def __init__(self):
        self.d = {}
    def add_group(self, keys, cluster_id, metrics):
        """keys: iterable of rule labels (len m); metrics: list of m-length arrays."""
        keys = np.asarray(keys)
        if len(keys) == 0:
            return
        uniq, inv = np.unique(keys, return_inverse=True)
        n = np.bincount(inv).astype(float)
        sums = [np.bincount(inv, weights=m).astype(float) for m in metrics]
        for k, idx in zip(uniq, range(len(uniq))):
            cdict = self.d.setdefault(str(k), {})
            arr = np.array([n[idx]] + [s[idx] for s in sums], float)
            old = cdict.get(cluster_id)
            cdict[cluster_id] = arr if old is None else old + arr

METRIC_NAMES = ['n','both','h1','h2','aprod','fprod','aprod2','both_aprod','fprod2','both_fprod']
def pair_metrics(h1, h2, a1, a2, f1=None, f2=None):
    both = h1 * h2
    aprod = a1 * a2
    m = [both, h1, h2, aprod, np.zeros_like(aprod)]
    # ap... fill fprod zeros if None
    if f1 is not None:
        fprod = f1 * f2
    else:
        fprod = np.zeros_like(aprod)
    return [both, h1, h2, aprod, fprod, aprod * aprod, both * aprod, fprod * fprod, both * fprod]

def finalize_acc(acc, cluster_fold, cluster_date, test_spec, universe, family,
                 holdout_acc=None, extra_meta=None):
    """Return list of ledger rows (one per hypothesis) from an accumulator.
    test_spec: dict with min_n, min_games, min_fold_n, price_hyp (bool), fair_hyp (bool).
    """
    rows = []
    for key in sorted(acc.d.keys()):
        cdict = acc.d[key]
        clusters = list(cdict.keys())
        arr = np.stack([cdict[c] for c in clusters])  # G x 10
        n = float(arr[:, 0].sum())
        if n < test_spec.get('min_log_n', 10):
            continue
        games = len(clusters)
        dates = len(set(cluster_date.get(c, '') for c in clusters))
        both = arr[:, 1].sum(); s1 = arr[:, 2].sum(); s2 = arr[:, 3].sum()
        aprod_sum = arr[:, 4].sum(); fprod_sum = arr[:, 5].sum()
        joint = both / n; h1m = s1 / n; h2m = s2 / n
        aprod_m = aprod_sum / n; fprod_m = fprod_sum / n
        edge_ask = joint - aprod_m
        edge_fair = joint - fprod_m
        phi = phi_from_sums(n, both, s1, s2)
        # cluster-robust p for ask edge and fair edge
        _, _, _, p_ask = cluster_ratio(arr[:, 0], arr[:, 1] - arr[:, 4])
        _, _, _, p_fair = cluster_ratio(arr[:, 0], arr[:, 1] - arr[:, 5])
        # folds
        fold_n = {}; fold_both = {}; fold_ap = {}; fold_fp = {}
        for c, r in zip(clusters, arr):
            f = cluster_fold.get(c, -1)
            fold_n[f] = fold_n.get(f, 0.0) + r[0]
            fold_both[f] = fold_both.get(f, 0.0) + r[1]
            fold_ap[f] = fold_ap.get(f, 0.0) + r[4]
            fold_fp[f] = fold_fp.get(f, 0.0) + r[5]
        fold_edges = {}
        for f in sorted(fold_n):
            if fold_n[f] > 0:
                fold_edges[f] = fold_both[f] / fold_n[f] - fold_ap[f] / fold_n[f]
        valid_folds = [f for f in fold_edges if fold_n[f] >= test_spec.get('min_fold_n', 5)]
        sign = 1 if edge_ask > 0 else (-1 if edge_ask < 0 else 0)
        fold_pass = sum(1 for f in valid_folds if (fold_edges[f] > 0) == (sign > 0) and fold_edges[f] != 0)
        fold_str = f'{fold_pass}/{len(valid_folds)}' if valid_folds else '0/0'
        base_meta = extra_meta.copy() if extra_meta else {}
        base_meta.update(dict(
            universe=universe, family=family, rule=key, n=int(n), n_games=games, n_dates=dates,
            joint=joint, hit=joint, h1=h1m, h2=h2m, mean_h1=h1m, mean_h2=h2m,
            price=aprod_m, mean_price_prod=aprod_m, fair_prod=fprod_m,
            edge=edge_ask, edge_vs_ask=edge_ask, lift_fair=edge_fair, phi=phi,
            fold_edges=json.dumps({int(k): round(v, 4) for k, v in fold_edges.items()}),
            fold_pass=fold_str, fold_valid=len(valid_folds), fold_pass_n=fold_pass,
            min_n=test_spec.get('min_n', 0), min_games=test_spec.get('min_games', 0),
            min_fold_n=test_spec.get('min_fold_n', 0),
        ))
        # ask-price hypothesis row
        h = base_meta.copy()
        h['hypothesis'] = 'edge_vs_price_product'
        h['p'] = p_ask
        h['direction'] = 'KEEP' if edge_ask > 0 else 'AVOID'
        rows.append(h)
        if test_spec.get('fair_hyp', False) and np.isfinite(p_fair):
            hf = base_meta.copy()
            hf['hypothesis'] = 'lift_vs_fair_product'
            hf['p'] = p_fair
            hf['edge'] = edge_fair
            hf['direction'] = 'POS_LIFT' if edge_fair > 0 else 'NEG_LIFT'
            rows.append(hf)
    return rows

# ---------------------------------------------------------------- per-leg test
def leg_test_row(mask, df, rule, universe, family, price_col, hit_col, cluster_col,
                 fold_col, min_n=20, min_games=5, min_fold_n=3):
    x = df.loc[mask].copy()
    n = len(x)
    if n == 0:
        return dict(universe=universe, family=family, rule=rule, n=0, n_games=0, n_dates=0,
                    hit=np.nan, price=np.nan, edge=np.nan, p=np.nan,
                    fold_pass='0/0', fold_edges='{}', direction='',
                    min_n=min_n, min_games=min_games, min_fold_n=min_fold_n, hypothesis='leg_hit_minus_price')
    hits = float((x[hit_col] > 0.5).sum())
    hit = hits / n
    price = float(x[price_col].mean())
    edge = hit - price
    d = x[hit_col].astype(float) - x[price_col].astype(float)
    g = d.groupby(x[cluster_col])
    _, _, _, p = cluster_ratio(g.size().values, g.sum().values)
    games = x[cluster_col].nunique()
    dates = x['slate_date_col'].nunique() if 'slate_date_col' in x.columns else (x['date'].nunique() if 'date' in x.columns else np.nan)
    fold_edges = {}
    fold_n = {}
    for f, gf in x.groupby(fold_col):
        nf = len(gf); fold_n[f] = nf
        if nf > 0:
            fold_edges[f] = gf[hit_col].mean() - gf[price_col].mean()
    valid = [f for f in fold_edges if fold_n[f] >= min_fold_n]
    sign = 1 if edge > 0 else (-1 if edge < 0 else 0)
    fp = sum(1 for f in valid if (fold_edges[f] > 0) == (sign > 0) and fold_edges[f] != 0)
    return dict(universe=universe, family=family, rule=rule, n=n, n_games=int(games),
                n_dates=int(dates) if dates == dates else 0,
                hits=hits, hit=hit, price=price, edge=edge, p=p,
                fold_edges=json.dumps({int(k) if str(k).lstrip('-').isdigit() else str(k): round(v, 4) for k, v in fold_edges.items()}),
                fold_pass=f'{fp}/{len(valid)}' if valid else '0/0',
                fold_valid=len(valid), fold_pass_n=fp,
                direction='KEEP' if edge > 0 else 'AVOID',
                min_n=min_n, min_games=min_games, min_fold_n=min_fold_n,
                hypothesis='leg_hit_minus_price')

# ================================================================ 1) KALSHI 85-95 NFL
log('loading compact inputs')
k = pd.read_parquet(TMP / 'nfl_kalshi.parquet')
h = pd.read_parquet(TMP / 'nfl_hist.parquet')
r = pd.read_parquet(TMP / 'nfl_real.parquet')
log('kalshi', k.shape, 'hist', h.shape, 'real', r.shape)

ledger = []

# Kalshi date folds
k_dates = sorted(k['date'].unique())
k_fold_map = date_folds_center(k['date'].values, 3)

# --- Kalshi pair data
log('kalshi pair engine')
kk = k.reset_index(drop=True).copy()
kk['player_flag'] = kk['player'].fillna('').astype(str).str.len() > 0
kk['player_s'] = kk['player'].fillna('').astype(str)
kk['team_s'] = kk['team'].fillna('').astype(str)
kk['stat_s'] = kk['stat_family'].fillna('').astype(str)
kk['side_s'] = kk['side'].fillna('').astype(str)
kk['token_s'] = kk['stat_s'] + '_' + kk['side_s']
# token factorization globally over all legs
tok_vals = sorted(kk['token_s'].unique())
tok_code_map = {v: i for i, v in enumerate(tok_vals)}
kk['tok'] = kk['token_s'].map(tok_code_map).astype(int)
ntok = len(tok_vals)
pair_token_labels = {}
for a in range(ntok):
    for b in range(a, ntok):
        pair_token_labels[(a, b)] = tok_vals[a] + '+' + tok_vals[b]
# factorize player/team/game strings for comparisons
kk['pid'] = pd.factorize(kk['player_s'])[0]
kk['tid'] = pd.factorize(kk['team_s'])[0]
kk['gid'] = pd.factorize(kk['game'].astype(str))[0]

rel_labels_k = [
    'same_player_same_stat_same_side',
    'same_player_same_stat_opp_side',
    'same_player_diff_stat_same_side',
    'same_player_diff_stat_opp_side',
    'same_team_diff_player_same_side',
    'same_team_diff_player_opp_side',
    'opponent_same_side',
    'opponent_opp_side',
    'game_line_prop_same_side',
    'game_line_prop_opp_side',
    'game_line_pair_same_side',
    'game_line_pair_opp_side',
]
k_acc = PairAcc()
k_acc_band = PairAcc()  # pairs where both asks 0.85-0.95 (all are) -> not needed; keep
k_games = {}
for game, gdf in kk.groupby('game', sort=False):
    if len(gdf) < 2:
        continue
    arr_pid = gdf['pid'].values; arr_tid = gdf['tid'].values
    arr_pf = gdf['player_flag'].values
    arr_stat = gdf['stat_s'].values
    arr_side = gdf['side_s'].values
    arr_tok = gdf['tok'].values
    arr_hit = (gdf['outcome_hit'].values > 0.5).astype(float)
    arr_ask = gdf['ask'].astype(float).values
    date_val = gdf['date'].iloc[0]
    k_games[game] = date_val
    idx_i, idx_j = np.triu_indices(len(gdf), 1)
    both_p = arr_pf[idx_i] & arr_pf[idx_j]
    same_p = both_p & (arr_pid[idx_i] == arr_pid[idx_j])
    same_t = both_p & ~same_p & (arr_tid[idx_i] == arr_tid[idx_j])
    same_s = arr_side[idx_i] == arr_side[idx_j]
    same_stat = arr_stat[idx_i] == arr_stat[idx_j]
    none_p = ~both_p
    # relation codes
    rel = np.empty(len(idx_i), dtype=np.int16)
    # both player
    m = both_p
    rel[m & same_p & same_stat & same_s] = 0
    rel[m & same_p & same_stat & ~same_s] = 1
    rel[m & same_p & ~same_stat & same_s] = 2
    rel[m & same_p & ~same_stat & ~same_s] = 3
    rel[m & ~same_p & same_t & same_s] = 4
    rel[m & ~same_p & same_t & ~same_s] = 5
    rel[m & ~same_p & ~same_t & same_s] = 6
    rel[m & ~same_p & ~same_t & ~same_s] = 7
    # one player one not
    m2 = (arr_pf[idx_i] != arr_pf[idx_j])
    rel[m2 & same_s] = 8
    rel[m2 & ~same_s] = 9
    # none player
    m3 = none_p
    rel[m3 & same_s] = 10
    rel[m3 & ~same_s] = 11
    # Hmm logic above for both_p & same_p false and same_t false: if same_p false and tid equal -> same team; else opponent. Good.
    tok_i = arr_tok[idx_i]; tok_j = arr_tok[idx_j]
    a_tok = np.minimum(tok_i, tok_j); b_tok = np.maximum(tok_i, tok_j)
    # token pair index
    pt_idx = a_tok * ntok + b_tok
    h1 = arr_hit[idx_i]; h2 = arr_hit[idx_j]
    p1 = arr_ask[idx_i]; p2 = arr_ask[idx_j]
    met = pair_metrics(h1, h2, p1, p2)
    metrics_list = met
    # level A: relation label only
    keys_a = np.array([rel_labels_k[x] for x in rel], dtype=object)
    k_acc.add_group(keys_a, game, metrics_list)
    # level B: relation + token pair label
    # build string labels per unique (rel, pt) efficiently
    comb = rel.astype(np.int64) * 100000 + pt_idx
    uniq, inv = np.unique(comb, return_inverse=True)
    # map unique to labels
    for kk_code, idx_u in zip(uniq, range(len(uniq))):
        pass
    # accumulate using integer-then-map: create key label array via mapping unique labels
    label_map = {}
    for code in uniq:
        rcode = code // 100000; pcode = code % 100000
        a = pcode // ntok; b = pcode % ntok
        label_map[code] = f'{rel_labels_k[rcode]}|{pair_token_labels[(a,b)]}'
    keys_b = np.array([label_map[c] for c in comb], dtype=object)
    k_acc.add_group(keys_b, game, metrics_list)
    # level C: relation + pair type but only for same-player diff-stat & same-stat? (already in B)
    # level D: aggregate side pattern relation collapsed? A already splits side pattern in relation names.

log('kalshi pairs accumulated; clusters', len(k_acc.d))
k_cluster_date_map = {g: k_games[g] for g in k_games}
k_cluster_fold_map = {g: k_fold_map[k_games[g]] for g in k_games}
k_rows = finalize_acc(k_acc, k_cluster_fold_map, k_cluster_date_map,
                      dict(min_n=50, min_games=10, min_fold_n=10, min_log_n=20,
                           fair_hyp=False, price_hyp=True),
                      universe='kalshi85', family='pair')
# filter tests: only rows with n>=30 pairs & games>=5 are formally tested; others log as short sample? 
for row in k_rows:
    row['sport'] = 'NFL'
    row['tested'] = bool(row['n'] >= 30 and row['n_games'] >= 5)
    if not row['tested']:
        row['p'] = np.nan
ledger.extend(k_rows)
log('kalshi pair rows', len(k_rows), 'tested', sum(1 for x in k_rows if x['tested']))

# --- Kalshi per-leg variants
log('kalshi per-leg variants')
kp = k.copy().reset_index(drop=True)
kp['player_s'] = kp['player'].fillna('').astype(str)
kp['team_s'] = kp['team'].fillna('').astype(str)
kp['is_player'] = kp['player_s'].str.len() > 0
kp2 = kp.copy()
for c in ['same_player_multi', 'same_player_cross_stat', 'same_player_same_stat_ladder', 'same_team_multi']:
    kp2[c] = False
pidx = kp2.index[kp2['is_player']]
sub = kp2.loc[pidx]
kp2.loc[pidx, 'same_player_multi'] = (sub.groupby(['game','player_s'])['kalshi_ticker'].transform('size').values >= 2)
kp2.loc[pidx, 'same_player_cross_stat'] = (sub.groupby(['game','player_s'])['stat_family'].transform('nunique').values >= 2)
kp2.loc[pidx, 'same_player_same_stat_ladder'] = (sub.groupby(['game','player_s','stat_family'])['kalshi_ticker'].transform('size').values >= 2)
tidx = kp2.index[kp2['team_s'].str.len() > 0]
sub_t = kp2.loc[tidx]
kp2.loc[tidx, 'same_team_multi'] = (sub_t.groupby(['game','team_s'])['kalshi_ticker'].transform('size').values >= 2)
kp2['slate_date_col'] = kp2['date']
kp2['fold'] = kp2['date'].map(k_fold_map).astype(int)
kp2['game'] = kp2['game'].astype(str)
kp2['hit'] = (kp2['outcome_hit'] > 0.5).astype(float)
kp2['ask'] = kp2['ask'].astype(float)
k_leg_rules = [
    ('same_player_multi_contract', kp2['same_player_multi'], False),
    ('same_player_cross_stat', kp2['same_player_cross_stat'], False),
    ('same_player_same_stat_ladder', kp2['same_player_same_stat_ladder'], False),
    ('same_team_multi_player', kp2['same_team_multi'], False),
    ('same_player_cross_stat_and_side_no', kp2['same_player_cross_stat'] & (kp2['side'] == 'no'), False),
    ('same_player_same_stat_ladder_and_side_no', kp2['same_player_same_stat_ladder'] & (kp2['side'] == 'no'), False),
    ('REDTEAM_stat_Passing_side_yes', (kp2['stat_family'] == 'Passing') & (kp2['side'] == 'yes'), True),
]
for name, mask, red in k_leg_rules:
    row = leg_test_row(mask, kp2, name, 'kalshi85', 'per_leg', 'ask', 'hit', 'game', 'fold',
                       min_n=100, min_games=20, min_fold_n=20)
    row['sport'] = 'NFL'
    row['tested'] = bool(row['n'] > 0)
    row['red_team'] = red
    ledger.append(row)
log('kalshi legs done', len(ledger))

# ================================================================ 2) HIST fs_parlay_legs NFL
log('hist pair engine')
hh = h[h.alt_dist == 0].copy().reset_index(drop=True)
hh['hit'] = (hh['hit'] > 0.5).astype(float)
hh['ask'] = hh['ask'].astype(float); hh['fair'] = hh['fair'].astype(float)
# codes
mkt_vals = sorted(hh['market'].astype(str).unique())
mkt_map = {v: i for i, v in enumerate(mkt_vals)}
hh['mkt'] = hh['market'].astype(str).map(mkt_map).astype(int)
side_vals = sorted(hh['side'].astype(str).unique())
side_map = {v: i for i, v in enumerate(side_vals)}
hh['sd'] = hh['side'].astype(str).map(side_map).astype(int)
hh['pid'] = pd.factorize(hh['player_key'].astype(str))[0]
# position: priority qb/rb/wr/te/other
pos = np.full(len(hh), 4, dtype=int)
pos[hh['f_is_te'].values > 0.5] = 3
pos[hh['f_is_wr'].values > 0.5] = 2
pos[hh['f_is_rb'].values > 0.5] = 1
pos[hh['f_is_qb'].values > 0.5] = 0
hh['pos'] = pos
pos_labels = ['QB','RB','WR','TE','OTHER']
ntok_h = len(mkt_vals) * len(side_vals)
# token = mkt*2 + side
hh['tok'] = hh['mkt'] * len(side_vals) + hh['sd']
tok_labels_h = {}
for m_i, mv in enumerate(mkt_vals):
    for s_i, sv in enumerate(side_vals):
        tok_labels_h[m_i * len(side_vals) + s_i] = f'{mv}_{sv}'
pair_tok_labels_h = {}
for a in range(ntok_h):
    for b in range(a, ntok_h):
        pair_tok_labels_h[(a, b)] = tok_labels_h[a] + '+' + tok_labels_h[b]
rel_labels_h = [
    'same_player_same_market_same_side',
    'same_player_same_market_opp_side',
    'same_player_RB_diff_market_same_side',
    'same_player_RB_diff_market_opp_side',
    'same_player_WR_diff_market_same_side',
    'same_player_WR_diff_market_opp_side',
    'same_player_TE_diff_market_same_side',
    'same_player_TE_diff_market_opp_side',
    'same_player_QB_diff_market_same_side',
    'same_player_QB_diff_market_opp_side',
    'same_player_OTHER_diff_market_same_side',
    'same_player_OTHER_diff_market_opp_side',
    'same_game_diff_player_same_side',
    'same_game_diff_player_opp_side',
]
agg_labels_h = ['same_player_same_market_same_side','same_player_same_market_opp_side',
                'same_player_diff_market_same_side','same_player_diff_market_opp_side',
                'same_game_diff_player_same_side','same_game_diff_player_opp_side']
# map rel code -> agg code (0..5)
rel_to_agg = {0:0, 1:1,
              2:2,4:2,6:2,8:2,10:2,
              3:3,5:3,7:3,9:3,11:3,
              12:4,13:5}
# folds = season
seasons = sorted(hh['season'].astype(str).unique())
season_fold = {s: i for i, s in enumerate(seasons)}
hh['fold'] = hh['season'].astype(str).map(season_fold).astype(int)
h_acc = PairAcc()
h_games = {}
h_game_fold = {}
h_game_date = {}
for gid, gdf in hh.groupby('gid', sort=False):
    if len(gdf) < 2:
        continue
    arr_pid = gdf['pid'].values; arr_mkt = gdf['mkt'].values; arr_sd = gdf['sd'].values
    arr_pos = gdf['pos'].values; arr_tok = gdf['tok'].values
    arr_hit = gdf['hit'].values; arr_ask = gdf['ask'].values; arr_fair = gdf['fair'].values
    h_games[gid] = (gdf['date'].iloc[0], int(gdf['fold'].iloc[0]))
    idx_i, idx_j = np.triu_indices(len(gdf), 1)
    same_p = arr_pid[idx_i] == arr_pid[idx_j]
    same_m = arr_mkt[idx_i] == arr_mkt[idx_j]
    same_s = arr_sd[idx_i] == arr_sd[idx_j]
    rel = np.select(
        [same_p & same_m & same_s,
         same_p & same_m & ~same_s,
         same_p & ~same_m],
        [0, 1, -1], default=-1).astype(np.int16)
    # same player diff market: use pos (same player -> same pos)
    if np.any(rel == -1):
        pos_i = arr_pos[idx_i]
        # assign based on pos: pos order QB=0,RB=1,WR=2,TE=3,OTHER=4
        base_map = {0:8, 1:2, 2:4, 3:6, 4:10}
        base = np.array([base_map[p] for p in pos_i], dtype=np.int16)
        rel = np.where((rel == -1) & same_s, base, rel)
        rel = np.where((rel == -1) & ~same_s, base + 1, rel)
    rel = np.where(same_p, rel, np.select([same_s, ~same_s], [12, 13], default=13)).astype(np.int16)
    # sanity: same_p mask already filled; for non same_p
    # Actually np.where(same_p, rel, ...) overwrites; ensure rel for same_p computed correctly
    tok_i = arr_tok[idx_i]; tok_j = arr_tok[idx_j]
    a_tok = np.minimum(tok_i, tok_j); b_tok = np.maximum(tok_i, tok_j)
    pt_idx = a_tok * ntok_h + b_tok
    h1 = arr_hit[idx_i]; h2 = arr_hit[idx_j]
    a1 = arr_ask[idx_i]; a2 = arr_ask[idx_j]
    f1 = arr_fair[idx_i]; f2 = arr_fair[idx_j]
    met = pair_metrics(h1, h2, a1, a2, f1, f2)
    # level A: agg relation
    agg_code = np.array([rel_to_agg[int(x)] for x in rel], dtype=np.int16)
    keys_a = np.array([agg_labels_h[x] for x in agg_code], dtype=object)
    h_acc.add_group(keys_a, gid, met)
    # level B: agg relation + token pair
    comb_b = agg_code.astype(np.int64) * 100000 + pt_idx
    uniq_b = np.unique(comb_b)
    if len(uniq_b):
        lm = {}
        for code in uniq_b:
            rc = code // 100000; pc = code % 100000
            a = pc // ntok_h; b = pc % ntok_h
            lm[code] = f'{agg_labels_h[rc]}|{pair_tok_labels_h[(a,b)]}'
        keys_b = np.array([lm[c] for c in comb_b], dtype=object)
        h_acc.add_group(keys_b, gid, met)
    # level C: detailed pos relation + token pair (only same_player rel codes 2..11)
    mcp = (rel >= 2) & (rel <= 11)
    if np.any(mcp):
        comb_c = rel[mcp].astype(np.int64) * 100000 + pt_idx[mcp]
        uniq_c = np.unique(comb_c)
        lm = {}
        for code in uniq_c:
            rc = code // 100000; pc = code % 100000
            a = pc // ntok_h; b = pc % ntok_h
            lm[code] = f'{rel_labels_h[rc]}|{pair_tok_labels_h[(a,b)]}'
        keys_c = np.array([lm[c] for c in comb_c], dtype=object)
        met_c = [m[mcp] for m in met]
        h_acc.add_group(keys_c, gid, met_c)

log('hist pairs accumulated; clusters', len(h_acc.d))
h_cluster_fold = {g: v[1] for g, v in h_games.items()}
h_cluster_date = {g: v[0] for g, v in h_games.items()}
h_rows = finalize_acc(h_acc, h_cluster_fold, h_cluster_date,
                      dict(min_n=200, min_games=50, min_fold_n=20, min_log_n=10,
                           fair_hyp=True, price_hyp=True),
                      universe='hist', family='pair')
for row in h_rows:
    row['sport'] = 'NFL'
    row['tested'] = bool(row['n'] >= (200 if row['hypothesis'] == 'edge_vs_price_product' else 200) and row['n_games'] >= 50)
    if not row['tested']:
        row['p'] = np.nan
ledger.extend(h_rows)
log('hist pair rows', len(h_rows), 'tested', sum(1 for x in h_rows if x['tested']))

# --- Hist OOS Brier calibration test (independent product vs correlation-adjusted shift)
log('hist OOS Brier calibration')
# Use aggregated relation cells only (level A) accumulated in h_acc
# For each agg relation cell: per-game sums n,both,fprod,fprod2,both_fprod; folds=season
# Compute leave-one-fold-out shift b = (sum_(train)(both - fprod)) / n_train, shrink k=20
# Brier_indep = (both - 2*both_fprod + fprod2)/n
# Brier_adj = (both - 2*both_fprod + fprod2) - 2*b*fprod(a)? formula using sum(y-q)=both-fprod
#   sum(y-(q+b))^2 = sum(y-q)^2 - 2b*sum(y-q) + n*b^2
# per game contribution for each cell; sum across cells per game; cluster by game.
def oos_brier_calibration(acc, clusters_fold, cell_filter, shrink_k=20,
                          q_slot=5, q2_slot=8, yq_slot=9):
    """Leave-one-fold-out shift-adjusted Brier vs independence for pairs.
    q_slot=q product (fair=5 or ask=4), q2_slot=sum q^2, yq_slot=sum y*q.
    """
    game_diff = {}  # game -> [n_pairs, sum_brier_indep, sum_brier_adj]
    for key, cdict in acc.d.items():
        if not cell_filter(key):
            continue
        clusters = list(cdict.keys())
        arr = np.stack([cdict[c] for c in clusters])
        folds = np.array([clusters_fold.get(c, -1) for c in clusters])
        for f in np.unique(folds):
            if f < 0:
                continue
            train = folds != f
            if train.sum() == 0:
                continue
            n_tr = arr[train, 0].sum()
            b_tr = (arr[train, 1].sum() - arr[train, q_slot].sum()) / max(n_tr, 1)
            b_use = b_tr * (n_tr / (n_tr + shrink_k))
            test = folds == f
            for c, row in zip(np.array(clusters)[test], arr[test]):
                n = row[0]; both = row[1]; qv = row[q_slot]; q2v = row[q2_slot]; yqv = row[yq_slot]
                bi = both - 2 * yqv + q2v
                ba = bi - 2 * b_use * (both - qv) + n * b_use * b_use
                gd = game_diff.setdefault(c, [0.0, 0.0, 0.0])
                gd[0] += n; gd[1] += bi; gd[2] += ba
    if not game_diff:
        return dict(n=0, brier_indep=np.nan, brier_adj=np.nan, improvement=np.nan, p=np.nan)
    arrg = np.array(list(game_diff.values()))
    n = arrg[:, 0].sum()
    bi = arrg[:, 1].sum() / n
    ba = arrg[:, 2].sum() / n
    _, _, _, p = cluster_ratio(arrg[:, 0], arrg[:, 1] - arrg[:, 2])
    return dict(n=int(n), brier_indep=float(bi), brier_adj=float(ba),
                improvement=float(bi - ba), p=float(p))

# cell_filter: aggregate level keys (no '|')
hist_agg_rows = [x for x in h_rows if x['hypothesis'] == 'edge_vs_price_product' and '|' not in x['rule']]
hist_cal = oos_brier_calibration(h_acc, h_cluster_fold,
                                 lambda key: '|' not in key and len(h_acc.d[key]) >= 20, shrink_k=20,
                                 q_slot=5, q2_slot=8, yq_slot=9)
hist_cal_by_rel = {}
for rk in ['same_game_diff_player_same_side','same_game_diff_player_opp_side',
           'same_player_diff_market_same_side','same_player_diff_market_opp_side',
           'same_player_same_market_opp_side']:
    hist_cal_by_rel[rk] = oos_brier_calibration(h_acc, h_cluster_fold,
                                 lambda key, rk=rk: key == rk, shrink_k=20,
                                 q_slot=5, q2_slot=8, yq_slot=9)
log('hist OOS Brier', hist_cal)
ledger.append(dict(sport='NFL', universe='hist', family='calibration', rule='OOS_Brier_independence_vs_correlation_adjusted_agg_relations',
                   hypothesis='brier_improvement', n=hist_cal['n'], n_games=len(set(h_cluster_date.values())), n_dates=0,
                   hit=np.nan, price=np.nan, edge=hist_cal['improvement'], p=hist_cal['p'],
                   fold_pass='n/a', direction='ADJ_BETTER' if hist_cal['improvement'] > 0 else 'ADJ_WORSE',
                   tested=True, tested_groups=len(hist_agg_rows), brier_indep=hist_cal['brier_indep'],
                   brier_adj=hist_cal['brier_adj']))
# Kalshi OOS Brier calibration on ask products (aggregate relation cells)
kalshi_cal = oos_brier_calibration(k_acc, k_cluster_fold_map,
                                   lambda key: '|' not in key and len(k_acc.d[key]) >= 10, shrink_k=20,
                                   q_slot=4, q2_slot=6, yq_slot=7)
kalshi_cal_by_rel = {}
for rk in ['same_player_diff_stat_same_side','same_player_diff_stat_opp_side',
           'same_player_same_stat_same_side','same_player_same_stat_opp_side',
           'same_team_diff_player_same_side','same_team_diff_player_opp_side',
           'opponent_same_side','opponent_opp_side']:
    kalshi_cal_by_rel[rk] = oos_brier_calibration(k_acc, k_cluster_fold_map,
                                 lambda key, rk=rk: key == rk, shrink_k=20,
                                 q_slot=4, q2_slot=6, yq_slot=7)
log('kalshi OOS Brier', kalshi_cal)
ledger.append(dict(sport='NFL', universe='kalshi85', family='calibration', rule='OOS_Brier_independence_vs_correlation_adjusted_agg_relations_ask_products',
                   hypothesis='brier_improvement', n=kalshi_cal['n'], n_games=111, n_dates=41,
                   hit=np.nan, price=np.nan, edge=kalshi_cal['improvement'], p=kalshi_cal['p'],
                   fold_pass='n/a', direction='ADJ_BETTER' if kalshi_cal['improvement'] > 0 else 'ADJ_WORSE',
                   tested=True, brier_indep=kalshi_cal['brier_indep'], brier_adj=kalshi_cal['brier_adj']))

# ================================================================ 3) REAL DISTINCT LEGS (discovery + holdout)
log('real distinct legs discovery')
r_disc = r[r['is_holdout'] == 0].copy().reset_index(drop=True)
r_hold = r[r['is_holdout'] == 1].copy().reset_index(drop=True)
# ensure dates and folds on discovery
r_disc['placed_date'] = r_disc['placed_date'].astype(str)
r_dates = sorted(r_disc['placed_date'].unique())
r_fold_map = date_folds_center(r_disc['placed_date'].values, 3)
r_disc['fold'] = r_disc['placed_date'].map(r_fold_map).astype(int)
# flags on ALL nfl real rows (for holdout reuse) based on ticket legs within NFL subset
def add_ticket_flags(df_all):
    df_all = df_all.copy()
    for c in ['same_player_coleg','same_game_any_coleg','same_game_diff_player_coleg','same_game_same_side_coleg','same_game_opp_side_coleg','cross_game_only_ticket','single_nfl_leg_ticket']:
        df_all[c] = False
    df_all['player_s'] = df_all['player'].fillna('').astype(str)
    df_all['is_player'] = df_all['player_s'].str.len() > 0
    df_all['ticket_s'] = df_all['ticket'].astype(str)
    df_all['game_s'] = df_all['game_key'].fillna('').astype(str)
    df_all['side_s'] = df_all['side'].fillna('').astype(str)
    # per ticket counts
    tc = df_all.groupby('ticket_s')['market_ticker'].transform('size')
    df_all['n_nfl_legs_ticket'] = tc
    # same player in ticket
    sp = df_all[df_all.is_player].groupby(['ticket_s','player_s'])['market_ticker'].transform('size')
    tmp_sp = pd.Series(0, index=df_all.index)
    tmp_sp.loc[sp.index] = (sp.values >= 2).astype(int)
    # but transform index maps rows; better group flag
    def has_pair_mask(group_cols, cond_extra=None):
        x = df_all.copy()
        if cond_extra is not None:
            x = x[cond_extra]
        sizes = x.groupby(group_cols)['market_ticker'].transform('size')
        idx = sizes[sizes >= 2].index
        out = pd.Series(False, index=df_all.index)
        out.loc[idx] = True
        return out
    df_all['same_player_coleg'] = has_pair_mask(['ticket_s','player_s'], df_all.is_player)
    # same game any coleg (different leg)
    df_all['same_game_any_coleg'] = has_pair_mask(['ticket_s','game_s'], df_all.game_s.str.len() > 0)
    # same game diff player
    df_all['same_game_diff_player_coleg'] = False
    x = df_all[df_all.game_s.str.len() > 0]
    # mark groups with >=2 legs that are not all same player (if both same player only, not diff player)
    gcount = x.groupby(['ticket_s','game_s'])['market_ticker'].transform('size')
    player_nunique = x.groupby(['ticket_s','game_s'])['player_s'].transform('nunique')
    mask_diff = (gcount >= 2) & (player_nunique >= 2)
    df_all.loc[x.index[mask_diff.values], 'same_game_diff_player_coleg'] = True
    # same game same side / opp side
    x['side_s'] = df_all.loc[x.index, 'side_s']
    gs = x.groupby(['ticket_s','game_s','side_s'])['market_ticker'].transform('size')
    same_side_flag = pd.Series(False, index=df_all.index)
    same_side_flag.loc[gs[gs >= 2].index] = True
    df_all['same_game_same_side_coleg'] = False
    df_all.loc[x.index[same_side_flag.loc[x.index].values], 'same_game_same_side_coleg'] = True
    # opp side: same game has both sides among legs
    g_side_n = x.groupby(['ticket_s','game_s'])['side_s'].transform('nunique')
    opp_flag = (gcount >= 2) & (g_side_n >= 2)
    df_all.loc[x.index[opp_flag.values], 'same_game_opp_side_coleg'] = True
    # cross-game only ticket (>=2 NFL legs all distinct games, and no same game)
    ngames = df_all[df_all.game_s.str.len() > 0].groupby('ticket_s')['game_s'].transform('nunique')
    df_all['n_games_ticket'] = ngames.reindex(df_all.index).fillna(0)
    df_all['cross_game_only_ticket'] = (df_all['n_nfl_legs_ticket'] >= 2) & (df_all['n_games_ticket'] == df_all['n_nfl_legs_ticket'])
    df_all['single_nfl_leg_ticket'] = df_all['n_nfl_legs_ticket'] == 1
    for c in ['same_player_coleg','same_game_any_coleg','same_game_diff_player_coleg','same_game_same_side_coleg','same_game_opp_side_coleg','cross_game_only_ticket','single_nfl_leg_ticket']:
        df_all[c] = df_all[c].fillna(False).astype(bool)
    return df_all

r_all = add_ticket_flags(r)
r_disc = r_all[r_all['is_holdout'] == 0].copy().reset_index(drop=True)
r_hold = r_all[r_all['is_holdout'] == 1].copy().reset_index(drop=True)
r_disc['fold'] = r_disc['placed_date'].astype(str).map(r_fold_map).astype(int)
r_disc['hit'] = (r_disc['hit'] > 0.5).astype(float)
r_disc['price'] = r_disc['price'].astype(float)
r_disc['slate_date_col'] = r_disc['placed_date']
# Universe: 80-95 price band (same U1 band as prior lane)
r_disc_u = r_disc[(r_disc['price'] >= 0.80) & (r_disc['price'] <= 0.95)].copy().reset_index(drop=True)
r_hold_u = r_hold[(r_hold['price'] >= 0.80) & (r_hold['price'] <= 0.95)].copy().reset_index(drop=True)
r_hold_u['hit'] = (r_hold_u['hit'] > 0.5).astype(float)
r_hold_u['price'] = r_hold_u['price'].astype(float)
log('real discovery rows', len(r_disc), 'band80_95', len(r_disc_u), 'holdout', len(r_hold), 'band80_95', len(r_hold_u))

r_leg_masks = {
    'same_player_coleg': lambda d: d['same_player_coleg'],
    'same_game_diff_player_coleg': lambda d: d['same_game_diff_player_coleg'],
    'same_game_any_coleg': lambda d: d['same_game_any_coleg'],
    'same_game_same_side_coleg': lambda d: d['same_game_same_side_coleg'],
    'same_game_opp_side_coleg': lambda d: d['same_game_opp_side_coleg'],
    'cross_game_only_ticket': lambda d: d['cross_game_only_ticket'],
    'single_nfl_leg_ticket': lambda d: d['single_nfl_leg_ticket'],
    'same_player_coleg_and_price85': lambda d: d['same_player_coleg'] & (d['price'] >= 0.85),
    'same_game_any_coleg_and_price85': lambda d: d['same_game_any_coleg'] & (d['price'] >= 0.85),
}
r_leg_rows = {}
for name, fn in r_leg_masks.items():
    row = leg_test_row(fn(r_disc_u), r_disc_u, name, 'real_distinct', 'per_leg', 'price', 'hit',
                       'game_key', 'fold', min_n=20, min_games=5, min_fold_n=3)
    row['sport'] = 'NFL'; row['tested'] = True
    r_leg_rows[name] = row
    ledger.append(row)

# --- real distinct pair rules (within-ticket NFL pairs, discovery)
log('real distinct pair rules')
def build_real_pairs(df, band=None):
    pairs = []
    for ticket, g in df.groupby('ticket', sort=False):
        recs = g.to_dict('records')
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                if a['market_ticker'] == b['market_ticker']:
                    continue
                if band is not None:
                    if not (band[0] <= float(a['price']) <= band[1] and band[0] <= float(b['price']) <= band[1]):
                        continue
                same_p = bool(str(a.get('player') or '').strip() and str(a.get('player') or '').strip() == str(b.get('player') or '').strip())
                same_g = bool(str(a.get('game_key') or '') and str(a.get('game_key')) == str(b.get('game_key')))
                if same_p:
                    rel = 'same_player'
                elif same_g:
                    rel = 'same_game_diff_player'
                else:
                    rel = 'cross_game'
                same_s = str(a.get('side')) == str(b.get('side'))
                pairs.append(dict(ticket=ticket, date=str(a.get('placed_date')), game=str(a.get('game_key')),
                                  rel=rel, side_same=same_s,
                                  h1=float(a['hit']), h2=float(b['hit']),
                                  a1=float(a['price']), a2=float(b['price']),
                                  fold=int(x_fold_map.get(str(a.get('placed_date')), -1))))
    return pd.DataFrame(pairs)

# Need fold map for holdout too; folds defined from discovery dates only for scoring; holdout fold -1
x_fold_map = r_fold_map
P_real = build_real_pairs(r_disc, band=None) if len(r_disc) else pd.DataFrame()
P_real_band = build_real_pairs(r_disc, band=(0.80, 0.95)) if len(r_disc) else pd.DataFrame()

def pair_df_to_rows(P, rule_fn, universe, family, bname, min_n=30, min_games=8, min_fold_n=5):
    rows = []
    if len(P) == 0:
        return rows
    P['rule'] = rule_fn(P)
    for rule, g in P.groupby('rule'):
        n = len(g); games = g['game'].nunique(); dates = g['date'].nunique()
        both = (g['h1'].values * g['h2'].values)
        aprod = g['a1'].values * g['a2'].values
        joint = both.mean(); ap_m = aprod.mean(); edge = joint - ap_m
        # cluster by ticket
        gb = pd.DataFrame({'t': g['ticket'].values, 'n': 1.0, 'd': both - aprod})
        agg = gb.groupby('t').agg(n=('n','sum'), d=('d','sum'))
        _, _, _, p = cluster_ratio(agg['n'].values, agg['d'].values)
        phi = phi_from_sums(n, both.sum(), g['h1'].sum(), g['h2'].sum())
        fold_edges = {}; fold_n = {}
        for f, gf in g.groupby('fold'):
            nf = len(gf); fold_n[f] = nf
            fold_edges[f] = (gf['h1'].values * gf['h2'].values).mean() - (gf['a1'].values * gf['a2'].values).mean()
        valid = [f for f in fold_edges if f >= 0 and fold_n[f] >= min_fold_n]
        sign = 1 if edge > 0 else -1
        fp = sum(1 for f in valid if (fold_edges[f] > 0) == (sign > 0) and fold_edges[f] != 0)
        rows.append(dict(sport='NFL', universe=universe, family=family, rule=f'{bname}:{rule}',
                         hypothesis='edge_vs_price_product', n=n, n_games=int(games), n_dates=int(dates),
                         joint=float(joint), hit=float(joint), price=float(ap_m), edge=float(edge),
                         phi=float(phi), p=p,
                         fold_edges=json.dumps({int(k) if k>=0 else str(k): round(v,4) for k,v in fold_edges.items()}),
                         fold_pass=f'{fp}/{len(valid)}' if valid else '0/0', fold_valid=len(valid), fold_pass_n=fp,
                         direction='KEEP' if edge > 0 else 'AVOID', min_n=min_n, min_games=min_games,
                         min_fold_n=min_fold_n, tested=bool(n >= min_n and games >= min_games)))
    return rows

def real_rule_fn(P):
    rel = P['rel'].values; ss = P['side_same'].values
    out = np.where(rel == 'same_player', 'same_player_all',
          np.where(rel == 'same_game_diff_player', 'same_game_diff_player_all', 'cross_game_all'))
    # side-split rules
    out2 = np.where(rel == 'same_player', np.where(ss, 'same_player_same_side', 'same_player_opp_side'),
           np.where(rel == 'same_game_diff_player',
                    np.where(ss, 'same_game_diff_player_same_side', 'same_game_diff_player_opp_side'),
                    np.where(ss, 'cross_game_same_side', 'cross_game_opp_side')))
    return out2

r_pair_rows = pair_df_to_rows(P_real, real_rule_fn, 'real_distinct', 'pair', 'allprices',
                              min_n=30, min_games=8, min_fold_n=5)
# also add aggregate rules manually from P_real
for agg_name, mask in [('same_player_all', P_real['rel'].eq('same_player')),
                       ('same_game_diff_player_all', P_real['rel'].eq('same_game_diff_player')),
                       ('cross_game_all', P_real['rel'].eq('cross_game')),
                       ('all_within_ticket_pairs', pd.Series(True, index=P_real.index))]:
    if len(P_real) == 0: continue
    g = P_real[mask]
    if len(g) == 0: continue
    n=len(g); both=(g['h1'].values*g['h2'].values); ap=g['a1'].values*g['a2'].values
    edge=both.mean()-ap.mean()
    gb=pd.DataFrame({'t':g['ticket'].values,'n':1.0,'d':both-ap}).groupby('t').agg({'n':'sum','d':'sum'})
    _,_,_,p=cluster_ratio(gb['n'].values,gb['d'].values)
    fold_edges={}; fold_n={}
    for f,gf in g.groupby('fold'):
        fold_n[f]=len(gf); fold_edges[f]=(gf['h1'].values*gf['h2'].values).mean()-(gf['a1'].values*gf['a2'].values).mean()
    valid=[f for f in fold_edges if f>=0 and fold_n[f]>=5]
    sign=1 if edge>0 else -1
    fp=sum(1 for f in valid if (fold_edges[f]>0)==(sign>0) and fold_edges[f]!=0)
    r_pair_rows.append(dict(sport='NFL', universe='real_distinct', family='pair', rule=f'allprices:{agg_name}',
        hypothesis='edge_vs_price_product', n=n, n_games=int(g['game'].nunique()), n_dates=int(g['date'].nunique()),
        joint=float(both.mean()), hit=float(both.mean()), price=float(ap.mean()), edge=float(edge),
        phi=float(phi_from_sums(n,both.sum(),g['h1'].sum(),g['h2'].sum())), p=p,
        fold_edges=json.dumps({int(k) if k>=0 else str(k): round(v,4) for k,v in fold_edges.items()}),
        fold_pass=f'{fp}/{len(valid)}' if valid else '0/0', fold_valid=len(valid), fold_pass_n=fp,
        direction='KEEP' if edge>0 else 'AVOID', min_n=30, min_games=8, min_fold_n=5,
        tested=bool(n>=30 and g['game'].nunique()>=8)))
# band 80-95 pairs
r_pair_rows_band = pair_df_to_rows(P_real_band, real_rule_fn, 'real_distinct', 'pair', 'band80_95',
                                   min_n=30, min_games=8, min_fold_n=5)
r_pair_rows += r_pair_rows_band
ledger.extend(r_pair_rows)
log('real pair rows', len(r_pair_rows))

# ================================================================ 4) REAL COMBO leg_grades NFL pairs (all discovery; no holdout)
log('parsing real_kalshi_combos.jsonl for leg_grades NFL pairs and receipts')
with open(ROOT / 'data/real_kalshi_combos.jsonl') as f:
    combo_recs = [json.loads(l) for l in f]
MONTHS = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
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
    t = (str(l.get('ticker') or l.get('market_ticker') or l.get('event_ticker') or '')).upper()
    return 'nfl' if 'NFL' in t else 'other'
def leg_ask_any(l):
    for k in ('side_ask','yes_ask','ask','live_ask','price'):
        v = l.get(k)
        if v is not None:
            try:
                v = float(v)
                if 0 < v < 1:
                    return v
            except Exception:
                pass
    if str(l.get('side','yes')).lower() == 'no':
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
    for k in ('event_ticker','game_key','game','event'):
        v = l.get(k)
        if v:
            return str(v)
    t = str(l.get('market_ticker') or l.get('ticker') or '')
    p = t.split('-')
    return p[1] if len(p) > 1 else t
def leg_series(l):
    s = l.get('series')
    if s:
        return str(s).upper()
    return str(l.get('market_ticker') or l.get('ticker') or '').split('-')[0].upper()
def leg_player_code(l):
    for k in ('player','name'):
        v = l.get(k)
        if v:
            return str(v).strip().lower()
    p = str(l.get('market_ticker') or l.get('ticker') or '').split('-')
    if len(p) >= 3 and any(x in p[0].upper() for x in ['REC','RSH','PASS','TD','RUSH','RECEPT']):
        return p[2].upper()
    return ''

# 4a. leg_grades NFL legs with outcomes
lg_legs = []
for d in combo_recs:
    if d.get('row_type') != 'leg_grades':
        continue
    legs = d.get('legs') or []
    nl = [l for l in legs if str(l.get('sport')) == 'nfl']
    if len(nl) < 2:
        continue
    dates = [pdate_from_ticker(l.get('market_ticker')) for l in legs]
    dates = [x for x in dates if x]
    row_date = max(dates) if dates else None
    hold = bool(row_date and row_date >= HOLDOUT_START)
    for l in nl:
        if l.get('outcome') not in ('hit', 'miss'):
            continue
        lg_legs.append(dict(ticket=str(d.get('ticker')), date=row_date, holdout=hold,
                            ticker=str(l.get('market_ticker')), series=leg_series(l),
                            side=str(l.get('side')), ask=l.get('side_ask'),
                            hit=1.0 if l.get('outcome') == 'hit' else 0.0,
                            player=leg_player_code(l), event=leg_event(l)))
df_lg = pd.DataFrame(lg_legs)
log('leg_grades NFL legs', len(df_lg), 'tickets', df_lg.ticket.nunique() if len(df_lg) else 0,
    'holdout', int(df_lg.holdout.sum()) if len(df_lg) else 0)

# Build pairs for discovery leg_grades and holdout separately
def build_combo_lg_pairs(df):
    rows = []
    for ticket, g in df.groupby('ticket', sort=False):
        recs = g.to_dict('records')
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                if a['ticker'] == b['ticker']:
                    continue
                same_p = bool(a['player'] and a['player'] == b['player'])
                same_g = bool(a['event'] and a['event'] == b['event'])
                if same_p:
                    rel = 'same_player'
                elif same_g:
                    rel = 'same_game_diff_player'
                else:
                    rel = 'cross_game'
                same_s = a['side'] == b['side']
                p1 = a['ask']; p2 = b['ask']
                rows.append(dict(ticket=ticket, game=ticket, date=a['date'], rel=rel, side_same=same_s,
                                 h1=a['hit'], h2=b['hit'], a1=p1 if p1 is not None else np.nan,
                                 a2=p2 if p2 is not None else np.nan,
                                 series_pair='+'.join(sorted([a['series'], b['series']]))))
    return pd.DataFrame(rows)

df_lg_disc = df_lg[df_lg.holdout == 0].copy() if len(df_lg) else df_lg
df_lg_hold = df_lg[df_lg.holdout == 1].copy() if len(df_lg) else df_lg
P_lg = build_combo_lg_pairs(df_lg_disc) if len(df_lg_disc) else pd.DataFrame()
if len(P_lg):
    # date folds on pair dates
    lg_fold_map = date_folds_center(P_lg['date'].values, 3)
    P_lg['fold'] = P_lg['date'].map(lg_fold_map).astype(int)
    P_lg = P_lg.dropna(subset=['a1','a2']).reset_index(drop=True)
    def lg_rule_fn(P):
        rel = P['rel'].values; ss = P['side_same'].values
        return np.where(rel == 'same_player', np.where(ss, 'same_player_same_side', 'same_player_opp_side'),
               np.where(rel == 'same_game_diff_player',
                        np.where(ss, 'same_game_diff_player_same_side', 'same_game_diff_player_opp_side'),
                        np.where(ss, 'cross_game_same_side', 'cross_game_opp_side')))
    lg_rows = pair_df_to_rows(P_lg, lg_rule_fn, 'real_combo_lg', 'pair', 'lg',
                              min_n=50, min_games=8, min_fold_n=10)
    # add aggregate rules
    for agg_name, mask in [('same_player_all', P_lg['rel'].eq('same_player')),
                           ('same_game_diff_player_all', P_lg['rel'].eq('same_game_diff_player')),
                           ('cross_game_all', P_lg['rel'].eq('cross_game'))]:
        g = P_lg[mask]
        if len(g) == 0: continue
        n=len(g); both=(g['h1'].values*g['h2'].values); ap=g['a1'].values*g['a2'].values
        edge=both.mean()-ap.mean()
        gb=pd.DataFrame({'t':g['ticket'].values,'n':1.0,'d':both-ap}).groupby('t').agg({'n':'sum','d':'sum'})
        _,_,_,p=cluster_ratio(gb['n'].values,gb['d'].values)
        fold_edges={}; fold_n={}
        for f,gf in g.groupby('fold'):
            fold_n[f]=len(gf); fold_edges[f]=(gf['h1'].values*gf['h2'].values).mean()-(gf['a1'].values*gf['a2'].values).mean()
        valid=[f for f in fold_edges if fold_n[f]>=10]
        sign=1 if edge>0 else -1
        fp=sum(1 for f in valid if (fold_edges[f]>0)==(sign>0) and fold_edges[f]!=0)
        lg_rows.append(dict(sport='NFL', universe='real_combo_lg', family='pair', rule=f'lg:{agg_name}',
            hypothesis='edge_vs_price_product', n=n, n_games=int(g['ticket'].nunique()), n_dates=int(g['date'].nunique()),
            joint=float(both.mean()), hit=float(both.mean()), price=float(ap.mean()), edge=float(edge),
            phi=float(phi_from_sums(n,both.sum(),g['h1'].sum(),g['h2'].sum())), p=p,
            fold_edges=json.dumps({int(k): round(v,4) for k,v in fold_edges.items()}),
            fold_pass=f'{fp}/{len(valid)}' if valid else '0/0', fold_valid=len(valid), fold_pass_n=fp,
            direction='KEEP' if edge>0 else 'AVOID', min_n=50, min_games=8, min_fold_n=10,
            tested=bool(n>=50 and g['ticket'].nunique()>=8)))
    ledger.extend(lg_rows)
    log('combo lg pair rows', len(lg_rows))
else:
    lg_rows = []

# 4b. Receipts (posted product vs fill price; NFL leg correlation structure)
log('parsing combo receipts')
def receipt_row_date(d, legs):
    sd = d.get('slate_date')
    pd_ = d.get('placed_at') or d.get('placed') or d.get('ts_pt')
    pd_ = str(pd_)[:10] if pd_ and str(pd_)[:4].isdigit() else None
    td = [pdate_from_ticker(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs]
    td = [x for x in td if x]
    return sd, pd_, (max(td) if td else None)

receipts = []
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
    sd, pd_, tdmax = receipt_row_date(d, legs)
    row_date = sd or pd_ or tdmax
    hold = bool((sd and sd >= HOLDOUT_START) or (pd_ and pd_ >= HOLDOUT_START) or (row_date and row_date >= HOLDOUT_START))
    nfl_legs = [l for l, s in zip(legs, sp) if s == 'nfl']
    # fill multiplier gross of fees
    payout = d.get('payout') or d.get('max_payout') or d.get('contracts')
    cost = d.get('cost')
    fee = d.get('fee')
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
    # NFL leg structure
    ev = [leg_event(l) for l in nfl_legs]
    pl = [leg_player_code(l) for l in nfl_legs]
    sg_pairs = sum(1 for i in range(len(ev)) for j in range(i+1, len(ev)) if ev[i] and ev[i] == ev[j])
    sp_pairs = sum(1 for i in range(len(pl)) for j in range(i+1, len(pl)) if pl[i] and pl[i] == pl[j])
    npairs = len(nfl_legs) * (len(nfl_legs) - 1) // 2
    receipts.append(dict(ticket=d.get('id') or d.get('ticket_id') or d.get('ticker'),
                         row_date=row_date, holdout=hold, mode=d.get('mode'),
                         n_legs=len(legs), n_nfl=len(nfl_legs),
                         all_nfl=all(s == 'nfl' for s in sp),
                         posted_mult=pm, fill_mult=fill_mult, ratio_raw=ratio,
                         has_same_game=bool(sg_pairs > 0), has_same_player=bool(sp_pairs > 0),
                         sg_pairs=sg_pairs, sp_pairs=sp_pairs, npairs=npairs))
dfR = pd.DataFrame(receipts)
R_disc = dfR[~dfR.holdout].copy() if len(dfR) else dfR
R_hold = dfR[dfR.holdout].copy() if len(dfR) else dfR
log('receipts NFL', len(dfR), 'discovery', len(R_disc), 'holdout', len(R_hold),
    'ratio nonnull disc', int(R_disc.ratio_raw.notna().sum()) if len(R_disc) else 0)

# Pricing tests on receipts (discovery)
def boot_diff_ratio(a, b, nboot=2000, seed=20261230):
    """Difference in mean log ratio a - b, bootstrap by ticket (independent)."""
    rng = np.random.default_rng(seed)
    a = np.asarray(a, float); b = np.asarray(b, float)
    a = a[np.isfinite(a) & (a > 0)]; b = b[np.isfinite(b) & (b > 0)]
    if len(a) < 3 or len(b) < 3:
        return np.nan, np.nan, np.nan, len(a), len(b)
    la = np.log(a); lb = np.log(b)
    point = la.mean() - lb.mean()
    bs = []
    for _ in range(nboot):
        bs.append(rng.choice(la, len(la), replace=True).mean() - rng.choice(lb, len(lb), replace=True).mean())
    bs = np.array(bs)
    # two-sided bootstrap p: 2*min(P(bs<=0), P(bs>=0))
    p = 2 * min((bs <= 0).mean(), (bs >= 0).mean())
    return float(point), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975)), len(a), len(b)

def boot_mean_test_one(a, nboot=2000, seed=20261230):
    rng = np.random.default_rng(seed)
    a = np.asarray(a, float); a = a[np.isfinite(a) & (a > 0)]
    if len(a) < 3:
        return np.nan, np.nan, np.nan, len(a)
    la = np.log(a)
    bs = np.array([rng.choice(la, len(la), replace=True).mean() for _ in range(nboot)])
    p = 2 * min((bs <= 0).mean(), (bs >= 0).mean())
    return float(la.mean()), float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975)), len(a)

R_disc_ok = R_disc[R_disc.ratio_raw.notna()].copy() if len(R_disc) else R_disc
pricing_rows = []
if len(R_disc_ok):
    # overall ratio < 0 (log ratio < 0 => fill mult below posted product)
    point, lo, hi, n = boot_mean_test_one(R_disc_ok.ratio_raw.values)
    pricing_rows.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_ratio',
        rule='fill_mult_over_posted_product_lt_1_(NFL_involving_receipts)',
        hypothesis='pricing_not_independent_product', n=n, n_games=int(R_disc_ok['row_date'].nunique()),
        n_dates=int(R_disc_ok['row_date'].nunique()), edge=point, p=(0.0 if (lo < 0 < hi) == False and point != 0 else np.nan),
        ci_lo=lo, ci_hi=hi, median_ratio=float(np.median(R_disc_ok.ratio_raw)),
        mean_ratio=float(R_disc_ok.ratio_raw.mean()), tested=True,
        fold_pass='n/a', direction='FILL_BELOW_POSTED' if point < 0 else 'FILL_ABOVE_POSTED'))
    # from bootstrap p we need actual p; recompute properly
    # group differences: same_game present vs absent; same_player present vs absent; same_game_player vs cross-game/no same_player
    groups = [
        ('same_game_NFL_present_vs_absent', R_disc_ok[R_disc_ok.has_same_game].ratio_raw.values, R_disc_ok[~R_disc_ok.has_same_game].ratio_raw.values),
        ('same_player_NFL_present_vs_absent', R_disc_ok[R_disc_ok.has_same_player].ratio_raw.values, R_disc_ok[~R_disc_ok.has_same_player].ratio_raw.values),
        ('same_game_and_player_vs_cross_game_no_same_player',
         R_disc_ok[R_disc_ok.has_same_game & R_disc_ok.has_same_player].ratio_raw.values,
         R_disc_ok[(~R_disc_ok.has_same_game) & (~R_disc_ok.has_same_player)].ratio_raw.values),
        ('same_game_no_player_vs_cross_game_no_same_player',
         R_disc_ok[R_disc_ok.has_same_game & (~R_disc_ok.has_same_player)].ratio_raw.values,
         R_disc_ok[(~R_disc_ok.has_same_game) & (~R_disc_ok.has_same_player)].ratio_raw.values),
    ]
    for name, a, b in groups:
        point, lo, hi, na, nb = boot_diff_ratio(a, b)
        # recompute p accurately from bootstrap already returned not; redo
        rng = np.random.default_rng(20261230)
        aa = np.log(a[np.isfinite(a) & (a > 0)]); bb = np.log(b[np.isfinite(b) & (b > 0)])
        p = np.nan
        if len(aa) >= 3 and len(bb) >= 3:
            bs = np.array([rng.choice(aa, len(aa), replace=True).mean() - rng.choice(bb, len(bb), replace=True).mean() for _ in range(2000)])
            p = 2 * min((bs <= 0).mean(), (bs >= 0).mean())
        pricing_rows.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_ratio',
            rule=f'log_ratio_diff:{name}', hypothesis='correlation_predicted_in_fill_price',
            n=int(na + nb), n_games=int(R_disc_ok['row_date'].nunique()), n_dates=int(R_disc_ok['row_date'].nunique()),
            edge=point, p=p, ci_lo=lo, ci_hi=hi, tested=True,
            fold_pass='n/a', direction='CORRELATED_LOWER_FILL_MULT' if point < 0 else 'CORRELATED_HIGHER_FILL_MULT'))
# fix first row p from bootstrap: recompute once
if pricing_rows:
    a = R_disc_ok.ratio_raw.values
    rng = np.random.default_rng(20261230)
    la = np.log(a); bs = np.array([rng.choice(la, len(la), replace=True).mean() for _ in range(2000)])
    pricing_rows[0]['p'] = float(2 * min((bs <= 0).mean(), (bs >= 0).mean()))
pricing_reg = {}
if len(R_disc_ok) >= 15:
    # OLS: log(ratio) ~ 1 + log(n_legs) + has_same_game + has_same_player + frac_nfl
    X = np.column_stack([
        np.ones(len(R_disc_ok)),
        np.log(R_disc_ok['n_legs'].astype(float).values),
        R_disc_ok['has_same_game'].astype(float).values,
        R_disc_ok['has_same_player'].astype(float).values,
        (R_disc_ok['n_nfl'].astype(float).values / np.maximum(R_disc_ok['n_legs'].astype(float).values, 1)),
    ])
    y = np.log(R_disc_ok['ratio_raw'].astype(float).values)
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    rng = np.random.default_rng(20261230)
    bs = []
    for _ in range(1000):
        idx = rng.integers(0, len(y), len(y))
        try:
            bs.append(np.linalg.lstsq(X[idx], y[idx], rcond=None)[0])
        except Exception:
            pass
    bs = np.array(bs)
    names = ['intercept','log_n_legs','has_same_game','has_same_player','frac_nfl']
    pricing_reg = {}
    for j, nm in enumerate(names):
        est = float(coef[j])
        se = float(bs[:, j].std(ddof=1)) if len(bs) > 10 else np.nan
        p = float(2 * min((bs[:, j] <= 0).mean(), (bs[:, j] >= 0).mean())) if len(bs) > 10 else np.nan
        pricing_reg[nm] = dict(coef=est, se=se, p=p)
    for nm in ['has_same_game','has_same_player','log_n_legs']:
        est = pricing_reg[nm]['coef']; pp = pricing_reg[nm]['p']
        pricing_rows.append(dict(sport='NFL', universe='real_combo_receipts', family='pricing_regression',
            rule=f'OLS_log_ratio:{nm}', hypothesis='correlation_predicted_in_fill_price_controlled',
            n=int(len(y)), n_games=int(R_disc_ok['row_date'].nunique()), n_dates=int(R_disc_ok['row_date'].nunique()),
            edge=est, p=pp, ci_lo=est - 1.96 * pricing_reg[nm]['se'] if np.isfinite(pricing_reg[nm]['se']) else np.nan,
            ci_hi=est + 1.96 * pricing_reg[nm]['se'] if np.isfinite(pricing_reg[nm]['se']) else np.nan,
            tested=True, fold_pass='n/a',
            direction='NEGATIVE_COEF' if est < 0 else 'POSITIVE_COEF'))
for row in pricing_rows:
    row['min_n'] = 10; row['min_games'] = 3; row['min_fold_n'] = 3
    ledger.append(row)
log('pricing rows', len(pricing_rows), 'reg', {k: round(v['coef'], 3) for k, v in pricing_reg.items()})

# ================================================================ 5) MULTIPLE TESTING / FROZEN / HOLDOUT
log('multiple testing and verdicts')
L = pd.DataFrame(ledger)
if 'tested' not in L.columns:
    L['tested'] = True
L['tested'] = L['tested'].fillna(True).astype(bool)
# For rows with p nan but tested True (e.g., short sample), exclude from BH
finite_p = L['tested'] & np.isfinite(L['p'].astype(float))
pvals = L['p'].astype(float).values
bh_mask = np.zeros(len(L), dtype=bool)
if finite_p.sum() > 0:
    sub = bh(pvals[finite_p], q=0.10)
    idx = np.where(finite_p)[0]
    bh_mask[idx[sub]] = True
m_tests = int(finite_p.sum())
bonf_thresh_10 = 0.10 / max(m_tests, 1)
bonf_thresh_05 = 0.05 / max(m_tests, 1)
L['bh_pass'] = bh_mask
L['bonf_pass_10'] = finite_p & (pvals <= bonf_thresh_10)
L['bonf_pass_05'] = finite_p & (pvals <= bonf_thresh_05)

def qualify(row):
    if not bool(row.get('tested', True)):
        return False, 'untested'
    n = row.get('n', 0) or 0
    games = row.get('n_games', 0) or 0
    min_n = row.get('min_n', 0) or 0
    min_g = row.get('min_games', 0) or 0
    if n < min_n:
        return False, f'n<{int(min_n)}'
    if games < min_g:
        return False, f'games<{int(min_g)}'
    if not bool(row.get('bh_pass', False)):
        return False, 'BH_fail'
    if row.get('fold_pass', '0/0') in ('n/a', '', '0/0'):
        return False, 'fold_unavailable'
    try:
        fp = int(str(row['fold_pass']).split('/')[0]); fv = int(str(row['fold_pass']).split('/')[1])
    except Exception:
        return False, 'fold_parse'
    if fv < 2 or fp < 2:
        return False, 'fold_fail'
    return True, 'qualified'

quals = L.apply(lambda row: qualify(row), axis=1)
L['discovery_qualified'] = [q[0] for q in quals]
L['qual_reason'] = [q[1] for q in quals]
# fold_pass_n/valid fields for per_leg rows may be missing in csv? ensure
log('total ledger rows', len(L), 'tested', int(finite_p.sum()), 'BH pass', int(bh_mask.sum()),
    'Bonf10', int((L['bonf_pass_10']).sum()), 'qualified', int(L['discovery_qualified'].sum()))
log('qualified by universe', L[L.discovery_qualified].groupby('universe').size().to_dict())

# Holdout scoring: only frozen (discovery_qualified) rules in real_distinct, real_combo_lg, receipts; others INCONCLUSIVE/NOT CONFIRMED
# Predefine holdout evaluation for real_distinct leg rules and pair rules
def holdout_leg_eval(name, fn, df_hold):
    if len(df_hold) == 0:
        return dict(holdout_n=0, holdout_hit=np.nan, holdout_price=np.nan, holdout_edge=np.nan)
    x = df_hold.loc[fn(df_hold)]
    n = len(x)
    if n == 0:
        return dict(holdout_n=0, holdout_hit=np.nan, holdout_price=np.nan, holdout_edge=np.nan)
    hit = float((x['hit'] > 0.5).mean()); price = float(x['price'].mean())
    return dict(holdout_n=int(n), holdout_hit=hit, holdout_price=price, holdout_edge=hit - price)
def holdout_pair_eval(pair_rule_name, P_hold):
    if len(P_hold) == 0:
        return dict(holdout_n=0, holdout_joint=np.nan, holdout_price=np.nan, holdout_edge=np.nan)
    rules = real_rule_fn(P_hold) if pair_rule_name.startswith('allprices') else None
    # handle rules
    if pair_rule_name.startswith('allprices:'):
        sub = pair_rule_name.split(':', 1)[1]
        if sub == 'same_player_all':
            g = P_hold[P_hold['rel'] == 'same_player']
        elif sub == 'same_game_diff_player_all':
            g = P_hold[P_hold['rel'] == 'same_game_diff_player']
        elif sub == 'cross_game_all':
            g = P_hold[P_hold['rel'] == 'cross_game']
        elif sub == 'all_within_ticket_pairs':
            g = P_hold
        else:
            rel = P_hold['rel'].values; ss = P_hold['side_same'].values
            r2 = np.where(rel == 'same_player', np.where(ss, 'same_player_same_side', 'same_player_opp_side'),
                 np.where(rel == 'same_game_diff_player',
                          np.where(ss, 'same_game_diff_player_same_side', 'same_game_diff_player_opp_side'),
                          np.where(ss, 'cross_game_same_side', 'cross_game_opp_side')))
            g = P_hold[r2 == sub]
    else:
        g = P_hold.iloc[0:0]
    if len(g) == 0:
        return dict(holdout_n=0, holdout_joint=np.nan, holdout_price=np.nan, holdout_edge=np.nan)
    both = g['h1'].values * g['h2'].values; ap = g['a1'].values * g['a2'].values
    return dict(holdout_n=int(len(g)), holdout_joint=float(both.mean()), holdout_price=float(ap.mean()),
                holdout_edge=float(both.mean() - ap.mean()))

# Build holdout pairs
P_real_hold = build_real_pairs(r_hold, band=None) if len(r_hold) else pd.DataFrame()
P_real_hold_band = build_real_pairs(r_hold, band=(0.80, 0.95)) if len(r_hold) else pd.DataFrame()
if len(P_real_hold):
    P_real_hold['fold'] = -1
if len(P_real_hold_band):
    P_real_hold_band['fold'] = -1

# Add holdout columns default
for c in ['holdout_n','holdout_hit','holdout_price','holdout_edge','holdout_joint']:
    if c not in L.columns:
        L[c] = np.nan
# Score frozen real_distinct per-leg rules (all names in r_leg_masks that qualified)
for i, row in L.iterrows():
    if row['universe'] == 'real_distinct' and row['family'] == 'per_leg':
        name = row['rule']
        if bool(row['discovery_qualified']) and name in r_leg_masks:
            hres = holdout_leg_eval(name, r_leg_masks[name], r_hold_u)
            for col_name, v in hres.items():
                L.at[i, col_name] = v
    elif row['universe'] == 'real_distinct' and row['family'] == 'pair':
        rule = row['rule']
        if bool(row['discovery_qualified']):
            P_h = P_real_hold_band if rule.startswith('band80_95:') else P_real_hold
            sub = rule.split(':', 1)[1]
            # build holdout pair eval using allprices logic
            hres = holdout_pair_eval('allprices:' + sub, P_h)
            L.at[i, 'holdout_n'] = hres['holdout_n']
            L.at[i, 'holdout_joint'] = hres['holdout_joint']
            L.at[i, 'holdout_hit'] = hres['holdout_joint']
            L.at[i, 'holdout_price'] = hres['holdout_price']
            L.at[i, 'holdout_edge'] = hres['holdout_edge']
# For combo leg_grades / receipts, holdout rows are zero/none for combo_lg; receipts have holdout summary separately
# Compute receipt holdout summary (descriptive)
R_hold_ok = R_hold[R_hold.ratio_raw.notna()].copy() if len(R_hold) else R_hold
receipt_holdout_summary = {}
if len(R_hold_ok):
    receipt_holdout_summary = dict(
        n=int(len(R_hold_ok)), n_holdout_tickets=int(len(R_hold)),
        median_ratio=float(R_hold_ok.ratio_raw.median()),
        mean_ratio=float(R_hold_ok.ratio_raw.mean()),
        n_same_game=int(R_hold_ok.has_same_game.sum()),
        median_ratio_same_game=float(R_hold_ok.loc[R_hold_ok.has_same_game, 'ratio_raw'].median()) if R_hold_ok.has_same_game.any() else None,
        median_ratio_no_same_game=float(R_hold_ok.loc[~R_hold_ok.has_same_game, 'ratio_raw'].median()) if (~R_hold_ok.has_same_game).any() else None,
        median_ratio_same_player=float(R_hold_ok.loc[R_hold_ok.has_same_player, 'ratio_raw'].median()) if R_hold_ok.has_same_player.any() else None,
        median_ratio_no_same_player=float(R_hold_ok.loc[~R_hold_ok.has_same_player, 'ratio_raw'].median()) if (~R_hold_ok.has_same_player).any() else None,
    )
    if len(R_hold_ok) >= 15:
        Xh = np.column_stack([
            np.ones(len(R_hold_ok)),
            np.log(R_hold_ok['n_legs'].astype(float).values),
            R_hold_ok['has_same_game'].astype(float).values,
            R_hold_ok['has_same_player'].astype(float).values,
            (R_hold_ok['n_nfl'].astype(float).values / np.maximum(R_hold_ok['n_legs'].astype(float).values, 1)),
        ])
        yh = np.log(R_hold_ok['ratio_raw'].astype(float).values)
        try:
            coefh = np.linalg.lstsq(Xh, yh, rcond=None)[0]
            receipt_holdout_summary['ols_coef'] = {nm: float(coefh[j]) for j, nm in enumerate(['intercept','log_n_legs','has_same_game','has_same_player','frac_nfl'])}
        except Exception:
            receipt_holdout_summary['ols_coef'] = {}

# Assign verdicts
verdicts = []; reasons = []
for i, row in L.iterrows():
    dq = bool(row.get('discovery_qualified', False))
    hn = row.get('holdout_n', np.nan)
    hn = int(hn) if pd.notna(hn) else 0
    if row.get('hypothesis') == 'brier_improvement':
        verdicts.append('CONFIRMED' if (dq and hn >= 10) else ('INCONCLUSIVE' if dq else 'NOT CONFIRMED'))
        reasons.append('calibration test')
        continue
    if row['family'] in ('pricing_ratio','pricing_regression'):
        # receipts: discovery frozen? require qualified impossible (fold n/a); treat via discovery significance + holdout descriptive
        p_ok = bool(row.get('bh_pass', False)) or (row.get('p', 1) < 0.05)
        if p_ok and len(R_hold_ok) >= 10:
            rule_s = str(row['rule'])
            hols = receipt_holdout_summary.get('ols_coef', {}) if receipt_holdout_summary else {}
            same = None
            if 'same_game_NFL_present' in rule_s or 'OLS_log_ratio:has_same_game' in rule_s:
                if 'OLS' in rule_s:
                    if 'has_same_game' in hols:
                        same = ((hols['has_same_game'] < 0) == (row['edge'] < 0))
                else:
                    h_sg = receipt_holdout_summary.get('median_ratio_same_game'); h_no = receipt_holdout_summary.get('median_ratio_no_same_game')
                    same = (h_sg is not None and h_no is not None and (h_sg < h_no) == (row['edge'] < 0))
            elif 'same_player_NFL_present' in rule_s or 'OLS_log_ratio:has_same_player' in rule_s:
                if 'OLS' in rule_s:
                    if 'has_same_player' in hols:
                        same = ((hols['has_same_player'] < 0) == (row['edge'] < 0))
                else:
                    h_sg = receipt_holdout_summary.get('median_ratio_same_player'); h_no = receipt_holdout_summary.get('median_ratio_no_same_player')
                    same = (h_sg is not None and h_no is not None and (h_sg < h_no) == (row['edge'] < 0))
            elif 'OLS_log_ratio:log_n_legs' in rule_s:
                if 'log_n_legs' in hols:
                    same = ((hols['log_n_legs'] < 0) == (row['edge'] < 0))
            elif 'lt_1' in rule_s:
                same = receipt_holdout_summary['median_ratio'] < 1.0
            if same is True:
                verdicts.append('CONFIRMED'); reasons.append('receipt pricing holdout same direction')
            elif same is False:
                verdicts.append('NOT CONFIRMED'); reasons.append('receipt pricing holdout opposite direction')
            else:
                verdicts.append('INCONCLUSIVE'); reasons.append('holdout slice unavailable')
        elif p_ok:
            verdicts.append('INCONCLUSIVE'); reasons.append('holdout n<10')
        else:
            verdicts.append('NOT CONFIRMED'); reasons.append('discovery p>=0.05')
        continue
    if dq:
        if hn >= 10:
            if row['universe'] == 'real_distinct':
                disc_sign = 1 if float(row['edge']) > 0 else -1
                h_edge = float(row['holdout_edge']) if pd.notna(row['holdout_edge']) else np.nan
                if np.isfinite(h_edge) and ((h_edge > 0) == (disc_sign > 0)):
                    verdicts.append('CONFIRMED'); reasons.append('frozen + holdout same sign (n>=10)')
                else:
                    verdicts.append('NOT CONFIRMED'); reasons.append('frozen but holdout opposite sign')
            else:
                verdicts.append('INCONCLUSIVE'); reasons.append('discovery qualified; no holdout rows in extract')
        else:
            verdicts.append('INCONCLUSIVE'); reasons.append('discovery qualified; holdout n<10' if row['universe'] == 'real_distinct' else 'discovery qualified; no holdout rows')
    else:
        # not discovery qualified
        reason = row.get('qual_reason', '')
        if reason.startswith('n<') or reason == 'untested':
            verdicts.append('INCONCLUSIVE'); reasons.append(f'discovery {reason}')
        else:
            verdicts.append('NOT CONFIRMED'); reasons.append(f'discovery {reason}')
L['verdict'] = verdicts
L['verdict_reason'] = reasons
# reorder columns
pref = ['sport','universe','family','rule','hypothesis','n','n_games','n_dates','joint','hit','price',
        'edge','lift_fair','phi','fold_pass','fold_edges','direction','p','bh_pass','bonf_pass_10','bonf_pass_05',
        'discovery_qualified','qual_reason','tested','holdout_n','holdout_hit','holdout_price','holdout_edge',
        'holdout_joint','verdict','verdict_reason','red_team','ci_lo','ci_hi','median_ratio','mean_ratio',
        'brier_indep','brier_adj','min_n','min_games','min_fold_n']
cols = [c for c in pref if c in L.columns] + [c for c in L.columns if c not in pref]
L = L[cols]
L.to_csv(OUT / 'gb200_028_ledger.csv', index=False)
L.to_json(OUT / 'gb200_028_ledger.jsonl', orient='records', lines=True, default_handler=str)
log('wrote ledger', L.shape)

# summary JSON
summary = {
    'study': 'GB200-028 NFL D_correlation',
    'research_only': True,
    'generated_epoch': time.time(),
    'variants_tested': int(finite_p.sum()),
    'variants_total_rows': int(len(L)),
    'variants_bh_pass': int(L['bh_pass'].sum()),
    'variants_bonf_pass_10': int(L['bonf_pass_10'].sum()),
    'variants_bonf_pass_05': int(L['bonf_pass_05'].sum()),
    'frozen_candidates': int(L['discovery_qualified'].sum()),
    'frozen_by_universe': L[L['discovery_qualified']].groupby('universe').size().to_dict(),
    'verdict_counts': L['verdict'].value_counts().to_dict(),
    'verdict_counts_by_universe': L.groupby(['universe','verdict']).size().unstack(fill_value=0).to_dict('index'),
    'data_coverage': {
        'kalshi85_nfl': dict(rows=int(len(k)), dates=int(k['date'].nunique()), games=int(k['game'].nunique()),
                             hit=float((k['outcome_hit']>0.5).mean()), ask=float(k['ask'].mean()),
                             holdout_rows=int((k['date']>=HOLDOUT_START).sum())),
        'hist_nfl_alt0': dict(rows=int(len(hh)), games=int(hh['gid'].nunique()), seasons=sorted(seasons),
                              hit=float(hh['hit'].mean()), ask=float(hh['ask'].mean()), fair=float(hh['fair'].mean()),
                              price_source='book_contract real vig (fair<ask); no translated_main_fair rows'),
        'real_distinct_nfl': dict(discovery_rows=int(len(r_disc)), discovery_band80_95=int(len(r_disc_u)),
                                  holdout_rows=int(len(r_hold)), holdout_band80_95=int(len(r_hold_u)),
                                  holdout_dates=sorted(r_hold['placed_date'].astype(str).unique()) if len(r_hold) else []),
        'real_combo_leg_grades_nfl': dict(legs=int(len(df_lg)), tickets=int(df_lg.ticket.nunique()) if len(df_lg) else 0,
                                          dates=int(df_lg.date.nunique()) if len(df_lg) else 0,
                                          pairs=int(len(P_lg)), holdout_rows=int(df_lg.holdout.sum()) if len(df_lg) else 0),
        'real_combo_receipts_nfl': dict(discovery=int(len(R_disc)), discovery_ratio_nonnull=int(R_disc.ratio_raw.notna().sum()) if len(R_disc) else 0,
                                        holdout=int(len(R_hold)), holdout_ratio_nonnull=int(R_hold.ratio_raw.notna().sum()) if len(R_hold) else 0),
    },
    'hist_calibration': hist_cal,
    'hist_calibration_by_relation': hist_cal_by_rel,
    'kalshi_calibration': kalshi_cal,
    'kalshi_calibration_by_relation': kalshi_cal_by_rel,
    'receipt_pricing_regression': pricing_reg,
    'receipt_holdout_summary': receipt_holdout_summary,
    'holdout_scored_real_distinct_rules': int(((L['universe']=='real_distinct') & (L['holdout_n'].notna()) & (L['holdout_n']>0)).sum()),
    'note': 'NFL only; holdout rows (>=2026-12-28) were not used for tuning; frozen discovery-qualified rules scored once.',
}
with open(OUT / 'gb200_028_summary.json', 'w') as f:
    json.dump(summary, f, indent=2, default=str)
log('wrote summary')

# print compact summary for console
print('\n=== SUMMARY ===')
print(json.dumps({k: summary[k] for k in ['variants_tested','variants_bh_pass','variants_bonf_pass_10','frozen_candidates','frozen_by_universe','verdict_counts']}, indent=2, default=str))
print('\nTop frozen candidates:')
fz = L[L.discovery_qualified].sort_values('p')
print(fz[['universe','family','rule','hypothesis','n','n_games','hit','price','edge','fold_pass','p','bh_pass','holdout_n','holdout_edge','verdict']].head(40).to_string())
print('\nKey hist pair rows (agg):')
hp = L[(L.universe=='hist') & (L.family=='pair') & (~L.rule.str.contains('\\|')) & (L.hypothesis=='edge_vs_price_product')]
print(hp[['rule','n','n_games','joint','price','fair_prod','lift_fair','edge','phi','p','fold_pass','bh_pass','verdict']].to_string())
print('\nKey kalshi agg rows:')
ka = L[(L.universe=='kalshi85') & (L.family=='pair') & (~L.rule.str.contains('\\|')) & (L.tested)]
print(ka[['rule','n','n_games','joint','price','edge','phi','p','fold_pass','bh_pass','verdict']].to_string())
print('\nKalshi leg rows:')
kl = L[(L.universe=='kalshi85') & (L.family=='per_leg')]
print(kl[['rule','n','n_games','hit','price','edge','p','fold_pass','bh_pass','verdict']].to_string())
print('\nReal leg rows:')
rl = L[(L.universe=='real_distinct') & (L.family=='per_leg')]
print(rl[['rule','n','n_games','hit','price','edge','p','fold_pass','bh_pass','discovery_qualified','holdout_n','holdout_hit','holdout_price','holdout_edge','verdict']].to_string())
print('\nReal pair rows:')
rp = L[(L.universe=='real_distinct') & (L.family=='pair')]
print(rp[['rule','n','n_games','joint','price','edge','phi','p','fold_pass','bh_pass','discovery_qualified','holdout_n','holdout_edge','verdict']].to_string())
print('\nCombo lg rows:')
cl = L[(L.universe=='real_combo_lg') & (L.family=='pair')]
print(cl[['rule','n','n_games','joint','price','edge','phi','p','fold_pass','bh_pass','verdict']].to_string())
print('\nPricing rows:')
pr = L[L.family=='pricing_ratio']
print(pr[['rule','n','edge','p','median_ratio','mean_ratio','verdict']].to_string())
print('\nReceipt holdout summary:', json.dumps(receipt_holdout_summary, indent=2))
print('DONE')
