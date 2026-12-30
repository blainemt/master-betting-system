#!/usr/bin/env python3
"""GB200-002 NBA near-locks: discovery-only rule scan.

Reads only derived research extract:
  research/gb200_zero_miss/inputs/real_distinct_legs.parquet
Filters sport == nba and is_holdout == 0 (never touches holdout outcomes here).
Writes all variants to a multiple-testing ledger and saves top near-lock rules.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = df[df['sport'] == 'nba'].copy()
disc = nba[nba['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nba[nba['is_holdout'] == 1].copy().reset_index(drop=True)

# Chronological 3 folds on discovery dates, balanced by leg count.
date_counts = disc.groupby('placed_date').size().sort_index()
cum = date_counts.cumsum() / date_counts.sum()
fold_of_date = {}
for d, c in cum.items():
    if c <= 1 / 3:
        fold_of_date[d] = 1
    elif c <= 2 / 3:
        fold_of_date[d] = 2
    else:
        fold_of_date[d] = 3
disc['fold'] = disc['placed_date'].map(fold_of_date)
fold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key):
    """Cluster-robust one-sided t test of mean(hit - price) > 0."""
    if len(sub) < 2:
        return 1.0, 0
    r = (sub['hit'].to_numpy(float) - sub['price'].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    p = float(stats.t.sf(t, df=G - 1))
    return p, G


def stats_for(sub):
    n = len(sub)
    if n == 0:
        return dict(
            n=0, hits=0, hit=None, price=None, edge=None,
            wilson_lo=None, wilson_hi=None,
            p_edge_game=None, p_edge_date=None, p_edge_cons=None,
            p_hit_gt97=None, n_games=0, n_dates=0,
        )
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, 'game_key')
    pd_, nd = cluster_p_one_sided(sub, 'placed_date')
    # Exact binomial edge test vs mean price guards against zero-variance
    # all-hit subsets where cluster SE collapses.
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)  # conservative: worst of game/date cluster + exact binomial
    p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
    return dict(
        n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
        edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
        p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
        p_edge_binom=round(pb, 6),
        p_edge_cons=round(p_cons, 6), p_hit_gt97=round(p97, 6),
        n_games=int(sub['game_key'].nunique()), n_dates=int(sub['placed_date'].nunique()),
    )


# ---------------- atomic conditions ----------------
cond = {}
cond['price>=0.95'] = disc['price'] >= 0.95
cond['price>=0.96'] = disc['price'] >= 0.96
cond['price>=0.97'] = disc['price'] >= 0.97
cond['price>=0.98'] = disc['price'] >= 0.98
cond['price>=0.99'] = disc['price'] >= 0.99
cond['price_band[0.95,0.97)'] = (disc['price'] >= 0.95) & (disc['price'] < 0.97)
cond['price_band[0.97,0.98)'] = (disc['price'] >= 0.97) & (disc['price'] < 0.98)
cond['price_band[0.98,0.99)'] = (disc['price'] >= 0.98) & (disc['price'] < 0.99)
cond['price_band[0.99,1.0]'] = disc['price'] >= 0.99
cond['mtype=prop_reb'] = disc['mtype'] == 'prop_reb'
cond['mtype=prop_ast'] = disc['mtype'] == 'prop_ast'
cond['mtype=prop_3pt'] = disc['mtype'] == 'prop_3pt'
cond['mtype=prop_pts'] = disc['mtype'] == 'prop_pts'
cond['mtype=spread'] = disc['mtype'] == 'spread'
cond['mtype=team_total'] = disc['mtype'] == 'team_total'
cond['mtype=total'] = disc['mtype'] == 'total'
cond['mtype=props'] = disc['mtype'].astype(str).str.startswith('prop_')
cond['mtype=game_lines'] = disc['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
cond['side=yes'] = disc['side'] == 'yes'
cond['side=no'] = disc['side'] == 'no'
cond['prot=True'] = disc['prot'].astype(bool)
cond['prot=False'] = ~disc['prot'].astype(bool)
cond['live=False'] = ~disc['live'].astype(bool)
cond['live=True'] = disc['live'].astype(bool)
cond['b2b=False'] = disc['b2b'] == False  # noqa: E712
cond['b2b=True'] = disc['b2b'] == True  # noqa: E712
cond['opp_b2b=True'] = disc['opp_b2b'] == True  # noqa: E712
cond['rest_days>=2'] = disc['rest_days'] >= 2
cond['rest_days==1'] = disc['rest_days'] == 1
cond['home_away=home'] = disc['home_away'] == 'home'
cond['home_away=away'] = disc['home_away'] == 'away'
cond['abs_spread>=7'] = disc['abs_spread'] >= 7
cond['abs_spread>=10'] = disc['abs_spread'] >= 10
cond['base_start_rate_l10>=0.8'] = disc['base_start_rate_l10'] >= 0.8
cond['base_start_rate_l10==1'] = disc['base_start_rate_l10'] == 1
cond['base_start_rate_l10<0.8'] = disc['base_start_rate_l10'] < 0.8
cond['base_l5_min>=28'] = disc['base_l5_min'] >= 28
cond['base_l5_min<25'] = disc['base_l5_min'] < 25
cond['lead_h>=1'] = disc['lead_h'] >= 1
cond['lead_h[0,2]'] = (disc['lead_h'] >= 0) & (disc['lead_h'] <= 2)
cond['lead_h>4'] = disc['lead_h'] > 4
cond['period=full'] = disc['period'] == 'full'
cond['model_p>=0.90'] = disc['model_p'] >= 0.90
cond['model_p>=0.95'] = disc['model_p'] >= 0.95
cond['model_p>=0.97'] = disc['model_p'] >= 0.97
cond['model_p>=0.98'] = disc['model_p'] >= 0.98
cond['model_p>=price'] = disc['model_p'] >= disc['price']
cond['model_p-price>=0.03'] = (disc['model_p'] - disc['price']) >= 0.03
cond['cal_p>=0.90'] = disc['cal_p'] >= 0.90
cond['cal_p>=0.95'] = disc['cal_p'] >= 0.95
cond['cal_p>=0.96'] = disc['cal_p'] >= 0.96
cond['cal_p>=0.97'] = disc['cal_p'] >= 0.97
cond['cal_p>=0.98'] = disc['cal_p'] >= 0.98
cond['cal_p>=price'] = disc['cal_p'] >= disc['price']

# ---------------- build variants (atoms + all unique pairs) ----------------
variants = {}
for name, mask in cond.items():
    m = mask.fillna(False).to_numpy(bool)
    h = hashlib.md5(m.tobytes()).hexdigest()
    variants.setdefault(h, (name, m))

names = list(cond.keys())
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        n1, n2 = names[i], names[j]
        # skip redundant price-threshold pairs that collapse to same semantics
        m = (cond[n1].fillna(False).to_numpy(bool) & cond[n2].fillna(False).to_numpy(bool))
        if not m.any():
            continue
        h = hashlib.md5(m.tobytes()).hexdigest()
        if h in variants:
            continue
        variants[h] = (f'{n1} & {n2}', m)

print('unique variants:', len(variants), 'discovery n:', len(disc))

# ---------------- evaluate variants on discovery only ----------------
records = []
for idx, (h, (name, mask)) in enumerate(variants.items()):
    sub = disc[mask]
    s = stats_for(sub)
    folds = {}
    for f in (1, 2, 3):
        fs = sub[sub['fold'] == f]
        folds[f] = stats_for(fs)
    eval_folds = [f for f in (1, 2, 3) if folds[f]['n'] >= 5]
    folds_same_sign = sum(1 for f in eval_folds if (folds[f]['edge'] or 0) > 0)
    fold_hits = [folds[f]['hit'] for f in eval_folds]
    rec = dict(
        variant_id=idx,
        rule=name,
        **{k: v for k, v in s.items() if k not in ('p_edge_cons',)},
        p_edge_cons=s['p_edge_cons'],
        folds_tested=len(eval_folds),
        folds_same_sign=folds_same_sign,
        fold1_n=folds[1]['n'], fold1_hit=folds[1]['hit'], fold1_price=folds[1]['price'], fold1_edge=folds[1]['edge'],
        fold2_n=folds[2]['n'], fold2_hit=folds[2]['hit'], fold2_price=folds[2]['price'], fold2_edge=folds[2]['edge'],
        fold3_n=folds[3]['n'], fold3_hit=folds[3]['hit'], fold3_price=folds[3]['price'], fold3_edge=folds[3]['edge'],
        min_fold_hit=round(min(fold_hits), 4) if fold_hits else None,
        max_fold_hit=round(max(fold_hits), 4) if fold_hits else None,
    )
    records.append(rec)

ledger = pd.DataFrame(records)

# BH q=0.10 and Bonferroni on conservative cluster p for edge>0, all variants.
m = len(ledger)
p = ledger['p_edge_cons'].fillna(1.0).to_numpy(float)
order = np.argsort(p)
q = np.empty(m)
prev = 1.0
for rank_pos in range(m - 1, -1, -1):
    i = order[rank_pos]
    rank = rank_pos + 1
    val = min(prev, p[i] * m / rank)
    q[i] = min(1.0, val)
    prev = val
ledger['q_bh_edge'] = np.round(q, 6)
ledger['bonf_sig_edge'] = (p <= 0.10 / m)
ledger['bh_sig_edge_q10'] = (q <= 0.10)

# Also BH for "hit >= 0.97" evidence (binomial p_hit_gt97 < 0.05? one-sided
# test of p>0.97). Apply BH q=0.10 across all variants for this family too.
p97 = ledger['p_hit_gt97'].fillna(1.0).to_numpy(float)
order97 = np.argsort(p97)
q97 = np.empty(m)
prev = 1.0
for rank_pos in range(m - 1, -1, -1):
    i = order97[rank_pos]
    rank = rank_pos + 1
    val = min(prev, p97[i] * m / rank)
    q97[i] = min(1.0, val)
    prev = val
ledger['q_bh_hit_gt97'] = np.round(q97, 6)

ledger = ledger.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)

# Write full ledger
with open(OUT / 'discovery_variants_ledger.jsonl', 'w') as f:
    for r in ledger.to_dict('records'):
        f.write(json.dumps(r, default=str) + '\n')

# Candidate near-lock filter (pre-holdout selection rule):
# discovery n >= 20, observed hit >= 0.97, Wilson lower >= 0.93,
# >=2 folds with n>=5, min fold hit >= 0.93, folds_same_sign >= 2.
cand_mask = (
    (ledger['n'] >= 20)
    & (ledger['hit'] >= 0.97)
    & (ledger['wilson_lo'] >= 0.93)
    & (ledger['folds_tested'] >= 2)
    & (ledger['min_fold_hit'] >= 0.93)
    & (ledger['folds_same_sign'] >= 2)
)
cands = ledger[cand_mask].sort_values(['n', 'hit'], ascending=[False, False])
cands.to_csv(OUT / 'discovery_candidates.csv', index=False)

summary = dict(
    discovery_n=int(len(disc)),
    discovery_dates=int(disc['placed_date'].nunique()),
    discovery_games=int(disc['game_key'].nunique()),
    holdout_n_no_outcomes=int(len(hold)),
    holdout_dates=sorted(hold['placed_date'].unique().tolist()),
    fold_dates={str(k): v for k, v in fold_dates.items()},
    fold_sizes={str(k): int((disc['fold'] == k).sum()) for k in (1, 2, 3)},
    variant_count_total=int(len(ledger)),
    variants_n_ge_20=int((ledger['n'] >= 20).sum()),
    bh_sig_edge_q10_count=int(ledger['bh_sig_edge_q10'].sum()),
    bonf_sig_edge_count=int(ledger['bonf_sig_edge'].sum()),
    bh_sig_hit_gt97_q10_count=int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
    candidate_count=int(len(cands)),
    candidates=cands.to_dict('records'),
    price_bands=ledger[ledger['rule'].str.startswith('price_band')].to_dict('records'),
    price_thresholds=ledger[ledger['rule'].isin(
        ['price>=0.95', 'price>=0.96', 'price>=0.97', 'price>=0.98', 'price>=0.99']
    )].to_dict('records'),
)
with open(OUT / 'discovery_summary.json', 'w') as f:
    json.dump(summary, f, indent=1, default=str)

print('fold dates/sizes:', summary['fold_dates'], summary['fold_sizes'])
print('total variants:', len(ledger), 'BH edge sig:', int(ledger['bh_sig_edge_q10'].sum()),
      'Bonf edge sig:', int(ledger['bonf_sig_edge'].sum()),
      'BH hit>97 sig:', int((ledger['q_bh_hit_gt97'] <= 0.10).sum()))
print('\nTop price thresholds/bands:')
print(ledger[ledger['rule'].isin([
    'price>=0.95', 'price>=0.96', 'price>=0.97', 'price>=0.98', 'price>=0.99',
    'price_band[0.95,0.97)', 'price_band[0.97,0.98)', 'price_band[0.98,0.99)', 'price_band[0.99,1.0]'
])][['rule', 'n', 'hit', 'price', 'edge', 'wilson_lo', 'min_fold_hit', 'folds_same_sign', 'p_edge_cons', 'q_bh_edge', 'q_bh_hit_gt97']].to_string(index=False))
print('\nCandidates (pre-holdout selection):', len(cands))
if len(cands):
    print(cands[['rule', 'n', 'hit', 'price', 'edge', 'wilson_lo', 'min_fold_hit', 'folds_same_sign', 'fold1_n', 'fold1_hit', 'fold2_n', 'fold2_hit', 'fold3_n', 'fold3_hit', 'p_edge_cons', 'q_bh_edge']].head(40).to_string(index=False))
print('\nBH edge-significant variants:')
print(ledger[ledger['bh_sig_edge_q10']][['rule', 'n', 'hit', 'price', 'edge', 'min_fold_hit', 'folds_same_sign', 'p_edge_cons', 'q_bh_edge']].head(20).to_string(index=False))
