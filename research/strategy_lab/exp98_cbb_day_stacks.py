#!/usr/bin/env python3
"""Exp 98 (E3/E4/E1 on real outcomes): day-stacks of extreme-favorite CBB legs (one lowest-ask>=0.93 leg per game, last pregame candle, tight spread) scored on REAL settled results
for the 2025-26 season (dev) and Nov 2026 (holdout 2026-27).  Product-of-asks price (PCT=1 = best case for a maker), plus PCT 0.5/0.25.  Also random sub-stacks to hit 50x-1000x targets.
Day-cluster is the unit (games within a day are different events, but 1 stack/day)."""
import os, sys, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
A = pd.read_parquet('/tmp/lpe_cbb_sides.parquet')
A = A[(A.horizon == 'last') & (A.spread <= 0.06) & (A.a >= 0.93) & (A.a < 0.995) & A.mkt.str.startswith('CBB')]
OUT = {}; rng = np.random.default_rng(21)
def stacks(s, target_lo, target_hi, n_draw=1):
    """Per day: sort legs by ask asc, one per game; random subset of games sized to land ask-product payout in [lo,hi]."""
    res = []
    for day, g in s.groupby('start'):
        g = g.sort_values('a').groupby('game_id').head(1)
        a = g.a.values; y = g.y.values; n = len(a)
        for _ in range(n_draw):
            idx = rng.permutation(n); cum = np.cumsum(-np.log(a[idx]))
            lo, hi = np.log(target_lo), np.log(target_hi)
            k = np.where((cum >= lo) & (cum <= hi))[0]
            if len(k) == 0: continue
            kk = k[0] + 1
            sel = idx[:kk]
            res.append(dict(day=day, n=kk, prod=float(np.prod(a[sel])), Y=int(y[sel].all()), leg_hit=float(y[sel].mean()), ask_mean=float(a[sel].mean())))
    return pd.DataFrame(res)
for w in ('dev_cbb_2025_26', 'holdout_cbb_2026_27'):
    s = A[A.win == w]
    for lo, hi in ((50, 150), (150, 500), (500, 1000), (1000, 2500)):
        d = stacks(s, lo, hi, n_draw=1)
        if len(d) == 0: OUT[f'{w}|{lo}-{hi}x'] = dict(n=0); continue
        wins = int(d.Y.sum())
        row = dict(n_stacks=len(d), n_days=int(d.day.nunique()), mean_legs=round(float(d.n.mean()), 1), mean_leg_hit=round(float(d.leg_hit.mean()), 4), mean_leg_ask=round(float(d.ask_mean.mean()), 4),
                   all_hit=wins, expected_all_hit_at_ask_product=round(float(d['prod'].sum()), 3), lift_hit_over_askprod=round(wins / float(d['prod'].sum()), 3) if d['prod'].sum() > 0 else None)
        for pct in (1.0, 0.5):
            qm = pct / d['prod']; pr = 1 / qm; st = 1 + 0.07 * (1 - pr); e = d.Y * qm / st - 1
            ci = boot_cluster(list(e), list(d.day), lambda s_: float(np.mean(s_)), B=1500)
            row[f'ev_PCT{pct}'] = round(float(e.mean()), 4); row[f'ev_PCT{pct}_ci95_day_cluster'] = [round(ci[0], 3), round(ci[1], 3)]
        lam_ci = None
        row['lambda_upper95'] = round(pb_lambda_upper(list(d['prod'].clip(upper=1)), wins, B=8000), 3)
        row['lambda_lower95'] = round(pb_lambda_lower(list(d['prod'].clip(upper=1)), wins, B=8000), 3) if wins > 0 else 0.0
        row.update({k: v for k, v in holdout_line(list(d.day), None, '').items() if k != 'label'})
        OUT[f'{w}|{lo}-{hi}x'] = row
for w in ('dev_cbb_2025_26', 'holdout_cbb_2026_27'):
    s_ = A[A.win == w]; pg = s_.sort_values('a').groupby(['start', 'game_id']).head(1).groupby('start').size()
    OUT[f'availability|{w}'] = dict(days_with_any_leg=int(len(pg)), days_with_ge15_games=int((pg >= 15).sum()), days_with_ge40_games=int((pg >= 40).sum()), max_games=int(pg.max()) if len(pg) else 0,
        note='n_draw=1 per day (no pseudo-replication); repeated random draws on the same few days are NOT independent and were discarded')
json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp98_cbb_day_stacks_results.json'), 'w'), indent=1)
for k, v in OUT.items(): print(k, json.dumps(v))
