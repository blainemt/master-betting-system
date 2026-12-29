"""Read-only: fetch settled results for every leg ticker in Dec 3-8 receipts (public GET /markets/<ticker>)."""
import json,glob,os,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT='leg_results.json'
cache=json.load(open(OUT)) if os.path.exists(OUT) else {}
ticks=set()
for f in glob.glob('../../data/real_bets/dec0[3-8]*receipt.json'):
    for l in json.load(open(f)).get('legs') or []: ticks.add(l['ticker'])
todo=[t for t in ticks if t not in cache or cache[t].get('result') in ('',None)]
def get(t):
    for i in range(4):
        try:
            with urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets/'+t,timeout=20) as r:
                m=json.load(r)['market']; return t,{k:m.get(k) for k in ('result','status','expiration_value','yes_sub_title','title','close_time')}
        except Exception as e:
            time.sleep(1.5*(i+1)); err=str(e)
    return t,{'result':None,'err':err}
with ThreadPoolExecutor(6) as ex:
    for t,v in ex.map(get,todo): cache[t]=v
json.dump(cache,open(OUT,'w'),indent=0)
import collections;print(len(ticks),collections.Counter(v.get('result') for v in cache.values()))
