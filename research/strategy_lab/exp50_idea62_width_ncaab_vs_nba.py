#!/usr/bin/env python3
"""Exp 50 = Ideas Bot IDEA-62: is the NCAAB Kalshi bid-ask wider / less usable than the NBA's? QUOTE-ONLY (no outcomes used). PAPER.
Overlap note: MR's cbb_track REPORT gives CBB-only liquidity (two-sided %, median spread, volume>0); it has no same-window NBA comparison.
Network: public unauthenticated Kalshi GETs (settled market lists + hourly candlesticks) for KXNBAGAME/KXNBASPREAD/KXNBATOTAL only, paced.
Sources (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (CBB), exp37_cache/espn_NBA_*.json (NBA starts),
research/listing_times/api_summary.json (2026-11-25 01:52 PT live snapshot, part a). Cache: exp50_cache/ (not committed).

PREREG (declared before computing; ONE look; nothing about results is read):
 Window: scheduled start 2026-11-01T00:00 PT .. 2026-11-28T19:00Z, both leagues. Families GAME / SPREAD / TOTAL.
 CBB rows: parquet horizon == 'last', tier 'live'. NBA rows: same 'last' definition as college_pregame/candles.py: the latest hourly candle
   with open_time <= end < scheduled start (NBA start = ESPN date; match event suffix to away+home codes with the Exp 43 team map);
   candles requested for [start-24h, start] (a market with no candle in that window counts as 'no last candle').
 Per row: two_sided = 0 < bid <= ask < 1; spread_c = (ask - bid)*100 if two-sided; usable = two_sided AND spread_c <= 6 AND candle volume > 0
   (candles carry no size; volume>0 is IDEA-62's stated proxy).
 Metrics by league x family: share two-sided, median and mean spread_c, share usable; game-cluster bootstrap B=2000 seed 62 95% CI for
   mean spread and usable share; Delta(NCAAB - NBA) usable share with independent game-cluster bootstraps. IDEA-56 labels per cell.
 Part (a): tabulate api_summary live_liquidity pct_spread_le_6c_and_size_ge_10 and median spread by league x family x age (as stored;
   no CI possible from the summary).
"""
import os, sys, json, time, hashlib, datetime as dt, urllib.request, urllib.error
import numpy as np, pandas as pd
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp50_cache'); os.makedirs(C, exist_ok=True)
NS = ['KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL']; T0 = pd.Timestamp('2026-11-01T00:00', tz='America/Los_Angeles'); T1 = pd.Timestamp('2026-11-28T19:00Z')
def markets(s):
    f = os.path.join(C, f'mk_{s}.json')
    if os.path.exists(f): return json.load(open(f))
    a = int(dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc).timestamp()); out = []; cur = ''
    while True:
        d = E.get(f'{E.B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a}' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'status')} for m in d['markets']]; cur = d.get('cursor'); time.sleep(0.35)
        if not cur or not d['markets']: break
    json.dump(out, open(f, 'w')); return out
def candles(tickers, a, b):
    f = os.path.join(C, f'cb_{a}_{hashlib.sha1(",".join(tickers).encode()).hexdigest()[:16]}.json')
    if os.path.exists(f): return json.load(open(f))
    d = E.get(f'{E.B}/markets/candlesticks?market_tickers={",".join(tickers)}&start_ts={a}&end_ts={b}&period_interval=60'); time.sleep(0.4)
    out = {m['market_ticker']: [{'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars'),
                                  'vol': c.get('volume_fp', c.get('volume'))} for c in m.get('candlesticks', [])] for m in d.get('markets', [])}
    json.dump(out, open(f, 'w')); return out
def nba_rows():
    plan = {}
    for s in NS:
        for m in markets(s):
            try: d, _ = E.ev_date(m['event_ticker'])
            except Exception: continue
            if dt.date(2026, 10, 31) <= d <= dt.date(2026, 11, 29): plan.setdefault(m['event_ticker'].split('-')[1], []).append((s, m))
    rows, unmatched = [], 0
    for seg, lst in sorted(plan.items()):
        S = E.start_of('nba', lst[0][1]['event_ticker'])
        if S is None: unmatched += 1; continue
        if not (T0 <= pd.Timestamp(S) <= T1): continue
        st = int(S.timestamp()); tick = sorted(m['ticker'] for _, m in lst)
        ot = {m['ticker']: int(pd.Timestamp(m['open_time']).timestamp()) for _, m in lst if m.get('open_time')}
        fam = {m['ticker']: s.replace('KXNBA', '') for s, m in lst}
        got = {}
        for i in range(0, len(tick), 100): got.update(candles(tick[i:i + 100], st - 86400, st))
        for t in tick:
            cs = [c for c in got.get(t, []) if ot.get(t, 0) <= c['ts'] < st]
            day = str(pd.Timestamp(S).tz_convert('America/Los_Angeles').date())
            if not cs: rows.append(dict(lg='NBA', fam=fam[t], game=seg, day=day, has=False)); continue
            c = max(cs, key=lambda c: c['ts']); rows.append(dict(lg='NBA', fam=fam[t], game=seg, day=day, has=True, bid=c['bid'], ask=c['ask'], vol=c['vol']))
    return pd.DataFrame(rows), unmatched
