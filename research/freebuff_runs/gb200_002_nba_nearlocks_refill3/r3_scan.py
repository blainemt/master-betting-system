#!/usr/bin/env python3
"""GB200-002 R3 (refill pass 3) — NBA near-locks, NEW discovery scan.

Discovery only (is_holdout == 0). Holdout outcomes are never read here.
New masks only: MD5 dedup against the R1 (1,090) and R2 (12,951) lane grids.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import r3_defs as D

ROOT = D.ROOT
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill3'
R1 = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'
R2 = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill2'
OUT.mkdir(parents=True, exist_ok=True)

nba = D.load_nba()
disc, hold = D.split_disc_hold(nba)
prior_summary = json.load(open(R1 / 'discovery_summary.json'))
fmap = {}
for f, ds in prior_summary['fold_dates'].items():
    for x in ds:
        fmap[x] = int(f)
disc['fold'] = disc['placed_date'].map(fmap)
assert disc['fold'].notna().all()

old_atoms = D.base_atoms(disc)
new_atoms = D.r3_atoms(disc)
all_atoms = dict(old_atoms)
all_atoms.update(new_atoms)

# ---------------- prior mask hashes (R1 + R2) ----------------
prior_rules = []
for f, loader in ((R1 / 'discovery_variants_ledger.jsonl', 'r1'),
                  (R2 / 'refill2_discovery_ledger.jsonl', 'r2')):
    if f.exists():
        with open(f) as fh:
            for line in fh:
                rec = json.loads(line)
                prior_rules.append(rec.get('rule'))
prior_rules = sorted({r for r in prior_rules if isinstance(r, str)})
prior_hashes = set()
unparsed_prior = 0
for r in prior_rules:
    try:
        m = D.eval_rule(all_atoms, r)
    except Exception:
        unparsed_prior += 1
        continue
    prior_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
print('prior unique rules', len(prior_rules), 'prior masks', len(prior_hashes),
      'unparsed', unparsed_prior)

# ---------------- build NEW variants ----------------
variants = {}
skipped_prior = 0
skipped_dup = 0


def add_variant(name, mask):
    global skipped_prior, skipped_dup
    if mask is None or not mask.any():
        return
    h = hashlib.md5(mask.tobytes()).hexdigest()
    if h in prior_hashes:
        skipped_prior += 1
        return
    if name in variants or h in seen_hashes:
        skipped_dup += 1
        return
    seen_hashes.add(h)
    variants[name] = mask


seen_hashes = set()

# (a) new atoms
for nn, mm in new_atoms.items():
    add_variant(nn, mm)

# (b) new x all (old + new)
all_names = list(all_atoms.keys())
for nn, nm in new_atoms.items():
    for on in all_names:
        if on == nn:
            continue
        add_variant(f'{nn} & {on}', nm & all_atoms[on])

# (c) price-focus x new context/model atom x old situational atom (triples)
pf_names = ['price>=0.95', 'price>=0.96', 'price>=0.97', 'price>=0.975',
            'price_band[0.98,0.99)', 'price==0.98', 'price_band[0.97,0.98)',
            'price==0.99']
new_context = [k for k in new_atoms if k.startswith(('ticket_', 'game_', 'price_below',
                                                    'same_', 'leg_is', 'both_models', 'model_',
                                                    'cal_p_band', 'model_p_band', 'confirm_',
                                                    'abs_model', 'price_ge95'))]
sit_old = ['mtype=props', 'mtype=game_lines', 'mtype=prop_reb', 'mtype=prop_ast',
           'mtype=prop_3pt', 'mtype=prop_pts', 'side=yes', 'side=no', 'live=False',
           'prot=False', 'b2b=False', 'home_away=home', 'home_away=away',
           'abs_spread>=7', 'base_l5_min>=28', 'base_start_rate_l10>=0.8',
           'lead_h>=1', 'rest_days>=2']
for pn in pf_names:
    pm = all_atoms[pn]
    for cn in new_context:
        cm = new_atoms[cn]
        for sn in sit_old:
            add_variant(f'{pn} & {cn} & {sn}', pm & cm & all_atoms[sn])

# (d) curated OR composites (new family; prior OR refs were not in ledger)
or_rules = [
    'price>=0.97 & (model_p>=0.95 | cal_p>=0.95)',
    'price>=0.97 & (model_p>=price | cal_p>=price)',
    'price>=0.95 & (model_p>=0.95 | cal_p>=0.95)',
    'price>=0.95 & (ticket_other_highprice>=1 | game_hi_other>=1)',
    'price>=0.95 & (ticket_size>=2 | same_player_legs>=2)',
    'price>=0.97 & (ticket_size>=2 | game_hi_other>=1)',
    'price>=0.97 & (base_l5_min>=28 | model_p>=0.95)',
    'price>=0.97 & (base_start_rate_l10>=0.8 | model_p>=0.95)',
    'price>=0.98 & (model_p>=0.95 | cal_p>=0.95)',
    'price>=0.98 & (ticket_size>=2 | game_hi_other>=1)',
]
for r in or_rules:
    add_variant(r, D.eval_rule(all_atoms, r))

print('new unique variants:', len(variants), 'skipped duplicate-of-prior:', skipped_prior,
      'skipped dup:', skipped_dup, 'discovery n:', len(disc))

# ---------------- evaluation ----------------
hit_arr = disc['hit'].to_numpy(float)
price_arr = disc['price'].to_numpy(float)
r0 = hit_arr - price_arr
game_code, _ = pd.factorize(disc['game_key'])
date_code, _ = pd.factorize(disc['placed_date'])
tick_code, _ = pd.factorize(disc['ticket'])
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
    return float(stats.t.sf(t, df=G - 1)), G


def eval_mask(mask):
    n = int(mask.sum())
    if n == 0:
        return None
    k = int(hit_arr[mask].sum())
    price = float(price_arr[mask].mean())
    hit = k / n
    edge = hit - price
    wlo, whi = D.wilson(k, n)
    pg, ng = cluster_p(mask, game_code)
    pd_, nd = cluster_p(mask, date_code)
    pt, nt = cluster_p(mask, tick_code)
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)
    p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
    rec = dict(
        n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
        edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
        p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
        p_edge_ticket=round(pt, 6),
        p_edge_binom=round(pb, 6), p_edge_cons=round(p_cons, 6),
        p_hit_gt97=round(p97, 6),
        n_games=int(len(np.unique(game_code[mask]))),
        n_dates=int(len(np.unique(date_code[mask]))),
        n_tickets=int(len(np.unique(tick_code[mask]))),
    )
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
for idx, (name, mask) in enumerate(variants.items()):
    rec = eval_mask(mask)
    if rec is None:
        continue
    rec['variant_id'] = idx
    rec['rule'] = name
    records.append(rec)

ledger = pd.DataFrame(records)
m = len(ledger)
p = ledger['p_edge_cons'].fillna(1.0).to_numpy(float)
q = D.bh_q(p)
ledger['q_bh_edge'] = np.round(q, 6)
ledger['bonf_sig_edge'] = p <= (0.10 / m)
ledger['bh_sig_edge_q10'] = q <= 0.10
p97 = ledger['p_hit_gt97'].fillna(1.0).to_numpy(float)
ledger['q_bh_hit_gt97'] = np.round(D.bh_q(p97), 6)

# combined BH with prior R1 + R2 p-values
prior_p = []
for f in (R1 / 'discovery_variants_ledger.jsonl', R2 / 'refill2_discovery_ledger.jsonl'):
    pl = pd.read_json(f, lines=True)
    prior_p.append(pd.to_numeric(pl['p_edge_cons'], errors='coerce').fillna(1.0).to_numpy(float))
prior_p = np.concatenate(prior_p) if prior_p else np.array([])
comb_p = np.concatenate([prior_p, p])
comb_q = D.bh_q(comb_p)
ledger['q_bh_edge_combined'] = np.round(comb_q[len(prior_p):], 6)
ledger['bh_comb_sig'] = comb_q[len(prior_p):] <= 0.10
ledger = ledger.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)

with open(OUT / 'r3_discovery_ledger.jsonl', 'w') as f:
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
passing = ledger[cand_mask].sort_values(['min_fold_hit', 'n', 'hit'],
                                        ascending=[False, False, False])
candidate_rules = passing['rule'].head(40).tolist()

new_reference_rules = [
    'price==0.95',
    'price==0.96',
    'price>=0.955',
    'price>=0.965',
    'ticket_size>=3',
    'ticket_other_highprice>=1',
    'game_hi_other>=1',
    'both_models>=price',
    'model_p_band[0.98,0.99)',
    'cal_p_band[0.97,0.98)',
    'confirm_score>=3',
    'price>=0.97 & ticket_size>=3',
    'price>=0.97 & ticket_other_highprice>=1',
    'price>=0.97 & game_hi_other>=1',
    'price>=0.97 & both_models>=price',
    'price>=0.97 & model_p_band[0.98,0.99)',
    'price==0.98 & ticket_size>=3',
    'price==0.98 & game_hi_other>=1',
    'price==0.98 & model_p_band[0.98,0.99)',
]
# add best new refs from ledger that are evaluable on holdout
for r in new_reference_rules[:]:
    try:
        D.eval_rule(all_atoms, r)
    except Exception:
        new_reference_rules.remove(r)
new_reference_rules = [r for r in new_reference_rules if r not in candidate_rules]

# prior key references re-scored once on this pass's holdout for continuity
prior_reference_rules = [
    'price==0.98',
    'price==0.99',
    'price>=0.975',
    'price>=0.985',
    'price_band[0.98,0.99)',
    'price_band[0.975,0.985)',
    'price>=0.97',
    'model_p>=0.98',
    'cal_p>=0.97',
    'prot=True & price>=0.97',
    'n_tickets>=3 & model_p>=0.95',
    'price>=0.97 & (model_p>=0.98 | cal_p>=0.97)',
]

summary = dict(
    lane='GB200-002 R3 refill3 (NBA near-locks)',
    discovery_n=int(len(disc)),
    discovery_dates=int(disc['placed_date'].nunique()),
    discovery_games=int(disc['game_key'].nunique()),
    holdout_n_no_outcomes=int(len(hold)),
    variant_count_new=int(m),
    skipped_duplicate_of_prior=int(skipped_prior),
    skipped_internal_dup=int(skipped_dup),
    prior_rule_count=int(len(prior_rules)),
    prior_mask_count=int(len(prior_hashes)),
    variants_n_ge_20=int((ledger['n'] >= 20).sum()),
    bh_sig_edge_q10_new=int(ledger['bh_sig_edge_q10'].sum()),
    bonf_sig_edge_new=int(ledger['bonf_sig_edge'].sum()),
    bh_sig_edge_q10_combined=int(ledger['bh_comb_sig'].sum()),
    bh_sig_hit_gt97_new=int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
    candidate_pass_count=int(len(passing)),
    candidate_count=int(len(candidate_rules)),
    candidates=candidate_rules,
    new_reference_rules=new_reference_rules,
    prior_reference_rules=prior_reference_rules,
)
with open(OUT / 'r3_discovery_summary.json', 'w') as f:
    json.dump(summary, f, indent=1)

manifest = dict(
    frozen_at='2026-12-30',
    selection_basis='discovery only (is_holdout==0), frozen before any holdout scoring in R3',
    candidate_rules=candidate_rules,
    new_reference_rules=new_reference_rules,
    prior_reference_rules=prior_reference_rules,
    frozen_rule_count=len(candidate_rules) + len(new_reference_rules) + len(prior_reference_rules),
    variant_count_new=m,
    prior_variant_count=int(len(prior_rules)),
    discovery_mask_hash_guard='MD5 of boolean mask; prior R1+R2 masks excluded',
)
with open(OUT / 'r3_frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1)

print(json.dumps({k: v for k, v in summary.items() if k not in ('candidates', 'new_reference_rules', 'prior_reference_rules')}, indent=1)[:1500])
print('top candidates:')
print(passing.head(15)[['rule', 'n', 'hit', 'price', 'edge', 'p_edge_cons', 'min_fold_hit', 'folds_tested']].to_string(index=False))
print('top edge-by-q:')
print(ledger.sort_values(['q_bh_edge', 'n'], ascending=[True, False]).head(12)[['rule', 'n', 'hit', 'price', 'edge', 'p_edge_cons', 'q_bh_edge', 'min_fold_hit']].to_string(index=False))
