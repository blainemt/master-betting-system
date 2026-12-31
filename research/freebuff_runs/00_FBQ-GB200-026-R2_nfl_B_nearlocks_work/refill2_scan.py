#!/usr/bin/env python3
"""GB200-026-R2 NFL B_nearlocks refill pass 2: discovery-only NEW variant scan.

Runs on Agent37 (heavy compute offload). Reads exported research inputs from
AGENT37_INPUT_DIR, writes compact ledgers/summaries to AGENT37_OUTPUT_DIR.
NFL only. Holdout rows are never read for discovery/tuning; a frozen manifest
is written before any holdout scoring (done by a separate lightweight script).
All new masks are deduped by mask hash against prior pass-0 and refill-1 lane
masks reconstructed from the compact ledgers.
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

_import_dirs = [Path(__file__).resolve().parent, Path.cwd(), IN_DIR, IN_DIR / 'inputs', IN_DIR / 'agent37_in']
for _p in IN_DIR.rglob('refill2_atoms.py'):
    _import_dirs.append(_p.parent)
for p in _import_dirs:
    if (p / 'refill2_atoms.py').exists():
        sys.path.insert(0, str(p))
        break
import refill2_atoms as A


def find_input(name):
    cands = [IN_DIR / name, IN_DIR / 'inputs' / name, Path(__file__).resolve().parent / name,
             Path(__file__).resolve().parent / 'inputs' / name, Path.cwd() / name]
    for c in cands:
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
                max_fold_hit=round(max(hits), 4) if hits else None)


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
    """Concentration / robustness diagnostics for a subset mask on its parent df."""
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
    # drop top date / top game
    md = mask & (dates != str(vc_d.index[0]))
    mg = mask & (games != str(vc_g.index[0]))
    out['drop_top_date_stats'] = ev.stats(md)
    out['drop_top_game_stats'] = ev.stats(mg)
    # leave-one-date-out / leave-one-game-out edge range (only dates/games with n >= 3)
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
        # drop top group for player / key col
        pv = pd.Series(sub[pcol].astype(str).to_numpy()[idx]).value_counts()
        if len(pv):
            mp = mask & (sub[pcol].astype(str).to_numpy() != str(pv.index[0]))
            out['key_col'] = pcol
            out['top_key_share'] = round(float(pv.iloc[0] / n), 4)
            out['drop_top_key_stats'] = ev.stats(mp)
    return out


# =====================================================================
# 1) REAL DISTINCT LEGS (NFL): new atoms / pairs / triples, discovery only
# =====================================================================
real_path = find_input('real_distinct_legs.parquet')
raw_real = pd.read_parquet(real_path)
nfl = raw_real[raw_real['sport'].astype(str).str.lower() == 'nfl'].copy()
disc = nfl[nfl['is_holdout'] == 0].copy().reset_index(drop=True)
del raw_real, nfl
disc = A.prepare_real2(disc)
am_real = build_atom_masks(disc, A.REAL_ATOMS)
resolve_real = make_resolver(am_real)

# prior real masks (pass 0 878 + R1 3067), deduped by mask hash
prior_real_rules = []
p0_path = find_input('real_p0_ledger.jsonl')
with open(p0_path) as f:
    for line in f:
        if line.strip():
            prior_real_rules.append(json.loads(line)['rule'])
r1_real_rules = pd.read_csv(find_input('refill1_real_ledger.csv'))['rule'].tolist()
prior_real_rules = list(dict.fromkeys(prior_real_rules + r1_real_rules))
prior_real_hashes = set()
for r in prior_real_rules:
    m = resolve_real(r)
    prior_real_hashes.add(hashlib.md5(np.asarray(m, bool).tobytes()).hexdigest())
print('prior real rules parsed', len(prior_real_rules), 'prior real masks', len(prior_real_hashes))

new_real_names = [n for n in A.REAL2_NEW_ATOMS if 0 < int(am_real[n].sum()) < len(disc)]
kept_real = {n: m for n, m in am_real.items() if 0 < int(m.sum()) < len(disc)}
core_real = ['price>=0.95', 'price>=0.97', 'price_band[0.90,0.95)', 'price_band[0.85,0.90)',
             'price_band[0.80,0.95)', 'price_band[0.95,0.97)', 'price_band[0.97,0.99)',
             'side=no', 'side=yes', 'live=False', 'live=True', 'live_missing', 'prot=True',
             'prot=False', 'prop_recyds_no', 'not_prop_recyds_no', 'mtype=props', 'mtype=game_lines',
             'model_p>=price', 'cal_p>=price', 'ticket_n_legs>=10', 'game_n_legs>=25',
             'days_before_game==0', 'days_before_game>=1', 'series_contains_PROT',
             'model_p>=0.90', 'cal_p>=0.90', 'model_and_cal_present', 'tag_present', 'tag_has_PROT']
core_real = [c for c in core_real if c in kept_real]
new_set_real = set(new_real_names)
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
    add_real(n, kept_real[n])
for n in new_real_names:
    mn = kept_real[n]
    for o, mo in kept_real.items():
        if o == n:
            continue
        add_real(f'{n} & {o}', mn & mo)
for c1, c2, c3 in itertools.combinations(core_real, 3):
    if not ({c1, c2, c3} & new_set_real):
        continue
    add_real(f'{c1} & {c2} & {c3}',
             kept_real[c1] & kept_real[c2] & kept_real[c3])
print('new real unique variants', len(real_variants))

# chronological 3 folds identical to prior passes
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
real_led.to_csv(OUT_DIR / 'refill2_real_ledger.csv', index=False)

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
ref_pool = real_led[(real_led['n'] >= 20) & (~real_led['rule'].isin(cand_rules))].sort_values(
    ['hit', 'edge', 'n'], ascending=[False, False, False])
ref_rules = ref_pool.head(15)['rule'].tolist()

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
    'candidate_count': int(len(real_cands)),
    'candidate_rules': cand_rules,
    'reference_rules': ref_rules,
    'top_by_edge_n20': real_led[real_led['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'top_by_hit_n20': real_led[real_led['n'] >= 20].sort_values(['hit', 'n'], ascending=[False, False]).head(20).to_dict('records'),
    'candidates': real_cands.to_dict('records'),
}

# discovery-only per-slate near-lock counts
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
        'price>=0.95 & not_prop_recyds_no': int((A.resolve_rule(s, 'price>=0.95 & not_prop_recyds_no', A.REAL_ATOMS)).sum()),
        'prop_recyds_no & live=False': int((A.resolve_rule(s, 'prop_recyds_no & live=False', A.REAL_ATOMS)).sum()),
        'price>=0.95 & live=False': int((A.resolve_rule(s, 'price>=0.95 & live=False', A.REAL_ATOMS)).sum()),
        'price>=0.95 & days_before_game==0': int((A.resolve_rule(s, 'price>=0.95 & days_before_game==0', A.REAL_ATOMS)).sum()),
    })
pd.DataFrame(slates).sort_values('slate_date').to_csv(OUT_DIR / 'refill2_discovery_slate_counts.csv', index=False)

# ---------- red-team R1 discovery-only leads + top R1 frozen candidates ----
rt_real_rules = [
    'side=no & live=False & ticket_n_legs>=10',
    'live=False & prop_recyds_no & ticket_n_legs>=10',
    'price_band[0.85,0.90) & prop_recyds_no & ticket_n_legs>=10',
    'live=False & prop_recyds_no & model_p>=price',
    'ticket_n_legs>=10 & mtype=game_lines',
    'price_band[0.95,0.99) & not_prop_recyds_no',
    'price>=0.95 & not_prop_recyds_no & mtype=props',
    'price>=0.95 & not_prop_recyds_no & cal_p_missing',
    'n_tickets==1 & price>=0.97',
    'live_known & price_band[0.95,0.97)',
    'game_n_legs>=10 & price>=0.97',
    'price>=0.95 & side=no & not_prop_recyds_no',
    'price_band[0.97,0.99) & not_prop_recyds_no',
    'price_band[0.95,0.99) & days_before_game>=1',
    'price>=0.95 & mtype=props & days_before_game>=1',
    'ticket_n_legs>=10 & price_band[0.95,0.97)',
    'price_band[0.85,0.90) & prop_recyds_no',
    'price>=0.95',
    'price>=0.97',
]
redteam = {'prior_r1_rules': {}, 'band_80_95_breakdown': {}}
for r in rt_real_rules:
    m = resolve_real(r)
    redteam['prior_r1_rules'][r] = {
        'stats': ev.stats(m),
        'concentration': concentration(disc, ev, m, 'placed_date', 'game_key', 'player'),
    }
# 80-95 band breakdown (discovery; priority 80-95% per-leg accuracy)
band = disc[(disc['price'] >= 0.80) & (disc['price'] < 0.95)].reset_index(drop=True)
bev = FastEval(band, 'price', 'game_key', 'placed_date', 'hit')
redteam['band_80_95_overall'] = bev.stats(np.ones(len(band), bool))
for col in ['side', 'live', 'prot', 'mtype', 'mtype2', 'series', 'tag_present']:
    if col not in band.columns:
        continue
    cell = {}
    for v, s in band.groupby(band[col].astype(str), dropna=False):
        if len(s) >= 10:
            idx = s.index.to_numpy()
            mk = np.zeros(len(band), bool)
            mk[idx] = True
            st = bev.stats(mk)
            cell[str(v)] = {k: st[k] for k in ['n', 'hits', 'hit', 'price', 'edge', 'p_edge_cons', 'n_games', 'n_dates']}
    redteam['band_80_95_breakdown'][col] = cell
for key, mask in {
    'band_80_95 & live=False': ((band['price'] >= 0.80) & (band['price'] < 0.95) & (band['live'] == False)),  # noqa: E712
    'band_80_95 & side=no': ((band['price'] >= 0.80) & (band['price'] < 0.95) & (band['side'] == 'no')),
    'band_80_95 & side=yes': ((band['price'] >= 0.80) & (band['price'] < 0.95) & (band['side'] == 'yes')),
    'band_80_95 & ticket_n_legs>=10': ((band['price'] >= 0.80) & (band['price'] < 0.95) & (band['ticket_n_legs'] >= 10)),
    'band_80_95 & prop_recyds_no': ((band['price'] >= 0.80) & (band['price'] < 0.95) & ((band['mtype'] == 'prop_recyds') & (band['side'] == 'no'))),
    'band_80_95 & not_prop_recyds_no': ((band['price'] >= 0.80) & (band['price'] < 0.95) & (~((band['mtype'] == 'prop_recyds') & (band['side'] == 'no')))),
}.items():
    mk = np.asarray(mask.fillna(False), bool)
    redteam['band_80_95_breakdown'][key] = bev.stats(mk)
# era comparison: pre/post live-known boundary 2026-11-21
era_dates = disc['placed_date'].astype(str)
for label, em in {
    'era_pre_2026-11-21': (era_dates < '2026-11-21').to_numpy(),
    'era_from_2026-11-21': (era_dates >= '2026-11-21').to_numpy(),
}.items():
    redteam[label] = {
        'overall': ev.stats(em),
        'price>=0.95': ev.stats(em & (disc['price'].to_numpy() >= 0.95)),
        'band_80_95': ev.stats(em & (disc['price'].to_numpy() >= 0.80) & (disc['price'].to_numpy() < 0.95)),
        'price>=0.95 & not_prop_recyds_no': ev.stats(em & resolve_real('price>=0.95 & not_prop_recyds_no')),
        'prop_recyds_no & live=False': ev.stats(em & resolve_real('prop_recyds_no & live=False')),
    }
with open(OUT_DIR / 'refill2_redteam_real.json', 'w') as f:
    json.dump(redteam, f, indent=1, default=str)

# =====================================================================
# 2) KALSHI 85-95c NFL (real asks; no holdout rows: max date 2026-12-26)
# =====================================================================
kraw = pd.read_csv(find_input('kalshi_legs_85_95.csv.gz'))
kn = kraw[kraw['sport'] == 'NFL'].copy().reset_index(drop=True)
del kraw
kn = A.prepare_kalshi(kn)
kn['hit'] = kn['outcome_hit'].astype(int)
kn['price'] = kn['ask'].astype(float)
kn['game'] = kn['game'].astype(str)
kn['date'] = kn['date'].astype(str)
am_k = build_atom_masks(kn, A.KALSHI_ATOMS)
resolve_k = make_resolver(am_k)

kalshi_p0_rules = []
with open(find_input('supporting_p0_ledger.jsonl')) as f:
    for line in f:
        if line.strip():
            x = json.loads(line)
            if x.get('family') == 'kalshi_85_95_nfl':
                kalshi_p0_rules.append(x['rule'])
kalshi_r1_rules = pd.read_csv(find_input('refill1_kalshi_ledger.csv'))['rule'].tolist()
prior_k_rules = list(dict.fromkeys(kalshi_p0_rules + kalshi_r1_rules))
prior_k_hashes = set()
for r in prior_k_rules:
    prior_k_hashes.add(hashlib.md5(np.asarray(resolve_k(r), bool).tobytes()).hexdigest())
print('prior kalshi rules parsed', len(prior_k_rules), 'masks', len(prior_k_hashes))

KALSHI2_NEW = [
    'ticker=KXNFLRECYDS', 'ticker=KXNFLREC', 'ticker=KXNFLRSHYDS', 'ticker=KXNFLPASSYDS',
    'ticker=KXNFLSPREAD', 'ticker=KXNFLTOTAL', 'ticker=KXNFLGAME',
    'ask_band[0.87,0.88)', 'ask_band[0.88,0.89)', 'ask_band[0.89,0.90)',
    'ask_band[0.92,0.93)', 'ask_band[0.93,0.94)', 'ask_band[0.94,0.95)',
    'qmin==15', 'qmin==20', 'qmin==25', 'qmin==30', 'qmin_60_120', 'qmin_90_120',
    'qmin>=15', 'qmin>=25', 'spread==0.00', 'spread>=0.05',
    'game_n_legs>=10', 'game_n_legs>=20', 'game_n_legs<=5',
    'player_n_legs>=5', 'player_n_legs>=10',
    'bid>=0.85', 'bid>=0.90', 'bid<=0.80', 'mid>=0.88', 'mid>=0.90',
]
new_k_names = [n for n in KALSHI2_NEW if n in am_k and 0 < int(am_k[n].sum()) < len(kn)]
kept_k = {n: m for n, m in am_k.items() if 0 < int(m.sum()) < len(kn)}
core_k = ['ask>=0.88', 'ask>=0.90', 'ask>=0.92', 'ask>=0.94', 'ask_band[0.85,0.88)',
          'ask_band[0.88,0.90)', 'ask_band[0.90,0.92)', 'ask_band[0.92,0.94)',
          'ask_band[0.94,0.95]', 'ask>=0.95', 'leg_type=player_no', 'leg_type=player_yes',
          'leg_type=game_team', 'leg_type=game_total', 'stat_family=Receiving',
          'stat_family=Rushing', 'stat_family=Passing', 'stat_family=Spread',
          'stat_family=Total', 'side=no', 'side=yes', 'quote_min<=10', 'quote_min<=30',
          'quote_min>60', 'qmin<=5', 'qmin_10_20', 'qmin_30_60', 'spread<=0.01',
          'spread>=0.02', 'spread>=0.03', 'spread>=0.04']
core_k = [c for c in core_k if c in kept_k]
new_k_set = set(new_k_names)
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
    add_k(n, kept_k[n])
for n in new_k_names:
    mn = kept_k[n]
    for o, mo in kept_k.items():
        if o == n:
            continue
        add_k(f'{n} & {o}', mn & mo)
for c1, c2, c3 in itertools.combinations(core_k, 3):
    if not ({c1, c2, c3} & new_k_set):
        continue
    add_k(f'{c1} & {c2} & {c3}', kept_k[c1] & kept_k[c2] & kept_k[c3])
print('new kalshi unique variants', len(k_variants))

dc = kn.groupby('date').size().sort_index()
kcum = dc.cumsum() / dc.sum()
kfold_of_date = {}
for d, c in kcum.items():
    kfold_of_date[d] = 1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)
kn['fold'] = kn['date'].map(kfold_of_date).fillna(3).astype(int)
kev = FastEval(kn, 'price', 'game', 'date', 'hit')
khit = kn['hit'].to_numpy(float)
kprice = kn['price'].to_numpy(float)
kfold = kn['fold'].to_numpy(int)
k_overall = kev.stats(np.ones(len(kn), bool))

krecs = []
for idx, (h, (name, mask)) in enumerate(k_variants.items()):
    s = kev.stats(mask)
    fs = fold_stats(khit, kprice, mask, kfold, [1, 2, 3], min_n=5, pos_sign=True)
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
kled.to_csv(OUT_DIR / 'refill2_kalshi_ledger.csv', index=False)

rt_k_rules = [
    'stat_family=Receiving & quote_min<=10 & spread>=0.03',
    'qmin>120',
    'qmin>120 & spread<=0.01',
    'ask>=0.88 & quote_min>60 & spread<=0.01',
    'qmin_10_20 & leg_type=player_yes & stat_family=Passing',
    'spread==0.02 & stat_family=Passing',
    'leg_type=player_yes & stat_family=Passing & ask_band[0.88,0.90)',
    'qmin>120 & side=no',
    'stat_family=Receiving & quote_min<=10 & spread>=0.02',
    'ticker=KXNFLRECYDS & side=yes',
    'ticker=KXNFLREC & side=yes',
]
kred = {}
for r in rt_k_rules:
    m = resolve_k(r)
    kred[r] = {'stats': kev.stats(m),
               'concentration': concentration(kn, kev, m, 'date', 'game', 'player')}
# ticker-level calibration table
k_by_ticker = {}
for tkr, s in kn.groupby('ticker'):
    if len(s) >= 20:
        mk = (kn['ticker'] == tkr).to_numpy()
        k_by_ticker[str(tkr)] = {k: kev.stats(mk)[k] for k in ['n', 'hits', 'hit', 'price', 'edge', 'p_edge_cons', 'n_games', 'n_dates']}
kalshi_summary = {
    'universe': 'kalshi_legs_85_95 NFL (real Kalshi asks; dates 2026-09-27..2026-12-26; no 2026-12-28+ holdout rows)',
    'n_rows': int(len(kn)), 'n_dates': int(kn['date'].nunique()),
    'date_min': str(kn['date'].min()), 'date_max': str(kn['date'].max()),
    'n_games': int(kn['game'].nunique()),
    'prior_pass_variants': int(len(prior_k_hashes)),
    'new_variants_total': int(len(kled)),
    'new_variants_n_ge_20': int((kled['n'] >= 20).sum()),
    'bh_sig_edge_q10_count': int(kled['bh_sig_edge_q10'].sum()) if len(kled) else 0,
    'bonf_sig_edge_count': int(kled['bonf_sig_edge'].sum()) if len(kled) else 0,
    'fold_dates': {str(k): sorted([d for d, v in kfold_of_date.items() if v == k]) for k in (1, 2, 3)},
    'overall': k_overall,
    'by_ticker': k_by_ticker,
    'top_by_edge_n20': kled[kled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(20).to_dict('records') if len(kled) else [],
    'top_by_p_n20': kled[kled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(20).to_dict('records') if len(kled) else [],
    'redteam_prior': kred,
}
with open(OUT_DIR / 'refill2_kalshi_summary.json', 'w') as f:
    json.dump(kalshi_summary, f, indent=1, default=str)

# =====================================================================
# 3) FS_PARLAY_LEGS NFL historical (book_contract real-vig; no holdout)
# =====================================================================
fs_cols = ['season', 'date', 'gid', 'market', 'side', 'ask', 'hit', 'price_source',
           'f_rest', 'f_wind', 'f_temp', 'f_total', 'f_implied', 'f_abs_spread',
           'f_alt_line', 'f_line_vs_modal', 'f_snap', 'f_route', 'f_target_share',
           'f_wopr', 'f_ewm5_usage', 'f_ewm5_stat', 'f_is_qb', 'f_is_rb', 'f_is_wr', 'f_is_te']
fn = pd.read_parquet(find_input('fs_parlay_legs.parquet'), columns=fs_cols,
                     filters=[('sport', '==', 'NFL')]).reset_index(drop=True)
fn['hit'] = fn['hit'].astype(int)
fn['price'] = fn['ask'].astype(float)
fn['game'] = fn['gid'].astype(str)
fn['date'] = fn['date'].astype(str)
am_f = build_atom_masks(fn, A.FS_ATOMS)
resolve_f = make_resolver(am_f)

fs_p0_rules = []
with open(find_input('supporting_p0_ledger.jsonl')) as f:
    for line in f:
        if line.strip():
            x = json.loads(line)
            if x.get('family') == 'fs_historical_nfl':
                fs_p0_rules.append(x['rule'])
fs_r1_rules = pd.read_csv(find_input('refill1_fs_ledger.csv'))['rule'].tolist()
prior_f_rules = list(dict.fromkeys(fs_p0_rules + fs_r1_rules))
prior_f_hashes = set()
for r in prior_f_rules:
    prior_f_hashes.add(hashlib.md5(np.asarray(resolve_f(r), bool).tobytes()).hexdigest())
print('prior fs rules parsed', len(prior_f_rules), 'masks', len(prior_f_hashes))

FS2_NEW = [
    'ask_band[0.80,0.82)', 'ask_band[0.82,0.84)', 'ask_band[0.84,0.86)',
    'ask_band[0.86,0.88)', 'ask_band[0.90,0.92)', 'ask_band[0.92,0.94)',
    'ask_band[0.94,0.95]', 'f_rest==7', 'f_rest>=9', 'f_rest<=5',
    'f_wind>=8', 'f_wind>=12', 'f_wind<=5', 'f_temp<=45', 'f_temp>=60',
    'f_abs_spread>=7', 'f_abs_spread<=3', 'f_total<=42', 'f_total>=45',
    'f_implied>=24', 'f_implied<=18', 'f_line_vs_modal>=5', 'f_line_vs_modal>=10',
    'f_line_vs_modal<=-5', 'f_snap>=0.60', 'f_snap>=0.70', 'f_route>=0.30',
    'f_route>=0.40', 'f_target_share>=0.18', 'f_target_share>=0.25',
    'f_wopr>=0.35', 'f_wopr>=0.45', 'f_ewm5_usage>=6', 'f_ewm5_usage>=12',
    'f_ewm5_usage>=20', 'f_ewm5_stat>=30', 'f_ewm5_stat>=80', 'f_alt_line<=20',
    'wr_rcvyds', 'wr_rec', 'te_rec', 'te_rcvyds', 'rb_rushyds', 'rb_rec',
    'wr_rcvyds_hi_snap', 'wr_rcvyds_lo_snap', 'wr_rcvyds_hi_route',
    'rb_rushyds_hi_usage', 'rb_rushyds_lo_usage',
]
new_f_names = [n for n in FS2_NEW if n in am_f and 0 < int(am_f[n].sum()) < len(fn)]
kept_f = {n: m for n, m in am_f.items() if 0 < int(m.sum()) < len(fn)}
core_fs = A.FS_BASE_NAMES + ['ask_band[0.80,0.85)', 'ask_band[0.85,0.90)', 'ask>=0.95',
                              'f_is_qb==1', 'f_is_rb==1', 'f_is_wr==1', 'f_is_te==1',
                              'f_snap>=0.80', 'f_route>=0.45', 'f_target_share>=0.22',
                              'f_wopr>=0.50', 'f_ewm5_usage>=10', 'f_rest>=10',
                              'f_wind>=10', 'f_temp<=32']
core_fs = [c for c in core_fs if c in kept_f]
new_f_set = set(new_f_names)
f_variants = {}


def add_f(name, mask):
    m = np.asarray(mask, bool)
    if not m.any():
        return
    h = hashlib.md5(m.tobytes()).hexdigest()
    if h in prior_f_hashes or h in f_variants:
        return
    f_variants[h] = (name, m)


for n in new_f_names:
    add_f(n, kept_f[n])
for n in new_f_names:
    mn = kept_f[n]
    for o in core_fs:
        if o == n:
            continue
        add_f(f'{n} & {o}', mn & kept_f[o])
for i in range(len(new_f_names)):
    for j in range(i + 1, len(new_f_names)):
        n1, n2 = new_f_names[i], new_f_names[j]
        add_f(f'{n1} & {n2}', kept_f[n1] & kept_f[n2])
for c1, c2, c3 in itertools.combinations(core_fs, 3):
    if not ({c1, c2, c3} & new_f_set):
        continue
    add_f(f'{c1} & {c2} & {c3}', kept_f[c1] & kept_f[c2] & kept_f[c3])
print('new fs unique variants', len(f_variants))

fev = FastEval(fn, 'price', 'game', 'date', 'hit')
fhit = fn['hit'].to_numpy(float)
fprice = fn['price'].to_numpy(float)
fseasons = fn['season'].to_numpy()
frecs = []
for idx, (h, (name, mask)) in enumerate(f_variants.items()):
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
fled.to_csv(OUT_DIR / 'refill2_fs_ledger.csv', index=False)

hi_rows = fn[fn['ask'] >= 0.95][['season', 'date', 'gid', 'market', 'side', 'ask', 'hit']].to_dict('records')
band_f = fn[(fn['ask'] >= 0.80) & (fn['ask'] < 0.95)]
fs_summary = {
    'universe': 'fs_parlay_legs NFL (book_contract real-vig; seasons 2023-24..2025-26; no 2026-12-28+ holdout rows)',
    'n_rows': int(len(fn)),
    'price_sources': fn['price_source'].value_counts().to_dict(),
    'seasons': fn['season'].value_counts().to_dict(),
    'ask_max': float(fn['ask'].max()),
    'rows_ask_ge_0.95': int((fn['ask'] >= 0.95).sum()),
    'rows_ask_ge_0.97': int((fn['ask'] >= 0.97).sum()),
    'high_price_stats': fev.stats((fn['ask'] >= 0.95).to_numpy()),
    'high_price_rows': hi_rows,
    'band_80_95_stats': fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95)).to_numpy()),
    'band_80_95_by_market': {
        str(m): fev.stats(((fn['ask'] >= 0.80) & (fn['ask'] < 0.95) & (fn['market'] == m)).to_numpy())
        for m in fn['market'].unique()
    },
    'prior_pass_variants': int(len(prior_f_hashes)),
    'new_variants_total': int(len(fled)),
    'bh_sig_edge_q10_count': int(fled['bh_sig_edge_q10'].sum()) if len(fled) else 0,
    'bonf_sig_edge_count': int(fled['bonf_sig_edge'].sum()) if len(fled) else 0,
    'top_by_edge_n20': fled[fled['n'] >= 20].sort_values(['edge', 'n'], ascending=[False, False]).head(15).to_dict('records') if len(fled) else [],
    'top_by_p_n20': fled[fled['n'] >= 20].sort_values(['p_edge_cons', 'n'], ascending=[True, False]).head(15).to_dict('records') if len(fled) else [],
}
with open(OUT_DIR / 'refill2_fs_summary.json', 'w') as f:
    json.dump(fs_summary, f, indent=1, default=str)

# =====================================================================
# 4) LIVE STATES NFL: new lead-dynamics variants (discovery only)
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


# prior live masks: R1 ledger specs + reconstructable pass-0 period/margin rules
prior_live_hashes = set()
r1_live = pd.read_csv(find_input('refill1_live_ledger.csv'))
for _, row in r1_live.iterrows():
    spec = dict(scope=row['scope'], margin_min=int(row['margin_min']),
                sec_max=(None if pd.isna(row['sec_max']) else int(row['sec_max'])),
                dyn_atom=row['dyn_atom'])
    try:
        m = A.apply_live_rule(panel, spec).to_numpy(bool)
        prior_live_hashes.add(hashlib.md5(m.tobytes()).hexdigest())
    except Exception:
        pass
with open(find_input('supporting_p0_ledger.jsonl')) as f:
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
print('prior live masks (reconstructed)', len(prior_live_hashes))

live_variants = {}
SCHEME = {
    'Q1': ('period_clock', [120, 300, 600, 900], [7, 10, 14, 21]),
    'Q2': ('period_clock', [60, 180, 300, 600, 900], [3, 5, 7, 10, 14, 21]),
    'H1': ('reg_clock', [300, 600, 900, 1200, 1800], [5, 7, 10, 14, 21]),
    'Q3': ('period_clock', [30, 90, 120, 240, 480, 720, 1200], [1, 2, 4, 6, 9, 12, 16, 21]),
    'Q4': ('period_clock', [30, 90, 120, 240, 480, 720, 1200], [1, 2, 4, 6, 9, 12, 16, 21]),
    'Q4_OT': ('period_clock', [30, 120, 240, 1200, 1500], [1, 2, 4, 6, 9, 12, 16, 21]),
    'H2': ('reg_clock', [120, 240, 480, 720, 1500], [1, 2, 4, 6, 9, 12, 16, 21]),
}
for scope, (clock_col, secs, margins) in SCHEME.items():
    for M in margins:
        for T in secs:
            for dyn in A.LIVE_DYNAMIC_ATOMS:
                spec = dict(scope=scope, margin_min=M, sec_max=T, dyn_atom=dyn)
                mask = A.apply_live_rule(panel, spec).to_numpy(bool)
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
                                disc_games=int(x['games']), disc_game_hit=float(x['game_hit']),
                                disc_dates=int(x['dates']),
                                p097=float(x['p097']), q097=float(x['q097']),
                                p080=float(x['p080']), q080=float(x['q080'])))
lled.to_csv(OUT_DIR / 'refill2_live_ledger.csv', index=False)

live_summary = {
    'universe': 'live_states_preholdout NFL discovery (ET dates 2026-12-10..2026-12-27)',
    'discovery_states': int(len(panel)), 'discovery_events': int(panel['event_id'].nunique()),
    'discovery_dates': sorted(panel['et_date'].unique().tolist()),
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
}
with open(OUT_DIR / 'refill2_live_summary.json', 'w') as f:
    json.dump(live_summary, f, indent=1, default=str)

# =====================================================================
# Save summaries + frozen manifest + global sensitivity
# =====================================================================
with open(OUT_DIR / 'refill2_real_summary.json', 'w') as f:
    json.dump(real_summary, f, indent=1, default=str)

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
    'prior_lane_variants_total': 1153 + 5846,
    'cumulative_lane_variants': 1153 + 5846 + int(len(real_led) + len(kled) + len(fled) + len(lled)),
}

frozen_manifest = {
    'created_for': 'GB200-026-R2 NFL B_nearlocks refill pass 2',
    'frozen_before_holdout_scoring': True,
    'sport': 'NFL',
    'discovery_basis': 'real_distinct_legs is_holdout==0 (19 dates); kalshi date<=2026-12-26; fs seasons 2023-24..2025-26; live ET dates<=2026-12-27. Holdout rows not read in discovery scan.',
    'prior_pass_variant_counts': {'pass0_real': 878, 'pass0_supporting': 275, 'refill1_new': 5846},
    'new_variant_counts': new_counts,
    'global_edge_bh_sensitivity': glob,
    'real_candidate_selection_rule': 'n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2',
    'real_candidate_qualified_before_cap': cand_qualified,
    'real_candidates': cand_rules,
    'real_reference_rules': ref_rules,
    'redteam_prior_rules': rt_real_rules,
    'live_frozen_rules': live_frozen,
    'holdout_verdict_rule': {
        'real_legs': 'CONFIRMED requires candidate + holdout n>=10, hit>=0.97, edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97, or n=5-9 with hit<0.90/edge<-0.02; else INCONCLUSIVE',
        'live_state': 'CONFIRMED requires holdout games>=5 and game_hit>=0.97; holdout 2026-12-28 has 1 NFL game, so any live rule is at best INCONCLUSIVE by game count; NOT CONFIRMED if games>=5 and game_hit<0.97',
        'kalshi_85_95': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
        'fs_historical': 'no 2026-12-28+ holdout rows -> INCONCLUSIVE (no holdout coverage)',
    },
}
with open(OUT_DIR / 'frozen_manifest_refill2.json', 'w') as f:
    json.dump(frozen_manifest, f, indent=1, default=str)

print('NEW COUNTS', new_counts)
print('REAL candidates', len(real_cands), 'qualified before cap', cand_qualified,
      'BH edge', real_summary['bh_sig_edge_q10_count'], 'Bonf', real_summary['bonf_sig_edge_count'])
print('KALSHI new', len(kled), 'BH edge', kalshi_summary['bh_sig_edge_q10_count'],
      'Bonf', kalshi_summary['bonf_sig_edge_count'])
print('FS new', len(fled), 'BH edge', fs_summary['bh_sig_edge_q10_count'],
      'Bonf', fs_summary['bonf_sig_edge_count'])
print('LIVE new', len(lled), 'BH97', live_summary['bh_pass97'], 'BH80', live_summary['bh_pass80'],
      'elig97', live_summary['elig97_count'], 'eligband', live_summary['elig_band_count'],
      'frozen', len(live_frozen))
print('GLOBAL edge BH sensitivity', glob)
print('DONE')
