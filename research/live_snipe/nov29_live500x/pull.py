import sys,json; sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; out=[]
for ser in ['KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLPASSYDS','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL']:
    for g in ['NELAC','WASARI','SEASF']:
        ev=f'{ser}-26NOV29{g}'; s,j=kq.req('GET',P+f'/markets?event_ticker={ev}&limit=500')
        ms=j.get('markets') or []; out+=ms; print(ev,s,len(ms),flush=True)
json.dump(out,open('mkts.json','w'))
