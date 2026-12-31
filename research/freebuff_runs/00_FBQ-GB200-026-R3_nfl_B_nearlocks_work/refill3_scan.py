#!/usr/bin/env python3
"""GB200-026-R3 NFL B_nearlocks refill pass 3: discovery-only scan.

NFL only. Holdout rows (is_holdout==1 / placed>=2026-12-28) are NEVER read
here. All new masks are deduped by mask hash against prior pass-0, R1, R2 lane
masks reconstructed from compact ledgers. Writes compact ledgers, summaries,
and a frozen manifest before any holdout scoring.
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

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
INPUTS = ROOT / 'research/gb200_zero_miss/inputs'
R0 = WORK.parent / '00_FBQ-GB200-026_nfl_B_nearlocks_work'
R1 = WORK.parent / '00_FBQ-GB200-026-R1_nfl_B_nearlocks_work'
R2 = WORK.parent / '00_FBQ-GB200-026-R2_nfl_B_nearlocks_work'
OUT = WORK / 'out'
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(WORK))
import refill3_atoms as A3  # noqa: E402
import refill2_atoms as A2  # noqa: E402


def find_input(name):
    for c in [INPUTS / name, WORK / name, R2 / name, WORK.parent / name]:
        if c.exists():
            return c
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
        pg, _ = self.cluster_p(idx, self.gcodes)
        pd_, _ = self.cluster_p(idx, self.dcodes)
        pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
        p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
        return dict(
            n=int(n), hits=int(k), hit=round(hit, 6), price=round(price, 6),
            edge=round(hit - price, 6),
            wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
            p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
            p_edge_binom=round(pb, 6), p_edge_cons=round(max(pg, pd_, pb), 6),
            p_hit_gt97=round(p97, 6),
            n_games=int(len(np.unique(self.gcodes[idx]))),
            n_dates=int(len(np.unique(self.dcodes[idx]))),
        )


def fold_stats(hit, price, mask, fold_codes, fold_vals, min_n=5, pos_sign=True):
    out = {}
    edges, hits = [], []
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
                max_fold_hit=round(max(hits), 4) if hits else None,
                min_fold_edge=round(min(edges), 6) if edges else None,
                max_fold_edge=round(max(edges), 6) if edges else None)


def build_atom_masks(df, atoms):
    am = {}
    for k, fn in atoms.items():
        m = np.asarray(fn(df).fillna(False), bool)
        am[k] = m
    return am


def make_resolver(am):
    sorted_keys = sorted(am.keys(), key=len, reverse=True)

    def resolve(rule):
        memo = {}

        def parse(s):
            if s in memo:
                return memo[s]
            if s in am:
                memo[s] = am[s]
                return am[s]
            for k in sorted_keys:
                if s.startswith(k + ' & '):
                    res = am[k] & parse(s[len(k) + 3:])
                    memo[s] = res
                    return res
            raise KeyError(f'unknown atom in rule: {s!r}')

        return parse(rule.strip())

    return resolve


def concentration(sub, ev, mask, dcol, gcol, pcol=None):
    idx = np.flatnonzero(mask)
    n = len(idx)
    if n == 0:
        return {'n': 0}
    dates = sub[dcol].astype(str).to_numpy()
    games = sub[gcol].astype(str).to_numpy()
    vc_d = pd.Series(dates[idx]).value_counts()
    vc_g = pd.Series(games[idx]).value_counts()
    out = {
        'n': int(n),
        'n_dates': int(len(vc_d)),
        'n_games': int(len(vc_g)),
        'top_date': str(vc_d.index[0]),
        'top_date_share': round(float(vc_d.iloc[0] / n), 4),
        'top_game': str(vc_g.index[0]),
        'top_game_share': round(float(vc_g.iloc[0] / n), 4),
    }
    md = mask & (dates != str(vc_d.index[0]))
    mg = mask & (games != str(vc_g.index[0]))
    out['drop_top_date'] = ev.stats(md)
    out['drop_top_game'] = ev.stats(mg)
    lodo = []
    for d in vc_d.index:
        if vc_d[d] >= 3:
            mm = mask & (dates != d)
            if int(mm.sum()) >= 10:
                lodo.append(round(float(ev.stats(mm)['edge']), 6))
    out['lodo_edge_min'] = min(lodo) if lodo else None
    out['lodo_edge_max'] = max(lodo) if lodo else None
    logo = []
    for g in vc_g.index:
        if vc_g[g] >= 3:
            mm = mask & (games != g)
            if int(mm.sum()) >= 10:
                logo.append(round(float(ev.stats(mm)['edge']), 6))
    out['logo_edge_min'] = min(logo) if logo else None
    out['logo_edge_max'] = max(logo) if logo else None
    if pcol is not None and pcol in sub.columns:
        pv = pd.Series(sub[pcol].astype(str).to_numpy()[idx]).value_counts()
        if len(pv):
            mp = mask & (sub[pcol].astype(str).to_numpy() != str(pv.index[0]))
            out['key_col'] = pcol
            out['top_key_share'] = round(float(pv.iloc[0] / n), 4)
            out['drop_top_key'] = ev.stats(mp)
    return out


# =====================================================================
# 1) REAL DISTINCT LEGS (NFL) — discovery only
# =====================================================================
raw_real = pd.read_parquet(find_input('real_distinct_legs.parquet'))
nfl = raw_real[raw_real['sport'].astype(str).str.lower() == 'nfl'].copy()
disc = nfl[nfl['is_holdout'] == 0].copy().reset_index(drop=True)
del raw_real, nfl
disc = A3.prepare_real3(disc)
disc = A3.attach_real_causal(disc)
print('real discovery', len(disc), 'dates', disc['placed_date'].nunique(), 'games', disc['game_key'].nunique())
am_real = build_atom_masks(disc, A3.REAL3_ATOMS)
resolve_real = make_resolver(am_real)

prior_real_rules = []
with open(R0 / 'discovery_variants_ledger.jsonl') as f:
    for line in f:
        if line.strip():
            prior_real_rules.append(json.loads(line)['rule'])
prior_real_rules += pd.read_csv(R1 / 'refill1_real_ledger.csv')['rule'].tolist()
prior_real_rules += pd.read_csv(R2 / 'refill2_real_ledger.csv')['rule'].tolist()
prior_real_rules = list(dict.fromkeys(prior_real_rules))
prior_real_hashes = set()
for r in prior_real_rules:
    try:
        m = resolve_real(r)
    except KeyError:
        continue
    prior_real_hashes.add(hashlib.md5(np.asarray(m, bool).tobytes()).hexdigest())
print('prior real rules', len(prior_real_rules), 'masks', len(prior_real_hashes))

new_real_names = [n for n in A3.REAL3_NEW_ATOMS
                  if n in am_real and 0 < int(am_real[n].sum()) < len(disc)]
kept_real = {n: m for n, m in am_real.items() if 0 < int(m.sum()) < len(disc)}
core_real = [c for c in A3.REAL3_CORE if c in kept_real]
core_small_real = [c for c in A3.REAL3_CORE_SMALL if c in kept_real]
new_set_real = set(new_real_names)
print('real new atoms active', len(new_real_names), 'core', len(core_real))
real_variants = {}


def add_real(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in prior_real_hashes or h in real_variants:
        return
    real_variants[h] = (name, m)


for n in new_real_names:
    add_real(n, am_real[n])
for n in new_real_names:
    mn = am_real[n]
    for o in core_real:
        if o == n:
            continue
        add_real(f'{n} & {o}', mn & am_real[o])
for n1, n2 in itertools.combinations(new_real_names, 2):
    add_real(f'{n1} & {n2}', am_real[n1] & am_real[n2])
for n in new_real_names:
    mn = am_real[n]
    for c1, c2 in itertools.combinations(core_small_real, 2):
        m = mn & am_real[c1] & am_real[c2]
        if int(m.sum()) >= 10:
            add_real(f'{n} & {c1} & {c2}', m)
print('new real unique variants', len(real_variants))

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
for idx, (h, (name, mask)) in enumerate(real_variants.items()):
    s = ev.stats(mask)
    fs = fold_stats(hit_arr, price_arr, mask, fold_arr, [1, 2, 3], min_n=5, pos_sign=True)
    rec = dict(variant_id=idx, family='real_legs_new', sport='NFL', rule=name, **s)
    rec.update({
        'folds_tested': fs['folds_tested'], 'folds_same_sign': fs['folds_same_sign'],
        'min_fold_hit': fs['min_fold_hit'], 'max_fold_hit': fs['max_fold_hit'],
        'min_fold_edge': fs['min_fold_edge'], 'max_fold_edge': fs['max_fold_edge'],
        'fold1_n': fs['folds'][1]['n'], 'fold1_hit': fs['folds'][1]['hit'], 'fold1_price': fs['folds'][1]['price'], 'fold1_edge': fs['folds'][1]['edge'],
        'fold2_n': fs['folds'][2]['n'], 'fold2_hit': fs['folds'][2]['hit'], 'fold2_price': fs['folds'][2]['price'], 'fold2_edge': fs['folds'][2]['edge'],
        'fold3_n': fs['folds'][3]['n'], 'fold3_hit': fs['folds'][3]['hit'], 'fold3_price': fs['folds'][3]['price'], 'fold3_edge': fs['folds'][3]['edge'],
        'has_holdout': True,
    })
    real_recs.append(rec)
real_led = pd.DataFrame(real_recs)
real_led['q_bh_edge'] = np.round(bh_q(real_led['p_edge_cons'].fillna(1.0).values), 6)
real_led['bonf_sig_edge'] = real_led['p_edge_cons'].fillna(1.0) <= (0.10 / len(real_led))
real_led['bh_sig_edge_q10'] = real_led['q_bh_edge'] <= 0.10
real_led['q_bh_hit_gt97'] = np.round(bh_q(real_led['p_hit_gt97'].fillna(1.0).values), 6)
real_led = real_led.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)
real_led.to_csv(OUT / 'refill3_real_ledger.csv', index=False)

# candidate selection (near-lock and 80-95 band priority)
cand_mask = (
    (real_led['n'] >= 20) & (real_led['hit'] >= 0.97) & (real_led['wilson_lo'] >= 0.85)
    & (real_led['folds_tested'] >= 2) & (real_led['min_fold_hit'] >= 0.93)
    & (real_led['folds_same_sign'] >= 2)
)
real_cands = real_led[cand_mask].sort_values(
    ['min_fold_hit', 'n', 'hit'], ascending=[False, False, False]).reset_index(drop=True)
cand_qualified = int(len(real_cands))
if len(real_cands) > 40:
    real_cands = real_cands.head(40)
cand_rules = real_cands['rule'].tolist()

band_cand_mask = (
    (real_led['n'] >= 30) & (real_led['price'] >= 0.80) & (real_led['price'] < 0.95)
    & (real_led['edge'] > 0) & (real_led['folds_tested'] >= 2)
    & (real_led['folds_same_sign'] >= 2) & (real_led['min_fold_hit'] >= 0.80)
)
band_cands = real_led[band_cand_mask].sort_values(
    ['p_edge_cons', 'edge', 'n'], ascending=[True, False, False]).reset_index(drop=True)
band_qualified = int(len(band_cands))
if len(band_cands) > 15:
    band_cands = band_cands.head(15)
band_rules = band_cands['rule'].tolist()

cand_all = list(dict.fromkeys(cand_rules + band_rules))
ref_pool = real_led[(real_led['n'] >= 20) & (~real_led['rule'].isin(cand_all))].sort_values(
    ['hit', 'edge', 'n'], ascending=[False, False, False])
ref_rules = ref_pool.head(10)['rule'].tolist()

# red-team earlier real candidates / leads
rt_real_rules = [
    'price_band[0.94,0.96) & ticket_share_high>=0.5',
    'price_band[0.95,0.96)', 'ticket_n_high95>=2 & live=False',
    'slate_n_games>=5 & price>=0.97', 'price>=0.95', 'price>=0.97',
    'side=no & live=False & ticket_n_legs>=10',
    'live=False & prop_recyds_no & ticket_n_legs>=10',
    'price_band[0.85,0.90) & prop_recyds_no & ticket_n_legs>=10',
    'prop_recyds_no', 'price_band[0.80,0.95) & live=False & prop_recyds_no',
    'series=KXNFLRECYDS & price_band[0.87,0.89)',
    'series=KXNFLRECYDS & model_and_cal_present',
]
rt_real = {}
for r in rt_real_rules:
    try:
        m = resolve_real(r)
    except KeyError:
        rt_real[r] = {'error': 'atom missing'}
        continue
    st = ev.stats(m)
    conc = concentration(disc, ev, m, 'placed_date', 'game_key', 'player')
    fs = fold_stats(hit_arr, price_arr, m, fold_arr, [1, 2, 3], min_n=5, pos_sign=True)
    rt_real[r] = {'stats': st, 'folds': {k: fs[k] for k in ['folds_tested', 'folds_same_sign', 'min_fold_hit', 'min_fold_edge']},
                  'concentration': conc}

# 80-95 band priority breakdown (discovery)
band = (disc['price'] >= 0.80) & (disc['price'] < 0.95)
band_base_stats = ev.stats(band.to_numpy())
band_breakdown = {}
for nm, mask in {
    'overall_80_95': band,
    'line_low_alt': band & A3.REAL3_NEW_ATOMS['line_low_alt'](disc).fillna(False),
    'line_high_alt': band & A3.REAL3_NEW_ATOMS['line_high_alt'](disc).fillna(False),
    'line_below_series_median': band & A3.REAL3_NEW_ATOMS['line_below_series_median'](disc).fillna(False),
    'player_prior_hit>=0.90': band & A3.REAL3_NEW_ATOMS['player_prior_hit>=0.90'](disc).fillna(False),
    'player_prior_hit>=0.85': band & A3.REAL3_NEW_ATOMS['player_prior_hit>=0.85'](disc).fillna(False),
    'side=no': band & (disc['side'] == 'no'),
    'side=yes': band & (disc['side'] == 'yes'),
    'prop_recyds_no': band & A3.REAL3_ATOMS['prop_recyds_no'](disc).fillna(False),
    'not_prop_recyds_no': band & A3.REAL3_ATOMS['not_prop_recyds_no'](disc).fillna(False),
    'live=False': band & (disc['live'] == False),  # noqa: E712
    'prot=True': band & (disc['prot'] == True),  # noqa: E712
    'series=KXNFLRECYDS': band & (disc['series'] == 'KXNFLRECYDS'),
    'series=KXNFLRSHYDS': band & (disc['series'] == 'KXNFLRSHYDS'),
    'ticket_n_legs>=10': band & A3.REAL3_ATOMS['ticket_n_legs>=10'](disc).fillna(False),
}.items():
    band_breakdown[nm] = ev.stats(np.asarray(mask, bool))

band_rt = {}
for r in band_rules:
    try:
        m = resolve_real(r)
    except KeyError:
        continue
    fs = fold_stats(hit_arr, price_arr, m, fold_arr, [1, 2, 3], min_n=5, pos_sign=True)
    band_rt[r] = {'stats': ev.stats(m),
                  'folds': {k: fs[k] for k in ['folds_tested', 'folds_same_sign', 'min_fold_hit', 'min_fold_edge']},
                  'concentration': concentration(disc, ev, m, 'placed_date', 'game_key', 'player')}
near_rt = {}
for r in cand_rules[:12]:
    try:
        m = resolve_real(r)
    except KeyError:
        continue
    near_rt[r] = {'stats': ev.stats(m),
                  'concentration': concentration(disc, ev, m, 'placed_date', 'game_key', 'player')}

real_summary = {
    'universe': 'real_distinct_legs NFL discovery is_holdout==0',
    'discovery_n': int(len(disc)),
    'discovery_dates': int(disc['placed_date'].nunique()),
    'discovery_games': int(disc['game_key'].nunique()),
    'discovery_tickets': int(disc['ticket'].nunique()),
    'prior_pass_real_variants': int(len(prior_real_hashes)),
    'new_variants_total': int(len(real_led)),
    'new_variants_n_ge_20': int((real_led['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(real_led['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(real_led['bonf_sig_edge'].sum()),
    'bh_sig_hit_gt97_q10_count': int((real_led['q_bh_hit_gt97'] <= 0.10).sum()),
    'fold_dates': {str(k): v for k, v in fold_dates.items()},
    'candidate_qualified_before_cap': cand_qualified,
    'candidate_count': int(len(cand_rules)),
    'candidate_rules': cand_rules,
    'band_candidate_qualified_before_cap': band_qualified,
    'band_candidate_count': int(len(band_rules)),
    'band_candidate_rules': band_rules,
    'reference_rules': ref_rules,
    'band_80_95_stats': band_base_stats,
    'band_80_95_breakdown': band_breakdown,
    'top_by_edge_n20': real_led[real_led['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'top_by_hit_n20': real_led[real_led['n'] >= 20].sort_values(['hit', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'candidates': real_cands.to_dict('records'),
    'band_candidates': band_cands.to_dict('records'),
    'redteam': rt_real,
    'band_candidate_redteam': band_rt,
    'candidate_redteam_sample': near_rt,
}
with open(OUT / 'refill3_real_summary.json', 'w') as f:
    json.dump(real_summary, f, indent=1, default=str)

# =====================================================================
# 2) KALSHI 85-95c NFL (real asks; no holdout rows)
# =====================================================================
kraw = pd.read_csv(find_input('kalshi_legs_85_95.csv.gz'))
kn = kraw[kraw['sport'] == 'NFL'].copy().reset_index(drop=True)
del kraw
kn = A3.prepare_kalshi3(kn)
kn['hit'] = kn['outcome_hit'].astype(int)
kn['price'] = kn['ask'].astype(float)
kn['game'] = kn['game'].astype(str)
kn['date'] = kn['date'].astype(str)
am_k = build_atom_masks(kn, A3.KALSHI3_ATOMS)
resolve_k = make_resolver(am_k)

kalshi_p0 = []
with open(R0 / 'supporting_ledger.jsonl') as f:
    for line in f:
        if line.strip():
            x = json.loads(line)
            if x.get('family') == 'kalshi_85_95_nfl':
                kalshi_p0.append(x['rule'])
prior_k_rules = list(dict.fromkeys(
    kalshi_p0 + pd.read_csv(R1 / 'refill1_kalshi_ledger.csv')['rule'].tolist()
    + pd.read_csv(R2 / 'refill2_kalshi_ledger.csv')['rule'].tolist()))
prior_k_hashes = set()
for r in prior_k_rules:
    try:
        m = resolve_k(r)
    except KeyError:
        continue
    prior_k_hashes.add(hashlib.md5(np.asarray(m, bool).tobytes()).hexdigest())
print('prior kalshi rules', len(prior_k_rules), 'masks', len(prior_k_hashes))

new_k_names = [n for n in A3.KALSHI3_NEW_ATOMS
               if n in am_k and 0 < int(am_k[n].sum()) < len(kn)]
kept_k = {n: m for n, m in am_k.items() if 0 < int(m.sum()) < len(kn)}
core_k = [c for c in A3.KALSHI3_CORE if c in kept_k]
core_small_k = [c for c in A3.KALSHI3_CORE_SMALL if c in kept_k]
k_variants = {}


def add_k(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in prior_k_hashes or h in k_variants:
        return
    k_variants[h] = (name, m)


for n in new_k_names:
    add_k(n, am_k[n])
for n in new_k_names:
    for o in core_k:
        if o == n:
            continue
        add_k(f'{n} & {o}', am_k[n] & am_k[o])
for n1, n2 in itertools.combinations(new_k_names, 2):
    add_k(f'{n1} & {n2}', am_k[n1] & am_k[n2])
for n in new_k_names:
    for c1, c2 in itertools.combinations(core_small_k, 2):
        m = am_k[n] & am_k[c1] & am_k[c2]
        if int(m.sum()) >= 15:
            add_k(f'{n} & {c1} & {c2}', m)
print('new kalshi unique variants', len(k_variants))

kdate_counts = kn.groupby('date').size().sort_index()
kcum = kdate_counts.cumsum() / kdate_counts.sum()
kfold_of_date = {}
for d, c in kcum.items():
    kfold_of_date[d] = 1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)
kn['fold'] = kn['date'].map(kfold_of_date).fillna(3).astype(int)
kev = FastEval(kn, 'price', 'game', 'date', 'hit')
khit = kn['hit'].to_numpy(float)
kprice = kn['price'].to_numpy(float)
kfold = kn['fold'].to_numpy(int)
krecs = []
for idx, (h, (name, mask)) in enumerate(k_variants.items()):
    s = kev.stats(mask)
    fs = fold_stats(khit, kprice, mask, kfold, [1, 2, 3], min_n=5, pos_sign=True)
    rec = dict(variant_id=idx, family='kalshi_85_95_new', sport='NFL', rule=name, **s)
    rec.update({
        'folds_tested': fs['folds_tested'], 'folds_same_sign': fs['folds_same_sign'],
        'min_fold_hit': fs['min_fold_hit'], 'max_fold_hit': fs['max_fold_hit'],
        'min_fold_edge': fs['min_fold_edge'], 'max_fold_edge': fs['max_fold_edge'],
        'fold1_n': fs['folds'][1]['n'], 'fold1_hit': fs['folds'][1]['hit'], 'fold1_price': fs['folds'][1]['price'], 'fold1_edge': fs['folds'][1]['edge'],
        'fold2_n': fs['folds'][2]['n'], 'fold2_hit': fs['folds'][2]['hit'], 'fold2_price': fs['folds'][2]['price'], 'fold2_edge': fs['folds'][2]['edge'],
        'fold3_n': fs['folds'][3]['n'], 'fold3_hit': fs['folds'][3]['hit'], 'fold3_price': fs['folds'][3]['price'], 'fold3_edge': fs['folds'][3]['edge'],
        'has_holdout': False,
    })
    krecs.append(rec)
kled = pd.DataFrame(krecs)
kled['q_bh_edge'] = np.round(bh_q(kled['p_edge_cons'].fillna(1.0).values), 6)
kled['bonf_sig_edge'] = kled['p_edge_cons'].fillna(1.0) <= (0.10 / len(kled))
kled['bh_sig_edge_q10'] = kled['q_bh_edge'] <= 0.10
kled = kled.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)
kled.to_csv(OUT / 'refill3_kalshi_ledger.csv', index=False)

k_overall = kev.stats(np.ones(len(kn), bool))
k_by_ticker = {}
for tkr, sub in kn.groupby('ticker'):
    mk = (kn['ticker'] == tkr).to_numpy()
    k_by_ticker[str(tkr)] = {k: kev.stats(mk)[k] for k in ['n', 'hits', 'hit', 'price', 'edge', 'p_edge_cons', 'n_games', 'n_dates']}
# band 90-95 subset
band90 = (kn['ask'] >= 0.90) & (kn['ask'] < 0.95)
k_band90 = kev.stats(band90.to_numpy())
# red-team R2 Kalshi discoveries
rt_k_rules = [
    'qmin>=15 & leg_type=player_yes & stat_family=Passing',
    'qmin>=15 & side=yes', 'qmin>=25 & side=yes',
    'mid>=0.88 & quote_min>60',
    'ticker=KXNFLRECYDS & leg_type=player_yes',
    'qmin==20 & leg_type=player_no & stat_family=Rushing',
    'ask_band[0.88,0.89) & leg_type=player_no & stat_family=Passing',
    'ticker=KXNFLRECYDS & side=yes',
]
rt_k = {}
for r in rt_k_rules:
    try:
        m = resolve_k(r)
    except KeyError:
        rt_k[r] = {'error': 'atom missing'}
        continue
    st = kev.stats(m)
    conc = concentration(kn, kev, m, 'date', 'game', 'player')
    fs = fold_stats(khit, kprice, m, kfold, [1, 2, 3], min_n=5, pos_sign=True)
    # per-date edge detail
    pd_det = []
    dates_arr = kn['date'].astype(str).to_numpy()
    for d in sorted(pd.unique(dates_arr[m])):
        mm = m & (dates_arr == d)
        ss = kev.stats(mm)
        pd_det.append({'date': d, 'n': ss['n'], 'hit': ss['hit'], 'price': ss['price'], 'edge': ss['edge']})
    rt_k[r] = {'stats': st, 'folds': {k: fs[k] for k in ['folds_tested', 'folds_same_sign', 'min_fold_hit', 'min_fold_edge']},
               'concentration': conc, 'by_date': pd_det}

k_new_top_rules = list(dict.fromkeys(
    kled[kled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(10)['rule'].tolist()
    + kled[kled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(10)['rule'].tolist()))
k_new_rt = {}
for r in k_new_top_rules:
    try:
        m = resolve_k(r)
    except KeyError:
        continue
    fs = fold_stats(khit, kprice, m, kfold, [1, 2, 3], min_n=5, pos_sign=True)
    k_new_rt[r] = {'stats': kev.stats(m),
                   'folds': {k: fs[k] for k in ['folds_tested', 'folds_same_sign', 'min_fold_hit', 'min_fold_edge']},
                   'concentration': concentration(kn, kev, m, 'date', 'game', 'player')}

kalshi_summary = {
    'universe': 'kalshi_legs_85_95 NFL (real Kalshi asks; dates 2026-09-27..2026-12-26; no 2026-12-28+ holdout rows)',
    'n_rows': int(len(kn)), 'n_dates': int(kn['date'].nunique()),
    'date_min': str(kn['date'].min()), 'date_max': str(kn['date'].max()),
    'n_games': int(kn['game'].nunique()),
    'prior_pass_variants': int(len(prior_k_hashes)),
    'new_variants_total': int(len(kled)),
    'new_variants_n_ge_20': int((kled['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(kled['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(kled['bonf_sig_edge'].sum()),
    'overall': k_overall,
    'band_90_95': k_band90,
    'by_ticker': k_by_ticker,
    'top_by_edge_n20': kled[kled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'top_by_p_n20': kled[kled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(20).to_dict('records'),
    'redteam': rt_k,
    'new_top_redteam': k_new_rt,
}
with open(OUT / 'refill3_kalshi_summary.json', 'w') as f:
    json.dump(kalshi_summary, f, indent=1, default=str)

# =====================================================================
# 3) FS_PARLAY_LEGS NFL historical (book_contract real-vig; no holdout)
# =====================================================================
fs_cols = ['season', 'date', 'gid', 'player_key', 'market', 'side', 'line', 'alt_dist',
           'ask', 'fair', 'hit', 'price_source',
           'f_rest', 'f_wind', 'f_temp', 'f_total', 'f_implied', 'f_abs_spread',
           'f_alt_line', 'f_line_vs_modal', 'f_snap', 'f_route', 'f_target_share',
           'f_wopr', 'f_ewm5_usage', 'f_ewm5_stat', 'f_is_qb', 'f_is_rb', 'f_is_wr', 'f_is_te']
fn = pd.read_parquet(find_input('fs_parlay_legs.parquet'), columns=fs_cols,
                     filters=[('sport', '==', 'NFL')]).reset_index(drop=True)
fn['hit'] = fn['hit'].astype(int)
fn['price'] = fn['ask'].astype(float)
fn['game'] = fn['gid'].astype(str)
fn['date'] = fn['date'].astype(str)
fn = A3.prepare_fs3(fn)
am_f = build_atom_masks(fn, A3.FS3_ATOMS)
resolve_f = make_resolver(am_f)

fs_p0 = []
with open(R0 / 'supporting_ledger.jsonl') as f:
    for line in f:
        if line.strip():
            x = json.loads(line)
            if x.get('family') == 'fs_historical_nfl':
                fs_p0.append(x['rule'])
prior_f_rules = list(dict.fromkeys(
    fs_p0 + pd.read_csv(R1 / 'refill1_fs_ledger.csv')['rule'].tolist()
    + pd.read_csv(R2 / 'refill2_fs_ledger.csv')['rule'].tolist()))
prior_f_hashes = set()
for r in prior_f_rules:
    try:
        m = resolve_f(r)
    except KeyError:
        continue
    prior_f_hashes.add(hashlib.md5(np.asarray(m, bool).tobytes()).hexdigest())
print('prior fs rules', len(prior_f_rules), 'masks', len(prior_f_hashes))

new_f_names = [n for n in A3.FS3_NEW_ATOMS
               if n in am_f and 0 < int(am_f[n].sum()) < len(fn)]
kept_f = {n: m for n, m in am_f.items() if 0 < int(m.sum()) < len(fn)}
core_f = [c for c in A3.FS3_CORE if c in kept_f]
core_small_f = [c for c in A3.FS3_CORE_SMALL if c in kept_f]
seasons = sorted(fn['season'].unique())
fold_map = {s: i + 1 for i, s in enumerate(seasons)}
fn['fold'] = fn['season'].map(fold_map).astype(int)
fev = FastEval(fn, 'price', 'game', 'date', 'hit')
fhit = fn['hit'].to_numpy(float)
fprice = fn['price'].to_numpy(float)
ffold = fn['fold'].to_numpy(int)
frecs = []
f_hashes = set()


def add_f(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in prior_f_hashes or h in f_hashes:
        return
    f_hashes.add(h)
    s = fev.stats(m)
    fs = fold_stats(fhit, fprice, m, ffold, [1, 2, 3], min_n=5, pos_sign=True)
    rec = dict(variant_id=len(frecs), family='fs_historical_new', sport='NFL', rule=name, **s)
    rec.update({
        'folds_tested': fs['folds_tested'], 'folds_same_sign': fs['folds_same_sign'],
        'min_fold_hit': fs['min_fold_hit'], 'max_fold_hit': fs['max_fold_hit'],
        'min_fold_edge': fs['min_fold_edge'], 'max_fold_edge': fs['max_fold_edge'],
        'fold1_n': fs['folds'][1]['n'], 'fold1_hit': fs['folds'][1]['hit'], 'fold1_price': fs['folds'][1]['price'], 'fold1_edge': fs['folds'][1]['edge'],
        'fold2_n': fs['folds'][2]['n'], 'fold2_hit': fs['folds'][2]['hit'], 'fold2_price': fs['folds'][2]['price'], 'fold2_edge': fs['folds'][2]['edge'],
        'fold3_n': fs['folds'][3]['n'], 'fold3_hit': fs['folds'][3]['hit'], 'fold3_price': fs['folds'][3]['price'], 'fold3_edge': fs['folds'][3]['edge'],
        'has_holdout': False,
    })
    frecs.append(rec)


for n in new_f_names:
    add_f(n, am_f[n])
for n in new_f_names:
    for o in core_f:
        if o == n:
            continue
        add_f(f'{n} & {o}', am_f[n] & am_f[o])
for n1, n2 in itertools.combinations(new_f_names, 2):
    add_f(f'{n1} & {n2}', am_f[n1] & am_f[n2])
for n in new_f_names:
    for c1, c2 in itertools.combinations(core_small_f, 2):
        m = am_f[n] & am_f[c1] & am_f[c2]
        if int(m.sum()) >= 20:
            add_f(f'{n} & {c1} & {c2}', m)
# free kept atom masks before dataframe build
del kept_f
print('new fs unique variants', len(frecs))
fled = pd.DataFrame(frecs)
fled['q_bh_edge'] = np.round(bh_q(fled['p_edge_cons'].fillna(1.0).values), 6)
fled['bonf_sig_edge'] = fled['p_edge_cons'].fillna(1.0) <= (0.10 / len(fled))
fled['bh_sig_edge_q10'] = fled['q_bh_edge'] <= 0.10
fled = fled.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)
fled.to_csv(OUT / 'refill3_fs_ledger.csv', index=False)

f_overall = fev.stats(np.ones(len(fn), bool))
f_band8095 = fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95)).to_numpy())
f_band_breakdown = {
    'band_80_95': f_band8095,
    'band_80_95_fair>=0.70': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95) & (fn['fair'] >= 0.70)).to_numpy()),
    'band_80_95_alt_dist==0': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95) & (fn['alt_dist'] == 0)).to_numpy()),
    'band_80_95_player_prior_hit>=0.55': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95) & (fn['player_prior_hit'] >= 0.55)).to_numpy()),
    'band_80_95_player_hi_prior_hit>=0.70': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95) & (fn['player_hi_prior_hit'] >= 0.70)).to_numpy()),
}
f_new_top_rules = list(dict.fromkeys(
    fled[fled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(10)['rule'].tolist()
    + fled[fled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(10)['rule'].tolist()))
f_new_rt = {}
for r in f_new_top_rules:
    try:
        m = resolve_f(r)
    except KeyError:
        continue
    fs = fold_stats(fhit, fprice, m, ffold, [1, 2, 3], min_n=5, pos_sign=True)
    f_new_rt[r] = {'stats': fev.stats(m),
                   'folds': {k: fs[k] for k in ['folds_tested', 'folds_same_sign', 'min_fold_hit', 'min_fold_edge']},
                   'concentration': concentration(fn, fev, m, 'date', 'game', 'player_key')}

fs_summary = {
    'universe': 'fs_parlay_legs NFL (book_contract real-vig supporting only; 3 seasons; no holdout)',
    'n_rows': int(len(fn)), 'n_dates': int(fn['date'].nunique()),
    'seasons': seasons, 'n_games': int(fn['game'].nunique()),
    'prior_pass_variants': int(len(prior_f_hashes)),
    'new_variants_total': int(len(fled)),
    'new_variants_n_ge_20': int((fled['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(fled['bh_sig_edge_q10'].sum()),
    'bonf_sig_edge_count': int(fled['bonf_sig_edge'].sum()),
    'overall': f_overall,
    'band_80_95': f_band8095,
    'band_80_95_breakdown': f_band_breakdown,
    'top_by_edge_n20': fled[fled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(15).to_dict('records'),
    'top_by_p_n20': fled[fled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(15).to_dict('records'),
    'new_top_redteam': f_new_rt,
}
with open(OUT / 'refill3_fs_summary.json', 'w') as f:
    json.dump(fs_summary, f, indent=1, default=str)

# =====================================================================
# 4) LIVE STATES NFL — new specs + red-team of R2 frozen rules
# =====================================================================
raw_live = []
finals = {}
with open(find_input('live_states_preholdout.jsonl')) as f:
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
panel_all = A2.build_live_panel_from_rows(raw_live, finals)
panel = panel_all[(panel_all['split'] == 'discovery') & (panel_all['y'] >= 0)].copy()
panel = panel.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
print('live discovery states', len(panel), 'events', panel['event_id'].nunique(), 'dates', panel['et_date'].nunique())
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
        folds[fnm] = dict(n=int(len(fi)), games=int(len(ffirst)),
                          hit=round(float(y_arr[fi].mean()), 6),
                          game_hit=round(float(y_arr[ffirst].mean()), 6))
    return dict(n=int(n), hits=hits, hit=round(hit, 6), games=int(gn), game_hits=ghits,
                game_hit=round(ghit, 6), dates=dates,
                p_binom97=round(p_b97, 6), p_game97=round(p_g97, 6), p_date97=round(p_d97, 6),
                p097=round(p97, 6), p_binom80=round(p_b80, 6), p_game80=round(p_g80, 6),
                p_date80=round(p_d80, 6), p080=round(p80, 6), folds=folds)


# prior live masks: R1 + R2 ledgers + pass0 supporting rules
prior_live_hashes = set()
for lpath in [R1 / 'refill1_live_ledger.csv', R2 / 'refill2_live_ledger.csv']:
    try:
        ll = pd.read_csv(lpath)
    except Exception:
        continue
    for _, row in ll.iterrows():
        spec = dict(scope=row['scope'], margin_min=int(row['margin_min']),
                    sec_max=(None if pd.isna(row['sec_max']) else int(row['sec_max'])),
                    dyn_atom=row['dyn_atom'])
        try:
            m = A2.apply_live_rule(panel, spec).to_numpy(bool)
            prior_live_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
        except Exception:
            pass
with open(R0 / 'supporting_ledger.jsonl') as f:
    for line in f:
        if not line.strip():
            continue
        x = json.loads(line)
        if x.get('family') != 'live_state_nfl':
            continue
        rule = x['rule']
        if rule.startswith('period>=4 & sec<='):
            parts = rule.split(' & ')
            T = int(parts[1].split('<=')[1])
            M = int(parts[2].split('>=')[1])
            m = ((panel['period'] >= 4) & (panel['sec_remaining'] <= T) & (panel['abs_margin'] >= M)).to_numpy(bool)
            prior_live_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
        elif rule.startswith('period>=3 & sec<='):
            parts = rule.split(' & ')
            T = int(parts[1].split('<=')[1])
            M = int(parts[2].split('>=')[1])
            m = ((panel['period'] >= 3) & (panel['sec_remaining'] <= T) & (panel['abs_margin'] >= M)).to_numpy(bool)
            prior_live_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
print('prior live masks', len(prior_live_hashes))

live_variants = {}
SCHEME = {
    'Q4': ([120, 180, 240, 300, 360, 480, 600, 720, 900, 1200, 1500], [6, 8, 9, 10, 11, 12, 13, 14, 16]),
    'Q3': ([240, 360, 480, 600, 720], [4, 6, 8, 9, 10, 12]),
    'Q4_OT': ([120, 240, 480, 720], [6, 8, 9, 10, 12]),
    'H2': ([600, 900, 1200, 1500], [3, 6, 8, 9, 10]),
}
for scope, (secs, margins) in SCHEME.items():
    for M in margins:
        for T in secs:
            for dyn in A3.LIVE3_DYNAMIC_ATOMS:
                spec = dict(scope=scope, margin_min=M, sec_max=T, dyn_atom=dyn)
                mask = A3.apply_live_rule3(panel, spec).to_numpy(bool)
                if not mask.any():
                    continue
                h = hashlib.md5(mask.tobytes()).hexdigest()
                if h in prior_live_hashes or h in live_variants:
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

    elig97, elig_band = [], []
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
lled.to_csv(OUT / 'refill3_live_ledger.csv', index=False)

live_frozen = []
if len(lled):
    sel97 = lled[lled['elig97']].sort_values(['games', 'hit', 'n'], ascending=[False, False, False]).head(15)
    selband = lled[lled['elig_band']].sort_values(['n', 'games'], ascending=[False, False]).head(15)
    for _, x in pd.concat([sel97, selband]).iterrows():
        spec = dict(scope=x['scope'], margin_min=int(x['margin_min']),
                    sec_max=(None if pd.isna(x['sec_max']) else int(x['sec_max'])),
                    dyn_atom=x['dyn_atom'])
        live_frozen.append(dict(rule=x['rule'], spec=spec,
                                family=('near97' if bool(x['elig97']) else 'band80'),
                                disc_n=int(x['n']), disc_hit=float(x['hit']),
                                disc_games=int(x['games']), disc_game_hit=float(x['game_hit'])))

# red-team R2 frozen live rules on discovery
r2_live = json.load(open(R2 / 'refill2_live_summary.json'))
rt_live = []
for fr in r2_live.get('frozen_live_rules', []):
    spec = fr['spec']
    mask = A2.apply_live_rule(panel, spec).to_numpy(bool)
    res = live_eval(mask)
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        rt_live.append({'rule': fr['rule'], 'error': 'no states'})
        continue
    dates_arr = panel['et_date'].astype(str).to_numpy()
    games_arr = panel['event_id'].astype(str).to_numpy()
    by_date = []
    for d in sorted(pd.unique(dates_arr[idx])):
        mm = mask & (dates_arr == d)
        s = live_eval(mm)
        by_date.append({'date': d, 'n': s['n'], 'games': s['games'], 'hit': s['hit'], 'game_hit': s['game_hit']})
    # drop top game
    vc_g = pd.Series(games_arr[idx]).value_counts()
    top_g = str(vc_g.index[0])
    mdrop = mask & (games_arr != top_g)
    drop_game = live_eval(mdrop)
    # leave-one-game-out game_hit range (games with >=3 states)
    logo = []
    for g in vc_g.index:
        if vc_g[g] >= 3:
            mm = mask & (games_arr != g)
            s = live_eval(mm)
            if s is not None:
                logo.append(round(float(s['game_hit']), 6))
    rt_live.append({
        'rule': fr['rule'], 'family': fr.get('family'), 'spec': spec,
        'disc': res, 'top_game': top_g,
        'top_game_share': round(float(vc_g.iloc[0] / len(idx)), 4),
        'drop_top_game': drop_game,
        'logo_game_hit_min': min(logo) if logo else None,
        'logo_game_hit_max': max(logo) if logo else None,
        'by_date': by_date,
        'margin_min': int(panel['abs_margin'].to_numpy()[idx].min()),
        'margin_max': int(panel['abs_margin'].to_numpy()[idx].max()),
    })

live_summary = {
    'universe': 'live_states_preholdout NFL discovery (ET dates<=2026-12-27; non-tied states)',
    'discovery_states': int(len(panel)),
    'discovery_events': int(panel['event_id'].nunique()),
    'discovery_dates': sorted(panel['et_date'].dropna().unique().tolist()),
    'discovery_dates_n': int(panel['et_date'].nunique()),
    'prior_pass_live_variants': int(len(prior_live_hashes)),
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
    'redteam_r2_live': rt_live,
}
with open(OUT / 'refill3_live_summary.json', 'w') as f:
    json.dump(live_summary, f, indent=1, default=str)

# =====================================================================
# Global sensitivity + frozen manifest
# =====================================================================
with open(OUT / 'refill3_real_summary.json', 'w') as f:
    json.dump(real_summary, f, indent=1, default=str)
with open(OUT / 'refill3_kalshi_summary.json', 'w') as f:
    json.dump(kalshi_summary, f, indent=1, default=str)
with open(OUT / 'refill3_fs_summary.json', 'w') as f:
    json.dump(fs_summary, f, indent=1, default=str)
with open(OUT / 'refill3_live_summary.json', 'w') as f:
    json.dump(live_summary, f, indent=1, default=str)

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
    'prior_pass0_variants': 1153,
    'prior_refill1_variants': 5846,
    'prior_refill2_variants': 8714,
    'prior_lane_variants_total': 1153 + 5846 + 8714,
    'cumulative_lane_variants': 1153 + 5846 + 8714 + int(len(real_led) + len(kled) + len(fled) + len(lled)),
}
# freeze line thresholds used for real atoms
line_stats = A3.compute_line_stats(disc)
manifest = {
    'created_for': 'GB200-026-R3 NFL B_nearlocks refill pass 3',
    'frozen_before_holdout_scoring': True,
    'sport': 'NFL',
    'discovery_basis': 'real_distinct_legs is_holdout==0 (19 dates); kalshi date<=2026-12-26; fs seasons 2023-24..2025-26; live ET dates<=2026-12-27. Holdout rows not read in discovery scan.',
    'prior_pass_variant_counts': {'pass0_real': 878, 'pass0_supporting': 275, 'refill1_new': 5846, 'refill2_new': 8714},
    'new_variant_counts': new_counts,
    'global_edge_bh_sensitivity': glob,
    'real_line_stats_frozen': line_stats,
    'real_candidate_selection_rule': 'n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2',
    'real_candidate_qualified_before_cap': cand_qualified,
    'real_candidates': cand_rules,
    'real_band_candidate_selection_rule': 'n>=30 & price in [0.80,0.95) & edge>0 & folds_tested>=2 & folds_same_sign>=2 & min_fold_hit>=0.80 (top 15 by p_edge_cons)',
    'real_band_candidate_qualified_before_cap': band_qualified,
    'real_band_candidates': band_rules,
    'real_reference_rules': ref_rules,
    'redteam_real_rules': rt_real_rules,
    'redteam_kalshi_rules': rt_k_rules,
    'live_frozen_rules': live_frozen,
    'redteam_live_rules': [fr['rule'] for fr in r2_live.get('frozen_live_rules', [])],
    'holdout_verdict_rule': {
        'real_legs': 'CONFIRMED requires candidate + holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97, or n=5-9 with hit<0.90/edge<-0.02; else INCONCLUSIVE',
        'band_80_95': 'Band candidate verdict uses same n thresholds but CONFIRMED requires holdout n>=10, hit>=0.85 and edge>=-0.01',
        'live_state': 'CONFIRMED requires holdout games>=5 and game_hit>=0.97; holdout 2026-12-28 has 1 NFL game, so any live rule is at best INCONCLUSIVE by game count; NOT CONFIRMED if games>=5 and game_hit<0.97',
        'kalshi_85_95': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
        'fs_historical': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
    },
}
with open(OUT / 'frozen_manifest_refill3.json', 'w') as f:
    json.dump(manifest, f, indent=1, default=str)

print('=== R3 SCAN DONE ===')
print('new variants:', new_counts)
print('global BH:', glob)
print('real cands', len(cand_rules), 'band cands', len(band_rules), 'refs', len(ref_rules))
print('real BH edge q10', real_summary['bh_sig_edge_q10_count'], 'bonf', real_summary['bonf_sig_edge_count'])
print('kalshi new', len(kled), 'BH', kalshi_summary['bh_sig_edge_q10_count'], 'bonf', kalshi_summary['bonf_sig_edge_count'])
print('fs new', len(fled), 'BH', fs_summary['bh_sig_edge_q10_count'], 'bonf', fs_summary['bonf_sig_edge_count'])
print('live new', len(lled), 'frozen', len(live_frozen), 'bh97', live_summary['bh_pass97'], 'elig97', live_summary['elig97_count'])
print('real 80-95 band:', band_base_stats)
