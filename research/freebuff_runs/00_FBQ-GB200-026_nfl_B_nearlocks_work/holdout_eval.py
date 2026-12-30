#!/usr/bin/env python3
"""GB200-026 NFL near-locks: freeze discovery candidates and score holdout ONCE."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from rules_nfl import mask_for

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-026_nfl_B_nearlocks_work'

ledger = pd.read_json(OUT / 'discovery_variants_ledger.jsonl', lines=True)
cand_df = pd.read_csv(OUT / 'discovery_candidates.csv')
candidate_rules = cand_df['rule'].tolist()

reference_rules = [
    'price>=0.95',
    'price>=0.96',
    'price>=0.97',
    'price>=0.98',
    'price>=0.99',
    'price_band[0.80,0.85)',
    'price_band[0.85,0.90)',
    'price_band[0.90,0.95)',
    'price_band[0.95,0.97)',
    'price_band[0.97,0.98)',
    'price_band[0.98,0.99)',
    'price_band[0.99,1.0]',
    'model_p>=0.90',
    'model_p>=0.95',
    'model_p>=0.97',
    'model_p>=0.98',
    'cal_p>=0.90',
    'cal_p>=0.95',
    'cal_p>=0.97',
    'cal_p>=0.98',
    'live=False & price>=0.95',
    'live=False & price>=0.97',
    'live=True & price>=0.90',
    'live=True & price>=0.95',
    'prot=True & price>=0.95',
    'prot=False & price>=0.95',
    'lead_h>=8 & price>=0.90',
    'lead_h>=8 & price>=0.95',
    'lead_h<3 & price>=0.90',
    'prop_recyds_no & price>=0.95',
    'not_prop_recyds_no & price>=0.95',
    'mtype=props & price>=0.90',
    'mtype=game_lines & price>=0.90',
    'mtype=game_lines & price>=0.95',
    'mtype=team_total & price>=0.90',
    'side=yes & price>=0.95',
    'side=no & price>=0.95',
    'n_tickets>=2 & price>=0.95',
    'n_tickets>=3 & price>=0.95',
    'model_p>=price & price>=0.90',
    'cal_p>=price & price>=0.90',
    'price>=0.90 & not_prop_recyds_no',
    'price>=0.95 & model_p>=0.85',
]
frozen = []
seen = set()
for r in candidate_rules + reference_rules:
    if r not in seen:
        seen.add(r)
        frozen.append(r)

manifest = {
    'frozen_at_pt': '2026-12-29/30',
    'selection_basis': 'discovery only (is_holdout==0), pre-holdout',
    'candidate_selection_rule': 'n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2 (strict GB200-002 Wilson>=0.93 gave 0 candidates)',
    'holdout_verdict_rule': 'CONFIRMED requires holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97, or n=5-9 with hit<0.90/edge<-0.02; else INCONCLUSIVE',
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
                    p_edge_date=None, p_edge_binom=None, p_edge_cons=None,
                    n_games=0, n_dates=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, 'game_key')
    pd_, nd = cluster_p_one_sided(sub, 'placed_date')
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


nfl = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nfl = nfl[nfl['sport'].str.lower() == 'nfl'].copy()
disc = nfl[nfl['is_holdout'] == 0].copy()
hold = nfl[nfl['is_holdout'] == 1].copy()

rows = []
for r in frozen:
    dm = mask_for(disc, r)
    hm = mask_for(hold, r)
    dsub = disc[dm]
    hsub = hold[hm]
    dstat = st(dsub)
    hstat = st(hsub)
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
    rows.append(dict(rule=r, is_candidate=r in candidate_rules, disc=dstat, hold=hstat))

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
for i, x in enumerate(rows):
    x['hold']['q_bh_edge_holdout'] = round(float(q[i]), 6)
    x['hold']['bonf_sig_edge_holdout'] = bool(p[i] <= 0.10 / m)

# Verdicts (rule frozen pre-holdout).
for x in rows:
    h = x['hold']
    hn, hh = h['n'], h['hit']
    if x['is_candidate']:
        if hn is None or hn == 0:
            verdict, reason = 'INCONCLUSIVE', 'no holdout rows for rule'
        elif hn < 5:
            verdict, reason = 'INCONCLUSIVE', f'holdout n={hn} too small'
        elif hn < 10:
            if hh < 0.90 or h['edge'] < -0.02:
                verdict, reason = 'NOT CONFIRMED', f'holdout n={hn} hit={hh:.3f} edge={h["edge"]:+.3f}'
            else:
                verdict, reason = 'INCONCLUSIVE', f'holdout n={hn} too small; hit={hh:.3f}'
        else:
            if hh >= 0.97 and h['edge'] >= -0.01:
                verdict, reason = 'CONFIRMED', f'holdout hit={hh:.3f} >= 0.97 and edge={h["edge"]:+.3f}'
            else:
                verdict, reason = 'NOT CONFIRMED', f'holdout hit={hh:.3f}, edge={h["edge"]:+.3f}'
    else:
        if hn == 0:
            verdict, reason = 'REFERENCE (no holdout rows)', 'no holdout rows'
        elif hh is not None and hh >= 0.97 and hn >= 5:
            verdict, reason = 'REFERENCE (holdout near-lock)', f'holdout n={hn} hit={hh:.3f}'
        else:
            verdict, reason = 'REFERENCE', f'holdout n={hn} hit={hh if hh is None else round(hh, 3)}'
    x['verdict'] = verdict
    x['verdict_reason'] = reason


# Per-slate near-lock counts (real Kalshi legs; discovery and holdout).
def slate_counts(sub, split):
    out = []
    for d, s in sub.groupby('placed_date'):
        out.append({
            'slate_date': str(d),
            'split': split,
            'n_legs': int(len(s)),
            'n_games': int(s['game_key'].nunique()),
            'n_tickets': int(s['ticket'].nunique()),
            'price>=0.95': int((s['price'] >= 0.95).sum()),
            'price>=0.97': int((s['price'] >= 0.97).sum()),
            'price>=0.98': int((s['price'] >= 0.98).sum()),
            'price_band[0.98,0.99)': int(((s['price'] >= 0.98) & (s['price'] < 0.99)).sum()),
            'price_band[0.99,1.0]': int((s['price'] >= 0.99).sum()),
            'cal_p>=0.97': int((s['cal_p'] >= 0.97).sum()),
            'model_p>=0.98': int((s['model_p'] >= 0.98).sum()),
            'live&price>=0.90': int(((s['live'] == True) & (s['price'] >= 0.90)).sum()),  # noqa: E712
            'live&price>=0.95': int(((s['live'] == True) & (s['price'] >= 0.95)).sum()),  # noqa: E712
            'non_recyds_no&price>=0.95': int(mask_for(s, 'not_prop_recyds_no & price>=0.95').sum()),
            'lead_h>=8&price>=0.90': int(mask_for(s, 'lead_h>=8 & price>=0.90').sum()),
        })
    return out


slate_rows = slate_counts(disc, 'discovery') + slate_counts(hold, 'holdout')
slate_df = pd.DataFrame(slate_rows).sort_values(['slate_date', 'split']).reset_index(drop=True)

summary_counts = {}
keys = ['price>=0.95', 'price>=0.97', 'price>=0.98', 'price_band[0.98,0.99)',
        'price_band[0.99,1.0]', 'cal_p>=0.97', 'model_p>=0.98',
        'live&price>=0.90', 'live&price>=0.95',
        'non_recyds_no&price>=0.95', 'lead_h>=8&price>=0.90']
for split in ('discovery', 'holdout', 'all'):
    s = slate_df if split == 'all' else slate_df[slate_df['split'] == split]
    d = {
        'n_slates': int(len(s)),
        'mean_legs_per_slate': round(float(s['n_legs'].mean()), 2),
        'mean_games_per_slate': round(float(s['n_games'].mean()), 2),
    }
    for k in keys:
        d[f'mean_{k}_per_slate'] = round(float(s[k].mean()), 2)
        d[f'median_{k}_per_slate'] = float(s[k].median())
        d[f'max_{k}_per_slate'] = int(s[k].max())
        d[f'total_{k}'] = int(s[k].sum())
        d[f'slates_with_any_{k}'] = int((s[k] > 0).sum())
    summary_counts[split] = d

out = {
    'frozen_rule_count': len(frozen),
    'candidate_count': len(candidate_rules),
    'variant_count_discovery_grid': int(len(ledger)),
    'discovery_n': int(len(disc)),
    'discovery_dates': sorted(disc['placed_date'].unique().tolist()),
    'holdout_n': int(len(hold)),
    'holdout_dates': sorted(hold['placed_date'].unique().tolist()),
    'discovery_bh_edge_q10_count': int(ledger['bh_sig_edge_q10'].sum()),
    'discovery_bonf_edge_count': int(ledger['bonf_sig_edge'].sum()),
    'discovery_bh_hit_gt97_count': int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
    'results': rows,
    'per_slate_summary': summary_counts,
    'per_slate_counts': slate_rows,
}
with open(OUT / 'eval_frozen_holdout.json', 'w') as f:
    json.dump(out, f, indent=1)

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
    print(f"{x['rule'][:58]:58s} | D n={d['n']:4d} hit={d['hit']:.3f} px={d['price']:.3f} fold={d.get('min_fold_hit')} | H n={h['n']:3d} hit={hh} px={hp} e={he} | {x['verdict']} ({x['verdict_reason']})")
print('\nREFERENCE:')
for x in rows:
    if x['is_candidate']:
        continue
    d, h = x['disc'], x['hold']
    hh = 'NA' if h['hit'] is None else f"{h['hit']:.3f}"
    hp = 'NA' if h['price'] is None else f"{h['price']:.3f}"
    he = 'NA' if h['edge'] is None else f"{h['edge']:+.3f}"
    print(f"{x['rule'][:42]:42s} | D n={d['n']:4d} hit={d['hit'] if d['hit'] is None else round(d['hit'],3)} px={d['price'] if d['price'] is None else round(d['price'],3)} | H n={h['n']:3d} hit={hh} px={hp} e={he} | {x['verdict']}")
print('\nper-slate summary:')
print(json.dumps(summary_counts, indent=1))
print('\nper-slate counts:')
print(slate_df.to_string(index=False))
