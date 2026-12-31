#!/usr/bin/env python3
"""GB200-026-R1 NFL B_nearlocks refill pass 1: discovery-only new variant scan.

Runs on Agent37 (heavy compute offload). Reads exported research inputs from
AGENT37_INPUT_DIR, writes compact ledgers/summaries to AGENT37_OUTPUT_DIR.
NFL only. Holdout rows are never read for discovery/tuning; a frozen manifest
is written before any holdout scoring (done by a separate local lightweight script).
"""
import os
import sys
import json
import math
import hashlib
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ.get('AGENT37_INPUT_DIR', '/workspace/master-betting/research/gb200_zero_miss/inputs'))
OUT_DIR = Path(os.environ.get('AGENT37_OUTPUT_DIR', str(Path(__file__).resolve().parent / 'out')))
OUT_DIR.mkdir(parents=True, exist_ok=True)

for p in [Path(__file__).resolve().parent, Path.cwd(), IN_DIR, IN_DIR / 'inputs']:
    if (p / 'refill1_atoms.py').exists():
        sys.path.insert(0, str(p))
        break
import refill1_atoms as A


def find_input(name):
    for c in [IN_DIR / name, IN_DIR / 'inputs' / name, Path.cwd() / name]:
        if c.exists():
            return c
    for p in IN_DIR.rglob(name):
        if p.is_file():
            return p
    raise FileNotFoundError(name)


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
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rp in range(m - 1, -1, -1):
        i = order[rp]
        val = min(prev, p[i] * m / (rp + 1))
        q[i] = min(1.0, val)
        prev = val
    return q


class FastEval:
    def __init__(self, df, price_col='price', game_col='game_key', date_col='placed_date', hit_col='hit'):
        self.hit = df[hit_col].to_numpy(float)
        self.price = df[price_col].to_numpy(float)
        self.gcodes, _ = pd.factorize(df[game_col])
        self.dcodes, _ = pd.factorize(df[date_col])
        self.n = len(df)

    def cluster_p(self, idx, codes):
        n = len(idx)
        if n < 2:
            return 1.0, 0
        r = self.hit[idx] - self.price[idx]
        mu = float(r.mean())
        c = codes[idx]
        u = np.bincount(c, weights=r - mu)
        G = int(np.count_nonzero(u))
        if G < 2:
            return 1.0, G
        var = (G / (G - 1.0)) * float(np.sum(u * u)) / (n * n)
        if var <= 1e-18:
            return (0.0 if mu > 0 else 1.0), G
        t = mu / math.sqrt(var)
        return float(stats.t.sf(t, df=G - 1)), G

    def stats(self, mask):
        idx = np.flatnonzero(mask)
        n = len(idx)
        if n == 0:
            return dict(n=0, hits=0, hit=None, price=None, edge=None, wilson_lo=None,
                        wilson_hi=None, p_edge_game=None, p_edge_date=None,
                        p_edge_binom=None, p_edge_cons=None, p_hit_gt97=None,
                        n_games=0, n_dates=0)
        k = int(self.hit[idx].sum())
        hit = k / n
        price = float(self.price[idx].mean())
        wlo, whi = wilson(k, n)
        pg, ng = self.cluster_p(idx, self.gcodes)
        pd_, nd = self.cluster_p(idx, self.dcodes)
        pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
        p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
        return dict(
            n=n, hits=k, hit=round(hit, 6), price=round(price, 6), edge=round(hit - price, 6),
            wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
            p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
            p_edge_binom=round(pb, 6), p_edge_cons=round(max(pg, pd_, pb), 6),
            p_hit_gt97=round(p97, 6), n_games=ng, n_dates=nd,
        )


def fold_stats(hit, price, mask, fold_codes, fold_vals, min_n=5, pos_sign=True):
    out = {}
    edges = []
    hits = []
    tested = 0
    same = 0
    for fv in fold_vals:
        fm = mask & (fold_codes == fv)
        idx = np.flatnonzero(fm)
        n = len(idx)
        if n == 0:
            out[fv] = dict(n=0, hit=None, price=None, edge=None)
            continue
        k = int(hit[idx].sum())
        h = k / n
        pr = float(price[idx].mean())
        ed = h - pr
        out[fv] = dict(n=n, hit=round(h, 6), price=round(pr, 6), edge=round(ed, 6))
        if n >= min_n:
            tested += 1
            hits.append(h)
            edges.append(ed)
            if pos_sign and ed > 0:
                same += 1
            if (not pos_sign) and ed < 0:
                same += 1
    return dict(folds=out, folds_tested=tested, folds_same_sign=same,
                min_fold_hit=round(min(hits), 4) if hits else None,
                max_fold_hit=round(max(hits), 4) if hits else None)


# =====================================================================
# 1) REAL DISTINCT LEGS (NFL): new atoms / pairs / triples, discovery only
# =====================================================================
real_path = find_input('real_distinct_legs.parquet')
raw_real = pd.read_parquet(real_path)
raw_real = raw_real[raw_real['sport'].astype(str).str.lower() == 'nfl'].copy()
disc = raw_real[raw_real['is_holdout'] == 0].copy().reset_index(drop=True)
del raw_real
disc = A.prepare_real(disc)

# prior 878 discovery masks (reconstruct exactly as prior pass 0)
prior_cond = {n: fn(disc).fillna(False) for n, fn in A.PRIOR_ATOMS.items()}
prior_kept = {n: m for n, m in prior_cond.items() if 0 < int(m.sum()) < len(disc)}
prior_hashes = set()
for n, m in prior_kept.items():
    prior_hashes.add(hashlib.md5(m.to_numpy(bool).tobytes()).hexdigest())
p_names = list(prior_kept.keys())
for i in range(len(p_names)):
    for j in range(i + 1, len(p_names)):
        m = prior_kept[p_names[i]].to_numpy(bool) & prior_kept[p_names[j]].to_numpy(bool)
        if m.any():
            prior_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
print('prior real masks', len(prior_hashes))

cond = {n: fn(disc).fillna(False) for n, fn in A.REAL_ATOMS.items()}
kept = {n: m for n, m in cond.items() if 0 < int(m.sum()) < len(disc)}
new_names = [n for n in A.NEW_ATOMS if n in kept]
core = ['price>=0.95', 'price>=0.97', 'price_band[0.90,0.95)', 'price_band[0.85,0.90)',
        'side=yes', 'side=no', 'live=True', 'live=False', 'live_missing', 'prot=True',
        'prop_recyds_no', 'not_prop_recyds_no', 'mtype=props', 'mtype=game_lines',
        'model_p>=price', 'model_p_missing', 'cal_p_missing', 'n_tickets>=2', 'lead_h>=8',
        'ticket_n_legs>=10', 'ticket_n_games>=2', 'days_before_game>=1', 'game_n_legs>=25',
        'tag_present', 'tag_has_PROT']
core = [c for c in core if c in kept]

variants = {}


