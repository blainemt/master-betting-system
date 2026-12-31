#!/usr/bin/env python3
"""GB200-010-R2 (NHL B_nearlocks refill pass 2): NEW discovery variant scan.

Discovery only (is_holdout == 0). New dimensions and interactions not in the
GB200-010 48-atom / pair grid: joined real_legs_preholdout l10/role/position
features, finer price ticks/bands, model-gap/fallback flags, finer lead/rest
bins, player multi-leg context, plus targeted 3-way extensions of the prior
4 candidate bases and 80-95% band. Every variant logged; BH q=0.10 and
Bonferroni applied. Masks identical to any prior GB200-010 variant are
dropped and counted. Holdout is not read here.
"""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
IN = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work'
PRIOR = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'
PRIOR.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)

import sys
sys.path.insert(0, str(PRIOR))
from rules_nhl import ATOMS, mask_for  # noqa: E402

# ---------------- load + derive NHL discovery frame ----------------
df = pd.read_parquet(IN / 'real_distinct_legs.parquet')
nhl = df[df['sport'].str.lower() == 'nhl'].copy().reset_index(drop=True)
st = pd.to_datetime(nhl['start'], utc=True).dt.tz_convert('America/New_York')
nhl['slate_date_et'] = st.dt.strftime('%Y-%m-%d')
nhl['start_hour_et'] = st.dt.hour
nhl['weekday_et'] = st.dt.dayofweek
nhl['weekend_et'] = nhl['weekday_et'] >= 5
nhl['price_cent'] = (nhl['price'] * 100).round().astype(int)
nhl['fallback_cal_eq_price'] = (nhl['cal_p'].notna()) & (np.isclose(nhl['cal_p'].fillna(-1), nhl['price']))
nhl['has_model'] = nhl['model_p'].notna() | nhl['cal_p'].notna()

# join real_legs_preholdout features (deduped per ticker|side; pregame rolling features only)
rows = []
with open(IN / 'real_legs_preholdout.jsonl') as f:
    for line in f:
        r = json.loads(line)
        if str(r.get('sport', '')).lower() == 'nhl':
            rows.append(r)
rl = pd.DataFrame(rows)
rl['key'] = rl['ticker'].astype(str) + '|' + rl['side'].astype(str)
feat_cols = ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min',
             'n_prior', 'pos', 'stat', 'line', 'live_state_reason']
rlg = rl.sort_values('live_state_reason', na_position='last').groupby('key').agg(
    {c: 'first' for c in feat_cols})
nhl['key'] = nhl['market_ticker'].astype(str) + '|' + nhl['side'].astype(str)
nhl = nhl.merge(rlg, left_on='key', right_index=True, how='left')
for c in ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min', 'n_prior']:
    nhl[c] = pd.to_numeric(nhl[c], errors='coerce')
nhl['has_live_state_text'] = nhl['live_state_reason'].notna()

# player multi-leg context: same player with >=2 distinct legs in same game
nhl['player_multi_leg'] = False
pm = nhl[nhl['player'].notna()].groupby(['game_key', 'player']).size()
multi_keys = set(pm[pm >= 2].index.tolist())
nhl['player_multi_leg'] = [((g, p) in multi_keys) if pd.notna(p) else False
                           for g, p in zip(nhl['game_key'], nhl['player'])]

disc = nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True)
disc['fold'] = 0
date_counts = disc.groupby('slate_date_et').size().sort_index()
cum = date_counts.cumsum() / date_counts.sum()
fold_of_date = {d: (1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)) for d, c in cum.items()}
disc['fold'] = disc['slate_date_et'].map(fold_of_date)
fold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}
fold_sizes = {str(f): int((disc['fold'] == f).sum()) for f in (1, 2, 3)}

