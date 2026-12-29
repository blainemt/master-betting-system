#!/usr/bin/env python3
"""leg_selection_ingest_periods.py — incremental ingest of NBA/NHL halves/quarters/periods settled history from the PUBLIC Kalshi API (unauthenticated GET only, read-only, no orders/RFQs)
into leg_selection_grid_data/periods/ in the exp43_cache schema (snapshots.json + mk_<SERIES>.json), so leg_selection_grid.py auto-loads it.
Price scored: the last hourly candle bid/ask at S-2h (game start minus 2h from ESPN scoreboards), same as Exp 43/87; a market needs 0 < bid <= ask < 1 and open_time before S-2h.  NOT last traded price.  Markets with no candle at S-2h are skipped (listed in no_candle).
Idempotent: reruns only fetch tickers not yet in snapshots/no_candle; settled markets from Nov 6 2026 on.  College series (NCAAMB/NCAAWB) are NOT ingested here (ESPN code matching differs; NCAAB Specialist's cells).
Usage: python3 leg_selection_ingest_periods.py [max_days_back]   (default: all days from 2026-11-06 to yesterday PT)"""
import os, sys, json, time, datetime as dt, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(H, 'leg_selection_grid_data', 'periods'); os.makedirs(O, exist_ok=True); E37 = os.path.join(H, 'exp37_cache')
B = 'https://api.elections.kalshi.com/trade-api/v2'; MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
MAP = {'GS': 'GSW', 'NO': 'NOP', 'SA': 'SAS', 'NY': 'NYK', 'UTAH': 'UTA', 'WSH': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
NBA = ['1H', '2H', '1Q', '2Q', '3Q', '4Q', '1HSPREAD', '1HTOTAL', '1HTEAMTOTAL', '2HSPREAD', '2HTOTAL'] + [f'{q}Q{k}' for q in '1234' for k in ('SPREAD', 'TOTAL')]
NHL = ['1P', '2P', '3P'] + [f'{p}P{k}' for p in '123' for k in ('TOTAL', 'SPREAD')]
SERIES = [('nba', f'KXNBA{x}') for x in NBA] + [('nhl', f'KXNHL{x}') for x in NHL]
ESPN = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            if i >= 3: raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i >= 3: raise
            time.sleep(2 * (i + 1))
    raise RuntimeError('429 persisted ' + u)
def ev_date(ev): s = ev.split('-')[1]; return dt.date(2000 + int(s[:2]), MON[s[2:5]], int(s[5:7])), s[7:]
def espn_games(lg, d):
    out = []
    for dd in (d - dt.timedelta(days=1), d, d + dt.timedelta(days=1)):
        f = os.path.join(E37, f'espn_{lg.upper()}_{dd:%Y%m%d}.json')
        if not os.path.exists(f):
            f = os.path.join(O, f'espn_{lg.upper()}_{dd:%Y%m%d}.json')
            if not os.path.exists(f):
                try:
                    j = get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[lg]}/scoreboard?dates={dd:%Y%m%d}&limit=200'); time.sleep(0.3)
                    gs = []
                    for e in j.get('events', []):
                        cp = e['competitions'][0]['competitors']; hm = [c for c in cp if c['homeAway'] == 'home'][0]['team']['abbreviation']; aw = [c for c in cp if c['homeAway'] == 'away'][0]['team']['abbreviation']; gs.append(dict(id=e['id'], date=e['date'], home=hm, away=aw))
                    json.dump(gs, open(f, 'w'))
                except Exception: continue
        out += json.load(open(f))
    return out
def start_of(lg, ev):
    d, suf = ev_date(ev); best = None
    for g in espn_games(lg, d):
        aw = {g['away'], MAP.get(g['away'], g['away'])}; hm = {g['home'], MAP.get(g['home'], g['home'])}
        if any(suf == a + h for a in aw for h in hm):
            S = dt.datetime.fromisoformat(g['date'].replace('Z', '+00:00')); loc = (S - dt.timedelta(hours=8)).date()
            if abs((loc - d).days) <= 1 and (best is None or abs((loc - d).days) < abs((best[1] - d).days)): best = (S, loc)
    return best[0] if best else None
def main():
    sf = os.path.join(O, 'snapshots.json'); st = json.load(open(sf)) if os.path.exists(sf) else dict(snaps={}, no_candle=[], unmatched_events=[], n_games_planned=0)
    a0 = int(dt.datetime(2026, 11, 5, tzinfo=dt.timezone.utc).timestamp()); today = (dt.datetime.utcnow() - dt.timedelta(hours=8)).date(); plan = {}
    for lg, s in SERIES:
        mkf = os.path.join(O, f'mk_{s}.json'); old = {m['ticker']: m for m in json.load(open(mkf))} if os.path.exists(mkf) else {}; cur = ''; new = {}
        for _ in range(6):
            d = get(f'{B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a0}' + (f'&cursor={cur}' if cur else '')); time.sleep(0.35)
            for m in d['markets']: new[m['ticker']] = {k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'close_time', 'result', 'settlement_value_dollars', 'status', 'floor_strike')}
            cur = d.get('cursor')
            if not cur or not d['markets']: break
        old.update(new); json.dump(list(old.values()), open(mkf, 'w')); print(s, len(old), file=sys.stderr, flush=True)
        for t, m in old.items():
            try: dd, _ = ev_date(m['event_ticker'])
            except Exception: continue
            if dd < dt.date(2026, 11, 6) or dd >= today or m.get('status') != 'finalized' or t in st['snaps'] or t in st['no_candle']: continue
            plan.setdefault((lg, m['event_ticker']), []).append(m)
    games = {}
    for (lg, ev), lst in plan.items(): games.setdefault((lg, ev.split('-')[1]), []).extend(lst)
    print('events to process', len(plan), 'games', len(games), file=sys.stderr, flush=True); n = 0
    for (lg, gk), lst in sorted(games.items()):
        S = start_of(lg, lst[0]['event_ticker'])
        if S is None:
            if gk not in st['unmatched_events']: st['unmatched_events'].append(gk)
            continue
        T = int((S - dt.timedelta(hours=2)).timestamp()); a = T - 3 * 3600
        tick = sorted(m['ticker'] for m in lst if m.get('open_time') and dt.datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp() < T)
        for t in set(m['ticker'] for m in lst) - set(tick): st['no_candle'].append(t)
        for i in range(0, len(tick), 100):
            d = get(f'{B}/markets/candlesticks?market_tickers={",".join(tick[i:i + 100])}&start_ts={a}&end_ts={T}&period_interval=60'); time.sleep(0.4)
            got = set()
            for m in d.get('markets', []):
                cs = [{'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars')} for c in m.get('candlesticks', [])]
                cs = [c for c in cs if c['ts'] <= T]
                if cs: st['snaps'][m['market_ticker']] = dict(T=T, S=int(S.timestamp()), c=max(cs, key=lambda c: c['ts'])); got.add(m['market_ticker'])
            for t in tick[i:i + 100]:
                if t not in got: st['no_candle'].append(t)
        n += 1
        if n % 20 == 0: json.dump(st, open(sf, 'w')); print('games', n, len(st['snaps']), file=sys.stderr, flush=True)
    st['n_games_planned'] = st.get('n_games_planned', 0) + n; json.dump(st, open(sf, 'w')); print('done', len(st['snaps']), 'snaps; unmatched events', len(st['unmatched_events']), file=sys.stderr, flush=True)
if __name__ == '__main__': main()
