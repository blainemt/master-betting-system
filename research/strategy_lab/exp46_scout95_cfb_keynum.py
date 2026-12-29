#!/usr/bin/env python3
"""Exp 46: Scout #95 (CFB alt-spread margin multipliers / key numbers) cheap check vs REAL Kalshi asks. PAPER / READ-ONLY, no network.
Source (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (public Kalshi hourly candles fetched by another
agent on Nov 28; KXNCAAFSPREAD, 2026 season, games starting 2026-08-27..11-28).

PREREG (declared before computing; ONE look):
 Rows: horizon 't6' (last hourly candle ending <= scheduled start - 6h, as defined by that file), both tiers, valid 0<bid<=ask<1.
   YES a = yes_ask; NO a = 1 - yes_bid; keep 0.03 <= a <= 0.97. y = result (yes/no). r = (y - a - 0.07a(1-a))*100.
 Claim tested: if Kalshi CFB rungs are priced from a smooth margin curve, YES on rungs just BELOW a key number (strike 2.5, 6.5, 9.5: YES
   needs margin >= 3/7/10, includes the key) is underpriced and YES just ABOVE (3.5, 7.5, 10.5: excludes the key) is overpriced.
 Primary: Delta = mean r(YES, below) - mean r(YES, above), game-cluster bootstrap B=2000 seed 46, 95% CI. SUPPORTED if CI lower > 0;
   REVERSED if CI upper < 0; else NOT CONFIRMED. Secondary: each class's r (YES and NO) with 95% CI, 90% LCB, IDEA-56 window.
 Report only; no construction change. Note: 2026 CFB season was already exposed in the Nov 28 college replay (nothing here is fit).
"""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P = P[(P.series == 'KXNCAAFSPREAD') & (P.horizon == 't6') & P.result.isin(['yes', 'no'])].copy()
P = P[(P.yes_bid > 0) & (P.yes_bid <= P.yes_ask) & (P.yes_ask < 1)]
P['cls'] = np.where(P.floor_strike.isin([2.5, 6.5, 9.5]), 'below', np.where(P.floor_strike.isin([3.5, 7.5, 10.5]), 'above', 'other'))
P['day'] = pd.to_datetime(P.scheduled_start_utc).dt.tz_convert('America/New_York').dt.date.astype(str); rows = []
for t in P.itertuples(index=False):
    yv = 1.0 if t.result == 'yes' else 0.0
    for side, a, y in (('yes', float(t.yes_ask), yv), ('no', round(1 - float(t.yes_bid), 4), 1 - yv)):
        if 0.03 <= a <= 0.97: rows.append(dict(game_id=t.game_id, ticker=t.ticker, strike=t.floor_strike, cls=t.cls, side=side, a=a, y=y, day=t.day, r=(y - a - 0.07 * a * (1 - a)) * 100))
D = pd.DataFrame(rows)
def cell(x):
    g = x.groupby('game_id').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(46)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.game_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x.r.mean()), 2),
                ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2), date_min=str(dd.min().date()), date_max=str(dd.max().date()),
                n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def delta(x1, x2):
    a = x1.groupby('game_id').r.agg(['sum', 'count']); b = x2.groupby('game_id').r.agg(['sum', 'count']); ids = sorted(set(a.index) | set(b.index))
    A = a.reindex(ids).fillna(0).values; Bm = b.reindex(ids).fillna(0).values; rng = np.random.default_rng(46); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); sa, sb = A[i].sum(0), Bm[i].sum(0)
        if sa[1] and sb[1]: o.append(sa[0] / sa[1] - sb[0] / sb[1])
    lo, hi = np.percentile(o, [2.5, 97.5]); d = float(x1.r.mean() - x2.r.mean())
    return dict(delta_pts=round(d, 2), ci95=[round(float(lo), 2), round(float(hi), 2)], verdict='SUPPORTED' if lo > 0 else 'REVERSED' if hi < 0 else 'NOT CONFIRMED')
Y = D[D.side == 'yes']
OUT = dict(n_rows=len(D), primary=delta(Y[Y.cls == 'below'], Y[Y.cls == 'above']),
           cells={f'{c}|{s}': cell(D[(D.cls == c) & (D.side == s)]) for c in ('below', 'above', 'other') for s in ('yes', 'no')},
           by_strike_yes={str(k): cell(Y[Y.strike == k]) for k in (2.5, 3.5, 6.5, 7.5, 9.5, 10.5)})
json.dump(OUT, open(os.path.join(H, 'exp46_scout95_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
