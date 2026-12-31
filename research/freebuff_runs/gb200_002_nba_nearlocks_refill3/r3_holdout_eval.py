#!/usr/bin/env python3
"""GB200-002 R3 — single frozen holdout scoring + per-slate counts + tick table."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import r3_defs as D

ROOT = D.ROOT
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill3'

nba = D.load_nba()
disc, hold = D.split_disc_hold(nba)
AD = dict(D.base_atoms(disc))
AD.update(D.r3_atoms(disc))
AH = dict(D.base_atoms(hold))
AH.update(D.r3_atoms(hold))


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
                    p_edge_ticket=None, p_edge_binom=None, p_edge_cons=None,
                    n_games=0, n_dates=0, n_tickets=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    edge = hit - price
    wlo, whi = D.wilson(k, n)
    pg, ng = cluster_p(sub, 'game_key')
    pd_, nd = cluster_p(sub, 'placed_date')
    pt, nt = cluster_p(sub, 'ticket')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_ticket=round(pt, 6), p_edge_binom=round(pb, 6),
                p_edge_cons=round(max(pg, pd_, pb), 6),
                n_games=int(sub['game_key'].nunique()),
                n_dates=int(sub['placed_date'].nunique()),
                n_tickets=int(sub['ticket'].nunique()))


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


manifest = json.load(open(OUT / 'r3_frozen_manifest.json'))
cands = manifest['candidate_rules']
new_refs = manifest['new_reference_rules']
prior_refs = manifest['prior_reference_rules']
all_rules = cands + new_refs + prior_refs
seen = set()
dedup_rules = []
for r in all_rules:
    if r not in seen:
        seen.add(r)
        dedup_rules.append(r)
all_rules = dedup_rules

results = []
for i, rule in enumerate(all_rules):
    group = ('candidate' if rule in cands else
             ('new_ref' if rule in new_refs else 'prior_ref'))
    dm = D.eval_rule(AD, rule)
    hm = D.eval_rule(AH, rule)
    ds = stats_for(disc[dm].reset_index(drop=True))
    hs = stats_for(hold[hm].reset_index(drop=True))
    v, why = verdict(hs)
    results.append(dict(rule=rule, group=group, is_candidate=(group == 'candidate'),
                        disc=ds, hold=hs, verdict=v, verdict_reason=why))

hp = np.array([r['hold']['p_edge_cons'] if r['hold']['n'] > 0 else 1.0 for r in results], float)
hq = D.bh_q(hp)
for r, p_, q_ in zip(results, hp, hq):
    r['hold']['q_bh_edge_holdout'] = round(float(q_), 6)
    r['hold']['bonf_sig_edge_holdout'] = bool(p_ <= 0.10 / len(results))
dp = np.array([r['disc']['p_edge_cons'] for r in results], float)
dq = D.bh_q(dp)
for r, q_ in zip(results, dq):
    r['disc']['q_bh_edge_frozen_set'] = round(float(q_), 6)

out = dict(
    frozen_rule_count=len(all_rules),
    candidate_count=sum(1 for r in results if r['is_candidate']),
    holdout_n=int(len(hold)),
    holdout_dates=sorted(hold['placed_date'].unique().tolist()),
    holdout_bh_q10_passes=int((hq <= 0.10).sum()),
    holdout_bonf_passes=int(sum(r['hold']['bonf_sig_edge_holdout'] for r in results)),
    results=results,
)
with open(OUT / 'r3_eval_holdout.json', 'w') as f:
    json.dump(out, f, indent=1)

# ---------------- per-slate counts ----------------
props = nba['mtype'].astype(str).str.startswith('prop_')
price = nba['price']
model_p = nba['model_p']
cal_p = nba['cal_p']
model_conf = (price >= 0.97) & ((model_p >= 0.98) | (cal_p >= 0.97))
cand_confirm = ((price >= 0.95).astype(int) + (model_p >= 0.95).astype(int)
                + (cal_p >= 0.95).astype(int)
                + ((nba['base_dnp_l5'] == 0) & (nba['base_l5_min'] >= 25)
                   & (nba['base_start_rate_l10'] >= 0.8)).astype(int)) >= 3
cand_tmax = nba['ticket_is_max_price'] & (price >= 0.95) & (price < 0.97)
cand_ntix = (nba['n_tickets'] >= 3) & (model_p >= 0.95)
rows = []
for date, sub in nba.sort_values('placed_date').groupby('placed_date'):
    idx = sub.index
    p_ = price[idx]
    mp_ = model_p[idx]
    cp_ = cal_p[idx]
    is_h = int(sub['is_holdout'].iloc[0]) == 1
    pr = props[idx]
    rows.append(dict(
        slate_date=date,
        split='holdout' if is_h else 'discovery',
        n_legs=int(len(sub)),
        n_games=int(sub['game_key'].nunique()),
        n_tickets=int(sub['ticket'].nunique()),
        price_ge_95=int((p_ >= 0.95).sum()),
        price_ge_97=int((p_ >= 0.97).sum()),
        band_98_99=int(((p_ >= 0.98) & (p_ < 0.99)).sum()),
        price_eq_98=int((D.eq(p_, 0.98)).sum()),
        price_ge_99=int((p_ >= 0.99).sum()),
        model_p_ge_98=int((mp_ >= 0.98).sum()),
        cal_p_ge_97=int((cp_ >= 0.97).sum()),
        model_confirmed=int(model_conf[idx].sum()),
        confirm_score_ge3=int(cand_confirm[idx].sum()),
        confirm_score_ge3_hits=int((cand_confirm[idx] & (sub['hit'] == 1)).sum()),
        ticket_max_95_97=int(cand_tmax[idx].sum()),
        ticket_max_95_97_hits=int((cand_tmax[idx] & (sub['hit'] == 1)).sum()),
        ntix3_model95=int(cand_ntix[idx].sum()),
        ntix3_model95_hits=int((cand_ntix[idx] & (sub['hit'] == 1)).sum()),
        price_ge_97_props=int(((p_ >= 0.97) & pr).sum()),
        price_ge_97_game_lines=int(((p_ >= 0.97) & ~pr).sum()),
    ))
per_slate = pd.DataFrame(rows)
per_slate.to_csv(OUT / 'r3_per_slate_nearlocks.csv', index=False)
with open(OUT / 'r3_per_slate_nearlocks.json', 'w') as f:
    json.dump(rows, f, indent=1)

# ---------------- tick calibration (descriptive) ----------------
tick_rows = []
for split_name, df in (('discovery', disc), ('holdout', hold)):
    pp = df['price']
    for lo, hi, label in [(0.80, 0.81, '0.80'), (0.85, 0.86, '0.85'), (0.88, 0.89, '0.88'),
                          (0.90, 0.91, '0.90'), (0.93, 0.94, '0.93'), (0.94, 0.95, '0.94'),
                          (0.95, 0.96, '0.95'), (0.96, 0.97, '0.96'), (0.97, 0.98, '0.97'),
                          (0.98, 0.99, '0.98'), (0.99, 1.01, '0.99')]:
        m = (pp >= lo - 1e-9) & (pp < hi - 1e-9) if label != '0.99' else pp >= 0.99
        sub = df[m]
        n = len(sub)
        if n == 0:
            continue
        k = int(sub['hit'].sum())
        tick_rows.append(dict(split=split_name, tick=label, n=n, hits=k,
                              hit=round(k / n, 6), price=round(float(sub['price'].mean()), 6),
                              edge=round(k / n - float(sub['price'].mean()), 6)))
for label, m in [('>=0.95', disc['price'] >= 0.95), ('>=0.97', disc['price'] >= 0.97),
                 ('>=0.98', disc['price'] >= 0.98)]:
    pass
for split_name, df in (('discovery', disc), ('holdout', hold)):
    for label, m in [('>=0.95', df['price'] >= 0.95), ('>=0.97', df['price'] >= 0.97),
                     ('>=0.98', df['price'] >= 0.98), ('>=0.99', df['price'] >= 0.99)]:
        sub = df[m]
        if len(sub) == 0:
            continue
        k = int(sub['hit'].sum())
        tick_rows.append(dict(split=split_name, tick=label, n=len(sub), hits=k,
                              hit=round(k / len(sub), 6),
                              price=round(float(sub['price'].mean()), 6),
                              edge=round(k / len(sub) - float(sub['price'].mean()), 6)))
with open(OUT / 'r3_tick_calibration.json', 'w') as f:
    json.dump(tick_rows, f, indent=1)

print('frozen rules scored:', len(all_rules), 'candidates:', out['candidate_count'])
print('holdout verdicts:', pd.Series([r['verdict'] for r in results]).value_counts().to_dict())
print('holdout BH q<=0.10:', int((hq <= 0.10).sum()),
      'bonf:', out['holdout_bonf_passes'])
print('\nCandidates with holdout n>0:')
for r in results:
    if r['is_candidate'] and r['hold']['n'] > 0:
        h = r['hold']
        d_ = r['disc']
        print(f"{r['verdict']:14s} hold n={h['n']:3d} hit={h['hit']:.3f} price={h['price']:.3f} "
              f"disc n={d_['n']:4d} hit={d_['hit']:.3f} | {r['rule']}")
print('\nNew refs:')
for r in results:
    if r['group'] == 'new_ref':
        h = r['hold']; d_ = r['disc']
        print(f"{r['verdict']:14s} disc n={d_['n']:4d} hit={d_['hit'] if d_['n'] else float('nan'):.3f} | "
              f"hold n={h['n']:3d} hit={h['hit'] if h['n'] else float('nan'):.3f} | {r['rule']}")
print('\nHoldout per-slate:')
print(per_slate[per_slate['split'] == 'holdout'].to_string(index=False))
