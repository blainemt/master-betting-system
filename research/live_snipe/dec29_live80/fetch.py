import sys,json,time,collections,concurrent.futures as cf,requests
from pathlib import Path
sys.path.insert(0,'/workspace/master-betting')
from research.live_snipe import kq
D=Path('/workspace/master-betting/research/live_snipe/dec29_live80/')

def markets(s_):
 ms=[];cur=''
 while True:
  for i in range(4):
   s,b=kq.req('GET','/trade-api/v2/markets?series_ticker=%s&status=open&limit=1000'%s_+(('&cursor='+cur) if cur else ''))
   if s in (429,500,502,503):time.sleep(.7*(i+1));continue
   break
  if s!=200:return s_,[]
  ms+=b.get('markets',[]);cur=b.get('cursor')
  if not cur:break
 return s_,[m for m in ms if '-26DEC29' in m.get('event_ticker','')]

if __name__=='__main__':
 s,b=kq.req('GET','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
 c=b.get('multivariate_contract') or b.get('collection') or b
 ae=c.get('associated_events') or []
 today=[x for x in ae if '-26DEC29' in x.get('ticker','')]
 json.dump(today,open(D/'collection_events.json','w'))
 series=sorted({x['ticker'].split('-')[0] for x in today})
 print('today collections',collections.Counter(x['ticker'].split('-')[0] for x in today),flush=True)
 # Fetch main game lines and protected props; skip unprotected player props.
 main=[s for s in series if s.startswith(('KXNBA','KXNHL','KXNCAA','KXNFL','KXMLB','KXNCAAF')) and
       (any(s.endswith(x) for x in ['GAME','SPREAD','TOTAL','1H','1Q','2H','1P','2P','3P']) or s.endswith('PROT'))]
 with cf.ThreadPoolExecutor(12) as ex:pool=dict(ex.map(markets,main))
 json.dump(pool,open(D/'pool_markets.json','w'))
 print('fetched', {k:len(v) for k,v in pool.items()})
