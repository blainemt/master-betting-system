#!/usr/bin/env python3
"""GB200-036-R1 refill pass 1b: NCAAF correlation, NEW variant families.

Adds on top of (does not repeat) the 70 variants already tested in
00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/gb200_036_r1_refill1.py:
  A. same-game 3-leg triples (SSS / TTT / MST)
  B. 80-95c and 85-95c ladder-band gates on SS / TT / MS / ST pairs
  C. quote-timing gates on SS / TT (prior pass gated timing only on ST)
  D. cross-game price-matched control pairs
  E. leg-level ladder-membership hit-rate test in the 80-95c band
  F. independent holdout audit (frozen-rule scoring, expected n=0)

Research only, read-only inputs, no DB, no bets. Local compute is lightweight
(single pass over ~11k legs; <512 MB). Writes only into this work dir.
"""
import os, re, math, json, csv
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss/inputs'
OUT = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work'
os.makedirs(OUT, exist_ok=True)
LEDGER_PRIOR = ('/workspace/master-betting/research/freebuff_runs/'
                '00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/ledger_new_NCAAF_036R1.csv')

# --------------------------------------------------------------- load/parse
def parse_suffix(ticker):
    suf = ticker.split('-')[-1]
    m = re.match(r'^([A-Z]+)(\d+)?$', suf)
    if m:
        return m.group(1), (float(m.group(2)) if m.group(2) else np.nan)
    if suf.isdigit():
        return None, float(suf)
    return None, np.nan

def market_of(ticker):
    if 'SPREAD' in ticker:
        return 'Spread'
    if 'TOTAL' in ticker:
        return 'Total'
    if 'GAME' in ticker:
        return 'ML'
    return 'Other'

k = pd.read_csv(f'{BASE}/kalshi_legs_85_95.csv.gz')
cf = k[k['sport'].astype(str).str.upper() == 'NCAAF'].copy()
cf['game_id'] = cf['game'].astype(str).str.split(':').str[-1]
pr = cf['kalshi_ticker'].apply(lambda t: pd.Series(parse_suffix(t)))
pr.columns = ['team_parse', 'num']
cf = pd.concat([cf, pr], axis=1)
cf['mkt'] = cf['kalshi_ticker'].map(market_of)
cf['y'] = cf['outcome_hit'].astype(float)
cf['ask'] = cf['ask'].astype(float)
cf['bid'] = cf['bid'].astype(float)
cf['mid'] = (cf['ask'] + cf['bid']) / 2.0
cf['syes'] = (cf['side'].astype(str).str.lower() == 'yes').astype(int)
cf['date_s'] = cf['date'].astype(str)
cf['qmin'] = pd.to_numeric(cf['quote_minutes_before_start'], errors='coerce')

side_n = cf.groupby('kalshi_ticker')['side'].nunique()
dual = side_n[side_n > 1].index.tolist()
legs = cf[~cf['kalshi_ticker'].isin(dual)].reset_index(drop=True)
legs = legs[legs['mkt'].isin(['Spread', 'Total', 'ML'])].reset_index(drop=True)
n_raw, n_dual, n_legs = len(cf), len(dual), len(legs)

RANK = {'ML': 0, 'Spread': 1, 'Total': 2}
COLS = ['kalshi_ticker', 'mkt', 'team_parse', 'num', 'y', 'ask', 'mid', 'syes', 'qmin', 'date_s']


def canon(a, b):
    if (RANK[b['mkt']], b['kalshi_ticker']) < (RANK[a['mkt']], a['kalshi_ticker']):
        return b, a
    return a, b


