"""Read-only: count live Kalshi pregame legs with a side ask >= 0.90 for Dec 16/17 (public market data)."""
import json, urllib.request, time, collections
B='https://api.elections.kalshi.com/trade-api/v2/markets'
SER=['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT',
     'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLPTS','KXNHLAST','KXNHLGOAL','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL']
out=[]; cnt=collections.Counter()
for s in SER:
    cur=''
    while True:
        u=f'{B}?series_ticker={s}&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')
        try: d=json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: print(s,'ERR',e); break
        for m in d.get('markets',[]):
            t=m['ticker']
            if '26DEC16' not in t and '26DEC17' not in t: continue
            day='16' if '26DEC16' in t else '17'
            cnt[(s,day,'all')]+=1
            for side,k in (('yes','yes_ask_dollars'),('no','no_ask_dollars')):
                a=float(m.get(k) or 0)
                if a>=0.90 and a<1: cnt[(s,day,'ask90')]+=1; out.append(dict(ticker=t,side=side,ask=a,series=s,day=day,game=t.split('-')[1]))
        cur=d.get('cursor')
        if not cur: break
        time.sleep(0.2)
json.dump(out,open('research/bankroll_scaling/dec16_9090/ask90_legs.json','w'),indent=0)
for k in sorted(cnt): print(k,cnt[k])
print('total ask>=0.90 sides',len(out),'games',len({x['game'] for x in out}))
