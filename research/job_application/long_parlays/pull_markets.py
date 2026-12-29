"""Read-only: fetch combo market objects (mve_selected_legs) for every API-filled combo ticker."""
import sys, json, time, os
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
from kq import req
d = json.load(open('raw/portfolio_pull.json')); h = json.load(open('raw/portfolio_hist_pull.json'))
tick = sorted({x['ticker'] for x in d['fills'] + h['hist_fills'] if x['ticker'].startswith('KXMVE')})
cache = json.load(open('raw/combo_markets.json')) if os.path.exists('raw/combo_markets.json') else {}
for t in tick:
    if t in cache and 'market' in cache[t]: continue
    s, m = req('GET', f'/trade-api/v2/markets/{t}')
    if s != 200:
        s, m = req('GET', f'/trade-api/v2/historical/markets/{t}')
    cache[t] = m if s == 200 else {'err': s, 'body': m}
    time.sleep(0.05)
json.dump(cache, open('raw/combo_markets.json', 'w'))
print(len(cache), sum('market' in v for v in cache.values()))
