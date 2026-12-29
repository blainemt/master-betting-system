"""Read-only Kalshi pulls: fills, settlements, orders (all GET). Saves to raw/."""
import sys, json, time, urllib.parse
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
from kq import req
def paged(path, key, extra=''):
    out, cur = [], None
    while True:
        q = f'{path}?limit=200{extra}' + (f'&cursor={urllib.parse.quote(cur)}' if cur else '')
        s, d = req('GET', q)
        if s != 200: print('ERR', q, s, d); break
        out += d.get(key, []); cur = d.get('cursor')
        if not cur or not d.get(key): break
        time.sleep(0.1)
    return out
res = {}
for sub in ['', '&subaccount=0', '&subaccount=1']:
    res['fills'+sub] = paged('/trade-api/v2/portfolio/fills', 'fills', sub)
    res['settlements'+sub] = paged('/trade-api/v2/portfolio/settlements', 'settlements', sub)
    print(sub, len(res['fills'+sub]), len(res['settlements'+sub]))
json.dump(res, open('raw/portfolio_pull.json', 'w'))
# historical (pre-cutoff) archive
res2 = {'hist_fills': paged('/trade-api/v2/historical/fills', 'fills'),
        'hist_settlements': [], 'cutoff': req('GET', '/trade-api/v2/historical/cutoff')[1]}
s, d = req('GET', '/trade-api/v2/historical/settlements?limit=5'); print('hist settlements probe', s, str(d)[:200])
if s == 200: res2['hist_settlements'] = paged('/trade-api/v2/historical/settlements', 'settlements')
print('hist', len(res2['hist_fills']), len(res2['hist_settlements']))
json.dump(res2, open('raw/portfolio_hist_pull.json', 'w'))