def add_variant(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in prior_hashes or h in variants:
        return
    variants[h] = (name, m)


for n in new_names:
    add_variant(n, kept[n].to_numpy(bool))
for n in new_names:
    mn = kept[n].to_numpy(bool)
    for o in kept:
        if o == n:
            continue
        add_variant(f'{n} & {o}', mn & kept[o].to_numpy(bool))
for c1, c2, c3 in itertools.combinations(core, 3):
    add_variant(f'{c1} & {c2} & {c3}',
                kept[c1].to_numpy(bool) & kept[c2].to_numpy(bool) & kept[c3].to_numpy(bool))
print('new real unique variants', len(variants))

# chronological 3 folds identical to prior pass 0
date_counts = disc.groupby('placed_date').size().sort_index()
cum = date_counts.cumsum() / date_counts.sum()
fold_of_date = {}
for d, c in cum.items():
    fold_of_date[d] = 1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)
disc['fold'] = disc['placed_date'].map(fold_of_date).fillna(3).astype(int)
fold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}
ev = FastEval(disc, 'price', 'game_key', 'placed_date', 'hit')
hit_arr = disc['hit'].to_numpy(float)
price_arr = disc['price'].to_numpy(float)
fold_arr = disc['fold'].to_numpy(int)

real_recs = []
for idx, (h, (name, mask)) in enumerate(variants.items()):
    s = ev.stats(mask)
    fs = fold_stats(hit_arr, price_arr, mask, fold_arr, [1, 2, 3], min_n=5, pos_sign=True)
    rec = dict(variant_id=idx, family='real_legs_new', sport='NFL', rule=name, **s)
    rec.update({
        'folds_tested': fs['folds_tested'], 'folds_same_sign': fs['folds_same_sign'],
        'min_fold_hit': fs['min_fold_hit'], 'max_fold_hit': fs['max_fold_hit'],
        'fold1_n': fs['folds'][1]['n'], 'fold1_hit': fs['folds'][1]['hit'], 'fold1_price': fs['folds'][1]['price'], 'fold1_edge': fs['folds'][1]['edge'],
        'fold2_n': fs['folds'][2]['n'], 'fold2_hit': fs['folds'][2]['hit'], 'fold2_price': fs['folds'][2]['price'], 'fold2_edge': fs['folds'][2]['edge'],
        'fold3_n': fs['folds'][3]['n'], 'fold3_hit': fs['folds'][3]['hit'], 'fold3_price': fs['folds'][3]['price'], 'fold3_edge': fs['folds'][3]['edge'],
        'has_holdout': True,
    })
    real_recs.append(rec)
real_led = pd.DataFrame(real_recs)
if len(real_led):
    real_led['q_bh_edge'] = np.round(bh_q(real_led['p_edge_cons'].fillna(1.0).values), 6)
    real_led['bonf_sig_edge'] = real_led['p_edge_cons'].fillna(1.0) <= (0.10 / len(real_led))
    real_led['bh_sig_edge_q10'] = real_led['q_bh_edge'] <= 0.10
    real_led['q_bh_hit_gt97'] = np.round(bh_q(real_led['p_hit_gt97'].fillna(1.0).values), 6)
    real_led = real_led.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)
real_led.to_csv(OUT_DIR / 'refill1_real_ledger.csv', index=False)

cand_mask = (
    (real_led['n'] >= 20) & (real_led['hit'] >= 0.97) & (real_led['wilson_lo'] >= 0.85)
    & (real_led['folds_tested'] >= 2) & (real_led['min_fold_hit'] >= 0.93)
    & (real_led['folds_same_sign'] >= 2)
)
real_cands = real_led[cand_mask].sort_values(
    ['min_fold_hit', 'n', 'hit'], ascending=[False, False, False]).reset_index(drop=True)
if len(real_cands) > 40:
    real_cands = real_cands.head(40)
cand_rules = real_cands['rule'].tolist()
ref_pool = real_led[(real_led['n'] >= 20) & (~real_led['rule'].isin(cand_rules))].sort_values(
    ['hit', 'edge', 'n'], ascending=[False, False, False])
ref_rules = ref_pool.head(15)['rule'].tolist()