# ------------------------------------------------------------------- pairs
prows = []
for gid, sub in legs.groupby('game_id'):
    recs = sub[COLS].to_dict('records')
    for a, b in combinations(recs, 2):
        a, b = canon(a, b)
        prows.append(dict(
            game_id=gid, date=a['date_s'],
            key='+'.join(sorted([a['mkt'], b['mkt']])),
            m1=a['mkt'], m2=b['mkt'],
            same_team=bool(a['team_parse'] is not None and b['team_parse'] is not None
                           and a['team_parse'] == b['team_parse']),
            s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
            ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'],
            q1=a['qmin'], q2=b['qmin'],
        ))
pairs = pd.DataFrame(prows)
pairs['both'] = pairs['y1'] * pairs['y2']
pairs['ask_prod'] = pairs['ask1'] * pairs['ask2']
pairs['mid_prod'] = pairs['mid1'] * pairs['mid2']
pairs['same_side'] = pairs['s1'] == pairs['s2']

# --------------------------------------------------------------- triples
trows = []
for gid, sub in legs.groupby('game_id'):
    recs = sub[COLS].to_dict('records')
    for tri in combinations(recs, 3):
        t = sorted(tri, key=lambda r: (RANK[r['mkt']], r['kalshi_ticker']))
        a, b, c = t
        teams = [r['team_parse'] for r in t]
        sides = [r['syes'] for r in t]
        trows.append(dict(
            game_id=gid, date=a['date_s'],
            key=''.join(sorted(r['mkt'][0] for r in t)),
            mkts='+'.join(sorted(r['mkt'] for r in t)),
            all_same_team=bool(teams[0] is not None and teams[0] == teams[1] == teams[2]),
            all_same_side=bool(sides[0] == sides[1] == sides[2]),
            all_no=bool(sides[0] == 0 and sides[1] == 0 and sides[2] == 0),
            s1=sides[0], s2=sides[1], s3=sides[2],
            y1=a['y'], y2=b['y'], y3=c['y'],
            ask1=a['ask'], ask2=b['ask'], ask3=c['ask'],
            mid1=a['mid'], mid2=b['mid'], mid3=c['mid'],
        ))
trips = pd.DataFrame(trows)
trips['y123'] = trips['y1'] * trips['y2'] * trips['y3']
trips['ask_prod'] = trips['ask1'] * trips['ask2'] * trips['ask3']
trips['mid_prod'] = trips['mid1'] * trips['mid2'] * trips['mid3']

# ------------------------------------------- cross-game control pairs
xrows = []
for dte, sub in legs.groupby('date_s'):
    gids = sorted(sub['game_id'].unique())
    by_g = {g: sub[sub['game_id'] == g][COLS].to_dict('records') for g in gids}
    for i in range(len(gids) - 1):
        for a in by_g[gids[i]]:
            for b in by_g[gids[i + 1]]:
                xrows.append(dict(
                    game_id=f'{gids[i]}|{gids[i + 1]}', date=dte,
                    s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
                    ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'],
                    q1=a['qmin'], q2=b['qmin'],
                ))
xg = pd.DataFrame(xrows)
xg['both'] = xg['y1'] * xg['y2']
xg['ask_prod'] = xg['ask1'] * xg['ask2']
xg['mid_prod'] = xg['mid1'] * xg['mid2']

# ------------------------------------------------------------- inference
def phi(y1, y2):
    n = len(y1)
    if n == 0:
        return np.nan
    n11 = float(np.sum((y1 == 1) & (y2 == 1)))
    n1, n2 = float(np.sum(y1)), float(np.sum(y2))
    den = math.sqrt(max(n1 * (n - n1) * n2 * (n - n2), 0.0))
    return (n11 * n - n1 * n2) / den if den else np.nan


