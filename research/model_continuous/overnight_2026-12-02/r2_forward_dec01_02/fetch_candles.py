"""R2 candles: batch GET /markets/candlesticks (<=100 tickers, hourly, [start-3h, start]) per event. Read-only."""
import json, os, glob, time, urllib.request, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache'); B = 'https://api.elections.kalshi.com/trade-api/v2'
MON = dict(NOV=11, DEC=12)
AL = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except Exception as e: err = e; time.sleep(2 * (i + 1))
    raise err
es = json.load(open(os.path.join(C, 'espn_all.json')))
def norm(x): return AL.get(x, x)
idx = {}
for e in es:
    t = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00')); d_et = (t - dt.timedelta(hours=5)).date()
    for a in {e['away'], norm(e['away'])}:
        for h in {e['home'], norm(e['home'])}: idx[(e['lg'], d_et, a + h)] = (int(t.timestamp()), e['status'], e['id'])
ev_start = {}; tick = {}
for f in glob.glob(os.path.join(C, 'mk_*.json')):
    s = os.path.basename(f)[3:-5]; lg = 'nba' if s.startswith('KXNBA') else 'nhl'
    for m in json.load(open(f)):
        p = m['event_ticker'].split('-')[1]
        try: d = dt.date(2000 + int(p[:2]), MON[p[2:5]], int(p[5:7]))
        except Exception: continue
        k = (lg, d, p[7:])
        if k not in idx:
            # try alias expansion on Kalshi side
            continue
        ev_start[m['event_ticker']] = idx[k]; tick.setdefault(m['event_ticker'], []).append(m['ticker'])
print('events matched', len(ev_start), 'tickers', sum(map(len, tick.values())))
json.dump({k: v for k, v in ev_start.items()}, open(os.path.join(C, 'event_start.json'), 'w'))
out = os.path.join(C, 'candles.json'); res = json.load(open(out)) if os.path.exists(out) else {}
for ev, ts in tick.items():
    st = ev_start[ev][0]; todo = [t for t in ts if t not in res]
    for i in range(0, len(todo), 100):
        ch = todo[i:i + 100]
        d = get(f'{B}/markets/candlesticks?market_tickers={",".join(ch)}&start_ts={st - 3 * 3600}&end_ts={st}&period_interval=60'); time.sleep(0.3)
        got = {m['market_ticker']: [dict(ts=c['end_period_ts'], bid=(c.get('yes_bid') or {}).get('close_dollars') or (c.get('yes_bid') or {}).get('close'),
                                         ask=(c.get('yes_ask') or {}).get('close_dollars') or (c.get('yes_ask') or {}).get('close')) for c in m.get('candlesticks', [])] for m in d.get('markets', [])}
        for t in ch: res[t] = got.get(t, [])
json.dump(res, open(out, 'w')); print('candles', len(res), 'nonempty', sum(1 for v in res.values() if v))
