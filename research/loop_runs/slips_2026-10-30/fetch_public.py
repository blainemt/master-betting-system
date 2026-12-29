import sys
sys.dont_write_bytecode=True
import requests,json,time
from pathlib import Path
from datetime import datetime,timezone
OUT=Path(__file__).parent
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36','Accept':'application/json'}
def stamp():return datetime.now(timezone.utc).isoformat()
def pp(label):
 for lg,lid in [('nba',7),('nhl',8)]:
  url=f'https://api.prizepicks.com/projections?league_id={lid}&per_page=250&single_stat=true'
  try:
   r=requests.get(url,headers=UA,timeout=20);(OUT/f'raw/prizepicks_{lg}_{label}.body').write_bytes(r.content);meta=dict(url=url,status=r.status_code,fetched_at=stamp(),content_type=r.headers.get('content-type'),bytes=len(r.content))
  except Exception as e:meta=dict(url=url,fetched_at=stamp(),error=str(e))
  (OUT/f'raw/prizepicks_{lg}_{label}.meta.json').write_text(json.dumps(meta,indent=2)+'\n');print(meta,flush=True)
def kalshi(tickers):
 out={}
 for t in tickers:
  url='https://api.elections.kalshi.com/trade-api/v2/markets/'+t
  try:
   r=requests.get(url,headers=UA,timeout=15);at=stamp();(OUT/f'raw/kalshi_{t}.json').write_text(json.dumps(dict(url=url,status=r.status_code,fetched_at=at,body=r.json()),indent=2)+'\n');m=r.json().get('market',{})
   def price(k):return float(m[k+'_dollars']) if m.get(k+'_dollars') is not None else float(m[k])/100 if m.get(k) is not None else None
   out[t]=dict(url=url,status=r.status_code,fetched_at=at,yes_ask=price('yes_ask'),yes_bid=price('yes_bid'),no_ask=price('no_ask'),no_bid=price('no_bid'),market_status=m.get('status'),result=m.get('result'))
  except Exception as e:out[t]=dict(url=url,fetched_at=stamp(),error=str(e))
  time.sleep(.25)
 (OUT/'raw/kalshi_fresh_quotes.json').write_text(json.dumps(out,indent=2)+'\n');print(out,flush=True)
if __name__=='__main__':
 label=sys.argv[1] if len(sys.argv)>1 else 'retry'
 if '--quotes-only' not in sys.argv:pp(label)
 path=OUT/'slips.json'
 tickers=[]
 if path.exists():
  d=json.loads(path.read_text())
  for kind in ['alt','regular']:
   tickers += [r['ticker'] for r in d['draftkings'][kind]['legs']]
 if not tickers:tickers=['KXNBAREB-26OCT30DENPHX-DENAGORDON32-2','KXNBAREB-26OCT30CHAWAS-CHABMILLER24-2']
 kalshi(list(dict.fromkeys(tickers)))