def cluster_p(psi, cl):
    n = len(psi)
    G = pd.Series(cl).nunique()
    if n < 2 or G < 2:
        return np.nan, np.nan
    sums = pd.Series(psi).groupby(cl).sum().to_numpy()
    var = (G / (G - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    if not (var > 0):
        return np.nan, np.nan
    se = math.sqrt(var)
    return se, float(se)


def p_from(psi, cl, est):
    n = len(psi)
    G = pd.Series(cl).nunique()
    if n < 2 or G < 2:
        return np.nan
    sums = pd.Series(psi).groupby(cl).sum().to_numpy()
    var = (G / (G - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    if not (var > 0) or est == 0 or not np.isfinite(est):
        return np.nan
    se = math.sqrt(var)
    return float(2.0 * tdist.sf(abs(est / se), df=G - 1))


def sum_pairs(d):
    n = len(d)
    if n == 0:
        return None
    y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float)
    both = d['both'].to_numpy(float)
    ap = d['ask_prod'].to_numpy(float); mp = d['mid_prod'].to_numpy(float)
    m1, m2, m11 = y1.mean(), y2.mean(), both.mean()
    delta = m11 - m1 * m2
    psi_d = (both - m11) - m2 * (y1 - m1) - m1 * (y2 - m2)
    gap_a = float(np.mean(both - ap))
    psi_a = (both - ap) - gap_a
    gap_m = float(np.mean(both - mp))
    psi_m = (both - mp) - gap_m
    out = dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()), n_dates=int(d['date'].nunique()),
        hit1=float(m1), hit2=float(m2), joint=float(m11), indep=float(m1 * m2),
        delta=float(delta), phi=phi(y1, y2),
        mid_prod=float(mp.mean()), ask_prod=float(ap.mean()),
        delta_mid=float(gap_m), delta_ask=float(gap_a),
        p_cons_delta=max([p_from(psi_d, d['game_id'].to_numpy(), delta),
                          p_from(psi_d, d['date'].to_numpy(), delta)] or [np.nan]),
        p_cons_mid=max([p_from(psi_m, d['game_id'].to_numpy(), gap_m),
                        p_from(psi_m, d['date'].to_numpy(), gap_m)] or [np.nan]),
        p_cons_ask=max([p_from(psi_a, d['game_id'].to_numpy(), gap_a),
                        p_from(psi_a, d['date'].to_numpy(), gap_a)] or [np.nan]),
    )
    return out


def sum_trips(d):
    n = len(d)
    if n == 0:
        return None
    y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float); y3 = d['y3'].to_numpy(float)
    y123 = d['y123'].to_numpy(float)
    ap = d['ask_prod'].to_numpy(float); mp = d['mid_prod'].to_numpy(float)
    m1, m2, m3 = y1.mean(), y2.mean(), y3.mean()
    m123 = y123.mean()
    indep = m1 * m2 * m3
    delta = m123 - indep
    psi_d = ((y123 - m123) - m2 * m3 * (y1 - m1) - m1 * m3 * (y2 - m2) - m1 * m2 * (y3 - m3))
    gap_a = float(np.mean(y123 - ap)); psi_a = (y123 - ap) - gap_a
    gap_m = float(np.mean(y123 - mp)); psi_m = (y123 - mp) - gap_m
    return dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()), n_dates=int(d['date'].nunique()),
        hit1=float(m1), hit2=float(m2), hit3=float(m3),
        joint=float(m123), indep=float(indep), delta=float(delta), phi=np.nan,
        mid_prod=float(mp.mean()), ask_prod=float(ap.mean()),
        delta_mid=float(gap_m), delta_ask=float(gap_a),
        p_cons_delta=max([p_from(psi_d, d['game_id'].to_numpy(), delta),
                          p_from(psi_d, d['date'].to_numpy(), delta)] or [np.nan]),
        p_cons_mid=max([p_from(psi_m, d['game_id'].to_numpy(), gap_m),
                        p_from(psi_m, d['date'].to_numpy(), gap_m)] or [np.nan]),
        p_cons_ask=max([p_from(psi_a, d['game_id'].to_numpy(), gap_a),
                        p_from(psi_a, d['date'].to_numpy(), gap_a)] or [np.nan]),
    )


def fold_of(s):
    if s <= '2026-10-17':
        return 'F1'
    if s <= '2026-11-07':
        return 'F2'
    return 'F3'


