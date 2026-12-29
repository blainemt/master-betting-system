"""Settle all Hunt B tickers via public Kalshi API (read-only), reusing cached results."""
import json, time, urllib.request, glob, collections
API='https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(u, timeout=30) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(1.5*(i+1))
    raise err
rows=json.load(open('/tmp/hunt_b_last.json'))
try: S=json.load(open('hunt_b_settlements.json'))
except FileNotFoundError: S={}
done={'-'.join(t.split('-')[:2]) for t in S}
evs=sorted({'-'.join(r[0].split('-')[:2]) for r in rows}-done)
print('to fetch',len(evs),flush=True)
for k,ev in enumerate(evs):
    cur=''
    try:
        while True:
            j=get(f'{API}/markets?event_ticker={ev}&limit=1000'+(f'&cursor={cur}' if cur else ''))
            for m in j.get('markets',[]): S[m['ticker']]=[m.get('result'),m.get('status'),m.get('settlement_value_dollars')]
            cur=j.get('cursor')
            if not cur or not j.get('markets'): break
    except Exception as e: print('ERR',ev,e)
    if k%200==0:
        print(k,len(S),flush=True); json.dump(S,open('hunt_b_settlements.json','w'))
    time.sleep(0.08)
json.dump(S,open('hunt_b_settlements.json','w'))
print('done',len(S),collections.Counter(v[0] for v in S.values()))
