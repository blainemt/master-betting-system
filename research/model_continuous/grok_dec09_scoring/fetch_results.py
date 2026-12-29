"""Read-only public Kalshi GETs for Dec 9 events -> dec09_results.json (own cache; does NOT touch forward_tracker/results.jsonl)."""
import json,sys,time,urllib.request
KAL='https://api.elections.kalshi.com/trade-api/v2'
def J(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception:
            if i==2: raise
            time.sleep(2)
legs=json.load(open('dec09_legs.json'))['legs']
evs=sorted({v['last']['event'] for v in legs.values()})
want={v['last']['ticker'] for v in legs.values()}
res={}; errs=[]
for e in evs:
    try:
        j=J(f'{KAL}/markets?event_ticker={e}&limit=1000')
        for m in j.get('markets',[]):
            if m['ticker'] in want:
                res[m['ticker']]=dict(status=m.get('status'),result=m.get('result'),exp=m.get('expiration_value'),settled=m.get('settlement_ts'),sv=m.get('settlement_value_dollars'))
    except Exception as ex: errs.append((e,str(ex)))
    time.sleep(0.15)
import datetime
json.dump({'fetched_at_pt':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'results':res,'errors':errs},open('dec09_results.json','w'))
import collections
print(len(res),len(want),errs[:3],collections.Counter((v['status'],v['result']) for v in res.values()))