# ------------------------------------------------------------- variants
specs = []


def add(name, family, rule, df, kind='pair'):
    specs.append(dict(name=name, family=family, rule=rule, df=df, kind=kind))


b8095 = lambda d: (d['ask1'] >= 0.80) & (d['ask2'] >= 0.80) & (d['ask1'] <= 0.95) & (d['ask2'] <= 0.95)
b8595 = lambda d: (d['ask1'] >= 0.85) & (d['ask2'] >= 0.85) & (d['ask1'] <= 0.95) & (d['ask2'] <= 0.95)

ss = pairs['key'] == 'Spread+Spread'
ss_st = ss & pairs['same_team']
ss_ct = ss & (~pairs['same_team'])
tt = pairs['key'] == 'Total+Total'
ms = pairs['key'] == 'ML+Spread'
st = pairs['key'] == 'Spread+Total'

# A. triples
add('TRI_SSS_same_team_same_side', '3-leg triples',
    'three Spread legs, same team, same side',
    trips[(trips['key'] == 'SSS') & trips['all_same_team'] & trips['all_same_side']], 'triple')
add('TRI_SSS_same_side_mixedteam', '3-leg triples',
    'three Spread legs, same side, not all same team',
    trips[(trips['key'] == 'SSS') & trips['all_same_side'] & (~trips['all_same_team'])], 'triple')
add('TRI_TTT_same_side', '3-leg triples',
    'three Total legs, same side',
    trips[(trips['key'] == 'TTT') & trips['all_same_side']], 'triple')
add('TRI_TTT_same_no', '3-leg triples',
    'three Total legs, all no',
    trips[(trips['key'] == 'TTT') & trips['all_no']], 'triple')
add('TRI_MST', '3-leg triples',
    'one ML + one Spread + one Total, same game',
    trips[trips['key'] == 'MST'], 'triple')

# B. ladder-band structure: the input extract IS the 85-95c universe, so a
#    [0.80,0.95] gate is a no-op (kept as ONE explicit falsification control,
#    not six duplicates). The informative splits are 85-90 vs 90-95.
lo = lambda d: (d['ask1'] <= 0.90) & (d['ask2'] <= 0.90)
hi = lambda d: (d['ask1'] >= 0.90) & (d['ask2'] >= 0.90)
add('BAND_noop_all_pairs', 'band no-op control',
    'all same-game pairs with both asks in [0.80,0.95]; must equal the full '
    'universe if the extract is truly the 85-95c band (falsification check)',
    pairs[b8095(pairs)])
add('LO8590_SS_same_team_same_side', '85-90c sub-band',
    'Spread+Spread same-team same-side, both asks <= 0.90',
    pairs[ss_st & pairs['same_side'] & lo(pairs)])
add('LO8590_TT_same_side', '85-90c sub-band',
    'Total+Total same-side, both asks <= 0.90',
    pairs[tt & pairs['same_side'] & lo(pairs)])
add('HI9095_SS_same_team_same_side', '90-95c sub-band',
    'Spread+Spread same-team same-side, both asks >= 0.90',
    pairs[ss_st & pairs['same_side'] & hi(pairs)])
add('HI9095_TT_same_side', '90-95c sub-band',
    'Total+Total same-side, both asks >= 0.90',
    pairs[tt & pairs['same_side'] & hi(pairs)])
add('HI9095_TT_same_no', '90-95c sub-band',
    'Total+Total both-no, both asks >= 0.90',
    pairs[tt & (pairs['s1'] == 0) & (pairs['s2'] == 0) & hi(pairs)])

# C. quote-timing gates on SS / TT
add('SS_both60', 'quote timing',
    'Spread+Spread same-team same-side, both quoted 60 min pre-start',
    pairs[ss_st & pairs['same_side'] & (pairs['q1'] == 60) & (pairs['q2'] == 60)])
