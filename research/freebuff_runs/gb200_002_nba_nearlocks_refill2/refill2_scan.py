#!/usr/bin/env python3
"""GB200-002 R2 (refill pass 2) — NBA near-locks, NEW discovery scan.

Reads only derived research extract:
  research/gb200_zero_miss/inputs/real_distinct_legs.parquet
Filters sport == 'nba' and is_holdout == 0 (never touches holdout outcomes here).

New variants only: refined price ticks/bands, mtype2 details, refined
situation thresholds and focused price x situation x situation triples.
Masks identical to the prior GB200-002 grid (1,090 variants) are excluded by
MD5 hash so no prior test is repeated. Every new variant is logged.
Writes discovery ledger + summary + frozen manifest (candidates + new refs).
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill2'
PRIOR = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'
OUT.mkdir(parents=True, exist_ok=True)

d = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = d[d['sport'] == 'nba'].copy()
for c in ['price', 'model_p', 'cal_p', 'lead_h', 'rest_days', 'abs_spread',
          'base_l5_min', 'base_start_rate_l10', 'base_n', 'base_dnp_l5',
          'n_tickets', 'hit', 'is_holdout']:
    nba[c] = pd.to_numeric(nba[c], errors='coerce')
disc = nba[nba['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nba[nba['is_holdout'] == 1].copy().reset_index(drop=True)

prior_summary = json.load(open(PRIOR / 'discovery_summary.json'))
fold_of_date = {}
for f, ds in prior_summary['fold_dates'].items():
    for x in ds:
        fold_of_date[x] = int(f)
disc['fold'] = disc['placed_date'].map(fold_of_date)
assert disc['fold'].notna().all()


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def bh_q(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for pos in range(m - 1, -1, -1):
        i = order[pos]
        rank = pos + 1
        val = min(prev, p[i] * m / rank)
        q[i] = min(1.0, val)
        prev = val
    return q


# ---------------- atoms (prior + new) ----------------
def eq(a, b, tol=1e-6):
    return (a - b).abs() <= tol


def build_atoms(df):
    c = {}
    p = df['price']
    # prior 54 atoms (used only for pairing with new atoms; old-old already tested)
    old = {}
    old['price>=0.95'] = p >= 0.95
    old['price>=0.96'] = p >= 0.96
    old['price>=0.97'] = p >= 0.97
    old['price>=0.98'] = p >= 0.98
    old['price>=0.99'] = p >= 0.99
    old['price_band[0.95,0.97)'] = (p >= 0.95) & (p < 0.97)
    old['price_band[0.97,0.98)'] = (p >= 0.97) & (p < 0.98)
    old['price_band[0.98,0.99)'] = (p >= 0.98) & (p < 0.99)
    old['price_band[0.99,1.0]'] = p >= 0.99
    old['mtype=prop_reb'] = df['mtype'] == 'prop_reb'
    old['mtype=prop_ast'] = df['mtype'] == 'prop_ast'
    old['mtype=prop_3pt'] = df['mtype'] == 'prop_3pt'
    old['mtype=prop_pts'] = df['mtype'] == 'prop_pts'
    old['mtype=spread'] = df['mtype'] == 'spread'
    old['mtype=team_total'] = df['mtype'] == 'team_total'
    old['mtype=total'] = df['mtype'] == 'total'
    old['mtype=props'] = df['mtype'].astype(str).str.startswith('prop_')
    old['mtype=game_lines'] = df['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
    old['side=yes'] = df['side'] == 'yes'
    old['side=no'] = df['side'] == 'no'
    old['prot=True'] = df['prot'].astype(bool)
    old['prot=False'] = ~df['prot'].astype(bool)
    old['live=False'] = ~df['live'].astype(bool)
    old['live=True'] = df['live'].astype(bool)
    old['b2b=False'] = df['b2b'] == False  # noqa: E712
    old['b2b=True'] = df['b2b'] == True  # noqa: E712
    old['opp_b2b=True'] = df['opp_b2b'] == True  # noqa: E712
    old['rest_days>=2'] = df['rest_days'] >= 2
    old['rest_days==1'] = df['rest_days'] == 1
    old['home_away=home'] = df['home_away'] == 'home'
    old['home_away=away'] = df['home_away'] == 'away'
    old['abs_spread>=7'] = df['abs_spread'] >= 7
    old['abs_spread>=10'] = df['abs_spread'] >= 10
    old['base_start_rate_l10>=0.8'] = df['base_start_rate_l10'] >= 0.8
    old['base_start_rate_l10==1'] = df['base_start_rate_l10'] == 1
    old['base_start_rate_l10<0.8'] = df['base_start_rate_l10'] < 0.8
    old['base_l5_min>=28'] = df['base_l5_min'] >= 28
    old['base_l5_min<25'] = df['base_l5_min'] < 25
    old['lead_h>=1'] = df['lead_h'] >= 1
    old['lead_h[0,2]'] = (df['lead_h'] >= 0) & (df['lead_h'] <= 2)
    old['lead_h>4'] = df['lead_h'] > 4
    old['period=full'] = df['period'] == 'full'
    old['model_p>=0.90'] = df['model_p'] >= 0.90
    old['model_p>=0.95'] = df['model_p'] >= 0.95
    old['model_p>=0.97'] = df['model_p'] >= 0.97
    old['model_p>=0.98'] = df['model_p'] >= 0.98
    old['model_p>=price'] = df['model_p'] >= df['price']
    old['model_p-price>=0.03'] = (df['model_p'] - df['price']) >= 0.03
    old['cal_p>=0.90'] = df['cal_p'] >= 0.90
    old['cal_p>=0.95'] = df['cal_p'] >= 0.95
    old['cal_p>=0.96'] = df['cal_p'] >= 0.96
    old['cal_p>=0.97'] = df['cal_p'] >= 0.97
    old['cal_p>=0.98'] = df['cal_p'] >= 0.98
    old['cal_p>=price'] = df['cal_p'] >= df['price']

    new = {}
    # refined price ticks / bands (new granularity)
    new['price>=0.975'] = p >= 0.975
    new['price>=0.985'] = p >= 0.985
    new['price==0.97'] = eq(p, 0.97)
    new['price==0.98'] = eq(p, 0.98)
    new['price==0.99'] = eq(p, 0.99)
    new['price==1.0'] = p >= 0.999
    new['price_band[0.95,0.96)'] = (p >= 0.95) & (p < 0.96)
    new['price_band[0.96,0.97)'] = (p >= 0.96) & (p < 0.97)
    new['price_band[0.96,0.98)'] = (p >= 0.96) & (p < 0.98)
    new['price_band[0.96,0.99)'] = (p >= 0.96) & (p < 0.99)
    new['price_band[0.97,0.99)'] = (p >= 0.97) & (p < 0.99)
    new['price_band[0.975,0.985)'] = (p >= 0.975) & (p < 0.985)
    new['price_band[0.98,1.0]'] = p >= 0.98
    # mtype2 detail
    for t in ['alt_spread', 'moneyline', 'prop_pra', 'prop_stl', 'prop_blk',
              'prop_2d', 'prop_reb', 'prop_ast', 'prop_3pt', 'prop_pts']:
        new[f'mtype2={t}'] = df['mtype2'] == t
    new['mtype2=prop_other'] = df['mtype2'].isin(['prop_pra', 'prop_stl', 'prop_blk', 'prop_2d'])
    new['mtype2=game_lines'] = df['mtype2'].isin(['spread', 'alt_spread', 'total', 'team_total', 'moneyline'])
    # situation refinements
    new['period=period'] = df['period'] == 'period'
    new['base_start_rate_l10>=0.9'] = df['base_start_rate_l10'] >= 0.9
    new['base_start_rate_l10>=0.99'] = df['base_start_rate_l10'] >= 0.99
    new['base_start_rate_l10==0'] = df['base_start_rate_l10'] == 0
    new['base_l5_min>=30'] = df['base_l5_min'] >= 30
    new['base_l5_min>=32'] = df['base_l5_min'] >= 32
    new['base_l5_min<=24'] = df['base_l5_min'] <= 24
    new['base_l5_min<=22'] = df['base_l5_min'] <= 22
    new['base_dnp_l5==0'] = df['base_dnp_l5'] == 0
    new['base_dnp_l5>=1'] = df['base_dnp_l5'] >= 1
    new['base_n>=15'] = df['base_n'] >= 15
    new['base_n>=25'] = df['base_n'] >= 25
    new['abs_spread>=3'] = df['abs_spread'] >= 3
    new['abs_spread>=5'] = df['abs_spread'] >= 5
    new['abs_spread<5'] = df['abs_spread'] < 5
    new['abs_spread<3'] = df['abs_spread'] < 3
    new['rest_days>=3'] = df['rest_days'] >= 3
    new['rest_days<=1'] = df['rest_days'] <= 1
    new['rest_days==2'] = df['rest_days'] == 2
    new['n_tickets>=2'] = df['n_tickets'] >= 2
    new['n_tickets>=3'] = df['n_tickets'] >= 3
    new['n_tickets>=5'] = df['n_tickets'] >= 5
    new['n_tickets==1'] = df['n_tickets'] == 1
    new['lead_h>=2'] = df['lead_h'] >= 2
    new['lead_h>=6'] = df['lead_h'] >= 6
    new['lead_h<0'] = df['lead_h'] < 0
    new['lead_h_band[0,1)'] = (df['lead_h'] >= 0) & (df['lead_h'] < 1)
    # model / cal refinements
    new['model_p>=0.96'] = df['model_p'] >= 0.96
    new['model_p>=0.99'] = df['model_p'] >= 0.99
    new['model_p_notna'] = df['model_p'].notna()
    new['model_p-price>=0.05'] = (df['model_p'] - df['price']) >= 0.05
    new['model_p-price>=0.10'] = (df['model_p'] - df['price']) >= 0.10
    new['model_p-price<0'] = (df['model_p'] - df['price']) < 0
    new['cal_p>=0.99'] = df['cal_p'] >= 0.99
    new['cal_p_notna'] = df['cal_p'].notna()
    new['cal_p-model_p>=0.03'] = (df['cal_p'] - df['model_p']) >= 0.03
    c.update(old)
    c.update(new)
    return old, new, c


old_atoms, new_atoms, all_atoms = build_atoms(disc)
old_h, new_h, all_h = build_atoms(hold)

print('atoms: old', len(old_atoms), 'new', len(new_atoms), 'all', len(all_atoms))

# ---------------- prior mask hashes (dedup guard) ----------------
prior_rules = []
with open(PRIOR / 'discovery_variants_ledger.jsonl') as f:
    for line in f:
        prior_rules.append(json.loads(line)['rule'])
prior_rules = sorted(set(prior_rules))
prior_hashes = set()
for r in prior_rules:
    m = np.ones(len(disc), dtype=bool)
    for part in [x.strip() for x in r.split(' & ')]:
        m &= old_atoms[part].fillna(False).to_numpy(bool)
    prior_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
print('prior unique rules', len(prior_rules), 'prior masks', len(prior_hashes))

# ---------------- build new variants ----------------
# (a) all new atoms
# (b) every new atom x every atom (old+new)
# (c) focused triples: price-focus x pair of situation atoms
price_focus = ['price>=0.95', 'price>=0.96', 'price>=0.97', 'price_band[0.98,0.99)',
               'price==0.98', 'price_band[0.97,0.98)', 'price<0.99 & price>=0.98']
price_focus = [x for x in price_focus if x in all_atoms or x in new_atoms]
# add explicit price focus masks if not existing names
def get_mask(atom_dict, name):
    return atom_dict[name].fillna(False).to_numpy(bool)

# build a clean price focus dict
pf = {
    'price>=0.95': get_mask(all_atoms, 'price>=0.95'),
    'price>=0.96': get_mask(all_atoms, 'price>=0.96'),
    'price>=0.97': get_mask(all_atoms, 'price>=0.97'),
    'price>=0.975': get_mask(all_atoms, 'price>=0.975'),
    'price_band[0.98,0.99)': get_mask(all_atoms, 'price_band[0.98,0.99)'),
    'price==0.98': get_mask(all_atoms, 'price==0.98'),
    'price_band[0.97,0.98)': get_mask(all_atoms, 'price_band[0.97,0.98)'),
    'price_band[0.95,0.97)': get_mask(all_atoms, 'price_band[0.95,0.97)'),
    'price>=0.90': (disc['price'] >= 0.90).to_numpy(bool),
}
situ_names = [k for k in all_atoms if k not in pf]
# keep focused situational atoms that can plausibly define near-locks
sit_focus = [k for k in situ_names if (
    k.startswith('mtype=') or k.startswith('mtype2=') or k.startswith('side=')
    or k.startswith('prot=') or k.startswith('live=') or k.startswith('b2b=')
    or k.startswith('opp_b2b') or k.startswith('rest_days') or k.startswith('home_away')
    or k.startswith('abs_spread') or k.startswith('base_') or k.startswith('lead_h')
    or k.startswith('period=') or k.startswith('n_tickets') or k.startswith('model_p>=')
    or k.startswith('cal_p>=')
) and k not in ('model_p>=price', 'cal_p>=price', 'model_p-price>=0.03')]
print('triple situational atoms', len(sit_focus))

variants = {}  # hash -> (rule, mask)
skipped_prior = 0


def add_variant(name, mask):
    global skipped_prior
    if not mask.any():
        return
    h = hashlib.md5(mask.tobytes()).hexdigest()
    if h in prior_hashes:
        skipped_prior += 1
        return
    if h in variants:
        return
    variants[h] = (name, mask)


# (a) new atoms
for name, s in new_atoms.items():
    add_variant(name, s.fillna(False).to_numpy(bool))

# (b) new x all
all_names = list(all_atoms.keys())
for nn, ns in new_atoms.items():
    nm = ns.fillna(False).to_numpy(bool)
    for on in all_names:
        if on == nn:
            continue
        om = all_atoms[on].fillna(False).to_numpy(bool)
        add_variant(f'{nn} & {on}', nm & om)

# (c) price focus x pairs of situational atoms (triples)
for pn, pm in pf.items():
    for i in range(len(sit_focus)):
        n1 = sit_focus[i]
        m1 = get_mask(all_atoms, n1)
        for j in range(i + 1, len(sit_focus)):
            n2 = sit_focus[j]
            m = pm & m1 & get_mask(all_atoms, n2)
            add_variant(f'{pn} & {n1} & {n2}', m)

print('new unique variants:', len(variants), 'skipped duplicate-of-prior:', skipped_prior)
print('discovery n:', len(disc))

# ---------------- evaluation arrays ----------------
hit_arr = disc['hit'].to_numpy(float)
price_arr = disc['price'].to_numpy(float)
r0 = hit_arr - price_arr
game_code, _ = pd.factorize(disc['game_key'])
date_code, _ = pd.factorize(disc['placed_date'])
fold_arr = disc['fold'].to_numpy(int)


def cluster_p(mask, group_code):
    n = int(mask.sum())
    if n < 2:
        return 1.0, 0
    r = r0[mask]
    mu = r.mean()
    gm = group_code[mask]
    uniq, inv = np.unique(gm, return_inverse=True)
    G = len(uniq)
    if G < 2:
        return 1.0, G
    u = np.bincount(inv, weights=r - mu)
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    p = float(stats.t.sf(t, df=G - 1))
    return p, G


def eval_mask(mask):
    n = int(mask.sum())
    if n == 0:
        return None
    k = int(hit_arr[mask].sum())
    price = float(price_arr[mask].mean())
    hit = k / n
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p(mask, game_code)
    pd_, nd = cluster_p(mask, date_code)
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)
    p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
    rec = dict(
        n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
        edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
        p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
        p_edge_binom=round(pb, 6), p_edge_cons=round(p_cons, 6),
        p_hit_gt97=round(p97, 6),
        n_games=int(len(np.unique(game_code[mask]))),
        n_dates=int(len(np.unique(date_code[mask]))),
    )
    # folds
    fold_stats = {}
    for f in (1, 2, 3):
        mf = mask & (fold_arr == f)
        nf = int(mf.sum())
        if nf == 0:
            fold_stats[f] = (0, None, None, None)
        else:
            kf = int(hit_arr[mf].sum())
            pf_ = float(price_arr[mf].mean())
            fold_stats[f] = (nf, round(kf / nf, 6), round(pf_, 6), round(kf / nf - pf_, 6))
    eval_folds = [f for f in (1, 2, 3) if fold_stats[f][0] >= 5]
    folds_same = sum(1 for f in eval_folds if (fold_stats[f][3] or 0) > 0)
    fold_hits = [fold_stats[f][1] for f in eval_folds]
    for f in (1, 2, 3):
        rec[f'fold{f}_n'] = fold_stats[f][0]
        rec[f'fold{f}_hit'] = fold_stats[f][1]
        rec[f'fold{f}_price'] = fold_stats[f][2]
        rec[f'fold{f}_edge'] = fold_stats[f][3]
    rec['folds_tested'] = len(eval_folds)
    rec['folds_same_sign'] = folds_same
    rec['min_fold_hit'] = round(min(fold_hits), 4) if fold_hits else None
    rec['max_fold_hit'] = round(max(fold_hits), 4) if fold_hits else None
    return rec


records = []
for idx, (h, (name, mask)) in enumerate(variants.items()):
    rec = eval_mask(mask)
    if rec is None:
        continue
    rec['variant_id'] = idx
    rec['rule'] = name
    records.append(rec)

ledger = pd.DataFrame(records)
m = len(ledger)
p = ledger['p_edge_cons'].fillna(1.0).to_numpy(float)
q = bh_q(p)
ledger['q_bh_edge'] = np.round(q, 6)
ledger['bonf_sig_edge'] = p <= (0.10 / m)
ledger['bh_sig_edge_q10'] = q <= 0.10
p97 = ledger['p_hit_gt97'].fillna(1.0).to_numpy(float)
ledger['q_bh_hit_gt97'] = np.round(bh_q(p97), 6)

# also BH combined with prior 1090 variant p-values (global lane sensitivity)
prior_led = pd.read_json(PRIOR / 'discovery_variants_ledger.jsonl', lines=True)
prior_p = pd.to_numeric(prior_led['p_edge_cons'], errors='coerce').fillna(1.0).to_numpy(float)
comb_p = np.concatenate([prior_p, p])
comb_q = bh_q(comb_p)
ledger['q_bh_edge_combined'] = np.round(comb_q[len(prior_p):], 6)
ledger['bh_comb_sig'] = comb_q[len(prior_p):] <= 0.10
ledger = ledger.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)

with open(OUT / 'refill2_discovery_ledger.jsonl', 'w') as f:
    for r in ledger.to_dict('records'):
        f.write(json.dumps(r, default=str) + '\n')

# ---------------- candidate selection (fixed pre-holdout rule) ----------------
cand_mask = (
    (ledger['n'] >= 20)
    & (ledger['hit'] >= 0.97)
    & (ledger['wilson_lo'] >= 0.93)
    & (ledger['folds_tested'] >= 2)
    & (ledger['min_fold_hit'] >= 0.93)
    & (ledger['folds_same_sign'] >= 2)
    & (ledger['edge'] > 0)
)
passing = ledger[cand_mask].sort_values(['min_fold_hit', 'n', 'hit'], ascending=[False, False, False])
candidate_rules = passing['rule'].head(40).tolist()

new_reference_rules = [
    'price==0.98',
    'price==0.99',
    'price>=0.975',
    'price>=0.985',
    'price_band[0.975,0.985)',
    'price>=0.97 & model_p>=0.99',
    'price>=0.97 & base_dnp_l5==0',
    'price>=0.97 & base_l5_min>=30',
    'price>=0.97 & base_start_rate_l10>=0.9',
    'price>=0.97 & n_tickets>=2',
    'price>=0.97 & mtype2=prop_other',
    'price>=0.97 & lead_h>=2',
]
# rule strings for new refs must be evaluable on holdout with holdout atoms; use same names
# drop any new ref not present in new atom/all names
valid_refs = []
for r in new_reference_rules:
    parts = [x.strip() for x in r.split(' & ')]
    if all((x in all_atoms or x in all_h or x in pf) for x in parts):
        valid_refs.append(r)
new_reference_rules = valid_refs

# OR-composite references (evaluated by explicit parser below)
or_reference_rules = [
    'price>=0.97 & (model_p>=0.98 | cal_p>=0.97)',
    'price>=0.98 & (model_p>=0.95 | cal_p>=0.95)',
    'price>=0.97 & (base_l5_min>=28 | model_p>=0.98)',
]

summary = dict(
    lane='GB200-002 R2 refill2 (NBA near-locks)',
    discovery_n=int(len(disc)),
    discovery_dates=int(disc['placed_date'].nunique()),
    discovery_games=int(disc['game_key'].nunique()),
    holdout_n_no_outcomes=int(len(hold)),
    variant_count_new=int(m),
    skipped_duplicate_of_prior=int(skipped_prior),
    variants_n_ge_20=int((ledger['n'] >= 20).sum()),
    bh_sig_edge_q10_new=int(ledger['bh_sig_edge_q10'].sum()),
    bonf_sig_edge_new=int(ledger['bonf_sig_edge'].sum()),
    bh_sig_edge_q10_combined=int(ledger['bh_comb_sig'].sum()),
    bh_sig_hit_gt97_new=int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
    candidate_pass_count=int(len(passing)),
    candidate_count=int(len(candidate_rules)),
    candidates=candidate_rules,
    new_reference_rules=new_reference_rules,
    or_reference_rules=or_reference_rules,
)
with open(OUT / 'refill2_discovery_summary.json', 'w') as f:
    json.dump(summary, f, indent=1)

manifest = dict(
    frozen_at='2026-12-30',
    selection_basis='discovery only (is_holdout==0), frozen before any holdout scoring in R2',
    candidate_rules=candidate_rules,
    new_reference_rules=new_reference_rules,
    or_reference_rules=or_reference_rules,
    frozen_rule_count=len(candidate_rules) + len(new_reference_rules) + len(or_reference_rules),
    variant_count_new=m,
    prior_variant_count=len(prior_rules),
    discovery_mask_hash_guard='MD5 of boolean mask; prior 1090 masks excluded',
)
with open(OUT / 'refill2_frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1)

print(json.dumps({k: v for k, v in summary.items() if k not in ('candidates',)}, indent=1)[:1500])
print('top candidates:')
print(passing.head(15)[['rule', 'n', 'hit', 'price', 'edge', 'p_edge_cons', 'min_fold_hit', 'folds_tested']].to_string(index=False))
print('top edge-by-q:')
print(ledger.sort_values(['q_bh_edge', 'n'], ascending=[True, False]).head(12)[['rule', 'n', 'hit', 'price', 'edge', 'p_edge_cons', 'q_bh_edge', 'min_fold_hit']].to_string(index=False))
