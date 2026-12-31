#!/usr/bin/env python3
"""GB200-002 R2 — single frozen holdout scoring + per-slate counts."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill2'

d = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = d[d['sport'] == 'nba'].copy()
for c in ['price', 'model_p', 'cal_p', 'lead_h', 'rest_days', 'abs_spread',
          'base_l5_min', 'base_start_rate_l10', 'base_n', 'base_dnp_l5',
          'n_tickets', 'hit', 'is_holdout']:
    nba[c] = pd.to_numeric(nba[c], errors='coerce')
disc = nba[nba['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nba[nba['is_holdout'] == 1].copy().reset_index(drop=True)


def eq(a, b, tol=1e-6):
    return (a - b).abs() <= tol


def atoms(df):
    p = df['price']
    a = {}
    a['price>=0.90'] = p >= 0.90
    a['price>=0.95'] = p >= 0.95
    a['price>=0.96'] = p >= 0.96
    a['price>=0.97'] = p >= 0.97
    a['price>=0.98'] = p >= 0.98
    a['price>=0.99'] = p >= 0.99
    a['price>=0.975'] = p >= 0.975
    a['price>=0.985'] = p >= 0.985
    a['price==0.97'] = eq(p, 0.97)
    a['price==0.98'] = eq(p, 0.98)
    a['price==0.99'] = eq(p, 0.99)
    a['price==1.0'] = p >= 0.999
    a['price_band[0.95,0.97)'] = (p >= 0.95) & (p < 0.97)
    a['price_band[0.97,0.98)'] = (p >= 0.97) & (p < 0.98)
    a['price_band[0.98,0.99)'] = (p >= 0.98) & (p < 0.99)
    a['price_band[0.99,1.0]'] = p >= 0.99
    a['price_band[0.95,0.96)'] = (p >= 0.95) & (p < 0.96)
    a['price_band[0.96,0.97)'] = (p >= 0.96) & (p < 0.97)
    a['price_band[0.96,0.98)'] = (p >= 0.96) & (p < 0.98)
    a['price_band[0.96,0.99)'] = (p >= 0.96) & (p < 0.99)
    a['price_band[0.97,0.99)'] = (p >= 0.97) & (p < 0.99)
    a['price_band[0.975,0.985)'] = (p >= 0.975) & (p < 0.985)
    a['price_band[0.98,1.0]'] = p >= 0.98
    for t in ['prop_reb', 'prop_ast', 'prop_3pt', 'prop_pts', 'spread', 'team_total',
              'total', 'prop_pra', 'prop_stl', 'prop_blk', 'prop_2d', 'alt_spread', 'moneyline']:
        a[f'mtype={t}'] = df['mtype'] == t
    a['mtype=props'] = df['mtype'].astype(str).str.startswith('prop_')
    a['mtype=game_lines'] = df['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
    for t in ['alt_spread', 'moneyline', 'prop_pra', 'prop_stl', 'prop_blk',
              'prop_2d', 'prop_reb', 'prop_ast', 'prop_3pt', 'prop_pts']:
        a[f'mtype2={t}'] = df['mtype2'] == t
    a['mtype2=prop_other'] = df['mtype2'].isin(['prop_pra', 'prop_stl', 'prop_blk', 'prop_2d'])
    a['mtype2=game_lines'] = df['mtype2'].isin(['spread', 'alt_spread', 'total', 'team_total', 'moneyline'])
    a['side=yes'] = df['side'] == 'yes'
    a['side=no'] = df['side'] == 'no'
    a['prot=True'] = df['prot'].astype(bool)
    a['prot=False'] = ~df['prot'].astype(bool)
    a['live=False'] = ~df['live'].astype(bool)
    a['live=True'] = df['live'].astype(bool)
    a['b2b=False'] = df['b2b'] == False  # noqa: E712
    a['b2b=True'] = df['b2b'] == True  # noqa: E712
    a['opp_b2b=True'] = df['opp_b2b'] == True  # noqa: E712
    a['rest_days>=2'] = df['rest_days'] >= 2
    a['rest_days==1'] = df['rest_days'] == 1
    a['rest_days>=3'] = df['rest_days'] >= 3
    a['rest_days<=1'] = df['rest_days'] <= 1
    a['rest_days==2'] = df['rest_days'] == 2
    a['home_away=home'] = df['home_away'] == 'home'
    a['home_away=away'] = df['home_away'] == 'away'
    a['abs_spread>=3'] = df['abs_spread'] >= 3
    a['abs_spread>=5'] = df['abs_spread'] >= 5
    a['abs_spread>=7'] = df['abs_spread'] >= 7
    a['abs_spread>=10'] = df['abs_spread'] >= 10
    a['abs_spread<5'] = df['abs_spread'] < 5
    a['abs_spread<3'] = df['abs_spread'] < 3
    a['base_start_rate_l10>=0.8'] = df['base_start_rate_l10'] >= 0.8
    a['base_start_rate_l10>=0.9'] = df['base_start_rate_l10'] >= 0.9
    a['base_start_rate_l10>=0.99'] = df['base_start_rate_l10'] >= 0.99
    a['base_start_rate_l10==1'] = df['base_start_rate_l10'] == 1
    a['base_start_rate_l10<0.8'] = df['base_start_rate_l10'] < 0.8
    a['base_start_rate_l10==0'] = df['base_start_rate_l10'] == 0
    a['base_l5_min>=28'] = df['base_l5_min'] >= 28
    a['base_l5_min>=30'] = df['base_l5_min'] >= 30
    a['base_l5_min>=32'] = df['base_l5_min'] >= 32
    a['base_l5_min<25'] = df['base_l5_min'] < 25
    a['base_l5_min<=24'] = df['base_l5_min'] <= 24
    a['base_l5_min<=22'] = df['base_l5_min'] <= 22
    a['base_dnp_l5==0'] = df['base_dnp_l5'] == 0
    a['base_dnp_l5>=1'] = df['base_dnp_l5'] >= 1
    a['base_n>=15'] = df['base_n'] >= 15
    a['base_n>=25'] = df['base_n'] >= 25
    a['lead_h>=1'] = df['lead_h'] >= 1
    a['lead_h>=2'] = df['lead_h'] >= 2
    a['lead_h>=6'] = df['lead_h'] >= 6
    a['lead_h<0'] = df['lead_h'] < 0
    a['lead_h_band[0,1)'] = (df['lead_h'] >= 0) & (df['lead_h'] < 1)
    a['lead_h[0,2]'] = (df['lead_h'] >= 0) & (df['lead_h'] <= 2)
    a['lead_h>4'] = df['lead_h'] > 4
    a['period=full'] = df['period'] == 'full'
    a['period=period'] = df['period'] == 'period'
    a['n_tickets>=2'] = df['n_tickets'] >= 2
    a['n_tickets>=3'] = df['n_tickets'] >= 3
    a['n_tickets>=5'] = df['n_tickets'] >= 5
    a['n_tickets==1'] = df['n_tickets'] == 1
    a['model_p>=0.90'] = df['model_p'] >= 0.90
    a['model_p>=0.95'] = df['model_p'] >= 0.95
    a['model_p>=0.96'] = df['model_p'] >= 0.96
    a['model_p>=0.97'] = df['model_p'] >= 0.97
    a['model_p>=0.98'] = df['model_p'] >= 0.98
    a['model_p>=0.99'] = df['model_p'] >= 0.99
    a['model_p>=price'] = df['model_p'] >= df['price']
    a['model_p_notna'] = df['model_p'].notna()
    a['model_p-price>=0.03'] = (df['model_p'] - df['price']) >= 0.03
    a['model_p-price>=0.05'] = (df['model_p'] - df['price']) >= 0.05
    a['model_p-price>=0.10'] = (df['model_p'] - df['price']) >= 0.10
    a['model_p-price<0'] = (df['model_p'] - df['price']) < 0
    a['cal_p>=0.90'] = df['cal_p'] >= 0.90
    a['cal_p>=0.95'] = df['cal_p'] >= 0.95
    a['cal_p>=0.96'] = df['cal_p'] >= 0.96
    a['cal_p>=0.97'] = df['cal_p'] >= 0.97
    a['cal_p>=0.98'] = df['cal_p'] >= 0.98
    a['cal_p>=0.99'] = df['cal_p'] >= 0.99
    a['cal_p>=price'] = df['cal_p'] >= df['price']
    a['cal_p_notna'] = df['cal_p'].notna()
    a['cal_p-model_p>=0.03'] = (df['cal_p'] - df['model_p']) >= 0.03
    return {k: v.fillna(False).to_numpy(bool) for k, v in a.items()}


AH = atoms(hold)
AD = atoms(disc)


def eval_rule(df, atoms_dict, rule):
    if '(' in rule:
        m = re.match(r'^(.+?)\s*&\s*\((.+)\)$', rule)
        assert m, rule
        base = np.ones(len(df), bool)
        for part in m.group(1).split(' & '):
            base &= atoms_dict[part.strip()]
        inner = m.group(2).split(' | ')
        orm = np.zeros(len(df), bool)
        for part in inner:
            orm |= atoms_dict[part.strip()]
        mask = base & orm
    else:
        mask = np.ones(len(df), bool)
        for part in rule.split(' & '):
            mask &= atoms_dict[part.strip()]
    return mask


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p(sub, key):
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
    return float(stats.t.sf(t, df=G - 1)), G


def stats_for(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, wilson_lo=None,
                    wilson_hi=None, p_edge_game=None, p_edge_date=None,
                    p_edge_binom=None, p_edge_cons=None, n_games=0, n_dates=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p(sub, 'game_key')
    pd_, nd = cluster_p(sub, 'placed_date')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(max(pg, pd_, pb), 6),
                n_games=int(sub['game_key'].nunique()),
                n_dates=int(sub['placed_date'].nunique()))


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


def verdict(h):
    n = h['n']
    if n == 0:
        return 'INCONCLUSIVE', 'no holdout rows'
    if n >= 10:
        if h['hit'] >= 0.97 and h['edge'] >= -0.01:
            return 'CONFIRMED', f"holdout n={n} hit={h['hit']:.3f} edge={h['edge']:+.3f}"
        return 'NOT CONFIRMED', f"holdout n={n} hit={h['hit']:.3f} edge={h['edge']:+.3f}"
    if n >= 5:
        if h['hit'] < 0.90 or h['edge'] < -0.02:
            return 'NOT CONFIRMED', f"holdout n={n} hit={h['hit']:.3f} edge={h['edge']:+.3f}"
        return 'INCONCLUSIVE', f"holdout n={n} < 10 threshold; hit={h['hit']:.3f}"
    return 'INCONCLUSIVE', f"holdout n={n} < 5; hit={h['hit']:.3f}"


manifest = json.load(open(OUT / 'refill2_frozen_manifest.json'))
cands = manifest['candidate_rules']
refs = manifest['new_reference_rules'] + manifest['or_reference_rules']
all_rules = cands + refs

results = []
for i, rule in enumerate(all_rules):
    is_cand = i < len(cands)
    dm = eval_rule(disc, AD, rule)
    hm = eval_rule(hold, AH, rule)
    ds = stats_for(disc[dm].reset_index(drop=True))
    hs = stats_for(hold[hm].reset_index(drop=True))
    v, why = verdict(hs)
    results.append(dict(rule=rule, is_candidate=is_cand, disc=ds, hold=hs, verdict=v, verdict_reason=why))

# BH q=0.10 on holdout edge p across frozen rules
hp = np.array([r['hold']['p_edge_cons'] if r['hold']['n'] > 0 else 1.0 for r in results], float)
hq = bh_q(hp)
for r, q in zip(results, hq):
    r['hold']['q_bh_edge_holdout'] = round(float(q), 6)
    r['hold']['bonf_sig_edge_holdout'] = bool(q <= 0.10 / len(results) or hp[results.index(r)] <= 0.10 / len(results))

# BH on discovery for candidates/refs (sensitivity, not selection)
dp = np.array([r['disc']['p_edge_cons'] for r in results], float)
dq = bh_q(dp)
for r, q in zip(results, dq):
    r['disc']['q_bh_edge_frozen_set'] = round(float(q), 6)

out = dict(
    frozen_rule_count=len(all_rules),
    candidate_count=len(cands),
    holdout_n=int(len(hold)),
    holdout_dates=sorted(hold['placed_date'].unique().tolist()),
    results=results,
)
with open(OUT / 'refill2_eval_holdout.json', 'w') as f:
    json.dump(out, f, indent=1)

# ---------------- per-slate counts ----------------
rows = []
for date, sub in nba.sort_values('placed_date').groupby('placed_date'):
    s = sub
    price = pd.to_numeric(s['price'])
    model_p = pd.to_numeric(s['model_p'], errors='coerce')
    cal_p = pd.to_numeric(s['cal_p'], errors='coerce')
    rows.append(dict(
        slate_date=date,
        split='holdout' if int(s['is_holdout'].iloc[0]) == 1 else 'discovery',
        n_legs=int(len(s)),
        n_games=int(s['game_key'].nunique()),
        n_tickets=int(s['ticket'].nunique()),
        price_ge_95=int((price >= 0.95).sum()),
        price_ge_97=int((price >= 0.97).sum()),
        band_98_99=int(((price >= 0.98) & (price < 0.99)).sum()),
        price_eq_98=int((eq(price, 0.98)).sum()),
        price_ge_99=int((price >= 0.99).sum()),
        model_p_ge_98=int((model_p >= 0.98).sum()),
        cal_p_ge_97=int((cal_p >= 0.97).sum()),
        model_confirmed=int(((price >= 0.97) & ((model_p >= 0.98) | (cal_p >= 0.97))).sum()),
        model_confirmed_props=int((((price >= 0.97) & ((model_p >= 0.98) | (cal_p >= 0.97))) & s['mtype'].astype(str).str.startswith('prop_')).sum()),
        price_ge_97_props=int(((price >= 0.97) & s['mtype'].astype(str).str.startswith('prop_')).sum()),
        price_ge_97_game_lines=int(((price >= 0.97) & ~s['mtype'].astype(str).str.startswith('prop_')).sum()),
    ))
per_slate = pd.DataFrame(rows)
per_slate.to_csv(OUT / 'refill2_per_slate_nearlocks.csv', index=False)
with open(OUT / 'refill2_per_slate_nearlocks.json', 'w') as f:
    json.dump(rows, f, indent=1)

print('frozen rules scored:', len(all_rules), 'candidates:', len(cands))
print('holdout verdicts:', pd.Series([r['verdict'] for r in results]).value_counts().to_dict())
print('holdout BH q<=0.10:', int((hq <= 0.10).sum()), 'bonf:', int(sum(r['hold']['bonf_sig_edge_holdout'] for r in results)))
print('\nCandidates with holdout n>0:')
for r in results:
    if r['is_candidate'] and r['hold']['n'] > 0:
        h = r['hold']
        print(f"{r['verdict']:14s} n={h['n']:3d} hit={h['hit']:.3f} price={h['price']:.3f} disc_n={r['disc']['n']:4d} {r['rule']}")
print('\nReference rules:')
for r in results:
    if not r['is_candidate']:
        h = r['hold']; d_ = r['disc']
        print(f"{r['verdict']:14s} disc n={d_['n']:4d} hit={d_['hit'] if d_['n'] else float('nan'):.3f} price={d_['price'] if d_['n'] else float('nan'):.3f} | hold n={h['n']:3d} hit={h['hit'] if h['n'] else float('nan'):.3f} price={h['price'] if h['n'] else float('nan'):.3f} | {r['rule']}")
print('\nPer-slate holdout near-lock counts:')
print(per_slate[per_slate['split'] == 'holdout'].to_string(index=False))