add('TT_both60', 'quote timing',
    'Total+Total same-side, both quoted 60 min pre-start',
    pairs[tt & pairs['same_side'] & (pairs['q1'] == 60) & (pairs['q2'] == 60)])
add('TT_same_no_both60', 'quote timing',
    'Total+Total both-no, both quoted 60 min pre-start',
    pairs[tt & (pairs['s1'] == 0) & (pairs['s2'] == 0) & (pairs['q1'] == 60) & (pairs['q2'] == 60)])

# D. cross-game controls (one variant; both gates are identical because the
#    whole extract is 85-95c, so only one row is kept)
add('XGAME_control_8595', 'cross-game control',
    'two legs from different games same date, both asks in [0.85,0.95]',
    xg[b8595(xg)])

print('universe: raw=%d dual=%d legs=%d pairs=%d triples=%d xgame=%d'
      % (n_raw, n_dual, n_legs, len(pairs), len(trips), len(xg)), flush=True)

# --------------------------------------------------------- leg-level test
spread_legs = legs[legs['mkt'] == 'Spread'].copy()
partners = spread_legs.groupby(['game_id', 'team_parse', 'syes']).size().rename('cnt').reset_index()
sl = spread_legs.merge(partners, on=['game_id', 'team_parse', 'syes'], how='left')
sl['has_ss_partner'] = (sl['cnt'] > 1) & sl['team_parse'].notna()
legs = legs.merge(sl[['kalshi_ticker', 'has_ss_partner']], on='kalshi_ticker', how='left')
legs['has_ss_partner'] = legs['has_ss_partner'].fillna(False).astype(bool)
band = legs[(legs['ask'] >= 0.80) & (legs['ask'] <= 0.95)].copy()

# ------------------------------------------------------------- holdout audit
hold = {}
hold['kalshi_ncaaf_rows_ge_2026_12_28'] = int((cf['date_s'] >= '2026-12-28').sum())
hold['kalshi_ncaaf_max_date'] = str(cf['date_s'].max())
rd = pd.read_parquet(f'{BASE}/real_distinct_legs.parquet')
rdc = rd[rd['sport'] == 'cfb']
hold['real_distinct_cfb_rows'] = int(len(rdc))
hold['real_distinct_cfb_holdout_rows'] = int(rdc['is_holdout'].sum())
hold['real_distinct_cfb_max_placed_date'] = str(rdc['placed_date'].max())
counts = dict(n_pairs=int(len(pairs)), n_triples=int(len(trips)),
              n_xgame_pairs=int(len(xg)))
del k, cf, xg, trips, pairs, spread_legs, sl, partners, rd, rdc
import gc
gc.collect()


def leg_level_test(d):
    a = d[d['has_ss_partner']]; b = d[~d['has_ss_partner']]
    if len(a) < 30 or len(b) < 30 or a['game_id'].nunique() < 10:
        return None
    mu_a, mu_b = a['y'].mean(), b['y'].mean()
    delta = mu_a - mu_b
    y = d['y'].to_numpy(float)
    ind = d['has_ss_partner'].to_numpy(bool)
    psi = np.where(ind, y - mu_a, -(y - mu_b))
    cl_g = d['game_id'].to_numpy(); cl_d = d['date_s'].to_numpy()
    return dict(
        n_pairs=int(len(d)), n_games=int(d['game_id'].nunique()), n_dates=int(d['date_s'].nunique()),
        hit1=float(mu_a), hit2=float(mu_b), joint=float(mu_a), indep=float(mu_b),
        delta=float(delta), phi=np.nan,
        mid_prod=float(d['mid'].mean()), ask_prod=float(d['ask'].mean()),
        delta_mid=float(mu_a - d[d['has_ss_partner']]['mid'].mean()),
        delta_ask=float(mu_a - d[d['has_ss_partner']]['ask'].mean()),
        p_cons_delta=max([p_from(psi, cl_g, delta), p_from(psi, cl_d, delta)] or [np.nan]),
        p_cons_mid=np.nan, p_cons_ask=np.nan,
        n_a=int(len(a)), n_b=int(len(b)), hit_a=float(mu_a), hit_b=float(mu_b),
    )


