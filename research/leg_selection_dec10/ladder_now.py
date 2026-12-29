import json,urllib.request,time,urllib.parse
out=[]
for s in ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLGOAL']:
    cur=None
    while True:
        u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&status=open&series_ticker='+s+('&cursor='+urllib.parse.quote(cur) if cur else '')
        try: d=json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: print('ERR',s,e); break
        for m in d['markets']:
            out.append({k:m.get(k) for k in('ticker','event_ticker','yes_bid_dollars','yes_ask_dollars','no_bid_dollars','no_ask_dollars','floor_strike','yes_sub_title','close_time','volume_fp','open_interest_fp')})
        cur=d.get('cursor')
        if not cur: break
        time.sleep(0.2)
    print(s,len(out))
json.dump(dict(ts=time.strftime('%Y-%m-%d %H:%M:%S %Z'),markets=out),open('ladder_now.json','w'))
