import sys,json; sys.path.insert(0,'/tmp'); import kq
from concurrent.futures import ThreadPoolExecutor
P='/trade-api/v2'
evs=[f'{s}-26NOV29{g}' for s in ['KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLPASSYDS'] for g in ['NELAC','WASARI','SEASF']]+[f'{s}-26NOV29{g}' for s in ['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT'] for g in ['MIACLE','LALMEM','BOSSAS']]
def f(ev):
    s,j=kq.req('GET',P+f'/markets?event_ticker={ev}&limit=500'); return ev,s,j.get('markets') or []
out=[]
with ThreadPoolExecutor(8) as ex:
    for ev,s,ms in ex.map(f,evs): out+=ms; print(ev,s,len(ms),flush=True)
json.dump(out,open('mkts.json','w'))
