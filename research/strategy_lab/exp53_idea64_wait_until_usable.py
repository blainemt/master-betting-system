#!/usr/bin/env python3
"""Exp 53 = Ideas Bot IDEA-64: NCAAB entry timing — buy at open vs wait until the book is usable vs last pregame. PAPER / READ-ONLY, no network.
Source (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (horizons open / t24 / t6 / last; result).
MR overlap: cbb_track scores a model vs the last ask; it has no entry-timing comparison.

PREREG (declared before computing; ONE look on the historical description; forward look frozen below):
 Universe: series KXNCAAMBGAME / KXNCAAMBSPREAD / KXNCAAMBTOTAL, tier 'live', result in {yes, no}, scheduled start PT date 2026-11-01..11-27
   (Nov 28-30 excluded). A horizon row is valid if candle_end >= market_open and 0 < bid <= ask < 1. Chronological order by candle_end.
 Side: FIXED at the open horizon from the open mid ((bid+ask)/2 >= 0.5 -> YES, else NO); no outcome used. Side ask: YES = yes_ask, NO = 1 - yes_bid.
 Entries per contract: OPEN = open row; WAIT = first valid row (chronological) with spread <= 6c (size is not in the file: spread-only rule,
   stated); LAST = last row. Contracts need valid OPEN and LAST; WAIT missing -> 'never usable' (share reported; excluded from WAIT cells).
 Metrics by family: (i) signal vs actual, price-free: Brier of the side's mid at OPEN vs LAST vs the outcome, and mean mid move
   open->last toward the side (pts). (ii) vs price: r = (y - a - fee)*100, fee = ceil(7a(1-a)) cents (Kalshi taker); paired deltas
   WAIT - OPEN, LAST - WAIT, LAST - OPEN on contracts with all three; game-cluster bootstrap B=2000 seed 64, 95% and 90% CIs.
   IDEA-64 success: WAIT - OPEN 90% CI > 0 with n_days >= 14 (report-only; no construction change; early-entry preference untouched).
 FORWARD LOOK (frozen, not run): same rule on starts after a new custody date once n_days >= 14 and n_games >= 300 per family.
"""
import os, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
d = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
d = d[d.series.isin(['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL']) & (d.tier == 'live') & d.result.isin(['yes', 'no'])].copy()
d['ptday'] = pd.to_datetime(d.scheduled_start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
d = d[(d.ptday >= '2026-11-01') & (d.ptday <= '2026-11-27')]
d['ce'] = pd.to_datetime(d.candle_end_utc, utc=True); d['mo'] = pd.to_datetime(d.market_open_utc, utc=True)
d = d[(d.ce >= d.mo) & (d.yes_bid > 0) & (d.yes_bid <= d.yes_ask) & (d.yes_ask < 1)].sort_values(['ticker', 'ce'])
fee = lambda a: math.ceil(round(7 * a * (1 - a), 6)) / 100
rows = []
for t, g in d.groupby('ticker'):
    o = g[g.horizon == 'open']; l = g[g.horizon == 'last']
    if o.empty or l.empty: continue
    o, l = o.iloc[0], l.iloc[0]; yes = (o.yes_bid + o.yes_ask) / 2 >= 0.5; y = 1.0 if (o.result == 'yes') == yes else 0.0
    sa = lambda r: float(r.yes_ask) if yes else round(1 - float(r.yes_bid), 4); mid = lambda r: (r.yes_bid + r.yes_ask) / 2 if yes else 1 - (r.yes_bid + r.yes_ask) / 2
    w = g[(g.yes_ask - g.yes_bid) <= 0.06 + 1e-9]; w = w.iloc[0] if len(w) else None
    rec = dict(ticker=t, fam=o.series.replace('KXNCAAMB', ''), gm=o.game_id, day=o.ptday, y=y, mid_o=mid(o), mid_l=mid(l), sp_o=(o.yes_ask - o.yes_bid) * 100,
               a_o=sa(o), a_l=sa(l), a_w=sa(w) if w is not None else np.nan, wait_h=w.horizon if w is not None else 'never')
    for k in ('o', 'l', 'w'):
        a = rec[f'a_{k}']; rec[f'r_{k}'] = (y - a - fee(a)) * 100 if a == a else np.nan
    rows.append(rec)
X = pd.DataFrame(rows)
def win(x):
    nd = int(x.day.nunique()); return dict(date_min=x.day.min(), date_max=x.day.max(), n_days=nd, n_games=int(x.gm.nunique()), flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def boot(x, col, seed=64):
    g = x.groupby('gm')[col].agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
    return dict(mean=round(float(x[col].mean()), 3), ci95=[round(float(o[50]), 3), round(float(o[1949]), 3)], ci90=[round(float(o[100]), 3), round(float(o[1899]), 3)])
OUT = {}
for fam in ('GAME', 'SPREAD', 'TOTAL'):
    x = X[X.fam == fam].copy(); x['b_o'] = (x.mid_o - x.y) ** 2; x['b_l'] = (x.mid_l - x.y) ** 2; x['b_diff'] = x.b_o - x.b_l; x['move'] = (x.mid_l - x.mid_o) * 100
    p = x[x.a_w.notna()].copy(); p['wo'] = p.r_w - p.r_o; p['lw'] = p.r_l - p.r_w; p['lo'] = p.r_l - p.r_o
    OUT[fam] = dict(window=win(x), n_contracts=len(x), open_spread_median_c=round(float(x.sp_o.median()), 1), share_never_usable=round(float((x.wait_h == 'never').mean()), 3),
                    wait_horizon_counts=x.wait_h.value_counts().to_dict(),
                    signal_brier_open=round(float(x.b_o.mean()), 5), signal_brier_last=round(float(x.b_l.mean()), 5), signal_brier_open_minus_last=boot(x, 'b_diff'),
                    signal_mid_move_toward_side_pts=boot(x, 'move'), r_open_all=boot(x, 'r_o'), r_last_all=boot(x, 'r_l'),
                    paired=dict(window=win(p), n=len(p), r_open=boot(p, 'r_o'), r_wait=boot(p, 'r_w'), r_last=boot(p, 'r_l'),
                                wait_minus_open=boot(p, 'wo'), last_minus_wait=boot(p, 'lw'), last_minus_open=boot(p, 'lo')))
    OUT[fam]['idea64_verdict'] = ('SUPPORTED (report-only)' if OUT[fam]['paired']['wait_minus_open']['ci90'][0] > 0 and OUT[fam]['paired']['window']['n_days'] >= 14
                                  else 'NOT SUPPORTED')
json.dump(OUT, open(os.path.join(H, 'exp53_idea64_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
