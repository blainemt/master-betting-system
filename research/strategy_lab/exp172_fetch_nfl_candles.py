"""Exp 172 fetch: public Kalshi GETs only (events + batch candlesticks). No orders/RFQs. Writes exp172_nfl_sides.parquet."""
import json, urllib.request, time, datetime as dt, pandas as pd, os
from concurrent.futures import ThreadPoolExecutor
B = "https://api.elections.kalshi.com/trade-api/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
def get(u, tries=4):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'research'}), timeout=30))
        except Exception as e:
            time.sleep(1.5 * (i + 1)); err = e
    raise err
FAM = {'KXNFLREC': 'receptions', 'KXNFLRECYDS': 'reception_yds', 'KXNFLRSHYDS': 'rush_yds', 'KXNFLPASSYDS': 'pass_yds'}
def do_event(e):
    out = []
    code = e['event_ticker'].split('-')[1]
    ms = [m for m in e.get('markets') or [] if m.get('result') in ('yes', 'no')]
    if not ms: return out
    occ = ms[0]['occurrence_datetime']; kick = int(dt.datetime.fromisoformat(occ.replace('Z', '+00:00')).timestamp()) - 3 * 3600
    for i in range(0, len(ms), 50):
        chunk = ms[i:i + 50]
        r = get(f"{B}/markets/candlesticks?market_tickers={','.join(m['ticker'] for m in chunk)}&start_ts={kick - 6 * 3600}&end_ts={kick}&period_interval=60")
        res = {m['ticker']: m['result'] for m in chunk}
        for mk in r.get('markets', []):
            cs = [c for c in mk['candlesticks'] if c['end_period_ts'] <= kick]
            if not cs: continue
            c = cs[-1]
            yb = c.get('yes_bid', {}).get('close_dollars'); ya = c.get('yes_ask', {}).get('close_dollars')
            if yb is None or ya is None: continue
            out.append(dict(series=e['series_ticker'], fam=FAM[e['series_ticker']], event=e['event_ticker'], game=code[7:], date=code[:7], ticker=mk['market_ticker'],
                            kick=kick, candle_end=c['end_period_ts'], yes_bid=float(yb), yes_ask=float(ya), result=res[mk['market_ticker']]))
    return out
rows = []; todo = []
for s, fam in FAM.items():
    cur = ''
    while True:
        d = get(f"{B}/events?series_ticker={s}&status=settled&limit=200&with_nested_markets=true" + (f"&cursor={cur}" if cur else ''))
        for e in d['events']:
            e['series_ticker'] = s; code = e['event_ticker'].split('-')[1]
            if code[:5] in ('26SEP', '26OCT', '26NOV') or code[:7] in ('26DEC01', '26DEC02'): todo.append(e)
        cur = d.get('cursor')
        if not cur or not d['events']: break
print('events', len(todo), flush=True)
t0 = time.time()
with ThreadPoolExecutor(8) as ex:
    for k, out in enumerate(ex.map(do_event, todo)):
        rows += out
        if k % 50 == 0: print(k, len(rows), round(time.time() - t0), flush=True)
pd.DataFrame(rows).to_parquet(os.path.join(HERE, 'exp172_nfl_sides.parquet'))
print('done', len(rows))
