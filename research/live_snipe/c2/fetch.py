# C2: fetch KXNHLGOAL 1+ markets for tonight's NHL games, read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json
G=['CBJCAR','UTAPIT','WPGTB','CHIDET','BOSSTL','MTLDAL','NYIMIN','WSHNSH','BUFANA','OTTLA','VANSJ']
out=[]
for g in G:
    ev=f'KXNHLGOAL-26OCT29{g}'
    st,j=req('GET',f'/trade-api/v2/markets?event_ticker={ev}&limit=1000')
    for m in j.get('markets',[]):
        out.append(dict(game=g,event=ev,ticker=m['ticker'],sub=m.get('yes_sub_title'),status=m['status'],ya=float(m.get('yes_ask_dollars') or 0),yb=float(m.get('yes_bid_dollars') or 0),
                        na=float(m.get('no_ask_dollars') or 0),nb=float(m.get('no_bid_dollars') or 0),exp=m.get('expected_expiration_time'),exch=m.get('exchange_index')))
json.dump(out,open('/tmp/c2_mk.json','w'))
print(len(out), sum(1 for m in out if m['sub'] and m['sub'].endswith('1+')))
