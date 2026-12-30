#!/usr/bin/env python3
"""GB200-002 NBA near-locks: freeze discovery candidates and score holdout ONCE."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from rules import mask_for

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'

ledger = pd.read_json(OUT / 'discovery_variants_ledger.jsonl', lines=True)
cand_df = pd.read_csv(OUT / 'discovery_candidates.csv')
candidate_rules = cand_df['rule'].tolist()

reference_rules = [
    'price>=0.95',
    'price>=0.97',
    'price>=0.98',
    'price_band[0.95,0.97)',
    'price_band[0.97,0.98)',
    'price_band[0.98,0.99)',
    'price>=0.99',
    'cal_p>=0.95',
    'cal_p>=0.97',
    'cal_p>=0.98',
    'model_p>=0.95',
    'model_p>=0.97',
    'model_p>=0.98',
    'live=False & price>=0.97',
    'live=True & price>=0.96',
    'prot=True & price>=0.96',
    'prot=True & price>=0.97',
]
frozen = []
seen = set()
for r in candidate_rules + reference_rules:
    if r not in seen:
        seen.add(r)
        frozen.append(r)

# Persist frozen manifest before scoring holdout.
manifest = {
    'frozen_at_pt': '2026-12-29',
    'selection_basis': 'discovery only (is_holdout==0), pre-holdout',
    'candidate_rules': candidate_rules,
    'reference_rules': reference_rules,
    'all_frozen_rules': frozen,
    'frozen_rule_count': len(frozen),
    'variant_count_discovery_grid': int(len(ledger)),
}
with open(OUT / 'frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key):
    if len(sub) < 2:
        return 1.0, 0
    r = sub['hit'].to_numpy(float) - sub['price'].to_numpy(float)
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
    return float(stats.t.sf(t, df=G - 1)), G


def st(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None,
                    wilson_lo=None, wilson_hi=None, p_edge_game=None,
                    p_edge_date=None, p_edge_cons=None, n_games=0, n_dates=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    wlo, whi = wilson(k, n)
    pg, _ = cluster_p_one_sided(sub, 'game_key')
    pd_, _ = cluster_p_one_sided(sub, 'placed_date')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(
        n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
        edge=round(hit - price, 6),
        wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
        p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
        p_edge_binom=round(pb, 6),
        p_edge_cons=round(max(pg, pd_, pb), 6),
        n_games=int(sub['game_key'].nunique()),
        n_dates=int(sub['placed_date'].nunique()),
    )


nba = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = nba[nba['sport'] == 'nba'].copy()
disc = nba[nba['is_holdout'] == 0].copy()
hold = nba[nba['is_holdout'] == 1].copy()

rows = []
for r in frozen:
    dm = mask_for(disc, r)
    hm = mask_for(hold, r)
    dsub = disc[dm]
    hsub = hold[hm]
    dstat = st(dsub)
    hstat = st(hsub)
    # use ledger discovery stats for exact consistency where available
    lrow = ledger[ledger['rule'] == r]
    if len(lrow):
        lr = lrow.iloc[0]
        dstat.update({
            'n': int(lr['n']), 'hits': int(lr['hits']), 'hit': float(lr['hit']),
            'price': float(lr['price']), 'edge': float(lr['edge']),
            'wilson_lo': float(lr['wilson_lo']), 'wilson_hi': float(lr['wilson_hi']),
            'p_edge_game': float(lr['p_edge_game']), 'p_edge_date': float(lr['p_edge_date']),
            'p_edge_cons': float(lr['p_edge_cons']),
            'folds_tested': int(lr['folds_tested']),
            'folds_same_sign': int(lr['folds_same_sign']),
            'min_fold_hit': None if pd.isna(lr['min_fold_hit']) else float(lr['min_fold_hit']),
            'q_bh_edge_disc': float(lr['q_bh_edge']),
        })
    row = dict(
        rule=r,
        is_candidate=r in candidate_rules,
        disc=dstat,
        hold=hstat,
    )
    rows.append(row)

# Holdout BH across frozen rules on edge>0 p (conservative cluster p).
p = np.array([(x['hold']['p_edge_cons'] if x['hold']['p_edge_cons'] is not None else 1.0) for x in rows], float)
order = np.argsort(p)
m = len(p)
q = np.empty(m)
prev = 1.0
for rank_pos in range(m - 1, -1, -1):
    i = order[rank_pos]
    rank = rank_pos + 1
    val = min(prev, p[i] * m / rank)
    q[i] = min(1.0, val)
    prev = val
for x, qi in zip(rows, q):
    x['hold']['q_bh_edge_holdout'] = round(float(qi), 6)
    x['hold']['bonf_sig_edge_holdout'] = bool(p[rows.index(x)] <= 0.10 / m)

# Verdicts (rule frozen pre-holdout):
for x in rows:
    d = x['disc']
    h = x['hold']
    if x['is_candidate']:
        dn, dh = d['n'], d['hit']
        hn, hh = h['n'], (h['hit'] if h['hit'] is not None else None)
        if hn is None or hn == 0:
            verdict = 'INCONCLUSIVE'
            reason = 'no holdout rows for rule'
        elif hn < 5:
            verdict = 'INCONCLUSIVE'
            reason = f'holdout n={hn} too small'
        elif hn < 10:
            if hh < 0.90 or h['edge'] < -0.02:
                verdict = 'NOT CONFIRMED'
                reason = f'holdout n={hn} hit={hh:.3f} edge={h["edge"]:+.3f}'
            else:
                verdict = 'INCONCLUSIVE'
                reason = f'holdout n={hn} too small; hit={hh:.3f}'
        else:
            if hh >= 0.97 and h['edge'] >= -0.01:
                verdict = 'CONFIRMED'
                reason = f'holdout hit={hh:.3f} >= 0.97 and price not overstating (edge={h["edge"]:+.3f})'
            else:
                verdict = 'NOT CONFIRMED'
                reason = f'holdout hit={hh:.3f}, edge={h["edge"]:+.3f}'
    else:
        # reference rules get informational labels only
        hn = h['n']
        hh = h['hit']
        if hn == 0:
            verdict = 'REFERENCE (no holdout rows)'
        elif hh is not None and hh >= 0.97 and hn >= 5:
            verdict = 'REFERENCE (holdout near-lock)'
        else:
            verdict = 'REFERENCE'
        reason = 'reference rule; not a discovery-selected candidate'
    x['verdict'] = verdict
    x['verdict_reason'] = reason

# ---------------- per-slate near-lock counts ----------------
# Frozen descriptive near-lock definitions (no outcome tuning):
#  (a) market band price in [0.98,0.99)
#  (b) cal_p >= 0.97 (model near-lock)
#  (c) model_p >= 0.98
# Also raw market counts price>=0.97 and price>=0.98.
def slate_counts(frame, label):
    out = []
    for date, sub in frame.groupby('placed_date'):
        r = {'slate_date': date, 'split': label, 'n_legs': int(len(sub))}
        r['price>=0.97'] = int((sub['price'] >= 0.97).sum())
        r['price>=0.98'] = int((sub['price'] >= 0.98).sum())
        r['price_band[0.98,0.99)'] = int(((sub['price'] >= 0.98) & (sub['price'] < 0.99)).sum())
        r['price>=0.99'] = int((sub['price'] >= 0.99).sum())
        r['cal_p>=0.97'] = int((sub['cal_p'] >= 0.97).sum())
        r['model_p>=0.98'] = int((sub['model_p'] >= 0.98).sum())
        r['cal_p_notnull'] = int(sub['cal_p'].notna().sum())
        r['model_p_notnull'] = int(sub['model_p'].notna().sum())
        out.append(r)
    return out

slate_rows = slate_counts(nba[nba['is_holdout'] == 0], 'discovery') + \
             slate_counts(nba[nba['is_holdout'] == 1], 'holdout')
slate_df = pd.DataFrame(slate_rows).sort_values(['slate_date', 'split'])
slate_df.to_csv(OUT / 'per_slate_nearlock_counts.csv', index=False)

summary_counts = {}
for split in ('discovery', 'holdout', 'all'):
    s = slate_df if split == 'all' else slate_df[slate_df['split'] == split]
    summary_counts[split] = {
        'n_slates': int(len(s)),
        'mean_legs_per_slate': round(float(s['n_legs'].mean()), 2),
        'mean_price>=0.97_per_slate': round(float(s['price>=0.97'].mean()), 2),
        'median_price>=0.97_per_slate': float(s['price>=0.97'].median()),
        'max_price>=0.97_per_slate': int(s['price>=0.97'].max()),
        'mean_price_band[0.98,0.99)_per_slate': round(float(s['price_band[0.98,0.99)'].mean()), 2),
        'mean_cal_p>=0.97_per_slate': round(float(s['cal_p>=0.97'].mean()), 2),
        'mean_model_p>=0.98_per_slate': round(float(s['model_p>=0.98'].mean()), 2),
        'total_price>=0.97': int(s['price>=0.97'].sum()),
        'total_price_band[0.98,0.99)': int(s['price_band[0.98,0.99)'].sum()),
        'total_cal_p>=0.97': int(s['cal_p>=0.97'].sum()),
        'total_model_p>=0.98': int(s['model_p>=0.98'].sum()),
    }

out = {
    'frozen_rule_count': len(frozen),
    'candidate_count': len(candidate_rules),
    'variant_count_discovery_grid': int(len(ledger)),
    'discovery_n': int(len(disc)),
    'holdout_n': int(len(hold)),
    'holdout_dates': sorted(hold['placed_date'].unique().tolist()),
    'discovery_bh_edge_q10_count': int(ledger['bh_sig_edge_q10'].sum()),
    'discovery_bonf_edge_count': int(ledger['bonf_sig_edge'].sum()),
    'results': rows,
    'per_slate_summary': summary_counts,
    'per_slate_file': str(OUT / 'per_slate_nearlock_counts.csv'),
}
with open(OUT / 'eval_frozen_holdout.json', 'w') as f:
    json.dump(out, f, indent=1)

# concise print
print('frozen rules:', len(frozen), 'candidates:', len(candidate_rules),
      'discovery variants:', len(ledger))
print('\nCANDIDATES:')
for x in rows:
    if not x['is_candidate']:
        continue
    d, h = x['disc'], x['hold']
    hh = 'NA' if h['hit'] is None else f"{h['hit']:.3f}"
    hp = 'NA' if h['price'] is None else f"{h['price']:.3f}"
    he = 'NA' if h['edge'] is None else f"{h['edge']:+.3f}"
    print(f"{x['rule'][:58]:58s} | D n={d['n']:4d} hit={d['hit']:.3f} px={d['price']:.3f} fold={d.get('min_fold_hit')} | H n={h['n']:3d} hit={hh} px={hp} e={he} | {x['verdict']}")
print('\nREFERENCE:')
for x in rows:
    if x['is_candidate']:
        continue
    d, h = x['disc'], x['hold']
    hh = 'NA' if h['hit'] is None else f"{h['hit']:.3f}"
    hp = 'NA' if h['price'] is None else f"{h['price']:.3f}"
    he = 'NA' if h['edge'] is None else f"{h['edge']:+.3f}"
    print(f"{x['rule'][:42]:42s} | D n={d['n']:4d} hit={d['hit']:.3f} px={d['price']:.3f} | H n={h['n']:3d} hit={hh} px={hp} e={he} q={h['q_bh_edge_holdout']} | {x['verdict']}")
print('\nper-slate summary:', json.dumps(summary_counts, indent=1))
