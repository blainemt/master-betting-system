#!/usr/bin/env python3
"""Maker-order simulation on Kalshi 2026 settled player props.
At the 3-6 h snapshot (last hourly candle ending 3-6 h before first pitch) post a resting limit:
  YES bid at floor(100*(p - margin))/100, capped at best ask - 1c (never crosses); NO bid likewise at 1 - p - margin, capped at (1 - best bid) - 1c.
Fill (conservative): only if a LATER candle that ends at or before first pitch shows a trade strictly through our price
  (YES: trade price low < our bid; NO: YES trade price high > 1 - our NO bid). A trade exactly at our price is NOT counted (queue position unknown).
P/L per filled contract = outcome - price - maker fee. Fee cases: 0 (no maker fee), 0.0175*p*(1-p) rounded up (Kalshi's published maker formula
for series that charge one; engine/venue.py has no maker function), and 0.07*p*(1-p) (venue.py taker formula, a pessimistic bound).
Adverse selection: win rate and model p on filled orders vs all posted orders. SEs clustered by player-game.
Usage: kalshi_maker_sim.py <label> <preds.parquet> SERIES:target:who [...]   (who = pit | bat | bat_all)"""
import os, sys, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kalshi_common import D, match, candles, maker_fee
OUT = os.path.dirname(os.path.abspath(__file__))
LABEL, PF = sys.argv[1], sys.argv[2]; SER = [a.split(':') for a in sys.argv[3:]]
P = pd.read_parquet(PF); P = P[P.season == 2026]
MARGINS = [0.0, 0.02, 0.04, 0.06, 0.08]; FEES = {'maker0': 0.0, 'maker1.75': 0.0175, 'taker7': 0.07}
def cl_se(v, cl):
    d = pd.DataFrame({'v': np.asarray(v, float), 'c': np.asarray(cl)}); s = d.groupby('c').v.agg(['sum', 'size']); mu = d.v.mean()
    return float(np.sqrt(((s['sum'] - s['size'] * mu) ** 2).sum()) / len(d)) if len(d) > 1 else float('nan')
res = dict(label=LABEL, preds=os.path.basename(PF), rule=__doc__.split('Usage')[0], results={})
for series, tgt, who in SER:
    M = match(series, who); C = candles(series)
    if 'px_lo' not in C: print(series, 'no OHLC candles yet; skip'); continue
    M = M[M.ticker.isin(set(C.ticker))]
    pr = P[P.target == tgt].melt(id_vars=['game_pk', 'player_id'], value_vars=[c for c in P.columns if c.startswith('p_ge_')], var_name='kk', value_name='p').dropna()
    pr['k'] = pr.kk.str[5:].astype(int); M = M.merge(pr[['game_pk', 'player_id', 'k', 'p']], on=['game_pk', 'player_id', 'k'])
    C = C.merge(M[['ticker', 'start']], on='ticker'); C = C.sort_values(['ticker', 'ts'])
    snap = C[(C.ts >= C.start - 6 * 3600) & (C.ts <= C.start - 3 * 3600) & C.bid.notna() & C.ask.notna()].groupby('ticker').tail(1)
    snap = snap[(snap.ask > 0) & (snap.ask < 1) & (snap.bid < snap.ask)][['ticker', 'ts', 'bid', 'ask']].rename(columns={'ts': 't0'})
    later = C.merge(snap[['ticker', 't0']], on='ticker'); later = later[(later.ts > later.t0) & (later.ts <= later.start)]
    lo = later.groupby('ticker').px_lo.min().rename('later_lo'); hi = later.groupby('ticker').px_hi.max().rename('later_hi')
    X = M.merge(snap, on='ticker').merge(lo, on='ticker', how='left').merge(hi, on='ticker', how='left'); X['cl'] = X.game_pk.astype(str) + '-' + X.player_id.astype(str)
    out = dict(markets_matched=len(M), with_3_6h_quote=len(X), clusters=int(X.cl.nunique()), base_rate=round(float(X.yes.mean()), 4) if len(X) else None, sides={})
    for side in ('yes', 'no'):
        for mg in MARGINS:
            if side == 'yes':
                L = np.floor((X.p - mg) * 100 + 1e-9) / 100; L = np.minimum(L, X.ask - 0.01); ok = L >= 0.01
                fill = ok & (X.later_lo < L - 1e-9); win = X.yes
            else:
                L = np.floor((1 - X.p - mg) * 100 + 1e-9) / 100; L = np.minimum(L, (1 - X.bid) - 0.01); ok = L >= 0.01
                fill = ok & (X.later_hi > (1 - L) + 1e-9); win = 1 - X.yes
            pm = X.p if side == 'yes' else 1 - X.p
            o = dict(orders=int(ok.sum()), filled=int(fill.sum()), fill_rate=round(float(fill.sum() / max(ok.sum(), 1)), 4),
                     win_rate_all_orders=round(float(win[ok].mean()), 4) if ok.any() else None, model_p_all_orders=round(float(pm[ok].mean()), 4) if ok.any() else None,
                     win_rate_filled=round(float(win[fill].mean()), 4) if fill.any() else None, model_p_filled=round(float(pm[fill].mean()), 4) if fill.any() else None,
                     avg_price_filled=round(float(L[fill].mean()), 4) if fill.any() else None)
            for fn, coef in FEES.items():
                if fill.sum() >= 2:
                    pl = win[fill] - L[fill] - L[fill].map(lambda q: maker_fee(q, coef))
                    o[f'pl_per_fill_{fn}'] = round(float(pl.mean()), 4); o[f'se_{fn}'] = round(cl_se(pl, X.cl[fill]), 4)
                    o[f'pl_per_order_{fn}'] = round(float(pl.sum() / ok.sum()), 4)
            out['sides'][f'{side}_m{int(mg*100)}'] = o
    res['results'][f'{series}:{tgt}'] = out
    print(series, tgt, 'matched', len(M), 'quoted 3-6h', len(X), 'clusters', out['clusters'])
    for k_, o in out['sides'].items():
        print('   ', k_, 'orders', o['orders'], 'fill', o['fill_rate'], 'win all/filled', o['win_rate_all_orders'], o['win_rate_filled'], 'p all/filled', o['model_p_all_orders'], o['model_p_filled'],
              'PL/fill m0 %s (se %s) m1.75 %s t7 %s' % (o.get('pl_per_fill_maker0'), o.get('se_maker0'), o.get('pl_per_fill_maker1.75'), o.get('pl_per_fill_taker7')))
json.dump(res, open(f'{OUT}/kalshi_maker_{LABEL}.json', 'w'), indent=1)
