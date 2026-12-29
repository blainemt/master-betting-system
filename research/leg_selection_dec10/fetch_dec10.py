import json,urllib.request,time
d=json.load(open('dec10_ticket_legs.json'))
ticks=sorted({l['ticker'] for v in d.values() for l in v})
print(len(ticks))
out={}
for i,t in enumerate(ticks):
    for a in range(3):
        try:
            r=json.load(urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets/'+t,timeout=15))['market']
            out[t]={k:r.get(k) for k in('status','result','expiration_value','floor_strike','yes_sub_title','no_sub_title','title','last_price_dollars','close_time')}
            break
        except Exception as e:
            time.sleep(1); out[t]={'err':str(e)}
    time.sleep(0.05)
json.dump(out,open('dec10_market_results.json','w'))
import collections
print(collections.Counter((v.get('status'),v.get('result')) for v in out.values()))
