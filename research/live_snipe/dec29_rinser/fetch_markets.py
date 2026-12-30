import sys, json
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
import kq
out = {}
for series in ['KXNCAAMBGAME', 'KXNCAAMBSPREAD']:
    ms = []; cursor = ''
    while True:
        path = '/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000' % series + (('&cursor=' + cursor) if cursor else '')
        s, b = kq.req('GET', path)
        if s != 200:
            print(series, s, str(b)[:300]); break
        ms += b.get('markets', [])
        cursor = b.get('cursor')
        if not cursor: break
    out[series] = ms
    print(series, len(ms), 'open')
json.dump(out, open('/workspace/master-betting/research/live_snipe/dec29_rinser/open_markets.json', 'w'))
s, b = kq.req('GET', '/trade-api/v2/portfolio/balance')
print('balance', s, b.get('balance_dollars'), b.get('balance'))
