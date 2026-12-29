#!/usr/bin/env python3
"""Exp 54 = Ideas Bot IDEA-71: graded pregame candle set for NCAAB 1H / 1H spread / 1H total / team-total Kalshi markets + one descriptive
hit-ask table. PAPER. Public unauthenticated Kalshi GETs only (settled market lists + hourly candlesticks), paced, 429 backoff (Exp 43 get()).
Writes ONLY under research/strategy_lab/ (cache exp54_cache/, not committed; parquet exp54_ncaab_1h_tt_last.parquet). Never data/cbb/.
Starts and game ids come from research/college_pregame_2026-11-28/eligible_markets.parquet (KXNCAAMBGAME live tier), matched on the event
ticker segment after the series prefix. MR overlap: cbb_track covers GAME/SPREAD/TOTAL only; these families are not in it.

PREREG (declared before computing; ONE look; descriptive, adopts nothing):
 Series: KXNCAAMB1H, KXNCAAMB1HSPREAD, KXNCAAMB1HTOTAL, KXNCAAMBTEAMTOTAL; settled, result yes/no; start matched; start PT date
   2026-11-01..11-27 for the table (Nov 28-30 rows are kept in the parquet with in_window=False and are NOT scored).
 Snapshot: LAST = latest hourly candle with end >= market open and end < start; candles requested for [start-48h, start]. Valid 0<bid<=ask<1.
 Sides YES at yes_ask, NO at 1 - yes_bid. r = (y - a - ceil(7a(1-a))c)*100. Bands as IDEA-66: 0.05-0.50, 0.50-0.70, 0.70-0.85, 0.85-0.90,
   0.90-0.93, 0.93-0.96, 0.96-0.99, plus all; by family. Game-cluster bootstrap (game_id) B=2000 seed 71, 95% CI and one-sided LCB90 (10th pct).
   Liquidity per family: share two-sided, median spread, share volume>0, usable (two-sided, spread<=6c, volume>0). IDEA-56 labels everywhere.
   'reported positive' only if LCB90 > 0 and n_days >= 14 (report-only).
 FORWARD LOOK (frozen, not run): same table on starts after a new custody date once n_days >= 14 and n_games >= 150 per family.
"""
import os, json, time, math, hashlib, datetime as dt, numpy as np, pandas as pd
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp54_cache'); os.makedirs(C, exist_ok=True)
SER = ['KXNCAAMB1H', 'KXNCAAMB1HSPREAD', 'KXNCAAMB1HTOTAL', 'KXNCAAMBTEAMTOTAL']
def markets(s):
    f = os.path.join(C, f'mk_{s}.json')
    if os.path.exists(f): return json.load(open(f))
    a = int(dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc).timestamp()); out = []; cur = ''
    while True:
        d = E.get(f'{E.B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a}' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'result', 'yes_sub_title', 'floor_strike')} for m in d['markets']]; cur = d.get('cursor'); time.sleep(0.35)
        if not cur or not d['markets']: break
    json.dump(out, open(f, 'w')); return out
def candles(tickers, a, b):
    f = os.path.join(C, f'cb_{a}_{hashlib.sha1(",".join(tickers).encode()).hexdigest()[:16]}.json')
    if os.path.exists(f): return json.load(open(f))
    d = E.get(f'{E.B}/markets/candlesticks?market_tickers={",".join(tickers)}&start_ts={a}&end_ts={b}&period_interval=60'); time.sleep(0.4)
    out = {m['market_ticker']: [{'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars'),
                                  'vol': c.get('volume_fp', c.get('volume'))} for c in m.get('candlesticks', [])] for m in d.get('markets', [])}
    json.dump(out, open(f, 'w')); return out
