#!/usr/bin/env python3
"""Public market GET only, for unresolved in-scope exact tickers; no account endpoints."""
import concurrent.futures,datetime,json,time,urllib.request,urllib.error
from pathlib import Path
P=Path('research/model_continuous/round_194'); rows=[json.loads(x) for x in (P/'legs.jsonl').read_text().splitlines()]
out=json.loads((P/'public_markets.json').read_text()) if (P/'public_markets.json').exists() else {}
tickers=sorted({r['ticker'] for r in rows if r['status']=='missing_or_nonfinal' and r.get('ticker')} - set(out))
def fetch(t):
 url='https://api.elections.kalshi.com/trade-api/v2/markets/'+t
 for attempt in range(3):
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'round194-paper-research'})
   with urllib.request.urlopen(req,timeout=12) as f:m=json.load(f)['market']
   return t,{'status':m.get('status'),'result':m.get('result'),'market_type':m.get('market_type'),'expiration_value':m.get('expiration_value'),'event_ticker':m.get('event_ticker'),'retrieved_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
  except urllib.error.HTTPError as e:
   if e.code==404:return t,{'status':'http_404'}
   err='http_'+str(e.code)
  except Exception as e:err=type(e).__name__
  time.sleep(0.5*(attempt+1))
 return t,{'status':'fetch_error','error':err}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 for n,(t,r) in enumerate(pool.map(fetch,tickers),1):
  out[t]=r
  if n%50==0:
   (P/'public_markets.json').write_text(json.dumps(out,sort_keys=True)+'\n');print(n,flush=True)
(P/'public_markets.json').write_text(json.dumps(out,sort_keys=True)+'\n')
print('finished',len(out),flush=True)
