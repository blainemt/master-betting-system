import kq,json,sys
P='/trade-api/v2'
t='KXMVECROSSCATEGORY-S2026CMELPMUX3PJIWNOT-TQDIIOL22'
s,f=kq.req('GET',P+'/portfolio/fills?ticker=%s&limit=50'%t); print('fills',len(f.get('fills') or []))
s,o=kq.req('GET',P+'/portfolio/orders?ticker=%s&limit=50'%t); print('orders',len(o.get('orders') or []))
s,b=kq.req('GET',P+'/portfolio/balance'); print({x['exchange_index']:x['balance'] for x in b.get('balance_breakdown',[])})