EM = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/eligible_markets.parquet'))
EM = EM[(EM.series == 'KXNCAAMBGAME') & (EM.tier == 'live')].drop_duplicates('event_ticker')
seg2 = {e.split('-', 1)[1]: (s, g) for e, s, g in zip(EM.event_ticker, EM.start_utc, EM.game_id)}
rows, unmatched = [], {}
for s in SER:
    ms = markets(s); byev = {}
    for m in ms:
        if m.get('result') not in ('yes', 'no'): continue
        byev.setdefault(m['event_ticker'], []).append(m)
    for ev, lst in sorted(byev.items()):
        k = seg2.get(ev.split('-', 1)[1])
        if k is None: unmatched[s] = unmatched.get(s, 0) + 1; continue
        S = pd.Timestamp(k[0]); st = int(S.timestamp()); day = str(S.tz_convert('America/Los_Angeles').date())
        if not ('2026-11-01' <= day <= '2026-11-29'): continue
        tick = sorted(m['ticker'] for m in lst); got = {}
        for i in range(0, len(tick), 100): got.update(candles(tick[i:i + 100], st - 172800, st))
        for m in lst:
            ot = int(pd.Timestamp(m['open_time']).timestamp()) if m.get('open_time') else 0
            cs = sorted([c for c in got.get(m['ticker'], []) if ot <= c['ts'] < st], key=lambda c: c['ts'])
            c = cs[-1] if cs else None
            bid = float(c['bid']) if c and c['bid'] is not None else np.nan; ask = float(c['ask']) if c and c['ask'] is not None else np.nan
            rows.append(dict(series=s, fam=s.replace('KXNCAAMB', ''), ticker=m['ticker'], event_ticker=ev, game_id=k[1], start_utc=str(S), day=day,
                             in_window=day <= '2026-11-27', result=m['result'], yes_sub_title=m.get('yes_sub_title'), floor_strike=m.get('floor_strike'),
                             last_candle_end=(c or {}).get('ts'), yes_bid=bid, yes_ask=ask, volume=float(c['vol']) if c and c['vol'] is not None else np.nan))
P = pd.DataFrame(rows); P.to_parquet(os.path.join(H, 'exp54_ncaab_1h_tt_last.parquet'), index=False)
W = P[P.in_window].copy(); W['two'] = (W.yes_bid > 0) & (W.yes_bid <= W.yes_ask) & (W.yes_ask < 1); W['sp'] = (W.yes_ask - W.yes_bid) * 100
OUT = dict(n_rows_parquet=len(P), parquet_days=[P.day.min(), P.day.max()] if len(P) else None, unmatched_events=unmatched, liquidity={}, table={})
for f in sorted(W.fam.unique()):
    x = W[W.fam == f]; t = x[x.two]
    OUT['liquidity'][f] = dict(n=len(x), n_games=int(x.game_id.nunique()), share_last_candle=round(float(x.last_candle_end.notna().mean()), 3), share_two_sided=round(float(x.two.mean()), 3),
                               median_spread_c=float(t.sp.median()) if len(t) else None, share_vol_pos=round(float((x.volume > 0).mean()), 3),
                               usable=round(float((x.two & (x.sp <= 6) & (x.volume > 0)).mean()), 3), date_min=x.day.min(), date_max=x.day.max(), n_days=int(x.day.nunique()))
S = []
for t in W[W.two].itertuples(index=False):
    yv = 1.0 if t.result == 'yes' else 0.0
    for side, a, y in (('yes', round(float(t.yes_ask), 4), yv), ('no', round(1 - float(t.yes_bid), 4), 1 - yv)):
        S.append(dict(fam=t.fam, game_id=t.game_id, day=t.day, side=side, a=a, y=y, r=(y - a - math.ceil(round(7 * a * (1 - a), 6)) / 100) * 100))
S = pd.DataFrame(S)
def cell(x):
    if len(x) < 2: return dict(n=len(x))
    g = x.groupby('game_id').r.agg(['sum', 'count']); Su, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(71)
    o = np.sort([(lambda i: Su[i].sum() / N[i].sum())(rng.integers(0, len(Su), len(Su))) for _ in range(2000)]); nd = int(x.day.nunique())
    return dict(n=len(x), n_games=int(x.game_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x.r.mean()), 2),
                ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2), date_min=x.day.min(), date_max=x.day.max(), n_days=nd,
                flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok', reported_positive=bool(o[200] > 0 and nd >= 14))
B = [(0.05, 0.50), (0.50, 0.70), (0.70, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 0.99)]
if len(S):
    for f in sorted(S.fam.unique()):
        x = S[S.fam == f]; OUT['table'][f] = dict(all=cell(x[(x.a >= 0.05) & (x.a <= 0.99)]))
        for lo, hi in B: OUT['table'][f][f'{lo:.2f}-{hi:.2f}'] = cell(x[(x.a >= lo) & ((x.a < hi) if hi < 0.99 else (x.a <= hi))])
OUT['reported_positive'] = [f'{f}|{b}' for f, v in OUT['table'].items() for b, c in v.items() if c.get('reported_positive')]
json.dump(OUT, open(os.path.join(H, 'exp54_idea71_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
