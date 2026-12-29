#!/usr/bin/env python3
"""Exp 75 = IDEA-109 (DESCRIPTIVE, post-hoc mirror of Exp 69 B; conf 2/10; singles-only even if it works). PAPER / READ-ONLY, no network.
Declared before computing:
 - Same parquet as Exp 69 B: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet, series KXNCAAFTOTAL + KXNCAAMBTOTAL, result yes/no,
   valid 0 < yes_bid <= yes_ask < 1, volume > 0. YES a = yes_ask, NO a = 1 - yes_bid. Side kept iff 0.07 <= a < 0.15 (the mirror of 0.85-0.93).
 - Candle rule = Exp 69's: horizon 'last' = last hourly candle ending at or before scheduled start (candles.py). NOTE: the brief described the
   rule as 'hourly candle ending in [S-3h, S-2h]'; the parquet has no such horizon (open / t24 / t6 / last), and Exp 69 used 'last'. Sensitivity:
   horizon 't6' (last candle ending <= S-6h). Exp 43's S-2h rule is not in this parquet and is not re-fetched here.
 - r = (y - a - 0.07a(1-a))*100 per contract-side; game = event_ticker segment 2; game-clustered bootstrap B 2000 seed 109: 95% CI and one-sided
   90% LCB (10th percentile). Event dates 2026-11-28/29 shown separately, never used. IDEA-56 window printed on every cell.
 - Signal vs actual: hit rate vs mean ask (pp) reported separately from r after fee (beats-the-price).
"""
import os, json
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
def boot(x, seed=109):
    g = x.groupby('game')['r'].agg(['sum', 'size']); rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])], round(float(np.percentile(v, 10)), 2)
def cell(x):
    if not len(x): return dict(n=0)
    ci, lcb = boot(x)
    return dict(n=len(x), n_games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(),
                TOO_SHORT_IDEA56=bool(x.day.nunique() < 14), hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.a.mean()), 4),
                signal_hit_minus_ask_pp=round(float((x.y - x.a).mean() * 100), 2), r_after_fee=round(float(x.r.mean()), 2), ci95=ci, lcb90_one_sided=lcb)
P0 = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
OUT = {}
for hz in ('last', 't6'):
    P = P0[P0.series.isin(['KXNCAAFTOTAL', 'KXNCAAMBTOTAL']) & (P0.horizon == hz) & P0.result.isin(['yes', 'no']) & (P0.yes_bid > 0) & (P0.yes_ask < 1) & (P0.yes_bid <= P0.yes_ask) & (P0.volume > 0)]
    B = pd.concat([P.assign(side='yes', a=P.yes_ask, y=(P.result == 'yes').astype(float)), P.assign(side='no', a=1 - P.yes_bid, y=(P.result == 'no').astype(float))])
    B = B[(B.a >= .07) & (B.a < .15)].copy(); B['game'] = B.event_ticker.map(lambda t: t.split('-')[1])
    B['day'] = pd.to_datetime(B.scheduled_start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); B['r'] = (B.y - B.a - 0.07 * B.a * (1 - B.a)) * 100
    bar = B.day.isin(['2026-11-28', '2026-11-29']); X = B[~bar]
    OUT[hz] = dict(excl_barred=cell(X), barred_shown_only=cell(B[bar]), by_series={s: cell(g) for s, g in X.groupby('series')}, by_side={s: cell(g) for s, g in X.groupby('side')})
json.dump(OUT, open(os.path.join(H, 'exp75_idea109_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
