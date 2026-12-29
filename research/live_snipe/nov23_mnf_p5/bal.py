import json
exec(open('/tmp/kq.py').read().split('import sys')[0])
s,b=req('GET','/trade-api/v2/portfolio/balance')
print('balance', b.get('balance_dollars', b.get('balance')))
s,p=req('GET','/trade-api/v2/portfolio/positions?count_filter=position&limit=100')
print('open positions', len(p.get('market_positions',[])))
s,o=req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=100')
print('resting orders', len(o.get('orders',[])))