add('LEG_band_ladder_partner', 'leg-level 85-95c band',
    'per-leg hit rate in the 85-95c band: legs with >=1 same-team same-side '
    'Spread partner in the same game vs legs without one',
    band, kind='leg')

# ------------------------------------------------------------- evaluation
prior_names = set()
if os.path.exists(LEDGER_PRIOR):
    prior_names = {r['variant'] for r in csv.DictReader(open(LEDGER_PRIOR))}

results = []
for sp in specs:
    d = sp['df']
    rec = dict(variant=sp['name'], family=sp['family'], rule=sp['rule'], kind=sp['kind'])
    rec['duplicate_of_prior_pass'] = sp['name'] in prior_names
    if sp['kind'] == 'leg':
        s = leg_level_test(d)
    else:
        s = sum_trips(d) if sp['kind'] == 'triple' else sum_pairs(d)
    if s is None:
        rec.update(dict(n_pairs=0, n_games=0, n_dates=0, evaluable=False,
                        fold_stability='0/0', fold_ok=False, F1_delta=np.nan,
                        F2_delta=np.nan, F3_delta=np.nan, F1_n=0, F2_n=0, F3_n=0))
        results.append(rec)
        continue
    rec.update(s)
    rec['evaluable'] = bool(rec['n_pairs'] >= 100 and rec['n_games'] >= 30 and rec['n_dates'] >= 5)
    if sp['kind'] == 'leg':
        rec['fold_stability'] = 'n/a'
        rec['fold_ok'] = False
        for f in ['F1', 'F2', 'F3']:
            rec[f'{f}_n'] = 0; rec[f'{f}_delta'] = np.nan
        results.append(rec)
        continue
    d = d.copy()
    d['fold'] = d['date'].map(fold_of)
    sign = np.sign(rec['delta'])
    same = 0; ev = 0
    for f in ['F1', 'F2', 'F3']:
        df = d[d['fold'] == f]
        fs = sum_trips(df) if sp['kind'] == 'triple' else sum_pairs(df)
        if fs is None:
            rec[f'{f}_n'] = 0; rec[f'{f}_delta'] = np.nan; rec[f'{f}_joint'] = np.nan
            continue
        rec[f'{f}_n'] = fs['n_pairs']; rec[f'{f}_delta'] = fs['delta']; rec[f'{f}_joint'] = fs['joint']
        if fs['n_pairs'] >= 30:
            ev += 1
            if np.sign(fs['delta']) == sign and sign != 0:
                same += 1
    rec['folds_eval'] = ev; rec['folds_same'] = same
    rec['fold_stability'] = f'{same}/{ev}'
    rec['fold_ok'] = bool(ev > 0 and same == ev)
    results.append(rec)

res = pd.DataFrame(results)

# BH + Bonferroni over evaluable new variants (two families of p: delta, ask)
ev_mask = res['evaluable'].astype(bool) & (res['kind'] != 'leg')
m = int(ev_mask.sum())


