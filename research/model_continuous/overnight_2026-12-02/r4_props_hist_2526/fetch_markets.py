"""R1 fetch step 1: Kalshi public GET /historical/markets for NBA/NHL main-line series (read-only, no auth).
Outcomes are cached, not analysed here."""
import json, os, time, urllib.request, sys
B = 'https://api.elections.kalshi.com/trade-api/v2'
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
def get(u):
    err = None
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except Exception as e: err = e; time.sleep(2 * (i + 1))
    raise err
KEEP = ('id','ticker','event_ticker','floor_strike','strike_type','result','status','settlement_value_dollars','yes_sub_title','no_sub_title','occurrence_datetime','expected_expiration_time','open_time','close_time','custom_strike','title')
for s in sys.argv[1:]:
    f = os.path.join(C, f'hist_mk_{s}.json')
    if os.path.exists(f): print(s, 'cached'); continue
    out, cur = [], ''
    while True:
        d = get(f'{B}/historical/markets?series_ticker={s}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in KEEP} for m in d.get('markets', [])]; cur = d.get('cursor')
        if not cur or not d.get('markets'): break
        time.sleep(0.2)
    json.dump(out, open(f, 'w')); print(s, len(out), flush=True)
