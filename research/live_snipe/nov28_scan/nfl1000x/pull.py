import json,sys
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
s,b=kq.req('GET',P+'/portfolio/balance'); print('BAL',s,b)
s,o=kq.req('GET',P+'/portfolio/orders?status=resting&limit=100'); print('RESTING',len(o.get('orders') or []))
s,o=kq.req('GET',P+'/portfolio/orders?limit=5'); print([ (x['order_id'][:8],x['ticker'][-12:],x['status']) for x in o.get('orders',[])])
out={}
for ser in ['KXNFLTD','KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS']:
    ms=[];cur=''
    while True:
        s,j=kq.req('GET',P+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
        ms+=j.get('markets') or []; cur=j.get('cursor')
        if not cur or not j.get('markets'): break
    ms=[m for m in ms if '-26NOV29' in m['ticker']]
    out[ser]=ms; print(ser,len(ms),sorted(set(m['event_ticker'] for m in ms)))
json.dump(out,open('mkts.json','w'))
