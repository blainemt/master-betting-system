import sys, json, collections
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
import kq
SERIES = ['KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL',
          'KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT','KXNBA3PTPROT',
          'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL','KXNHLPTSPROT','KXNHLASTPROT','KXNHLGOALPROT','KXNHLSAVEPROT']
out = {}
for s_ in SERIES:
    ms = []; cur = ''
    while True:
        s, b = kq.req('GET', '/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000' % s_ + (('&cursor=' + cur) if cur else ''))
        if s != 200:
            print(s_, 'ERR', s, str(b)[:200]); break
        ms += b.get('markets', []); cur = b.get('cursor')
        if not cur: break
    today = [m for m in ms if '26DEC29' in m.get('event_ticker', '')]
    out[s_] = today
    print(s_, 'open', len(ms), 'today', len(today))
json.dump(out, open('/workspace/master-betting/research/live_snipe/dec29_retry/pool_markets.json', 'w'))