real_summary = {
    'universe': 'real_distinct_legs NFL discovery is_holdout==0',
    'discovery_n': int(len(disc)),
    'discovery_dates': int(disc['placed_date'].nunique()),
    'discovery_games': int(disc['game_key'].nunique()),
    'discovery_tickets': int(disc['ticket'].nunique()),
    'prior_pass_real_variants': int(len(prior_hashes)),
    'new_variants_total': int(len(real_led)),
    'new_variants_n_ge_20': int((real_led['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(real_led['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(real_led['bonf_sig_edge'].sum()),
    'bh_sig_hit_gt97_q10_count': int((real_led['q_bh_hit_gt97'] <= 0.10).sum()),
    'fold_dates': {str(k): v for k, v in fold_dates.items()},
    'candidate_count': int(len(real_cands)),
    'candidate_rules': cand_rules,
    'reference_rules': ref_rules,
    'top_by_edge_n20': real_led[real_led['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'candidates': real_cands.to_dict('records'),
}

# per-slate near-lock counts (discovery only here)
slates = []
for d, s in disc.groupby('placed_date'):
    slates.append({
        'slate_date': str(d), 'split': 'discovery', 'n_legs': int(len(s)),
        'n_games': int(s['game_key'].nunique()), 'n_tickets': int(s['ticket'].nunique()),
        'price>=0.95': int((s['price'] >= 0.95).sum()),
        'price>=0.97': int((s['price'] >= 0.97).sum()),
        'price>=0.98': int((s['price'] >= 0.98).sum()),
        'price>=0.99': int((s['price'] >= 0.99).sum()),
        'price_band[0.97,0.99)': int(((s['price'] >= 0.97) & (s['price'] < 0.99)).sum()),
        'model_p>=0.98': int((s['model_p'] >= 0.98).sum()),
        'cal_p>=0.97': int((s['cal_p'] >= 0.97).sum()),
        'live&price>=0.90': int(((s['live'] == True) & (s['price'] >= 0.90)).sum()),  # noqa: E712
        'price>=0.95 & not_prop_recyds_no': int((A.mask_for(s, 'price>=0.95 & not_prop_recyds_no')).sum()),
        'prop_recyds_no & live=False': int((A.mask_for(s, 'prop_recyds_no & live=False')).sum()),
    })
pd.DataFrame(slates).sort_values('slate_date').to_csv(OUT_DIR / 'refill1_discovery_slate_counts.csv', index=False)

# ---------- red-team prior 11 candidates (discovery-only diagnostics) ----------
prior_candidates = [
    'price>=0.95', 'prop_recyds_no & live=False', 'price>=0.95 & not_prop_recyds_no',
    'price>=0.95 & live=False', 'price>=0.96 & not_prop_recyds_no',
    'price_band[0.85,0.90) & prop_recyds_no', 'prop_recyds_no & model_p>=0.85',
    'price>=0.93 & mtype=prop_rshyds', 'price_band[0.95,0.97) & live=False',
    'price>=0.97 & not_prop_recyds_no', 'price_band[0.95,0.97) & not_prop_recyds_no',
]


def sub_stats(sub):
    if len(sub) == 0:
        return dict(n=0)
    k = int(sub['hit'].sum())
    h = k / len(sub)
    pr = float(sub['price'].mean())
    return dict(n=int(len(sub)), hits=int(k), hit=round(h, 6), price=round(pr, 6),
                edge=round(h - pr, 6), n_games=int(sub['game_key'].nunique()),
                n_dates=int(sub['placed_date'].nunique()))


def concentration(sub):
    n = len(sub)
    if n == 0:
        return {}
    vc_d = sub['placed_date'].value_counts()
    vc_g = sub['game_key'].value_counts()
    vc_t = sub['ticket'].value_counts()
    edges_lodo, hits_lodo = [], []
    for d in vc_d.index:
        s2 = sub[sub['placed_date'] != d]
        if len(s2):
            edges_lodo.append(round(float(s2['hit'].mean() - s2['price'].mean()), 6))
            hits_lodo.append(round(float(s2['hit'].mean()), 6))
    edges_lodo_g = []
    for g in vc_g.index:
        s2 = sub[sub['game_key'] != g]
        if len(s2):
            edges_lodo_g.append(round(float(s2['hit'].mean() - s2['price'].mean()), 6))
    drop_top_date = sub[sub['placed_date'] != vc_d.index[0]]
    return {
        'top_date_share': round(float(vc_d.iloc[0] / n), 4),
        'top_game_share': round(float(vc_g.iloc[0] / n), 4),
        'top_ticket_share': round(float(vc_t.iloc[0] / n), 4),
        'date_counts': {str(k): int(v) for k, v in vc_d.sort_index().items()},
        'top_dates': {str(k): int(v) for k, v in vc_d.head(5).items()},
        'lodo_edge_min': min(edges_lodo) if edges_lodo else None,
        'lodo_edge_max': max(edges_lodo) if edges_lodo else None,
        'lodo_hit_min': min(hits_lodo) if hits_lodo else None,
        'lodo_hit_max': max(hits_lodo) if hits_lodo else None,
        'logo_edge_min': min(edges_lodo_g) if edges_lodo_g else None,
        'drop_top_date_stats': sub_stats(drop_top_date),
        'unique_game_player_series_side': int(sub.drop_duplicates(['game_key', 'player', 'series', 'side']).shape[0]),
        'unique_players': int(sub['player'].dropna().nunique()),
        'live_known_share': round(float(sub['live'].notna().mean()), 4),
        'model_known_share': round(float(sub['model_p'].notna().mean()), 4),
    }


redteam = {'prior_candidates': {}}
for r in prior_candidates:
    m = A.mask_for(disc, r).to_numpy(bool)
    sub = disc[m]
    s = ev.stats(m)
    redteam['prior_candidates'][r] = {
        'stats': s,
        'concentration': concentration(sub),
    }

# price>=0.95 decomposition / leave-one-market-out
m95 = A.mask_for(disc, 'price>=0.95').to_numpy(bool)
sub95 = disc[m95]
losses95 = sub95[sub95['hit'] == 0][['placed_date', 'game_key', 'mtype', 'side', 'price',
                                     'live', 'prot', 'model_p', 'n_tickets', 'tag']].to_dict('records')
by_mk = {}
for (mt, sd), s2 in sub95.groupby(['mtype', 'side']):
    by_mk[f'{mt}|{sd}'] = sub_stats(s2)
excl = {}
for mk, g in sub95.groupby(sub95['mtype'] + '|' + sub95['side']):
    s2 = sub95[sub95['mtype'] + '|' + sub95['side'] != mk]
    if len(s2):
        excl[mk] = sub_stats(s2)
redteam['price095_decomposition'] = {
    'base': sub_stats(sub95),
    'losses': losses95,
    'by_market_side': by_mk,
    'leave_one_market_out': excl,
    'leave_one_market_out_edge_min': min([v['edge'] for v in excl.values()]) if excl else None,
    'leave_one_market_out_edge_max': max([v['edge'] for v in excl.values()]) if excl else None,
}

# prop_recyds_no live-field era comparison
propr = A.mask_for(disc, 'prop_recyds_no').to_numpy(bool)
live_known_dates = sorted(disc.loc[disc['live'].notna(), 'placed_date'].unique().tolist())
era = {}
for label, mask in {
    'prop_recyds_no_all': propr,
    'prop_recyds_no & live_known': propr & disc['live'].notna().to_numpy(),
    'prop_recyds_no & live=False': propr & (disc['live'] == False).fillna(False).to_numpy(),  # noqa: E712
    'prop_recyds_no & live=True': propr & (disc['live'] == True).fillna(False).to_numpy(),  # noqa: E712
    'prop_recyds_no & live_missing': propr & disc['live'].isna().to_numpy(),
    'prop_recyds_no on live-known dates': propr & disc['placed_date'].isin(live_known_dates).to_numpy(),
}.items():
    era[label] = ev.stats(mask)
redteam['prop_recyds_no_live_era'] = {
    'live_known_dates': [str(x) for x in live_known_dates],
    'subsets': era,
}
with open(OUT_DIR / 'refill1_redteam_prior.json', 'w') as f:
    json.dump(redteam, f, indent=1, default=str)

# =====================================================================
# 2) KALSHI 85-95c NFL (real asks; no holdout rows: max date 2026-12-26)
# =====================================================================
kpath = find_input('kalshi_legs_85_95.csv.gz')
kraw = pd.read_csv(kpath)
kn = kraw[kraw['sport'] == 'NFL'].copy().reset_index(drop=True)
del kraw
kn['hit'] = kn['outcome_hit'].astype(int)
kn['price'] = kn['ask'].astype(float)
kn['game'] = kn['game'].astype(str)
kn['date'] = kn['date'].astype(str)
kn['spread'] = (kn['ask'] - kn['bid']).round(4)

# prior 204 masks (reconstruct prior supporting atoms singles+pairs)
katoms_prior = {
    'ask_band[0.85,0.88)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.92)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.92),
    'ask_band[0.92,0.94)': lambda d: (d['ask'] >= 0.92) & (d['ask'] < 0.94),
    'ask_band[0.94,0.95]': lambda d: (d['ask'] >= 0.94) & (d['ask'] <= 0.95),
    'ask>=0.88': lambda d: d['ask'] >= 0.88,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
    'ask>=0.92': lambda d: d['ask'] >= 0.92,
    'ask>=0.94': lambda d: d['ask'] >= 0.94,
    'spread<=0.01': lambda d: d['spread'] <= 0.01,
    'spread>=0.02': lambda d: d['spread'] >= 0.02,
    'spread>=0.03': lambda d: d['spread'] >= 0.03,
    'leg_type=player_no': lambda d: d['leg_type'] == 'player_no',
    'leg_type=player_yes': lambda d: d['leg_type'] == 'player_yes',
    'leg_type=game_team': lambda d: d['leg_type'] == 'game_team',
    'leg_type=game_total': lambda d: d['leg_type'] == 'game_total',
    'stat_family=Receiving': lambda d: d['stat_family'] == 'Receiving',
    'stat_family=Rushing': lambda d: d['stat_family'] == 'Rushing',
    'stat_family=Passing': lambda d: d['stat_family'] == 'Passing',
    'stat_family=Spread': lambda d: d['stat_family'] == 'Spread',
    'stat_family=Total': lambda d: d['stat_family'] == 'Total',
    'side=no': lambda d: d['side'] == 'no',
    'side=yes': lambda d: d['side'] == 'yes',
    'quote_min<=10': lambda d: d['quote_minutes_before_start'] <= 10,
    'quote_min<=30': lambda d: d['quote_minutes_before_start'] <= 30,
    'quote_min>60': lambda d: d['quote_minutes_before_start'] > 60,
}
kprior_cond = {n: fn(kn).fillna(False) for n, fn in katoms_prior.items()}
kprior_kept = {n: m for n, m in kprior_cond.items() if 0 < int(m.sum()) < len(kn)}
kprior_hashes = set()
for n, m in kprior_kept.items():
    kprior_hashes.add(hashlib.md5(m.to_numpy(bool).tobytes()).hexdigest())
kn_names = list(kprior_kept.keys())
for i in range(len(kn_names)):
    for j in range(i + 1, len(kn_names)):
        m = kprior_kept[kn_names[i]].to_numpy(bool) & kprior_kept[kn_names[j]].to_numpy(bool)
        if m.any():
            kprior_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
print('prior kalshi masks', len(kprior_hashes))

katoms_new = {
    'ask_band[0.85,0.86)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.86),
    'ask_band[0.86,0.87)': lambda d: (d['ask'] >= 0.86) & (d['ask'] < 0.87),
    'ask_band[0.90,0.91)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.91),
    'ask_band[0.91,0.92)': lambda d: (d['ask'] >= 0.91) & (d['ask'] < 0.92),
    'ask>=0.95': lambda d: d['ask'] >= 0.95,
    'ask==0.95': lambda d: d['ask'] == 0.95,
    'qmin<=5': lambda d: d['quote_minutes_before_start'] <= 5,
    'qmin_5_10': lambda d: (d['quote_minutes_before_start'] > 5) & (d['quote_minutes_before_start'] <= 10),
    'qmin_10_20': lambda d: (d['quote_minutes_before_start'] > 10) & (d['quote_minutes_before_start'] <= 20),
    'qmin_20_30': lambda d: (d['quote_minutes_before_start'] > 20) & (d['quote_minutes_before_start'] <= 30),
    'qmin_30_60': lambda d: (d['quote_minutes_before_start'] > 30) & (d['quote_minutes_before_start'] <= 60),
    'qmin>120': lambda d: d['quote_minutes_before_start'] > 120,
    'spread==0.01': lambda d: d['spread'] == 0.01,
    'spread==0.02': lambda d: d['spread'] == 0.02,
    'spread>=0.04': lambda d: d['spread'] >= 0.04,
    'date>=2026-12-01': lambda d: d['date'] >= '2026-12-01',
    'date>=2026-11-15': lambda d: d['date'] >= '2026-11-15',
    'date<=2026-10-31': lambda d: d['date'] <= '2026-10-31',
    'stat_family=ML': lambda d: d['stat_family'] == 'ML',
    'leg_type=game_team & side=no': lambda d: (d['leg_type'] == 'game_team') & (d['side'] == 'no'),
    'leg_type=game_team & side=yes': lambda d: (d['leg_type'] == 'game_team') & (d['side'] == 'yes'),
    'leg_type=player_yes & stat_family=Passing': lambda d: (d['leg_type'] == 'player_yes') & (d['stat_family'] == 'Passing'),
    'leg_type=player_yes & stat_family=Receiving': lambda d: (d['leg_type'] == 'player_yes') & (d['stat_family'] == 'Receiving'),
    'leg_type=player_no & stat_family=Rushing': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Rushing'),
    'leg_type=player_no & stat_family=Receiving': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Receiving'),
    'leg_type=player_no & stat_family=Passing': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Passing'),
}
kcond = {n: fn(kn).fillna(False) for n, fn in {**katoms_prior, **katoms_new}.items()}
kkept = {n: m for n, m in kcond.items() if 0 < int(m.sum()) < len(kn)}
knew_names = [n for n in katoms_new if n in kkept]

# folds: 3 contiguous date-ordered folds balanced by row count (same as prior)
dc = kn.groupby('date').size().sort_index()
kcum = dc.cumsum() / dc.sum()
kfold_of_date = {}
for d, c in kcum.items():
    kfold_of_date[d] = 1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)
kn['fold'] = kn['date'].map(kfold_of_date).fillna(3).astype(int)

kn_variants = {}


def kadd(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in kprior_hashes or h in kn_variants:
        return
    kn_variants[h] = (name, m)


for n in knew_names:
    kadd(n, kkept[n].to_numpy(bool))
for n in knew_names:
    mn = kkept[n].to_numpy(bool)
    for o in kkept:
        if o == n:
            continue
        kadd(f'{n} & {o}', mn & kkept[o].to_numpy(bool))
kcore = ['ask>=0.88', 'ask>=0.90', 'ask>=0.92', 'ask>=0.94', 'ask_band[0.85,0.88)',
         'ask_band[0.88,0.90)', 'ask_band[0.90,0.92)', 'ask_band[0.92,0.94)',
         'ask_band[0.94,0.95]', 'ask>=0.95', 'leg_type=player_no', 'leg_type=player_yes',
         'leg_type=game_team', 'leg_type=game_total', 'stat_family=Receiving',
         'stat_family=Rushing', 'stat_family=Passing', 'stat_family=Spread',
         'stat_family=Total', 'side=no', 'side=yes', 'quote_min<=10', 'quote_min<=30',
         'quote_min>60', 'qmin<=5', 'qmin_10_20', 'qmin_30_60', 'spread<=0.01',
         'spread>=0.02', 'spread>=0.03', 'spread>=0.04']
kcore = [c for c in kcore if c in kkept]
for c1, c2, c3 in itertools.combinations(kcore, 3):
    kadd(f'{c1} & {c2} & {c3}',
         kkept[c1].to_numpy(bool) & kkept[c2].to_numpy(bool) & kkept[c3].to_numpy(bool))
print('new kalshi unique variants', len(kn_variants))

kev = FastEval(kn, 'price', 'game', 'date', 'hit')
khit = kn['hit'].to_numpy(float)
kprice = kn['price'].to_numpy(float)
kfold = kn['fold'].to_numpy(int)
krecs = []
for idx, (h, (name, mask)) in enumerate(kn_variants.items()):
    s = kev.stats(mask)
    fs = fold_stats(khit, kprice, mask, kfold, [1, 2, 3], min_n=10, pos_sign=True)
    rec = dict(variant_id=idx, family='kalshi_85_95_new', sport='NFL', rule=name, **s)
    rec.update({
        'folds_tested': fs['folds_tested'], 'folds_same_sign': fs['folds_same_sign'],
        'min_fold_hit': fs['min_fold_hit'], 'max_fold_hit': fs['max_fold_hit'],
        'fold1_n': fs['folds'][1]['n'], 'fold1_hit': fs['folds'][1]['hit'], 'fold1_price': fs['folds'][1]['price'], 'fold1_edge': fs['folds'][1]['edge'],
        'fold2_n': fs['folds'][2]['n'], 'fold2_hit': fs['folds'][2]['hit'], 'fold2_price': fs['folds'][2]['price'], 'fold2_edge': fs['folds'][2]['edge'],
        'fold3_n': fs['folds'][3]['n'], 'fold3_hit': fs['folds'][3]['hit'], 'fold3_price': fs['folds'][3]['price'], 'fold3_edge': fs['folds'][3]['edge'],
        'has_holdout': False,
    })
    krecs.append(rec)
kled = pd.DataFrame(krecs)
if len(kled):
    kled['q_bh_edge'] = np.round(bh_q(kled['p_edge_cons'].fillna(1.0).values), 6)
    kled['bonf_sig_edge'] = kled['p_edge_cons'].fillna(1.0) <= (0.10 / len(kled))
    kled['bh_sig_edge_q10'] = kled['q_bh_edge'] <= 0.10
    kled = kled.sort_values(['n', 'edge'], ascending=[False, False]).reset_index(drop=True)
kled.to_csv(OUT_DIR / 'refill1_kalshi_ledger.csv', index=False)

kalshi_summary = {
    'universe': 'kalshi_legs_85_95 NFL (real asks; max date 2026-12-26; no 2026-12-28+ holdout rows)',
    'n_rows': int(len(kn)), 'n_dates': int(kn['date'].nunique()),
    'date_min': str(kn['date'].min()), 'date_max': str(kn['date'].max()),
    'n_games': int(kn['game'].nunique()),
    'prior_pass_variants': int(len(kprior_hashes)),
    'new_variants_total': int(len(kled)),
    'new_variants_n_ge_20': int((kled['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(kled['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(kled['bonf_sig_edge'].sum()),
    'fold_dates': {str(k): sorted([d for d, v in kfold_of_date.items() if v == k]) for k in (1, 2, 3)},
    'overall': kev.stats(np.ones(len(kn), bool)),
    'top_by_edge_n20': kled[kled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records'),
}

# red-team prior top nominal Kalshi edges
kred_rules = [
    'spread>=0.03 & leg_type=player_yes', 'ask>=0.88 & quote_min>60',
    'ask>=0.90 & quote_min>60', 'leg_type=player_yes & stat_family=Passing',
    'ask_band[0.88,0.90) & stat_family=Passing', 'ask>=0.92 & quote_min>60',
]


def kmask(rule):
    parts = [p.strip() for p in rule.split(' & ')]
    m = pd.Series(True, index=kn.index)
    for p in parts:
        m = m & kcond[p].fillna(False)
    return m


def concentration_gen(sub, date_col, game_col):
    n = len(sub)
    if n == 0:
        return {}
    vd = sub[date_col].value_counts()
    vg = sub[game_col].value_counts()
    lodo_edges, lodo_hits, logo_edges = [], [], []
    for d in vd.index:
        s2 = sub[sub[date_col] != d]
        if len(s2):
            lodo_edges.append(round(float(s2['hit'].mean() - s2['price'].mean()), 6))
            lodo_hits.append(round(float(s2['hit'].mean()), 6))
    for g in vg.index:
        s2 = sub[sub[game_col] != g]
        if len(s2):
            logo_edges.append(round(float(s2['hit'].mean() - s2['price'].mean()), 6))
    return {
        'top_date_share': round(float(vd.iloc[0] / n), 4),
        'top_game_share': round(float(vg.iloc[0] / n), 4),
        'n_dates': int(len(vd)), 'n_games': int(len(vg)),
        'top_dates': {str(k): int(v) for k, v in vd.head(8).items()},
        'lodo_edge_min': min(lodo_edges) if lodo_edges else None,
        'lodo_edge_max': max(lodo_edges) if lodo_edges else None,
        'lodo_hit_min': min(lodo_hits) if lodo_hits else None,
        'lodo_hit_max': max(lodo_hits) if lodo_hits else None,
        'logo_edge_min': min(logo_edges) if logo_edges else None,
        'drop_top_date': sub_stats_generic(sub[sub[date_col] != vd.index[0]], date_col, game_col),
    }


def sub_stats_generic(sub, date_col, game_col):
    if len(sub) == 0:
        return dict(n=0)
    k = int(sub['hit'].sum())
    h = k / len(sub)
    pr = float(sub['price'].mean())
    return dict(n=int(len(sub)), hits=int(k), hit=round(h, 6), price=round(pr, 6),
                edge=round(h - pr, 6), n_games=int(sub[game_col].nunique()),
                n_dates=int(sub[date_col].nunique()))



kredteam = {}
for r in kred_rules:
    m = kmask(r).to_numpy(bool)
    sub = kn[m]
    s = kev.stats(m)
    diag = concentration_gen(sub, 'date', 'game')
    # exclude Dec 6-19 high-quote window for quote_min rules
    if 'quote_min>60' in r:
        sub2 = sub[~sub['date'].isin([d for d in sub['date'].unique() if '2026-12-06' <= str(d) <= '2026-12-19'])]
        diag['exclude_2026-12-06_to_19'] = sub_stats_generic(sub2, 'date', 'game')
        diag['exclude_top3_dates'] = sub_stats_generic(
            sub[~sub['date'].isin(sub['date'].value_counts().head(3).index)], 'date', 'game')
    kredteam[r] = {'stats': s, 'concentration': diag}
kalshi_summary['redteam_prior_top'] = kredteam


# =====================================================================
# 3) FS_PARLAY_LEGS NFL historical (book_contract real-vig; no holdout)
# =====================================================================
fspath = find_input('fs_parlay_legs.parquet')
import pyarrow.parquet as pq
allc = pq.read_schema(fspath).names
fs_cols = [c for c in [
    'sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
    'price_source', 'f_rest', 'f_wind', 'f_temp', 'f_implied', 'f_total',
    'f_abs_spread', 'f_alt_line', 'f_line_vs_modal', 'f_snap', 'f_route',
    'f_target_share', 'f_wopr', 'f_ewm5_usage', 'f_ewm5_stat', 'f_is_qb',
    'f_is_rb', 'f_is_wr', 'f_is_te'] if c in allc]
fn = pd.read_parquet(fspath, columns=fs_cols, filters=[('sport', '==', 'NFL')]).reset_index(drop=True)
fn['hit'] = fn['hit'].astype(int)
fn['price'] = fn['ask'].astype(float)
fn['game'] = fn['gid'].astype(str)
fn['date'] = fn['date'].astype(str)

fs_new_atoms = {
    'ask_band[0.85,0.88)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.93)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.93),
    'ask_band[0.93,0.95)': lambda d: (d['ask'] >= 0.93) & (d['ask'] < 0.95),
    'ask>=0.70': lambda d: d['ask'] >= 0.70,
    'ask>=0.75': lambda d: d['ask'] >= 0.75,
    'ask>=0.78': lambda d: d['ask'] >= 0.78,
    'f_rest>=10': lambda d: d['f_rest'] >= 10,
    'f_rest>=12': lambda d: d['f_rest'] >= 12,
    'f_rest<=4': lambda d: d['f_rest'] <= 4,
    'f_wind>=10': lambda d: d['f_wind'] >= 10,
    'f_wind>=15': lambda d: d['f_wind'] >= 15,
    'f_temp<=32': lambda d: d['f_temp'] <= 32,
    'f_temp<=20': lambda d: d['f_temp'] <= 20,
    'f_temp<=40': lambda d: d['f_temp'] <= 40,
    'f_abs_spread>=10': lambda d: d['f_abs_spread'] >= 10,
    'f_abs_spread<=2': lambda d: d['f_abs_spread'] <= 2,
    'f_total>=48': lambda d: d['f_total'] >= 48,
    'f_total>=50': lambda d: d['f_total'] >= 50,
    'f_total<=38': lambda d: d['f_total'] <= 38,
    'f_implied>=28': lambda d: d['f_implied'] >= 28,
    'f_implied<=15': lambda d: d['f_implied'] <= 15,
    'f_alt_line>=50': lambda d: d['f_alt_line'] >= 50,
    'f_alt_line>=80': lambda d: d['f_alt_line'] >= 80,
    'f_line_vs_modal>=3': lambda d: d['f_line_vs_modal'] >= 3,
    'f_line_vs_modal<=-3': lambda d: d['f_line_vs_modal'] <= -3,
    'f_snap>=0.80': lambda d: d['f_snap'] >= 0.80,
    'f_snap>=0.90': lambda d: d['f_snap'] >= 0.90,
    'f_route>=0.45': lambda d: d['f_route'] >= 0.45,
    'f_route>=0.55': lambda d: d['f_route'] >= 0.55,
    'f_target_share>=0.22': lambda d: d['f_target_share'] >= 0.22,
    'f_target_share>=0.30': lambda d: d['f_target_share'] >= 0.30,
    'f_wopr>=0.50': lambda d: d['f_wopr'] >= 0.50,
    'f_wopr>=0.65': lambda d: d['f_wopr'] >= 0.65,
    'f_ewm5_usage>=10': lambda d: d['f_ewm5_usage'] >= 10,
    'f_ewm5_usage>=15': lambda d: d['f_ewm5_usage'] >= 15,
    'f_ewm5_stat>=60': lambda d: d['f_ewm5_stat'] >= 60,
    'f_is_qb==1': lambda d: d['f_is_qb'] == 1,
    'f_is_rb==1': lambda d: d['f_is_rb'] == 1,
    'f_is_wr==1': lambda d: d['f_is_wr'] == 1,
    'f_is_te==1': lambda d: d['f_is_te'] == 1,
    'side=NO': lambda d: d['side'] == 'NO',
    'side=YES': lambda d: d['side'] == 'YES',
    'market=player_reception_yds': lambda d: d['market'] == 'player_reception_yds',
    'market=player_rush_yds': lambda d: d['market'] == 'player_rush_yds',
    'market=player_receptions': lambda d: d['market'] == 'player_receptions',
    'ask>=0.80': lambda d: d['ask'] >= 0.80,
    'ask>=0.85': lambda d: d['ask'] >= 0.85,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
}
fcond = {n: fnm(fn).fillna(False) for n, fnm in fs_new_atoms.items()}
fkept = {n: m for n, m in fcond.items() if 0 < int(m.sum()) < len(fn)}
base_names = ['ask>=0.80', 'ask>=0.85', 'ask>=0.90', 'side=NO', 'side=YES',
              'market=player_reception_yds', 'market=player_rush_yds', 'market=player_receptions']
base_names = [b for b in base_names if b in fkept]
fs_variants = {}


def fadd(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in fs_variants:
        return
    fs_variants[h] = (name, m)


new_feat = [n for n in fs_new_atoms if n in fkept and n not in base_names]
for n in new_feat:
    fadd(n, fkept[n].to_numpy(bool))
for n in new_feat:
    mn = fkept[n].to_numpy(bool)
    for b in base_names:
        fadd(f'{n} & {b}', mn & fkept[b].to_numpy(bool))
for i in range(len(new_feat)):
    for j in range(i + 1, len(new_feat)):
        n1, n2 = new_feat[i], new_feat[j]
        fadd(f'{n1} & {n2}', fkept[n1].to_numpy(bool) & fkept[n2].to_numpy(bool))
print('new fs unique variants', len(fs_variants))

fev = FastEval(fn, 'price', 'game', 'date', 'hit')
fhit = fn['hit'].to_numpy(float)
fprice = fn['price'].to_numpy(float)
fseasons = fn['season'].to_numpy()
frecs = []
for idx, (h, (name, mask)) in enumerate(fs_variants.items()):
    s = fev.stats(mask)
    season_stats = {}
    pos = 0
    tested = 0
    for se in ['2023-24', '2024-25', '2025-26']:
        sm = mask & (fseasons == se)
        ii = np.flatnonzero(sm)
        if len(ii) == 0:
            season_stats[se] = dict(n=0, hit=None, ask=None)
            continue
        hh = float(fhit[ii].mean())
        aa = float(fprice[ii].mean())
        season_stats[se] = dict(n=int(len(ii)), hit=round(hh, 6), ask=round(aa, 6))
        if len(ii) >= 10:
            tested += 1
            if hh > aa:
                pos += 1
    rec = dict(variant_id=idx, family='fs_historical_new', sport='NFL', rule=name,
               price_source='book_contract (real-vig, fair<ask; not Kalshi ask)', **s)
    rec.update({'folds_tested': tested, 'folds_same_sign': pos,
                'season_stats': json.dumps(season_stats), 'has_holdout': False,
                'note': 'historical sportsbook contract prices; no ROI/EDGE claim'})
    frecs.append(rec)
fled = pd.DataFrame(frecs)
if len(fled):
    fled['q_bh_edge'] = np.round(bh_q(fled['p_edge_cons'].fillna(1.0).values), 6)
    fled['bonf_sig_edge'] = fled['p_edge_cons'].fillna(1.0) <= (0.10 / len(fled))
    fled['bh_sig_edge_q10'] = fled['q_bh_edge'] <= 0.10
    fled = fled.sort_values(['n', 'edge'], ascending=[False, False]).reset_index(drop=True)
fled.to_csv(OUT_DIR / 'refill1_fs_ledger.csv', index=False)

hi_rows = fn[fn['ask'] >= 0.95][['season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit']].to_dict('records')
band = fn[(fn['ask'] >= 0.80) & (fn['ask'] < 0.95)]
fs_summary = {
    'universe': 'fs_parlay_legs NFL (book_contract real-vig; seasons 2023-24..2025-26; date max 2026-01-04; no 2026-12-28+ holdout rows)',
    'n_rows': int(len(fn)),
    'price_sources': fn['price_source'].value_counts().to_dict(),
    'fair_equals_ask_share': float((fn['fair'] == fn['ask']).mean()),
    'seasons': fn['season'].value_counts().to_dict(),
    'ask_max': float(fn['ask'].max()),
    'rows_ask_ge_0.95': int((fn['ask'] >= 0.95).sum()),
    'rows_ask_ge_0.97': int((fn['ask'] >= 0.97).sum()),
    'high_price_stats': fev.stats((fn['ask'] >= 0.95).to_numpy()),
    'high_price_rows': hi_rows,
    'band_80_95_stats': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95)).to_numpy()),
    'new_variants_total': int(len(fled)),
    'bh_sig_edge_q10_count': int(fled['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(fled['bonf_sig_edge'].sum()),
    'top_by_edge_n20': fled[fled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(15).to_dict('records'),
}

# =====================================================================
# 4) LIVE STATES NFL: new lead-dynamics variants (discovery only)
# =====================================================================
live_path = find_input('live_states_preholdout.jsonl')
raw_live = []
finals = {}
with open(live_path) as f:
    for line in f:
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get('league') != 'nfl':
            continue
        if r.get('is_final'):
            hs, aw = r.get('home_score'), r.get('away_score')
            if hs is not None and aw is not None and hs != aw:
                finals[str(r['event_id'])] = (int(hs), int(aw))
            continue
        if r.get('status') != 'in' or r.get('period') is None:
            continue
        if r.get('home_score') is None or r.get('away_score') is None or r.get('sec_remaining') is None:
            continue
        raw_live.append(r)
panel_all = A.build_live_panel_from_rows(raw_live, finals)
panel = panel_all[(panel_all['split'] == 'discovery') & (panel_all['y'] >= 0)].copy()
panel = panel.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
print('live discovery non-tied states', len(panel), 'events', panel['event_id'].nunique(),
      'dates', panel['et_date'].nunique())

ev_codes, _ = pd.factorize(panel['event_id'])
dt_codes, _ = pd.factorize(panel['et_date'])
y_arr = panel['y'].to_numpy(float)
LIVE_FOLDS = [('F1', '2026-12-10', '2026-12-14'), ('F2', '2026-12-17', '2026-12-26'), ('F3', '2026-12-27', '2026-12-27')]


def live_cluster_p(y, codes, thr):
    n = len(y)
    if n == 0:
        return 1.0
    edge = float(y.mean() - thr)
    if edge <= 0:
        return 1.0
    dev = y - y.mean()
    u = np.bincount(codes, weights=dev)
    G = int(np.count_nonzero(np.bincount(codes)))
    if G < 2:
        return 1.0
    se = math.sqrt((G / (G - 1.0)) * float(np.sum(u * u))) / n
    if se <= 0:
        return 0.0
    z = edge / se
    return float(1.0 - stats.norm.cdf(z))


def live_eval(mask):
    idx = np.flatnonzero(mask)
    n = len(idx)
    if n == 0:
        return None
    hits = int(y_arr[idx].sum())
    hit = hits / n
    # first qualifying state per event (idx sorted because flatnonzero sorted; panel sorted by event,fetched)
    ec = ev_codes[idx]
    _, pos = np.unique(ec, return_index=True)
    first_idx = idx[pos]
    gn = len(first_idx)
    ghits = int(y_arr[first_idx].sum())
    ghit = ghits / gn
    dates = int(len(np.unique(dt_codes[idx])))
    p_b97 = float(stats.binom.sf(hits - 1, n, 0.97)) if hits > 0 else 1.0
    p_g97 = live_cluster_p(y_arr[idx], ev_codes[idx], 0.97)
    p_d97 = live_cluster_p(y_arr[idx], dt_codes[idx], 0.97)
    p97 = max(p_b97, p_g97, p_d97)
    p_b80 = float(stats.binom.sf(hits - 1, n, 0.80)) if hits > 0 else 1.0
    p_g80 = live_cluster_p(y_arr[idx], ev_codes[idx], 0.80)
    p_d80 = live_cluster_p(y_arr[idx], dt_codes[idx], 0.80)
    p80 = max(p_b80, p_g80, p_d80)
    folds = {}
    for fnm, a, b in LIVE_FOLDS:
        fm = mask & ((panel['et_date'] >= a) & (panel['et_date'] <= b)).to_numpy()
        fi = np.flatnonzero(fm)
        if len(fi) == 0:
            folds[fnm] = dict(n=0, games=0, hit=None, game_hit=None)
            continue
        ffirst = fi[np.unique(ev_codes[fi], return_index=True)[1]]
        folds[fnm] = dict(
            n=int(len(fi)), games=int(len(ffirst)),
            hit=round(float(y_arr[fi].mean()), 6),
            game_hit=round(float(y_arr[ffirst].mean()), 6),
        )
    return dict(
        n=int(n), hits=hits, hit=round(hit, 6), games=int(gn), game_hits=ghits,
        game_hit=round(ghit, 6), dates=dates,
        p_binom97=round(p_b97, 6), p_game97=round(p_g97, 6), p_date97=round(p_d97, 6),
        p097=round(p97, 6), p_binom80=round(p_b80, 6), p_game80=round(p_g80, 6),
        p_date80=round(p_d80, 6), p080=round(p80, 6), folds=folds,
    )


live_variants = {}
live_specs = {}
SCOPES_CLOCKS = {
    'Q3': ('period_clock', [60, 180, 300, 600, 900]),
    'Q4': ('period_clock', [60, 180, 300, 600, 900]),
    'Q4_OT': ('period_clock', [60, 180, 300, 600, 900]),
    'H2': ('reg_clock', [300, 600, 900, 1200, 1800]),
}
for scope, (clock_col, secs) in SCOPES_CLOCKS.items():
    for M in [3, 5, 7, 8, 10, 14]:
        for T in secs:
            for dyn in A.LIVE_DYNAMIC_ATOMS:
                spec = dict(scope=scope, margin_min=M, sec_max=T, dyn_atom=dyn)
                mask = A.apply_live_rule(panel, spec).to_numpy(bool)
                if not mask.any():
                    continue
                h = hashlib.md5(mask.tobytes()).hexdigest()
                if h in live_variants:
                    continue
                clock_name = 'period_clock' if scope != 'H2' else 'reg_clock'
                rule = f'{scope}|margin>={M}|{clock_name}<={T}|{dyn}'
                live_variants[h] = (rule, mask, spec)
print('new live unique variants', len(live_variants))

lrecs = []
for idx, (h, (rule, mask, spec)) in enumerate(live_variants.items()):
    res = live_eval(mask)
    if res is None:
        continue
    rec = dict(variant_id=idx, family='live_state_new', sport='NFL', rule=rule, **spec,
               **{k: v for k, v in res.items() if k != 'folds'},
               folds_json=json.dumps(res['folds']), has_holdout=True)
    lrecs.append(rec)
lled = pd.DataFrame(lrecs)
if len(lled):
    lled['q097'] = np.round(bh_q(lled['p097'].fillna(1.0).values), 6)
    lled['q080'] = np.round(bh_q(lled['p080'].fillna(1.0).values), 6)
    lled['bh_pass97'] = lled['q097'] <= 0.10
    lled['bh_pass80'] = lled['q080'] <= 0.10
    lled['bonf_pass97'] = lled['p097'] <= (0.10 / len(lled))
    lled['bonf_pass80'] = lled['p080'] <= (0.10 / len(lled))

    def fold_ok(x, thr_hit, thr_game):
        folds = json.loads(x['folds_json'])
        ok = True
        for fnm, a, b in LIVE_FOLDS:
            f = folds.get(fnm, {})
            if f.get('n', 0) >= 10 and (f.get('hit') is None or f['hit'] < thr_hit):
                ok = False
            if f.get('games', 0) >= 5 and (f.get('game_hit') is None or f['game_hit'] < thr_game):
                ok = False
        return ok

    elig97 = []
    elig_band = []
    for _, x in lled.iterrows():
        e97 = (x['hit'] >= 0.97 and x['game_hit'] >= 0.97 and x['n'] >= 50
               and x['games'] >= 8 and x['dates'] >= 5 and x['bh_pass97']
               and fold_ok(x, 0.95, 0.90))
        eb = (0.80 <= x['hit'] < 0.95 and x['n'] >= 50 and x['games'] >= 8
              and x['dates'] >= 5 and x['bh_pass80'] and fold_ok(x, 0.80, 0.70))
        elig97.append(bool(e97))
        elig_band.append(bool(eb))
    lled['elig97'] = elig97
    lled['elig_band'] = elig_band
    lled = lled.sort_values(['games', 'n'], ascending=[False, False]).reset_index(drop=True)

# choose frozen live rules (near-lock and band) deterministically
live_frozen = []
sel97 = lled[lled['elig97']].sort_values(['games', 'hit', 'n'], ascending=[False, False, False]).head(15)
selband = lled[lled['elig_band']].sort_values(['n', 'games'], ascending=[False, False]).head(15)
for _, x in pd.concat([sel97, selband]).iterrows():
    spec = dict(scope=x['scope'], margin_min=int(x['margin_min']),
                sec_max=(None if pd.isna(x['sec_max']) else int(x['sec_max'])),
                dyn_atom=x['dyn_atom'])
    live_frozen.append(dict(rule=x['rule'], spec=spec, family=('near97' if bool(x['elig97']) else 'band80'),
                            disc_n=int(x['n']), disc_hit=float(x['hit']), disc_games=int(x['games']),
                            disc_game_hit=float(x['game_hit']), disc_dates=int(x['dates']),
                            p097=float(x['p097']), q097=float(x['q097']),
                            p080=float(x['p080']), q080=float(x['q080'])))
lled.to_csv(OUT_DIR / 'refill1_live_ledger.csv', index=False)

live_summary = {
    'universe': 'live_states_preholdout NFL discovery (ET dates 2026-12-10..2026-12-27; 32 games; 9 dates)',
    'discovery_states': int(len(panel)), 'discovery_events': int(panel['event_id'].nunique()),
    'discovery_dates': sorted(panel['et_date'].unique().tolist()),
    'discovery_dates_n': int(panel['et_date'].nunique()),
    'prior_pass_live_variants': 52,
    'gb200_029_variants': 1084,
    'new_variants_total': int(len(lled)),
    'bh_pass97': int(lled['bh_pass97'].sum()) if len(lled) else 0,
    'bh_pass80': int(lled['bh_pass80'].sum()) if len(lled) else 0,
    'bonf_pass97': int(lled['bonf_pass97'].sum()) if len(lled) else 0,
    'bonf_pass80': int(lled['bonf_pass80'].sum()) if len(lled) else 0,
    'elig97_count': int(lled['elig97'].sum()) if len(lled) else 0,
    'elig_band_count': int(lled['elig_band'].sum()) if len(lled) else 0,
    'frozen_live_rules_count': len(live_frozen),
    'frozen_live_rules': live_frozen,
    'top95_by_n': lled[lled['n'] >= 50].sort_values(['hit', 'games'], ascending=[False, False]).head(20).to_dict('records') if len(lled) else [],
}

# =====================================================================
# Save summaries + frozen manifest + compact combined new ledger
# =====================================================================
with open(OUT_DIR / 'refill1_real_summary.json', 'w') as f:
    json.dump(real_summary, f, indent=1, default=str)
with open(OUT_DIR / 'refill1_kalshi_summary.json', 'w') as f:
    json.dump(kalshi_summary, f, indent=1, default=str)
with open(OUT_DIR / 'refill1_fs_summary.json', 'w') as f:
    json.dump(fs_summary, f, indent=1, default=str)
with open(OUT_DIR / 'refill1_live_summary.json', 'w') as f:
    json.dump(live_summary, f, indent=1, default=str)

# global BH across real + kalshi + fs edge tests (different universes; sensitivity only)
all_edge_p = []
for df_, fam in [(real_led, 'real'), (kled, 'kalshi'), (fled, 'fs')]:
    if len(df_) and 'p_edge_cons' in df_.columns:
        all_edge_p.extend(df_['p_edge_cons'].fillna(1.0).tolist())
glob = {}
if all_edge_p:
    qg = bh_q(all_edge_p)
    glob = {'n_edge_tests_real_kalshi_fs': len(all_edge_p),
            'global_bh_q10_pass': int((qg <= 0.10).sum()),
            'global_bonf_pass': int((np.array(all_edge_p) <= 0.10 / len(all_edge_p)).sum())}

new_counts = {
    'real_legs_new': int(len(real_led)),
    'kalshi_85_95_new': int(len(kled)),
    'fs_historical_new': int(len(fled)),
    'live_state_new': int(len(lled)),
    'total_new_variants': int(len(real_led) + len(kled) + len(fled) + len(lled)),
    'prior_pass_variants_total': 878 + 275,
    'cumulative_lane_variants': 878 + 275 + int(len(real_led) + len(kled) + len(fled) + len(lled)),
}

frozen_manifest = {
    'created_for': 'GB200-026-R1 NFL B_nearlocks refill pass 1',
    'frozen_before_holdout_scoring': True,
    'sport': 'NFL',
    'discovery_basis': 'real_distinct_legs is_holdout==0 (19 dates); kalshi date<=2026-12-26; fs seasons 2023-24..2025-26; live ET dates<=2026-12-27. Holdout rows not read in discovery scan.',
    'prior_pass_variant_counts': {'real_legs_pass0': 878, 'supporting_pass0': 275, 'total_pass0': 1153},
    'new_variant_counts': new_counts,
    'global_edge_bh_sensitivity': glob,
    'real_candidate_selection_rule': 'n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2',
    'real_candidates': cand_rules,
    'real_reference_rules': ref_rules,
    'redteam_prior_candidates': prior_candidates,
    'live_frozen_rules': live_frozen,
    'holdout_verdict_rule': {
        'real_legs': 'CONFIRMED requires candidate + holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97, or n=5-9 with hit<0.90/edge<-0.02; else INCONCLUSIVE',
        'live_state': 'CONFIRMED requires holdout games>=5 and game_hit>=0.97; holdout 2026-12-28 has 1 NFL game, so any live rule is at best INCONCLUSIVE by game count; NOT CONFIRMED if games>=5 and game_hit<0.97',
        'kalshi_85_95': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
        'fs_historical': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
    },
}
with open(OUT_DIR / 'frozen_manifest_refill1.json', 'w') as f:
    json.dump(frozen_manifest, f, indent=1, default=str)

print('NEW COUNTS', new_counts)
print('REAL candidates', len(real_cands), 'BH edge', real_summary['bh_sig_edge_q10_count'],
      'Bonf', real_summary['bonf_sig_edge_count'])
print('KALSHI new', len(kled), 'BH edge', kalshi_summary['bh_sig_edge_q10_count'],
      'Bonf', kalshi_summary['bonf_sig_edge_count'])
print('FS new', len(fled), 'BH edge', fs_summary['bh_sig_edge_q10_count'],
      'Bonf', fs_summary['bonf_sig_edge_count'])
print('LIVE new', len(lled), 'BH97', live_summary['bh_pass97'], 'BH80', live_summary['bh_pass80'],
      'elig97', live_summary['elig97_count'], 'eligband', live_summary['elig_band_count'],
      'frozen', len(live_frozen))
print('GLOBAL edge BH sensitivity', glob)
print('DONE')