def cbb_rows():
    P = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
    P = P[P.series.isin(['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL']) & (P.horizon == 'last') & (P.tier == 'live')].copy()
    P['st'] = pd.to_datetime(P.scheduled_start_utc, utc=True); P = P[(P.st >= T0) & (P.st <= T1)]
    return pd.DataFrame(dict(lg='NCAAB', fam=P.series.str.replace('KXNCAAMB', ''), game=P.game_id.astype(str), day=P.st.dt.tz_convert('America/Los_Angeles').dt.date.astype(str),
                             has=True, bid=P.yes_bid, ask=P.yes_ask, vol=P.volume))
def boot(x, col, seed=62):
    g = x.groupby('game')[col].agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(seed)
    o = np.array([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); return float(S.sum() / N.sum()), o
def main():
    nb, unm = nba_rows(); D = pd.concat([nb, cbb_rows()], ignore_index=True)
    for c in ('bid', 'ask', 'vol'): D[c] = pd.to_numeric(D[c], errors='coerce')
    D['two'] = D.has & (D.bid > 0) & (D.bid <= D.ask) & (D.ask < 1); D['spr'] = np.where(D.two, (D.ask - D.bid) * 100, np.nan)
    D['usable'] = (D.two & (D.spr <= 6.0001) & (D.vol > 0)).astype(float)
    OUT = dict(nba_unmatched_events=unm); boots = {}
    for lg in ('NBA', 'NCAAB'):
        for fam in ('GAME', 'SPREAD', 'TOTAL'):
            x = D[(D.lg == lg) & (D.fam == fam)]
            if not len(x): OUT[f'{lg}|{fam}'] = dict(n=0); continue
            u, uo = boot(x, 'usable'); xs = x[x.two]; m, mo = boot(xs, 'spr') if len(xs) else (float('nan'), np.array([np.nan]))
            boots[(lg, fam)] = uo; dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
            OUT[f'{lg}|{fam}'] = dict(n=len(x), n_games=int(x.game.nunique()), share_with_last_candle=round(float(x.has.mean()), 3), share_two_sided=round(float(x.two.mean()), 3),
                                     median_spread_c=round(float(xs.spr.median()), 2) if len(xs) else None, mean_spread_c=round(m, 2),
                                     mean_spread_ci95=[round(float(np.percentile(mo, 2.5)), 2), round(float(np.percentile(mo, 97.5)), 2)],
                                     share_vol_pos=round(float((x.vol > 0).mean()), 3), usable_share=round(u, 3),
                                     usable_ci95=[round(float(np.percentile(uo, 2.5)), 3), round(float(np.percentile(uo, 97.5)), 3)],
                                     date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
    for fam in ('GAME', 'SPREAD', 'TOTAL'):
        if ('NBA', fam) in boots and ('NCAAB', fam) in boots:
            dlt = boots[('NCAAB', fam)] - boots[('NBA', fam)]
            OUT[f'delta_usable_NCAAB_minus_NBA|{fam}'] = dict(delta=round(OUT[f'NCAAB|{fam}']['usable_share'] - OUT[f'NBA|{fam}']['usable_share'], 3),
                                                              ci95=[round(float(np.percentile(dlt, 2.5)), 3), round(float(np.percentile(dlt, 97.5)), 3)])
    ll = json.load(open(os.path.join(R, 'research/listing_times/api_summary.json')))
    OUT['part_a_listing_snapshot'] = dict(generated_pt=ll.get('generated_pt'), cells={k: dict(n=v.get('n'), median_spread_c=(v.get('spread_cents') or {}).get('median'),
                                          pct_usable=v.get('pct_spread_le_6c_and_size_ge_10')) for k, v in ll['live_liquidity'].items() if k.split('|')[0] in ('NBA', 'NCAAB', 'CBB', 'NCAAMB')})
    json.dump(OUT, open(os.path.join(H, 'exp50_idea62_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
if __name__ == '__main__':
    main()
