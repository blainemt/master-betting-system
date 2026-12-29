#!/usr/bin/env python3
"""Exp 97 (E3): extreme-favorite legs (ask>=0.93) actually used in our real tickets (real_legs_graded.json: ask at build time, settled hit) + availability per day.
Hit vs ask incl. fee; day-cluster bootstrap; Nov 28-29 shown separately.  Dedupe by (date,ticker,side)."""
import os, sys, json, collections, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
G = json.load(open(os.path.join(os.path.dirname(__file__), 'real_legs_graded.json')))
seen = set(); L = []
for x in G:
    k = (x['date'], x['ticker'], x['side'])
    if k in seen or x.get('hit') is None or not x.get('ask') or x.get('live'): continue
    seen.add(k); L.append(x)
def win(d): return 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else ('train_nov06_20' if d <= '2026-11-20' else 'holdout_nov21_dec01')
OUT = {}
def summ(sub):
    a = np.array([x['ask'] for x in sub]); y = np.array([x['hit'] for x in sub]); f = 0.07 * a * (1 - a)
    ev = (y - a - f).sum() / (a + f).sum()
    vals = list(zip(y - a - f, a + f, y, a)); days = [x['date'] for x in sub]
    ci = boot_cluster(vals, days, lambda s: sum(v[0] for v in s) / sum(v[1] for v in s), B=2000)
    hci = boot_cluster(vals, days, lambda s: float(np.mean([v[2] - v[3] for v in s])), B=2000)
    return dict(n=len(sub), hit=round(float(y.mean()), 4), ask=round(float(a.mean()), 4), hit_minus_ask=round(float((y - a).mean()), 4), hma_ci95=[round(hci[0], 4), round(hci[1], 4)],
                ev_per_dollar=round(float(ev), 4), ev_ci95=[round(ci[0], 4), round(ci[1], 4)], required_hit_incl_fee=round(float((a + f).mean()), 4), **{k: v for k, v in holdout_line(days, None, '').items() if k != 'label'})
for name, flt in (('ask>=0.93', lambda x: x['ask'] >= 0.93), ('ask 0.93-0.96', lambda x: 0.93 <= x['ask'] < 0.96), ('ask>=0.96', lambda x: x['ask'] >= 0.96), ('ask 0.85-0.93', lambda x: 0.85 <= x['ask'] < 0.93)):
    for w in ('ALL_ex_barred', 'train_nov06_20', 'holdout_nov21_dec01', 'barred_nov28_29'):
        sub = [x for x in L if flt(x) and ((win(x['date']) != 'barred_nov28_29') if w == 'ALL_ex_barred' else win(x['date']) == w)]
        if len(sub) >= 15: OUT[f'{name}|{w}'] = summ(sub)
    for sp in sorted(set(x.get('sport') for x in L)):
        sub = [x for x in L if flt(x) and x.get('sport') == sp and win(x['date']) != 'barred_nov28_29']
        if len(sub) >= 25 and name == 'ask>=0.93': OUT[f'{name}|{sp}|ex_barred'] = summ(sub)
# stack feasibility: how many >=0.93 legs per day exist (CBB candle data) and the max payout multiple of an all-hit stack
import pandas as pd
A = pd.read_parquet('/tmp/lpe_cbb_sides.parquet') if os.path.exists('/tmp/lpe_cbb_sides.parquet') else None
if A is not None:
    s = A[(A.horizon == 'last') & (A.spread <= 0.06) & (A.a >= 0.93) & (A.a < 0.995) & (A.win == 'holdout_cbb_2026_27')]
    per_day = s.groupby('start').agg(n_legs=('ticker', 'size'), n_games=('game_id', 'nunique'), mean_ask=('a', 'mean'))
    # one best leg per game (highest ask-hit proxy = lowest ask >=0.93) -> product-of-asks payout
    best = s.sort_values('a').groupby(['start', 'game_id']).head(1).groupby('start').agg(n=('a', 'size'), prod=('a', lambda v: float(np.prod(v))))
    OUT['stack_feasibility_cbb_holdout'] = dict(days=int(len(per_day)), median_legs_per_day=float(per_day.n_legs.median()), median_games_per_day=float(per_day.n_games.median()), max_games_per_day=int(per_day.n_games.max()),
        median_max_payout_one_leg_per_game=round(float(np.median(1 / best['prod'])), 2), max_max_payout_one_leg_per_game=round(float(np.max(1 / best['prod'])), 2))

    # realized all-hit outcome of day stacks: one lowest-ask>=0.93 leg per game (CBB, all markets), real results; PCT=1 is the UPPER bound on what a maker would pay
    days = []
    for d_, g in s.sort_values('a').groupby(['start', 'game_id']).head(1).groupby('start'):
        days.append((d_, len(g), float(np.prod(g.a.values)), int(g.y.all()), float(g.y.mean())))
    dd = pd.DataFrame(days, columns=['day', 'n', 'prod', 'Y', 'leg_hit'])
    for lo, hi in ((5, 15), (15, 40), (40, 200)):
        x = dd[(dd.n >= lo) & (dd.n < hi)]
        if len(x):
            for pct in (1.0, 0.5, 0.25):
                qm = pct / x['prod']; pr = 1 / qm; stake = 1 + 0.07 * (1 - pr)
                ev = float(np.mean(x.Y * qm / stake - 1))
                OUT[f'realized_day_stack|legs{lo}-{hi}|PCT{pct}'] = dict(days=int(len(x)), all_hit_days=int(x.Y.sum()), expected_all_hit_days_at_ask_product=round(float(x['prod'].sum()), 3), mean_leg_hit=round(float(x.leg_hit.mean()), 4), mean_ask_product_payout=round(float(np.mean(1 / x['prod'])), 1), ev_per_dollar=round(ev, 4), date_min=x.day.min(), date_max=x.day.max(), too_short=len(x) < 14)


    x = dd[dd.n >= 40]
    if len(x):
        OUT['realized_day_stack|legs40-200|bounds'] = dict(days=int(len(x)), all_hit_days=int(x.Y.sum()), lambda_lower95=round(pb_lambda_lower(list(x['prod']), int(x.Y.sum())), 3), lambda_upper95=round(pb_lambda_upper(list(x['prod']), int(x.Y.sum())), 3),
            p_ge_obs_all_hits_if_hit_prob_eq_ask_product=round(float(np.mean((np.random.default_rng(5).random((20000, len(x))) < np.minimum(1, x['prod'].values)).sum(1) >= int(x.Y.sum()))), 4),
            mean_n_legs=round(float(x.n.mean()), 1), per_leg_hit_over_ask_pooled=round(float((x.leg_hit).mean() / 0.96), 4),
            note='2 all-hit days in 15 is a 2-event result; leg-level hit<ask here, so it is variance, not edge. Dev-season (2025-26) not scoreable for stacks (only last-candle per game snapshot, would need same construction: see exp95 per-leg dev EV +0.3%).')

json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp97_real_ticket_favorites_results.json'), 'w'), indent=1)
for k, v in OUT.items(): print(k, json.dumps(v))
