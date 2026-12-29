import json,sys
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
G=['ATLNYK','DENTOR','NOPPOR','ORLDET','LACGSW','MINSAC']
SER=['KXNBASPREAD','KXNBATOTAL','KXNBAGAME','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT']
out=[]
def get(ev):
    s,j=kq.req('GET',P+f'/markets?event_ticker={ev}&limit=200'); return j.get('markets',[])
for g in G:
    for ser in SER: out+=get(f'{ser}-26NOV29{g}')
for ser in ['KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLPASSYDS','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL']: out+=get(f'{ser}-26NOV29LVCLE')
json.dump(out,open('mkts.json','w'))
from collections import Counter
print(len(out),Counter(m['event_ticker'].split('-')[0] for m in out),Counter(m['status'] for m in out))
