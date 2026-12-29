# C2: fetch KXNHLGOAL 1+ markets for tonight's NHL games, then probe whether an MVE combo accepts side='no' (creates combo market only; no RFQ, no order).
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
legs=[m for m in out if m['sub'].endswith('1+') and m['status']=='active'][:2]
s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=m['ticker'],event_ticker=m['event'],side='no') for m in legs],with_market_payload=True))
print('NO-side combo create:',s,json.dumps(j)[:600])
