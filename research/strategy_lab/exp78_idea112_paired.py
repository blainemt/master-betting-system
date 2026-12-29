#!/usr/bin/env python3
"""Exp 78 = IDEA-112: NCAAMB totals timing, PAIRED t6 vs last pregame candle. DESCRIPTIVE, no prereg. PAPER / READ-ONLY, no network.
Declared before computing:
 - Same parquet and validity filters as Exp 75: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet, series KXNCAAMBTOTAL, result yes/no,
   0 < yes_bid <= yes_ask < 1, volume > 0 (applied at each horizon). YES a = yes_ask, NO a = 1 - yes_bid. Horizons: t6 = last hourly candle ending
   <= S-6h; last = last hourly candle ending <= S (candles.py).
 - Pair = same market ticker and side with a valid t6 AND a valid last row. d = r(t6) - r(last), r = (y - a - 0.07a(1-a))*100.
   y is identical in both, so d = -(a_t6 + fee_t6 - a_last - fee_last)*100: a pure price-drift (CLV) number; outcomes cancel.
 - Cells: (i) all price bands (every valid pair); (ii) the Exp 75 cell: a_t6 in [0.07, 0.15); (iii) a_last in [0.07, 0.15); (iv) by a_t6 band
   <0.15 / 0.15-0.50 / 0.50-0.85 / >=0.85. Sensitivity: volume filter dropped (valid quotes only).
 - Game-clustered bootstrap (game = event ticker segment 2), B 2000, seed 112; 95% CI + width. Win = CI upper < 0 (t6 worse -> buy at the last
   pregame candle only). Event dates 2026-11-28/29 shown separately only. IDEA-56 window on every cell.
 - Signal vs actual: mean hit and both asks reported; beats-the-price r at each horizon reported separately from the paired d.
"""
import os, json
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P0 = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P0 = P0[(P0.series == 'KXNCAAMBTOTAL') & P0.result.isin(['yes', 'no'])]
fee = lambda a: 0.07 * a * (1 - a)
def sides(hz, vol):
    P = P0[(P0.horizon == hz) & (P0.yes_bid > 0) & (P0.yes_ask < 1) & (P0.yes_bid <= P0.yes_ask)]
    if vol: P = P[P.volume > 0]
    B = pd.concat([P.assign(side='yes', a=P.yes_ask, y=(P.result == 'yes').astype(float)), P.assign(side='no', a=1 - P.yes_bid, y=(P.result == 'no').astype(float))])
    return B[['ticker', 'event_ticker', 'side', 'a', 'y', 'scheduled_start_utc']]
def boot(x, col, seed=112):
    g = x.groupby('game')[col].agg(['sum', 'size']); rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); lo, hi = np.percentile(v, [2.5, 97.5]); return [round(float(lo), 2), round(float(hi), 2)], round(float(hi - lo), 2)
def cell(x):
    if not len(x): return dict(n_sides=0)
    ci, w = boot(x, 'd'); c6, _ = boot(x, 'r6'); cl, _ = boot(x, 'rl')
    return dict(n_sides=len(x), n_games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), TOO_SHORT_IDEA56=bool(x.day.nunique() < 14),
                hit=round(float(x.y.mean()), 4), a_t6=round(float(x.a6.mean()), 4), a_last=round(float(x.al.mean()), 4),
                r_t6=round(float(x.r6.mean()), 2), r_t6_ci=c6, r_last=round(float(x.rl.mean()), 2), r_last_ci=cl,
                paired_d_t6_minus_last=round(float(x.d.mean()), 2), d_ci95=ci, d_ci_width=w, WIN_ci_upper_lt_0=bool(ci[1] < 0))
def run(vol):
    A = sides('t6', vol).merge(sides('last', vol), on=['ticker', 'event_ticker', 'side', 'y', 'scheduled_start_utc'], suffixes=('6', 'l'))
    A['r6'] = (A.y - A.a6 - fee(A.a6)) * 100; A['rl'] = (A.y - A.al - fee(A.al)) * 100; A['d'] = A.r6 - A.rl
    A['game'] = A.event_ticker.map(lambda t: t.split('-')[1]); A['day'] = pd.to_datetime(A.scheduled_start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    bar = A.day.isin(['2026-11-28', '2026-11-29']); X = A[~bar]
    band = lambda a: '<0.15' if a < .15 else ('0.15-0.50' if a < .5 else ('0.50-0.85' if a < .85 else '>=0.85'))
    return dict(all_bands=cell(X), exp75_cell_t6_007_015=cell(X[(X.a6 >= .07) & (X.a6 < .15)]), last_007_015=cell(X[(X.al >= .07) & (X.al < .15)]),
                by_t6_band={b: cell(g) for b, g in X.groupby(X.a6.map(band))}, barred_shown_only=cell(A[bar]))
OUT = dict(volume_gt_0_each_horizon=run(True), sensitivity_no_volume_filter=run(False))
json.dump(OUT, open(os.path.join(H, 'exp78_idea112_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items():
    print('==', k)
    for c, x in v.items():
        if c == 'by_t6_band':
            for b, y in x.items(): print('  band', b, y)
        else: print(' ', c, x)