# ---------------- fast statistics on discovery ----------------
hit = disc['hit'].to_numpy(float)
price = disc['price'].to_numpy(float)
rvec = hit - price
game_codes, _ = pd.factorize(disc['game_key'])
date_codes, _ = pd.factorize(disc['slate_date_et'])
G_all = game_codes.max() + 1
D_all = date_codes.max() + 1
fold_arr = disc['fold'].to_numpy(int)


def _cluster_p(mask, codes, n_all):
    r = rvec[mask]
    n = len(r)
    if n < 2:
        return 1.0, 0
    mu = r.mean()
    cnt = np.bincount(codes[mask], minlength=n_all)
    u = np.bincount(codes[mask], weights=r - mu, minlength=n_all)
    present = cnt > 0
    G = int(present.sum())
    if G < 2:
        return 1.0, G
    uu = u[present]
    var = (G / (G - 1)) * float(np.sum(uu * uu)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def fast_stats(mask):
    n = int(mask.sum())
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None,
                    wilson_lo=None, wilson_hi=None,
                    p_edge_game=None, p_edge_date=None, p_edge_binom=None,
                    p_edge_cons=None, p_hit_gt97=None, n_games=0, n_dates=0)
    k = int(hit[mask].sum())
    h = k / n
    p = float(price[mask].mean())
    e = h - p
    z = 1.959963984540054
    den = 1 + z * z / n
    ctr = (h + z * z / (2 * n)) / den
    half = z * math.sqrt(h * (1 - h) / n + z * z / (4 * n * n)) / den
    wlo = max(0.0, ctr - half)
    whi = min(1.0, ctr + half)
    pg, ng = _cluster_p(mask, game_codes, G_all)
    pd_, nd = _cluster_p(mask, date_codes, D_all)
    p0 = min(max(p, 1e-9), 1 - 1e-9)
    pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
    return dict(n=n, hits=k, hit=round(h, 6), price=round(p, 6),
                edge=round(e, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(min(1.0, max(pg, pd_, pb)), 6),
                p_hit_gt97=round(p97, 6), n_games=int(ng), n_dates=int(nd))


# ---------------- atom definitions ----------------
# New dimensions (not in prior GB200-010 48-atom grid; l10/pos/stat/live_state
# text are also not in the GB200-009-R1 1,007-variant band grid).
new_atoms = {
    # joined role/rolling features (Dec 1-22 discovery coverage; F2/F3 only, no holdout)
    'l10_side_rate>=0.6': lambda d: d['l10_side_rate'] >= 0.6,
    'l10_side_rate>=0.7': lambda d: d['l10_side_rate'] >= 0.7,
    'l10_side_rate>=0.8': lambda d: d['l10_side_rate'] >= 0.8,
    'l10_side_rate>=0.9': lambda d: d['l10_side_rate'] >= 0.9,
    'l10_side_rate<=0.5': lambda d: d['l10_side_rate'] <= 0.5,
    'l10_reach<=0.1': lambda d: d['l10_reach'] <= 0.1,
    'l10_reach>=0.5': lambda d: d['l10_reach'] >= 0.5,
    'l10_mean>=1.0': lambda d: d['l10_mean'] >= 1.0,
    'l10_mean>=1.5': lambda d: d['l10_mean'] >= 1.5,
    'l5_min<15': lambda d: d['l5_min'] < 15,
    'l5_min>=20': lambda d: d['l5_min'] >= 20,
    'season_min>=18': lambda d: d['season_min'] >= 18,
    'pos=C': lambda d: d['pos'] == 'C',
    'pos=D': lambda d: d['pos'] == 'D',
    'pos=wing': lambda d: d['pos'].isin(['L', 'R']),
    'stat=pts': lambda d: d['stat'] == 'pts',
    'stat=goals': lambda d: d['stat'] == 'goals',
    'stat=ast': lambda d: d['stat'] == 'ast',
    # model / fallback structure
    'has_model=True': lambda d: d['has_model'] == True,  # noqa: E712
    'fallback_cal_eq_price=True': lambda d: d['fallback_cal_eq_price'] == True,  # noqa: E712
    'model_p-price>=0.05': lambda d: (d['model_p'] - d['price']) >= 0.05,
    'cal_p-price>=0.05': lambda d: (d['cal_p'] - d['price']) >= 0.05,
    'model_p<price': lambda d: d['model_p'] < d['price'],
    # finer price cells
    'price_cent=95': lambda d: d['price_cent'] == 95,
    'price_cent=96': lambda d: d['price_cent'] == 96,
    'price_cent=97': lambda d: d['price_cent'] == 97,
    'price_band[0.95,0.96)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.96),
    'price_band[0.96,0.97)': lambda d: (d['price'] >= 0.96) & (d['price'] < 0.97),
    'price_band[0.93,0.95)': lambda d: (d['price'] >= 0.93) & (d['price'] < 0.95),
    # in-game state text / finer schedule bins
    'has_live_state_text': lambda d: d['has_live_state_text'] == True,  # noqa: E712
    'lead_h<=1': lambda d: (d['lead_h'] > 0) & (d['lead_h'] <= 1),
    'lead_h(2,4]': lambda d: (d['lead_h'] > 2) & (d['lead_h'] <= 4),
    'lead_h>12': lambda d: d['lead_h'] > 12,
    'rest_days==2': lambda d: d['rest_days'] == 2,
    'rest_days==3': lambda d: d['rest_days'] == 3,
    'rest_days>=4': lambda d: d['rest_days'] >= 4,
    'n_tickets=1': lambda d: d['n_tickets'] == 1,
    'player_multi_leg': lambda d: d['player_multi_leg'] == True,  # noqa: E712
}

old_atom_names = [
    'price>=0.90', 'price>=0.93', 'price>=0.95', 'price>=0.97',
    'price_band[0.80,0.85)', 'price_band[0.85,0.90)',
    'price_band[0.90,0.95)', 'price_band[0.95,0.97)',
    'mtype=props', 'mtype=prop_pts', 'mtype=prop_goal', 'mtype=prop_ast',
    'mtype=game_lines', 'mtype=total', 'mtype=team_total', 'mtype=spread',
    'side=no', 'side=yes', 'live=True', 'live=False', 'b2b=True', 'b2b=False',
    'opp_b2b=True', 'rest_days>=2', 'rest_days==1', 'home_away=away',
    'home_away=home', 'abs_spread>=1.5',
    'lead_h>=1', 'lead_h[0,2]', 'lead_h>4', 'model_p>=0.90', 'model_p>=0.95',
    'model_p>=price', 'cal_p>=0.90', 'n_tickets>=2', 'n_tickets>=3',
]

# prior GB200-010 mask hashes on the same discovery universe
prior_rules = []
with open(PRIOR / 'discovery_variants_ledger.jsonl') as f:
    for line in f:
        prior_rules.append(json.loads(line)['rule'])
prior_hashes = set()
for r in prior_rules:
    m = mask_for(disc, r).fillna(False).to_numpy(bool)
    prior_hashes.add(m.tobytes())

# evaluate atom masks
all_atoms = {}
for name in old_atom_names:
    all_atoms[name] = ATOMS[name](disc).fillna(False).to_numpy(bool)
for name, fn in new_atoms.items():
    all_atoms[name] = fn(disc).fillna(False).to_numpy(bool)
# drop constant / empty atoms
drop_const = []
for name in list(all_atoms):
    m = all_atoms[name]
    if m.sum() == 0 or m.sum() == len(disc):
        drop_const.append(name)
        del all_atoms[name]

# base masks for triple generation
def base_mask(rule):
    return mask_for(disc, rule).fillna(False).to_numpy(bool)

bases = {
    'base_price95_away': base_mask('price>=0.95 & home_away=away'),
    'base_price93_oppb2b': base_mask('price>=0.93 & opp_b2b=True'),
    'base_price95_live': base_mask('price>=0.95 & live=True'),
    'base_price95': base_mask('price>=0.95'),
    'base_band90_95': base_mask('price_band[0.90,0.95)'),
    'base_band80_95': (disc['price'] >= 0.80) & (disc['price'] < 0.95),
}
bases = {k: np.asarray(v, dtype=bool) for k, v in bases.items()}

curated_extra_names = [
    'home_away=away', 'home_away=home', 'live=True', 'live=False', 'opp_b2b=True',
    'side=no', 'mtype=prop_goal', 'mtype=prop_pts', 'mtype=props', 'rest_days>=2',
    'lead_h>=1', 'l10_side_rate>=0.7', 'l10_side_rate>=0.8', 'l10_reach<=0.1',
    'l5_min<15', 'n_tickets=1', 'model_p>=0.90', 'has_model=True',
]
# add live=False / n_tickets=1 if absent from ATOMS? define here
extra_masks = {}
for name in curated_extra_names:
    if name in all_atoms:
        extra_masks[name] = all_atoms[name]
    elif name == 'live=False':
        extra_masks[name] = (disc['live'] == False).to_numpy(bool)  # noqa: E712
    elif name == 'n_tickets=1':
        extra_masks[name] = (disc['n_tickets'] == 1).to_numpy(bool)
    elif name == 'rest_days>=2':
        extra_masks[name] = (disc['rest_days'] >= 2).to_numpy(bool)

# ---------------- generate variants ----------------
variants = {}   # hash -> (family, rule, mask)
eligible_prior = 0
empty_or_full = 0


def add_variant(family, rule, m):
    global eligible_prior, empty_or_full
    m = np.asarray(m, dtype=bool)
    s = int(m.sum())
    if s == 0 or s == len(disc):
        empty_or_full += 1
        return
    h = m.tobytes()
    if h in prior_hashes:
        eligible_prior += 1
        return
    if h in variants:
        return
    variants[h] = (family, rule, m)


# 1) new 1-way
for name, m in all_atoms.items():
    if name in new_atoms:
        add_variant('new_1way', name, m)

# 2) new 2-way: new x old and new x new
new_names = [n for n in all_atoms if n in new_atoms]
old_names = [n for n in all_atoms if n not in new_atoms]
for n1 in new_names:
    for n2 in old_names:
        add_variant('new_2way', f'{n1} & {n2}', all_atoms[n1] & all_atoms[n2])
for i in range(len(new_names)):
    for j in range(i + 1, len(new_names)):
        n1, n2 = new_names[i], new_names[j]
        add_variant('new_2way', f'{n1} & {n2}', all_atoms[n1] & all_atoms[n2])

# 3) candidate-base extensions (candidate base + single atom) -> 3-atom rules
cand_base_names = ['base_price95_away', 'base_price93_oppb2b', 'base_price95_live']
cand_base_rules = {
    'base_price95_away': 'price>=0.95 & home_away=away',
    'base_price93_oppb2b': 'price>=0.93 & opp_b2b=True',
    'base_price95_live': 'price>=0.95 & live=True',
}
for bk in cand_base_names:
    bm = bases[bk]
    br = cand_base_rules[bk]
    for name, m in all_atoms.items():
        # skip atoms already part of the base
        if name in br:
            continue
        add_variant('cand_ext', f'{br} & {name}', bm & m)

# 4) targeted 3-way: base & two curated extras
extra_names = list(extra_masks)
for bk, bm in bases.items():
    for i in range(len(extra_names)):
        for j in range(i + 1, len(extra_names)):
            n1, n2 = extra_names[i], extra_names[j]
            add_variant('new_3way', f'{bk} & {n1} & {n2}', bm & extra_masks[n1] & extra_masks[n2])

print(f'families raw unique variants: {len(variants)} (prior-mask duplicates dropped: {eligible_prior}, empty/full: {empty_or_full})')
print('dropped constant atoms:', drop_const)
print('fold dates/sizes:', fold_sizes)

# ---------------- evaluate all variants on discovery ----------------
records = []
for idx, (h, (family, rule, mask)) in enumerate(variants.items()):
    s = fast_stats(mask)
    if s['n'] == 0:
        continue
    folds = {}
    for f in (1, 2, 3):
        folds[f] = fast_stats(mask & (fold_arr == f))
    eval_folds = [f for f in (1, 2, 3) if folds[f]['n'] >= 5]
    folds_same_sign = sum(1 for f in eval_folds if (folds[f]['edge'] or 0) > 0)
    fold_hits = [folds[f]['hit'] for f in eval_folds]
    rec = dict(variant_id=idx, family=family, rule=rule, **s,
               folds_tested=len(eval_folds), folds_same_sign=folds_same_sign,
               fold1_n=folds[1]['n'], fold1_hit=folds[1]['hit'], fold1_edge=folds[1]['edge'],
               fold2_n=folds[2]['n'], fold2_hit=folds[2]['hit'], fold2_edge=folds[2]['edge'],
               fold3_n=folds[3]['n'], fold3_hit=folds[3]['hit'], fold3_edge=folds[3]['edge'],
               min_fold_hit=round(min(fold_hits), 4) if fold_hits else None,
               max_fold_hit=round(max(fold_hits), 4) if fold_hits else None)
    records.append(rec)

ledger = pd.DataFrame(records)

# BH q=0.10 and Bonferroni on conservative edge p and hit>97 p
for pcol, qcol, bcol in [
    ('p_edge_cons', 'q_bh_edge', 'bonf_sig_edge'),
    ('p_hit_gt97', 'q_bh_hit_gt97', 'bonf_sig_hit_gt97'),
]:
    m_all = len(ledger)
    p = ledger[pcol].fillna(1.0).to_numpy(float)
    order = np.argsort(p)
    q = np.empty(m_all)
    prev = 1.0
    for rank_pos in range(m_all - 1, -1, -1):
        i = order[rank_pos]
        rank = rank_pos + 1
        val = min(prev, p[i] * m_all / rank)
        q[i] = min(1.0, val)
        prev = val
    ledger[qcol] = np.round(q, 6)
    ledger[bcol] = p <= 0.10 / m_all

ledger = ledger.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)

