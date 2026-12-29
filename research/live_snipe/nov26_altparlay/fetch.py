import json,urllib.request,time,urllib.parse
B='https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json'}),timeout=30))
        except Exception as e: time.sleep(2); err=e
    raise err
S=['KXNFLPASSYDS','KXNFLRSHYDS','KXNFLRECYDS','KXNFLREC','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNHLPTS','KXNHLSOG','KXNHLSHOTS','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL']
out=[]
for s in S:
    cur=None;n=0
    while True:
        q=dict(series_ticker=s,status='open',limit=1000)
        if cur:q['cursor']=cur
        d=get(B+'/markets?'+urllib.parse.urlencode(q))
        for m in d.get('markets',[]):
            if any(x in m['event_ticker'] for x in ('-26NOV26','-25NOV26')): out.append(m);n+=1
        cur=d.get('cursor')
        if not cur or not d.get('markets'):break
    print(s,n,flush=True)
json.dump(out,open('markets_raw.json','w'))
print(len(out))
