# Oct 29: fetch live Kalshi markets for today's pregame slate (read-only)
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json
G={'nba':['CLEATL','SACNOP','MEMPOR'],'nfl':['CARGB'],
   'nhl':['CBJCAR','UTAPIT','WPGTB','CHIDET','BOSSTL','MTLDAL','NYIMIN','WSHNSH','BUFANA','OTTLA','VANSJ']}
S={'nba':['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBATOTAL','KXNBASPREAD','KXNBAGAME'],
   'nfl':['KXNFLREC','KXNFLRECYDS','KXNFLRSHYDS','KXNFLTOTAL','KXNFLSPREAD','KXNFLGAME'],
   'nhl':['KXNHLTOTAL','KXNHLGAME','KXNHLSPREAD']}
out=[]
for lg,games in G.items():
  for g in games:
    for s in S[lg]:
      ev=f'{s}-26OCT29{g}'; cur=None
      while True:
        st,j=req('GET',f'/trade-api/v2/markets?event_ticker={ev}&limit=1000'+(f'&cursor={cur}' if cur else ''))
        for m in j.get('markets',[]):
          out.append(dict(league=lg,game=g,series=s,event=ev,ticker=m['ticker'],title=m.get('title'),sub=m.get('yes_sub_title'),
            floor_strike=m.get('floor_strike'),strike_type=m.get('strike_type'),status=m['status'],
            ya=float(m.get('yes_ask_dollars') or 0),yb=float(m.get('yes_bid_dollars') or 0),close=m.get('close_time'),exp=m.get('expected_expiration_time')))
        cur=j.get('cursor')
        if not cur: break
json.dump(out,open('/tmp/b29_mk.json','w'))
import collections; print(len(out),collections.Counter(m['series'] for m in out))
print([m for m in out if m['series']=='KXNHLTOTAL'][:2]); print([m for m in out if m['series']=='KXNBASPREAD'][:2])
