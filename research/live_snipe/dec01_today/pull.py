import json,sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'
out=[]
for ser in ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASPREAD','KXNBATOTAL','KXNBAGAME']:
    cur=''
    while True:
        s,j=kq.req('GET',P+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
        ms=j.get('markets',[]); out+=[m for m in ms if '-26DEC01' in m['event_ticker']]
        cur=j.get('cursor')
        if not cur or not ms: break
json.dump(out,open('mkts.json','w'))
from collections import Counter
print(len(out)); print(Counter((m['event_ticker'].split('-')[0],m['event_ticker'].split('-')[1][7:]) for m in out))
