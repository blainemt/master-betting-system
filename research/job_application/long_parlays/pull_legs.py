"""Read-only: fetch every leg market of every 30+ leg combo the account bought (result, status, title)."""
import sys, json, time, os
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
from kq import req
cm = json.load(open('raw/combo_markets.json'))
legs = sorted({l['market_ticker'] for v in cm.values() for l in (v['market'].get('mve_selected_legs') or [])
               if len(v['market'].get('mve_selected_legs') or []) >= 30})
cache = json.load(open('raw/leg_markets.json')) if os.path.exists('raw/leg_markets.json') else {}
print('legs', len(legs), 'cached', len(cache))
KEEP = ['status', 'result', 'title', 'yes_sub_title', 'no_sub_title', 'event_ticker', 'expiration_value',
        'close_time', 'expected_expiration_time', 'settlement_ts', 'floor_strike', 'last_price_dollars']
for i, t in enumerate(legs):
    if t in cache and 'err' not in cache[t] and cache[t].get('status') in ('finalized', 'settled'): continue
    s, m = req('GET', f'/trade-api/v2/markets/{t}')
    if s != 200: s, m = req('GET', f'/trade-api/v2/historical/markets/{t}')
    cache[t] = {k: m['market'].get(k) for k in KEEP} if s == 200 else {'err': s}
    if i % 200 == 0: json.dump(cache, open('raw/leg_markets.json', 'w')); print(i, flush=True)
    time.sleep(0.03)
json.dump(cache, open('raw/leg_markets.json', 'w'))
import collections
print(collections.Counter((v.get('status'), v.get('result')) for v in cache.values()))
