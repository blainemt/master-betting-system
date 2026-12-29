import sys,json; sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
s,b=kq.req('GET',P+'/portfolio/balance'); print('bal',s,{k:v for k,v in b.items()})
s,p=kq.req('GET',P+'/portfolio/positions?limit=200&count_filter=position'); print('pos',s,[(x['ticker'],x.get('position_fp',x.get('position'))) for x in p.get('market_positions',[])], len(p.get('event_positions',[])))
s,o=kq.req('GET',P+'/portfolio/orders?status=resting&limit=100'); print('resting',s,[(x['order_id'],x['ticker']) for x in o.get('orders',[])])
s,f=kq.req('GET',P+'/portfolio/fills?limit=3'); print('fills',[(x['order_id'],x['market_ticker'],x['created_time']) for x in f.get('fills',[])])
