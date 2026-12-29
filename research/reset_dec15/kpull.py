import sys,json; sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'
out={}
for name,path in [('balance','/portfolio/balance'),('bal_sub','/portfolio/subaccounts/balances'),('positions','/portfolio/positions?limit=200&count_filter=position'),('fills','/portfolio/fills?limit=200&min_ts='+str(int(__import__('time').time()-5*86400))),('orders','/portfolio/orders?limit=100&min_ts='+str(int(__import__('time').time()-5*86400))),('settlements','/portfolio/settlements?limit=200&min_ts='+str(int(__import__('time').time()-5*86400)))]:
    s,b=kq.req('GET',P+path); out[name]={'status':s,'body':b}; print(name,s)
json.dump(out,open('/workspace/master-betting/research/reset_dec15/kalshi_pull.json','w'),indent=1)
