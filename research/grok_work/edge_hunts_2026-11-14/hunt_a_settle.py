"""Read-only public Kalshi API: settle own-player tickers in hunt_a_events.json."""
import json, time, urllib.request
API='https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(u, timeout=30) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(1.5*(i+1))
    raise err
raw=json.load(open('/tmp/hunt_a_raw.json'))
evs=sorted({'-'.join(t.split('-')[:2]) for e in raw for t in e['own']})
print('kalshi events',len(evs))
res={}; meta={}
for ev in evs:
    cur=''
    while True:
        j=get(f'{API}/markets?event_ticker={ev}&limit=1000'+(f'&cursor={cur}' if cur else ''))
        for m in j.get('markets',[]):
            res[m['ticker']]=m.get('result'); meta[m['ticker']]=dict(status=m.get('status'),result=m.get('result'),close_time=m.get('close_time'),settlement_value=m.get('settlement_value_dollars'))
        cur=j.get('cursor')
        if not cur or not j.get('markets'): break
    time.sleep(0.1)
json.dump(res,open('hunt_a_settlements.json','w'))
json.dump(meta,open('hunt_a_settlement_meta.json','w'))
import collections; print(len(res), collections.Counter(res.values()))
