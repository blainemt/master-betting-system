"""R5: fetch hourly candles [start-3h, start] per ticker (public GET /historical/markets/{t}/candlesticks), seeded order, resumable. Waits for R4's fetch to exit."""
import json, os, time, subprocess, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache'); B = 'https://api.elections.kalshi.com/trade-api/v2'
U = json.load(open(os.path.join(C, 'universe.json')))
while subprocess.run(['pgrep', '-f', 'r4_props_hist_2526/build_and_fetch|build_and_fetch.py'], capture_output=True).stdout.strip(): time.sleep(20)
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
    d = get(f"{B}/historical/markets/{r['ticker']}/candlesticks?start_ts={r['start_ts'] - 3 * 3600}&end_ts={r['start_ts']}&period_interval=60")
    if d == 'ERR': return
    cs = [] if not isinstance(d, dict) else [dict(ts=c['end_period_ts'], bid=(c.get('yes_bid') or {}).get('close'), ask=(c.get('yes_ask') or {}).get('close')) for c in d.get('candlesticks', [])]
    with lock:
        with open(OUT, 'a') as f: f.write(json.dumps(dict(ticker=r['ticker'], c=cs)) + '\n')
    time.sleep(0.25)
with ThreadPoolExecutor(12) as ex: list(ex.map(one, U))
print('done', flush=True)
