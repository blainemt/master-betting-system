"""R4: map prop events to ESPN starts, seeded-shuffle tickers, fetch hourly candles [start-3h, start] per ticker (public GET, read-only).
Waits until R1's candle fetchers have exited. Appends to cache/candles.jsonl (resumable)."""
import json, os, glob, time, datetime as dt, subprocess, threading, urllib.request, urllib.error, random
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache'); B = 'https://api.elections.kalshi.com/trade-api/v2'
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
AL = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
idx = {}
for f in glob.glob(os.path.join(C, 'espn', '*.json')):
    lg = os.path.basename(f)[:3]
    for e in json.load(open(f)):
        t = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00')); d = (t - dt.timedelta(hours=5)).date()
        for a in {e['away'], AL.get(e['away'], e['away'])}:
            for h in {e['home'], AL.get(e['home'], e['home'])}: idx[(lg, d, a + h)] = int(t.timestamp())
U = []; un = 0
for f in sorted(glob.glob(os.path.join(C, 'hist_mk_*.json'))):
    s = os.path.basename(f)[8:-5]; lg = 'nba' if s.startswith('KXNBA') else 'nhl'
    if s not in ('KXNBAPTS', 'KXNBA3PT', 'KXNBAREB', 'KXNBAAST', 'KXNHLPTS'): continue
    for m in json.load(open(f)):
        p = m['event_ticker'].split('-')[1]
        try: d = dt.date(2000 + int(p[:2]), MON[p[2:5]], int(p[5:7]))
        except Exception: continue
        st = idx.get((lg, d, p[7:]))
        if st is None: un += 1; continue
        U.append(dict(ticker=m['ticker'], series=s, event=m['event_ticker'], start_ts=st, date=str(d), result=m.get('result'), strike=m.get('floor_strike')))
json.dump(U, open(os.path.join(C, 'universe.json'), 'w')); print('universe', len(U), 'unmatched', un, flush=True)
random.Random(20261203).shuffle(U)
while subprocess.run(['pgrep', '-f', 'r1_mainlines_2526/fetch_candles|fetch_candles.py'], capture_output=True).stdout.strip(): time.sleep(30)
OUT = os.path.join(C, 'candles.jsonl'); lock = threading.Lock(); done = set()
if os.path.exists(OUT): done = {json.loads(l)['ticker'] for l in open(OUT) if l.strip()}
U = [u for u in U if u['ticker'] not in done]; print('todo', len(U), flush=True)
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(1.5 * (i + 1))
        except Exception: time.sleep(1.5 * (i + 1))
    return 'ERR'
def one(r):
    q = f"?start_ts={r['start_ts'] - 3 * 3600}&end_ts={r['start_ts']}&period_interval=60"
    d = get(f"{B}/historical/markets/{r['ticker']}/candlesticks" + q)
    if d == 'ERR': return
    cs = [] if not isinstance(d, dict) else [dict(ts=c['end_period_ts'], bid=(c.get('yes_bid') or {}).get('close'), ask=(c.get('yes_ask') or {}).get('close')) for c in d.get('candlesticks', [])]
    with lock:
        with open(OUT, 'a') as f: f.write(json.dumps(dict(ticker=r['ticker'], c=cs)) + '\n')
    time.sleep(0.25)
with ThreadPoolExecutor(12) as ex: list(ex.map(one, U))
print('done', flush=True)
