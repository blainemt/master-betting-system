#!/usr/bin/env python3
"""Exp 93 (LARGE_PARLAY_EDGE E1b): same-game vs cross-game k-leg stacks from the real Kalshi leg table (k_legs.parquet: ask at pregame snapshot + settled y).
Return of buying a k-leg stack at the PRODUCT of leg asks (what an independent-pricing maker would charge, ratio=1): sum(Y-a-fee)/sum(a), game/day-cluster bootstrap.
Lift = sum(Y)/sum(a).  If Kalshi under-prices correlation, same-game lift > cross-game lift and > 1.  Exploratory; read-only."""
import os, sys, json, itertools, numpy as np, pandas as pd, collections
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
d = pd.read_parquet(os.path.join(ROOT, 'research/mass_search/data/k_legs.parquet'))
d = d[(d.ask >= 0.03) & (d.ask <= 0.995)].copy()
d['pl'] = d.player.where(d.player != '', d.ticker.str.split('-').str[1])   # same-player / same-market key
# one leg per (player, family) per stack: nested ladders (1+,2+,...) excluded by construction
rng = np.random.default_rng(11)
def sample_stack(g, k, same_game, day_df_by_game, glist):
    if same_game:
        legs = day_df_by_game[g]
        if len(legs) < k: return None
        idx = rng.choice(len(legs), size=min(len(legs), k * 4), replace=False)
        out, seen = [], set()
        for i in idx:
            key = (legs.pl.iat[i], legs.family.iat[i]) if False else legs.ticker.iat[i].rsplit('-', 1)[0]  # market root = player+prop
            if key in seen: continue
            seen.add(key); out.append(i)
            if len(out) == k: break
        if len(out) < k: return None
        return [(legs.ask.iat[i], legs.y.iat[i], legs.family.iat[i], legs.pl.iat[i]) for i in out]
    else:
        if len(glist) < k: return None
        gs = rng.choice(len(glist), size=k, replace=False); out = []
        for gi in gs:
            legs = day_df_by_game[glist[gi]]; i = rng.integers(len(legs))
            out.append((legs.ask.iat[i], legs.y.iat[i], legs.family.iat[i], legs.pl.iat[i]))
        return out
recs = []
days = sorted(d.day.unique())
for day in days:
    dd = d[d.day == day]; byg = {g: x.reset_index(drop=True) for g, x in dd.groupby('game')}; gl = list(byg)
    for g in gl:
        for k in (2, 3, 4, 6):
            for same in (True, False):
                for _ in range(40 if k <= 3 else 25):
                    s = sample_stack(g, k, same, byg, gl)
                    if s is None: continue
                    a = np.prod([x[0] for x in s]); Y = int(all(x[1] == 1 for x in s))
                    recs.append(dict(day=day, game=g, k=k, same=same, a=a, Y=Y, amin=min(x[0] for x in s), amax=max(x[0] for x in s),
                                     same_player=len(set(x[3] for x in s)) < k, fams=len(set(x[2] for x in s))))
R = pd.DataFrame(recs); print(len(R))
def win(day):
    if day in ('2026-11-28', '2026-11-29'): return 'barred_nov28_29'
    return 'train_nov06_20' if day <= '2026-11-20' else 'holdout_nov21_27'
R['win'] = R.day.map(win)
def stat(sub):
    a = sub.a.values; Y = sub.Y.values; f = 0.07 * a * (1 - a)
    return (Y - a - f).sum() / a.sum()
def lift(sub): return sub.Y.sum() / sub.a.sum()
def summarize(sub, cluster):
    if len(sub) < 50: return dict(n=len(sub))
    vals = list(zip(sub.a.values, sub.Y.values)); cl = sub[cluster].values
    def st(s):
        a = np.array([x[0] for x in s]); Y = np.array([x[1] for x in s]); return (Y - a - 0.07 * a * (1 - a)).sum() / a.sum()
    ci = boot_cluster(vals, cl, st, B=1000)
    def li(s):
        a = np.array([x[0] for x in s]); Y = np.array([x[1] for x in s]); return Y.sum() / a.sum()
    lci = boot_cluster(vals, cl, li, B=1000)
    return dict(n=int(len(sub)), n_hits=int(sub.Y.sum()), expected_hits_at_ask_product=round(float(sub.a.sum()), 2), ev_at_ask_product_per_dollar=round(float(stat(sub)), 4),
                ev_ci95=[round(ci[0], 4), round(ci[1], 4)], lift_hit_over_askprod=round(float(lift(sub)), 4), lift_ci95=[round(lci[0], 4), round(lci[1], 4)],
                **{k: v for k, v in holdout_line(list(sub.day), list(sub.game), '').items() if k != 'label'})
OUT = {}
for k in (2, 3, 4, 6):
    for win_ in ('train_nov06_20', 'holdout_nov21_27', 'barred_nov28_29'):
        for same in (True, False):
            sub = R[(R.k == k) & (R.win == win_) & (R.same == same)]
            if same and True: sub = sub[~sub.same_player] if False else sub
            OUT[f'k{k}|{win_}|{"same_game" if same else "cross_game"}'] = summarize(sub, 'game' if same else 'day')
# ask-band splits, pooled non-barred windows
nb = R[R.win != 'barred_nov28_29']
for k in (2, 3, 4):
    for band, (lo, hi) in {'all_legs_ge0.8': (0.8, 1.0), 'mid_0.3_0.8': (0.3, 0.8)}.items():
        for same in (True, False):
            sub = nb[(nb.k == k) & (nb.same == same)]
            sub = sub[(sub.amin >= lo) & (sub.amax <= hi)] if band.startswith('all') else sub[(sub.amin >= lo) & (sub.amax <= hi)]
            OUT[f'POOLED_ex_barred|k{k}|{band}|{"same_game" if same else "cross_game"}'] = summarize(sub, 'game' if same else 'day')
# same player involvement
for k in (2, 3):
    for sp in (True, False):
        sub = nb[(nb.k == k) & nb.same & (nb.same_player == sp)]
        OUT[f'POOLED_ex_barred|k{k}|same_game|same_player={sp}'] = summarize(sub, 'game')
json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp93_corr_lift_results.json'), 'w'), indent=1)
for k, v in OUT.items(): print(k, json.dumps(v))