# Pre-holdout candidate selection: same rule as prior GB200-010 NHL relaxed selection
cand_mask = (
    (ledger['n'] >= 20) & (ledger['hit'] >= 0.97) &
    (ledger['wilson_lo'] >= 0.85) & (ledger['folds_tested'] >= 2) &
    (ledger['min_fold_hit'] >= 0.93) & (ledger['folds_same_sign'] >= 2)
)
cands = ledger[cand_mask].sort_values(['n', 'hit', 'p_edge_cons'], ascending=[False, False, True])

# strict NBA-style Wilson>=0.93
strict_mask = cand_mask & (ledger['wilson_lo'] >= 0.93)
strict_cands = ledger[strict_mask]

# priority 80-95 band summary
band_led = ledger[ledger['rule'].str.contains('band80_95|band90_95|0\\.80,0\\.95|price>=0\\.80|price>=0\\.85')]
prio_led = ledger[ledger['rule'].str.contains('0\\.80', regex=False) | ledger['rule'].str.contains('0\\.8[0-9]', regex=True)]

ledger.to_csv(WORK / 'refill2_variants_ledger.csv', index=False)

summary = dict(
    discovery_n=int(len(disc)),
    discovery_dates=int(disc['slate_date_et'].nunique()),
    discovery_games=int(disc['game_key'].nunique()),
    fold_dates={str(k): v for k, v in fold_dates.items()},
    fold_sizes=fold_sizes,
    new_atom_count=len(new_atoms),
    old_atom_count=len(old_names),
    dropped_constant_atoms=drop_const,
    prior_010_mask_duplicates_dropped=int(eligible_prior),
    empty_or_full_masks_dropped=int(empty_or_full),
    variant_count_total=int(len(ledger)),
    families=ledger['family'].value_counts().to_dict(),
    variants_n_ge_20=int((ledger['n'] >= 20).sum()),
    variants_n_ge_10=int((ledger['n'] >= 10).sum()),
    bh_sig_edge_q10_count=int(ledger['bh_sig_edge_q10' if 'bh_sig_edge_q10' in ledger else 'bonf_sig_edge'].sum()) if False else int((ledger['q_bh_edge'] <= 0.10).sum()),
    bonf_sig_edge_count=int(ledger['bonf_sig_edge'].sum()),
    bh_sig_hit_gt97_q10_count=int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
    bonf_sig_hit_gt97_count=int(ledger['bonf_sig_hit_gt97'].sum()),
    candidate_count=int(len(cands)),
    strict_candidate_count=int(len(strict_cands)),
    candidates=cands.to_dict('records'),
    strict_candidates=strict_cands.to_dict('records'),
    top_by_n=ledger[ledger['n'] >= 20].sort_values(['hit', 'n'], ascending=[False, False]).head(60).to_dict('records'),
    top_by_p=ledger.sort_values('p_edge_cons').head(40).to_dict('records'),
    bh_edge=ledger[ledger['q_bh_edge'] <= 0.10].to_dict('records'),
    bh_hit97=ledger[ledger['q_bh_hit_gt97'] <= 0.10].to_dict('records'),
    bonf_edge=ledger[ledger['bonf_sig_edge']].to_dict('records'),
)
with open(WORK / 'refill2_scan_summary.json', 'w') as f:
    json.dump(summary, f, indent=1, default=str)

