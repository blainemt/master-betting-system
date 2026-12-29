import json,urllib.request,time,os
L=json.load(open('selected_legs.json'))
cache=json.load(open('kalshi_leg_settlements.json')) if os.path.exists('kalshi_leg_settlements.json') else {}
need=sorted({l['ticker'] for l in L}-set(k for k,v in cache.items() if 'result' in v))
print('to fetch',len(need))
for i in range(0,len(need),50):
    b=need[i:i+50]
    try:
        r=urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets?limit=100&tickers='+','.join(b),timeout=30)
        ms=json.load(r)['markets']
        for m in ms: cache[m['ticker']]={k:m.get(k) for k in ['status','result','expiration_value','title','yes_sub_title','close_time']}
    except Exception as e: print('batch err',e)
    time.sleep(0.3)
miss=[t for t in need if t not in cache]
for t in miss:
    try:
        m=json.load(urllib.request.urlopen(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}',timeout=20))['market']
        cache[t]={k:m.get(k) for k in ['status','result','expiration_value','title','yes_sub_title','close_time']}
    except Exception as e: cache[t]={'error':str(e)}
    time.sleep(0.15)
json.dump(cache,open('kalshi_leg_settlements.json','w'),indent=1)
from collections import Counter
print(Counter((cache[l['ticker']].get('status'),cache[l['ticker']].get('result')) for l in L))
