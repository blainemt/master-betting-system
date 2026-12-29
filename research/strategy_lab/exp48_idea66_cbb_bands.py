#!/usr/bin/env python3
"""Exp 48 = Ideas Bot IDEA-66 (+ IDEA-67 bands as a secondary table): population fee-adjusted hit - ask by price band on last-pregame CBB
Kalshi candles. PAPER / READ-ONLY, no network. Overlap note: Model Researcher's cbb_track REPORT gives pooled hit-ask per family on the
same replay contracts but NOT by band; this is the by-band table only.
Source (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (public candles fetched Nov 28 by another agent).

PREREG (verbatim from IDEA-66, declared before computing; ONE look; descriptive, adopts nothing):
 Rows: horizon == 'last', tier == 'live', series KXNCAAMBGAME / KXNCAAMBSPREAD / KXNCAAMBTOTAL, scheduled_start_utc <= 2026-11-28T19:00Z
   (excludes Nov 29-30), result in {yes,no}, valid 0 < yes_bid <= yes_ask < 1. Sides: YES at yes_ask and NO at 1 - yes_bid.
 Fee primary = Kalshi rounded taker fee for one contract = ceil(7*a*(1-a)) cents; sensitivity = unrounded 0.07a(1-a).
 r = (y - a - fee)*100 pts. Bands (IDEA-66): 0.05-0.50, 0.50-0.70, 0.70-0.85, 0.85-0.90, 0.90-0.93, 0.93-0.96, 0.96-0.99, plus all;
 split by family. IDEA-67 bands (secondary): 0.05-0.15, 0.15-0.30, 0.70-0.85, 0.85-0.95, 0.95-0.99. Lower edge inclusive, upper exclusive
 except 0.99 inclusive. Game-clustered bootstrap (game_id) B=2000 seed 66: 90% CI (5/95 pct, as IDEA-66 asks) + 95% CI; LCB90 = 5th pct of the
 two-sided 90% interval is reported as 'lcb90_two_sided' and the one-sided 90% LCB (10th pct) as 'lcb90'. IDEA-56 labels on every cell.
 'reported positive' only if one-sided LCB90 > 0 and n_days >= 14 (still report-only; IDEA-66 says a later sealed window is needed).
 Also the historical tier (2025-26) GAME family as a separate sensitivity table (SPREAD/TOTAL historical are a thin hashed sample).
"""
import os, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P = P[P.series.isin(['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL']) & (P.horizon == 'last') & P.result.isin(['yes', 'no'])]
P = P[(P.yes_bid > 0) & (P.yes_bid <= P.yes_ask) & (P.yes_ask < 1)].copy()
P['start'] = pd.to_datetime(P.scheduled_start_utc, utc=True); P = P[P.start <= pd.Timestamp('2026-11-28T19:00Z')]
P['day'] = P.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
rows = []
for t in P.itertuples(index=False):
    yv = 1.0 if t.result == 'yes' else 0.0
    for side, a, y in (('yes', round(float(t.yes_ask), 4), yv), ('no', round(1 - float(t.yes_bid), 4), 1 - yv)):
        fr = math.ceil(round(7 * a * (1 - a), 6)) / 100; fu = 0.07 * a * (1 - a)
        rows.append(dict(tier=t.tier, fam=t.series.replace('KXNCAAMB', ''), game_id=t.game_id, day=t.day, side=side, a=a, y=y, r=(y - a - fr) * 100, ru=(y - a - fu) * 100,
                         vol=float(t.volume) if t.volume == t.volume else np.nan, spr=round(float(t.yes_ask - t.yes_bid), 4)))
D = pd.DataFrame(rows)
def cell(x, col='r'):
    x = x[x.a.between(0.0, 1.0)]
    if len(x) < 2: return dict(n=len(x))
    g = x.groupby('game_id')[col].agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(66)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.game_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x[col].mean()), 2),
                ci90=[round(float(o[100]), 2), round(float(o[1899]), 2)], ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2),
                fee_unrounded_pts=round(float(x.ru.mean()), 2), share_vol_pos=round(float((x.vol > 0).mean()), 3), median_spread=float(x.spr.median()),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok', reported_positive=bool(o[200] > 0 and nd >= 14))
B66 = [(0.05, 0.50), (0.50, 0.70), (0.70, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 0.99)]
B67 = [(0.05, 0.15), (0.15, 0.30), (0.70, 0.85), (0.85, 0.95), (0.95, 0.99)]
def band(x, lo, hi): return x[(x.a >= lo) & ((x.a < hi) if hi < 0.99 else (x.a <= hi))]
L = D[D.tier == 'live']; OUT = dict(n_rows_live=len(L))
for fam in ('GAME', 'SPREAD', 'TOTAL'):
    x = L[L.fam == fam]; x5 = x[(x.a >= 0.05) & (x.a <= 0.99)]
    OUT[f'IDEA66|{fam}|all'] = cell(x5)
    for lo, hi in B66: OUT[f'IDEA66|{fam}|{lo:.2f}-{hi:.2f}'] = cell(band(x, lo, hi))
    for lo, hi in B67: OUT[f'IDEA67|{fam}|{lo:.2f}-{hi:.2f}'] = cell(band(x, lo, hi))
Hg = D[(D.tier == 'historical') & (D.fam == 'GAME')]
OUT['HIST_GAME|all'] = cell(Hg[(Hg.a >= 0.05) & (Hg.a <= 0.99)])
for lo, hi in B66: OUT[f'HIST_GAME|{lo:.2f}-{hi:.2f}'] = cell(band(Hg, lo, hi))
OUT['reported_positive'] = [k for k, v in OUT.items() if isinstance(v, dict) and v.get('reported_positive')]
json.dump(OUT, open(os.path.join(H, 'exp48_idea66_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
