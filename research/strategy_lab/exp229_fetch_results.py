"""Exp 228: Kalshi public unauthenticated GET /markets?event_ticker=... (read-only) -> results cache. Resumable."""
import json, os, time, urllib.request, concurrent.futures as cf
H=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(H,'exp228_data','event_results.jsonl')
d=json.load(open(os.path.join(H,'exp228_data','neartip_snapshots.json')))['legs']
ev=sorted({r['kalshi_event'] for r in d for b,a in ((r['yes_bid'],r['yes_ask']),(r['no_bid'],r['no_ask'])) if b is not None and a is not None and 0<b<a<1 and (a+b)/2>=0.75})
done=set()
if os.path.exists(OUT):
    for l in open(OUT): done.add(json.loads(l)['event'])
todo=[e for e in ev if e not in done]; print('events',len(ev),'todo',len(todo),flush=True)
def get(e):
    url=f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={e}&limit=1000'
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json'}),timeout=20) as r:
                ms=json.load(r).get('markets',[])
            return dict(event=e,markets={m['ticker']:dict(status=m.get('status'),result=m.get('result')) for m in ms})
        except Exception as x:
            err=str(x)[:100]; time.sleep(2*(k+1))
    return dict(event=e,error=err)
with open(OUT,'a') as f, cf.ThreadPoolExecutor(4) as ex:
    for i,r in enumerate(ex.map(get,todo)):
        f.write(json.dumps(r)+'\n')
        if i%200==0: print(i,flush=True); f.flush()
print('done')
