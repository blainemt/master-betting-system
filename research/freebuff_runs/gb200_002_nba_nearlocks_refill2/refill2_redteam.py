#!/usr/bin/env python3
"""GB200-002 R2 — red-team diagnostics for prior and new frozen candidates."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill2'
PRIOR = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'

d = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = d[d['sport'] == 'nba'].copy()
for c in ['price', 'model_p', 'cal_p', 'lead_h', 'rest_days', 'abs_spread',
          'base_l5_min', 'base_start_rate_l10', 'base_n', 'base_dnp_l5',
          'n_tickets', 'hit', 'is_holdout']:
    nba[c] = pd.to_numeric(nba[c], errors='coerce')
disc = nba[nba['is_holdout'] == 0].copy().reset_index(drop=True)
hold = nba[nba['is_holdout'] == 1].copy().reset_index(drop=True)
prior_summary = json.load(open(PRIOR / 'discovery_summary.json'))
fmap = {}
for f, ds in prior_summary['fold_dates'].items():
    for x in ds:
        fmap[x] = int(f)
disc['fold'] = disc['placed_date'].map(fmap)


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


AD = atoms(disc)
AH = atoms(hold)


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
        return base & orm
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
                    p_edge_binom=None, p_edge_cons=None, n_games=0, n_dates=0,
                    n_tickets=0, n_tickers=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p(sub, 'game_key')
    pd_, nd = cluster_p(sub, 'placed_date')
    pt, nt = cluster_p(sub, 'ticket')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_ticket=round(pt, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(max(pg, pd_, pb), 6),
                n_games=int(sub['game_key'].nunique()),
                n_dates=int(sub['placed_date'].nunique()),
                n_tickets=int(sub['ticket'].nunique()),
                n_tickers=int(sub['market_ticker'].nunique()))


def concentration(sub):
    if len(sub) == 0:
        return {}
    dc = sub['placed_date'].value_counts()
    gc = sub['game_key'].value_counts()
    tc = sub['ticket'].value_counts()
    top_date = dc.index[0]
    top_game = gc.index[0]
    top_ticket = tc.index[0]
    nod = sub[sub['placed_date'] != top_date]
    nog = sub[sub['game_key'] != top_game]
    f = {}
    for fold in (1, 2, 3):
        if 'fold' not in sub.columns:
            f[fold] = (0, None, None, None)
            continue
        fs = sub[sub['fold'] == fold]
        f[fold] = (len(fs), round(float(fs['hit'].mean()), 6) if len(fs) else None,
                   round(float(fs['price'].mean()), 6) if len(fs) else None,
                   round(float(fs['hit'].mean() - fs['price'].mean()), 6) if len(fs) else None)
    return dict(
        top_date=str(top_date), top_date_share=round(float(dc.iloc[0] / len(sub)), 4),
        top_game=str(top_game), top_game_share=round(float(gc.iloc[0] / len(sub)), 4),
        top_ticket=str(top_ticket), top_ticket_share=round(float(tc.iloc[0] / len(sub)), 4),
        drop_top_date_n=int(len(nod)),
        drop_top_date_hit=round(float(nod['hit'].mean()), 6) if len(nod) else None,
        drop_top_date_price=round(float(nod['price'].mean()), 6) if len(nod) else None,
        drop_top_date_edge=round(float(nod['hit'].mean() - nod['price'].mean()), 6) if len(nod) else None,
        drop_top_game_n=int(len(nog)),
        drop_top_game_hit=round(float(nog['hit'].mean()), 6) if len(nog) else None,
        drop_top_game_price=round(float(nog['price'].mean()), 6) if len(nog) else None,
        drop_top_game_edge=round(float(nog['hit'].mean() - nog['price'].mean()), 6) if len(nog) else None,
        folds={str(k): v for k, v in f.items()},
    )


def combined_test(ds_mask, hs_mask, rule):
    sub = pd.concat([disc[ds_mask], hold[hs_mask]], ignore_index=True)
    s = stats_for(sub)
    s['per_split'] = dict(
        disc=stats_for(disc[ds_mask]),
        hold=stats_for(hold[hs_mask]),
    )
    return s


prior_manifest = json.load(open(PRIOR / 'frozen_manifest.json'))
prior_eval = json.load(open(PRIOR / 'eval_frozen_holdout.json'))
prior_verdicts = {r['rule']: (r['verdict'], r['verdict_reason']) for r in prior_eval['results']}
prior_cands = prior_manifest['candidate_rules']
prior_refs = [r for r in prior_manifest['reference_rules']]

rt_prior = []
for rule in prior_cands + prior_refs:
    dm = eval_rule(disc, AD, rule)
    hm = eval_rule(hold, AH, rule)
    subd = disc[dm].reset_index(drop=True)
    dstat = stats_for(subd)
    hstat = stats_for(hold[hm].reset_index(drop=True))
    conc = concentration(subd)
    v, why = prior_verdicts.get(rule, ('n/a', ''))
    rt_prior.append(dict(
        rule=rule, is_candidate=rule in prior_cands,
        disc=dstat, fold_stability=conc, hold=hstat,
        combined=stats_for(pd.concat([subd, hold[hm].reset_index(drop=True)], ignore_index=True)),
        verdict=v, verdict_reason=why,
    ))

# new candidates + new refs from refill eval
refill_eval = json.load(open(OUT / 'refill2_eval_holdout.json'))
rt_new = []
for r in refill_eval['results']:
    rule = r['rule']
    dm = eval_rule(disc, AD, rule)
    hm = eval_rule(hold, AH, rule)
    subd = disc[dm].reset_index(drop=True)
    dstat = stats_for(subd)
    conc = concentration(subd)
    rt_new.append(dict(
        rule=rule, is_candidate=r['is_candidate'],
        disc=dstat, fold_stability=conc, hold=r['hold'],
        combined=stats_for(pd.concat([subd, hold[hm].reset_index(drop=True)], ignore_index=True)),
        verdict=r['verdict'], verdict_reason=r['verdict_reason'],
        disc_q_bh_frozen=r['disc'].get('q_bh_edge_frozen_set'),
        hold_q_bh=r['hold'].get('q_bh_edge_holdout'),
    ))

# focused red-team diagnostics
focused = {}
focus_rules = {
    'price>=0.97': 'price>=0.97',
    'price_band[0.98,0.99)': 'price_band[0.98,0.99)',
    'price==0.98': 'price==0.98',
    'price==0.99': 'price==0.99',
    'price>=0.99': 'price>=0.99',
    'model_p>=0.98': 'model_p>=0.98',
    'cal_p>=0.97': 'cal_p>=0.97',
    'prot=True & price>=0.97': 'prot=True & price>=0.97',
    'new_confirmed_n_tickets3_model95': 'n_tickets>=3 & model_p>=0.95',
    'model_p>=0.95': 'model_p>=0.95',
    'n_tickets>=3': 'n_tickets>=3',
    'price>=0.97 & (model_p>=0.98 | cal_p>=0.97)': 'price>=0.97 & (model_p>=0.98 | cal_p>=0.97)',
}
for name, rule in focus_rules.items():
    dm = eval_rule(disc, AD, rule)
    hm = eval_rule(hold, AH, rule)
    subd = disc[dm].reset_index(drop=True)
    subh = hold[hm].reset_index(drop=True)
    focused[name] = dict(
        rule=rule,
        disc=stats_for(subd),
        disc_conc=concentration(subd),
        hold=stats_for(subh),
        hold_conc=concentration(subh),
        combined=stats_for(pd.concat([subd, subh], ignore_index=True)),
    )

# 0.98 vs 0.99 tick difference (discovery, holdout, combined)
def two_prop(a_k, a_n, b_k, b_n):
    if a_n == 0 or b_n == 0:
        return {'p_fisher': None}
    tab = [[a_k, a_n - a_k], [b_k, b_n - b_k]]
    return dict(a_hit=a_k / a_n, b_hit=b_k / b_n,
                p_fisher=float(stats.fisher_exact(tab, alternative='two-sided')[1]),
                p_fisher_greater=float(stats.fisher_exact(tab, alternative='greater')[1]))

d98 = disc[AD['price==0.98']]
d99 = disc[AD['price==0.99']]
h98 = hold[AH['price==0.98']]
h99 = hold[AH['price==0.99']]
tick_compare = dict(
    discovery=two_prop(int(d98.hit.sum()), len(d98), int(d99.hit.sum()), len(d99)),
    holdout=two_prop(int(h98.hit.sum()), len(h98), int(h99.hit.sum()), len(h99)),
    combined=two_prop(int(d98.hit.sum() + h98.hit.sum()), len(d98) + len(h98),
                      int(d99.hit.sum() + h99.hit.sum()), len(d99) + len(h99)),
)

# price tick calibration table
price_cal = []
for split_name, sub in [('discovery', disc), ('holdout', hold)]:
    for label, mask in [
        ('price==0.90', eq(sub.price, 0.90)),
        ('price==0.93', eq(sub.price, 0.93)),
        ('price==0.94', eq(sub.price, 0.94)),
        ('price==0.95', eq(sub.price, 0.95)),
        ('price==0.96', eq(sub.price, 0.96)),
        ('price==0.97', eq(sub.price, 0.97)),
        ('price==0.98', eq(sub.price, 0.98)),
        ('price==0.99', eq(sub.price, 0.99)),
        ('price>=0.95', sub.price >= 0.95),
        ('price>=0.97', sub.price >= 0.97),
        ('price>=0.98', sub.price >= 0.98),
        ('price>=0.99', sub.price >= 0.99),
    ]:
        s = sub[mask]
        n = len(s)
        k = int(s.hit.sum()) if n else 0
        wlo, whi = wilson(k, n) if n else (None, None)
        price_cal.append(dict(
            split=split_name, cell=label, n=n, hits=k,
            hit=round(k / n, 6) if n else None,
            price=round(float(s.price.mean()), 6) if n else None,
            edge=round(k / n - float(s.price.mean()), 6) if n else None,
            wilson_lo=round(wlo, 6) if n else None,
            wilson_hi=round(whi, 6) if n else None,
        ))

# model_p calibration within high-price rows
model_cal = []
for split_name, sub in [('discovery', disc), ('holdout', hold)]:
    hp = sub[sub.price >= 0.90].copy()
    for label, mask in [
        ('model_p notna', hp.model_p.notna()),
        ('model_p>=0.90', hp.model_p >= 0.90),
        ('model_p>=0.95', hp.model_p >= 0.95),
        ('model_p>=0.96', hp.model_p >= 0.96),
        ('model_p>=0.97', hp.model_p >= 0.97),
        ('model_p>=0.98', hp.model_p >= 0.98),
        ('model_p 0.90-0.95', (hp.model_p >= 0.90) & (hp.model_p < 0.95)),
        ('model_p 0.95-0.98', (hp.model_p >= 0.95) & (hp.model_p < 0.98)),
        ('model_p<0.90', hp.model_p < 0.90),
    ]:
        s = hp[mask]
        n = len(s)
        k = int(s.hit.sum()) if n else 0
        model_cal.append(dict(
            split=split_name, cell=label, base='price>=0.90', n=n, hits=k,
            hit=round(k / n, 6) if n else None,
            price=round(float(s.price.mean()), 6) if n else None,
            mean_model=round(float(s.model_p.mean()), 4) if n and s.model_p.notna().any() else None,
            edge=round(k / n - float(s.price.mean()), 6) if n else None,
        ))

# model coverage by date/slate
model_cov = disc.groupby('placed_date').agg(
    n=('hit', 'size'), model_notna=('model_p', lambda x: int(x.notna().sum())),
    cal_notna=('cal_p', lambda x: int(x.notna().sum())),
    n_ge97=('price', lambda x: int((x >= 0.97).sum())),
).reset_index().to_dict('records')
hold_cov = hold.groupby('placed_date').agg(
    n=('hit', 'size'), model_notna=('model_p', lambda x: int(x.notna().sum())),
    cal_notna=('cal_p', lambda x: int(x.notna().sum())),
    n_ge97=('price', lambda x: int((x >= 0.97).sum())),
).reset_index().to_dict('records')

# data shift: high-price props vs game lines
shift = []
for split_name, sub in [('discovery', disc), ('holdout', hold)]:
    hp = sub[sub.price >= 0.97]
    props = hp[hp.mtype.astype(str).str.startswith('prop_')]
    gl = hp[~hp.mtype.astype(str).str.startswith('prop_')]
    for lbl, s in [('props', props), ('game_lines', gl)]:
        shift.append(dict(split=split_name, bucket=lbl, n=len(s),
                          hits=int(s.hit.sum()),
                          hit=round(float(s.hit.mean()), 6) if len(s) else None,
                          price=round(float(s.price.mean()), 6) if len(s) else None,
                          mtypes=s.mtype2.value_counts().to_dict() if len(s) else {}))

# new candidate details (n_tickets>=3 & model_p>=0.95)
new_rule = 'n_tickets>=3 & model_p>=0.95'
dm = eval_rule(disc, AD, new_rule)
hm = eval_rule(hold, AH, new_rule)
cand_sub = disc[dm]
cand_h = hold[hm]
cand_details = dict(
    rule=new_rule,
    disc_n=len(cand_sub), disc_hits=int(cand_sub.hit.sum()),
    disc_miss_rows=cand_sub[cand_sub.hit == 0][
        ['placed_date', 'game_key', 'market_ticker', 'mtype2', 'side', 'price',
         'model_p', 'n_tickets', 'base_l5_min', 'base_start_rate_l10', 'prot', 'live']].to_dict('records'),
    disc_price_dist=cand_sub.price.value_counts().sort_index().to_dict(),
    disc_lt95_n=int((cand_sub.price < 0.95).sum()),
    disc_lt95_hits=int(cand_sub[cand_sub.price < 0.95].hit.sum()),
    hold_n=len(cand_h), hold_hits=int(cand_h.hit.sum()),
    hold_rows=cand_h[['placed_date', 'game_key', 'ticket', 'market_ticker', 'mtype2',
                      'side', 'price', 'model_p', 'n_tickets', 'hit']].to_dict('records'),
    hold_price_dist=cand_h.price.value_counts().sort_index().to_dict(),
    hold_lt95_n=int((cand_h.price < 0.95).sum()),
    hold_lt95_hits=int(cand_h[cand_h.price < 0.95].hit.sum()),
    disc_dates=cand_sub.placed_date.value_counts().sort_index().to_dict(),
    hold_dates=cand_h.placed_date.value_counts().sort_index().to_dict(),
    disc_games=int(cand_sub.game_key.nunique()),
    disc_tickers=int(cand_sub.market_ticker.nunique()),
    disc_tickets=int(cand_sub.ticket.nunique()),
)
# provenance check on n_tickets using jsonl duplicate ticker rows (descriptive only)
rows_j = []
for line in open(ROOT / 'research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl'):
    r = json.loads(line)
    if r.get('sport') == 'nba':
        rows_j.append(r)
jj = pd.DataFrame(rows_j)
jj_n = jj.rename(columns={'ticker': 'market_ticker', 'slate_date': 'placed_date'})
ticker_reuse = []
for t, cnt in cand_sub.market_ticker.value_counts().items():
    if cnt > 1:
        ticker_reuse.append(t)
# distinct_legs has one row per ticker already; check jsonl duplicates for candidate tickers
cand_tickers = set(cand_sub.market_ticker.tolist())
jsub = jj_n[jj_n.market_ticker.isin(cand_tickers)]
provenance = dict(
    distinct_leg_rows_with_dup_ticker=int((cand_sub.market_ticker.value_counts() > 1).sum()),
    jsonl_matched_rows=int(len(jsub)),
    jsonl_unique_tickers=int(jsub.market_ticker.nunique()),
    note='n_tickets is a ticket-reuse count from the source extract; it is not self-evidently known at placement time and may embed later tickets. Treat as non-deployable provenance feature unless computed from open exposure at entry.',
)

out = dict(
    prior_candidates_and_refs=rt_prior,
    new_frozen_rules=rt_new,
    focused=focused,
    tick_compare=tick_compare,
    price_calibration=price_cal,
    model_calibration=model_cal,
    model_coverage={'discovery': model_cov, 'holdout': hold_cov},
    high_price_shift=shift,
    new_candidate_details=cand_details,
    n_tickets_provenance=provenance,
)
with open(OUT / 'refill2_redteam.json', 'w') as f:
    json.dump(out, f, indent=1, default=str)

print('redteam written')
print('0.98 vs 0.99 fisher:', tick_compare)
print('\nfocus new candidate:', json.dumps(focused['new_confirmed_n_tickets3_model95'], indent=1)[:1800])
print('\nnew candidate details:', json.dumps({k: v for k, v in cand_details.items() if k not in ('hold_rows',)}, indent=1)[:1500])
print('\nhigh price shift:')
for x in shift:
    print(x)
