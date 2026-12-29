import json,sys
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
SER=['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLSHOTS','KXNHLAST','KXNHLGOAL','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLPASSYDS','KXNFLGAME']
out=[]
for ser in SER:
    cur=''
    while True:
        s,j=kq.req('GET',P+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
        ms=j.get('markets',[]); out+=[m for m in ms if '-26NOV30' in m['event_ticker']]
        cur=j.get('cursor')
        if not cur or not ms: break
json.dump(out,open('mkts.json','w'))
from collections import Counter
print(len(out)); print(Counter((m['event_ticker'].split('-')[0],m['event_ticker'].split('-')[1][7:]) for m in out))