def bh(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    v = p[ok]
    order = np.argsort(v)
    ranked = v[order]
    q = ranked * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    tmp = np.empty(n); tmp[order] = q
    out[ok] = tmp[ok]
    return out


for src, dst in [('p_cons_delta', 'q_bh_delta'), ('p_cons_ask', 'q_bh_ask'),
                 ('p_cons_mid', 'q_bh_mid')]:
    q = np.full(len(res), np.nan)
    q[ev_mask.to_numpy()] = bh(res.loc[ev_mask, src].to_numpy())
    res[dst] = q
res['p_bonf_delta'] = res['p_cons_delta'] * m
res['bh_pass_delta'] = (res['q_bh_delta'] <= 0.10) & res['fold_ok']
res['bh_pass_ask'] = (res['q_bh_ask'] <= 0.10) & res['fold_ok']
res['bonf_pass_delta'] = (res['p_bonf_delta'] <= 0.05) & res['fold_ok']
res['discovery_pass_delta'] = res['bh_pass_delta'] & res['bonf_pass_delta']
res['discovery_pass_ask'] = res['bh_pass_ask']


def verdict(r):
    if not r.get('evaluable', False):
        return 'NOT CONFIRMED (n too small or leg-level)'
    if r['kind'] == 'leg':
        p = r.get('p_cons_delta', np.nan)
        if np.isfinite(p) and p <= 0.05 and abs(r['delta']) >= 0.02:
            return 'INCONCLUSIVE (leg-level band split; no NCAAF holdout)'
        return 'NOT CONFIRMED (leg-level band split null)'
    if r.get('duplicate_of_prior_pass'):
        return 'NOT CONFIRMED (duplicate of prior pass)'
    if r['family'] == 'cross-game control':
        return ('CONTROL OK (null as expected)' if (abs(r['delta']) < 0.02 and not r['discovery_pass_delta'])
                else 'CONTROL DEVIATES (inspect)')
    if r['discovery_pass_delta'] and r['discovery_pass_ask']:
        return 'INCONCLUSIVE (discovery-supported on delta and ask gap; no NCAAF holdout)'
    if r['discovery_pass_delta']:
        return 'NOT CONFIRMED (correlation only; ask-gap pricing test fails)'
    if r['bh_pass_delta']:
        return 'NOT CONFIRMED (BH-only delta pass; Bonferroni/fold criteria fail)'
    if abs(r['delta']) >= 0.02 and r['fold_ok']:
        return 'NOT CONFIRMED (effect size present but multiplicity criteria fail)'
    return 'NOT CONFIRMED (discovery null)'


res['verdict'] = res.apply(verdict, axis=1)

# ------------------------------------------------------------- holdout audit (export)
exp_path = '/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv'
exp_ncaaf_hold_groups = None
try:
    ex = pd.read_csv(exp_path, low_memory=False)
    exn = ex[ex['sport'].astype(str).str.upper().isin(['NCAAF', 'CFB', 'NCAAF-FB'])].copy()
    ts = pd.to_datetime(exn['time_placed_utc'], errors='coerce', utc=True)
    et = ts.dt.tz_convert('America/New_York').dt.date.astype(str)
    exn['slate_date'] = et
    ho = exn[exn['slate_date'] >= '2026-12-28']
    hold['export_ncaaf_holdout_legs'] = int(len(ho))
    if len(ho):
        g = ho.groupby(['ticket_id', 'game_or_event']).size()
        hold['export_ncaaf_holdout_groups_2plus'] = int((g >= 2).sum())
        settled = ho[ho['leg_result'].isin(['hit', 'miss'])].copy()
        gg = settled.groupby(['ticket_id', 'game_or_event']).size()
        hold['export_ncaaf_holdout_settled_groups_2plus'] = int((gg >= 2).sum())
        # frozen-rule score: joint hit vs product of per-leg fills, settled
        # same-game 2-leg holdout groups (independent re-derivation of the
        # prior pass's frozen rule; also tags same-team same-side spreads).
        scores, ss_scores = [], []
        for (t, gm), sub in settled.groupby(['ticket_id', 'game_or_event']):
            if len(sub) < 2 or sub['fill_price'].isna().any():
                continue
            ys = (sub['leg_result'] == 'hit').astype(float).to_numpy()
            ps = sub['fill_price'].astype(float).to_numpy()
            scores.append((float(np.prod(ys)), float(np.prod(ps)), len(sub)))
            tk = sub['market_or_ticker'].astype(str).tolist()
            sides = sub['side'].astype(str).str.lower().tolist()
            if (len(sub) == 2 and all(x.startswith('KXNCAAFSPREAD') for x in tk)
                    and sides[0] == sides[1]):
                t0 = tk[0].split('-')[-1]
                t1 = tk[1].split('-')[-1]
                r0 = re.match(r'^([A-Z]+)\d+$', t0)
                r1 = re.match(r'^([A-Z]+)\d+$', t1)
                if r0 and r1 and r0.group(1) == r1.group(1):
                    ss_scores.append((float(np.prod(ys)), float(np.prod(ps))))
        if scores:
            hold['export_holdout_frozen_rule_n'] = len(scores)
            hold['export_holdout_frozen_rule_joint'] = float(np.mean([s[0] for s in scores]))
            hold['export_holdout_frozen_rule_fillprod'] = float(np.mean([s[1] for s in scores]))
            hold['export_holdout_frozen_rule_gap_pp'] = (
                hold['export_holdout_frozen_rule_joint'] -
                hold['export_holdout_frozen_rule_fillprod']) * 100.0
        if ss_scores:
            hold['export_holdout_SS_rule_n'] = len(ss_scores)
            hold['export_holdout_SS_rule_joint'] = float(np.mean([s[0] for s in ss_scores]))
            hold['export_holdout_SS_rule_fillprod'] = float(np.mean([s[1] for s in ss_scores]))
            hold['export_holdout_SS_rule_gap_pp'] = (
                hold['export_holdout_SS_rule_joint'] -
                hold['export_holdout_SS_rule_fillprod']) * 100.0
        hold['export_holdout_n_games'] = int(ho['game_or_event'].nunique())
except Exception as e:
    hold['export_error'] = str(e)[:200]

# ------------------------------------------------------------- outputs
res.to_csv(f'{OUT}/ledger_new_NCAAF_036R1b.csv', index=False)

summ = dict(
    universe=dict(raw_ncaaf_rows=n_raw, dual_side_tickers=n_dual, primary_legs=n_legs,
                  n_pairs=counts['n_pairs'], n_triples=counts['n_triples'],
                  n_xgame_pairs=counts['n_xgame_pairs'], n_band_legs_80_95=int(len(band)),
                  base_leg_hit=float(legs['y'].mean()),
                  date_min=str(legs['date_s'].min()), date_max=str(legs['date_s'].max())),
    variants=dict(total_rows=int(len(res)), new_tested=int(len(res)),
                  new_evaluable=int(ev_mask.sum()), m_bh=m,
                  prior_pass_variant_names_overlapped=int(res['duplicate_of_prior_pass'].sum()),
                  bh_pass_delta=int(res['bh_pass_delta'].sum()),
                  discovery_pass_delta=int(res['discovery_pass_delta'].sum()),
                  discovery_pass_ask=int(res['discovery_pass_ask'].sum())),
    holdout=hold,
    leg_level_band=dict(
        n=int(len(band)),
        with_partner=int(band['has_ss_partner'].sum()),
        without_partner=int((~band['has_ss_partner']).sum()),
        hit_with=float(band[band['has_ss_partner']]['y'].mean()) if band['has_ss_partner'].any() else None,
        hit_without=float(band[~band['has_ss_partner']]['y'].mean()) if (~band['has_ss_partner']).any() else None,
    ),
)
with open(f'{OUT}/summary_036R1b.json', 'w') as f:
    json.dump(summ, f, indent=1, default=str)

# compact stdout summary
cols = ['variant', 'family', 'n_pairs', 'n_games', 'joint', 'indep', 'delta',
        'ask_prod', 'delta_ask', 'fold_stability', 'q_bh_delta', 'q_bh_ask',
        'discovery_pass_delta', 'verdict']
print(res[cols].to_string(index=False, max_colwidth=44))
print('\nSUMMARY', json.dumps(summ, default=str))
import resource
print('peak_rss_mb', int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))