cols = ['family', 'rule', 'n', 'hits', 'hit', 'price', 'edge', 'wilson_lo', 'folds_tested',
        'folds_same_sign', 'min_fold_hit', 'p_edge_cons', 'q_bh_edge', 'q_bh_hit_gt97']
print('\nsummary counts:', {k: summary[k] for k in ['variant_count_total', 'families', 'bh_sig_edge_q10_count',
      'bonf_sig_edge_count', 'bh_sig_hit_gt97_q10_count', 'bonf_sig_hit_gt97_count', 'candidate_count', 'strict_candidate_count']})
print('\nCandidates (relaxed selection):', len(cands))
if len(cands):
    print(cands[cols + ['fold1_n', 'fold1_hit', 'fold2_n', 'fold2_hit', 'fold3_n', 'fold3_hit']].head(40).to_string(index=False))
print('\nTop by p_edge_cons:')
print(ledger.sort_values('p_edge_cons')[cols].head(25).to_string(index=False))
print('\nBH edge pass:')
print(ledger[ledger['q_bh_edge'] <= 0.10][cols].head(30).to_string(index=False))
print('\nBH hit>97 pass:')
print(ledger[ledger['q_bh_hit_gt97'] <= 0.10][cols].head(30).to_string(index=False))
print('\nNear-lock 95+ new variants (n>=10):')
p95 = ledger[ledger['rule'].str.contains(r'95|price_cent=9[567]', regex=True) & (ledger['n'] >= 10)]
print(p95.sort_values(['hit', 'n'], ascending=[False, False])[cols].head(35).to_string(index=False))
print('\n80-95 band new variants (n>=20, hit desc):')
p80 = ledger[ledger['rule'].str.contains(r'0\.8[0-9]|price>=0\.8|band80|band90', regex=True) & (ledger['n'] >= 20)]
print(p80.sort_values(['hit', 'n'], ascending=[False, False])[cols].head(35).to_string(index=False))
print('\nl10 rule top (n>=20):')
pl10 = ledger[ledger['rule'].str.contains('l10|pos=|stat=|l5_min|season_min', regex=True) & (ledger['n'] >= 20)]
print(pl10.sort_values(['hit', 'n'], ascending=[False, False])[cols].head(30).to_string(index=False))
