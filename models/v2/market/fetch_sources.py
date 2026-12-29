"""Cache public HTTP responses, including failures, without credentials."""
import hashlib,json,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
def fetch(url,folder='market',suffix=None):
 cache=ROOT/f'data/raw/{folder}_v2/sources';cache.mkdir(parents=True,exist_ok=True)
 key=hashlib.sha256(url.encode()).hexdigest();meta=cache/(key+'.json');body=cache/(key+(suffix or '.body'))
 if meta.exists():return json.loads(meta.read_text()),body
 req=urllib.request.Request(url,headers={'User-Agent':'public-prop-research/1.0'})
 try:
  with urllib.request.urlopen(req,timeout=90) as r:
   status=r.status;headers=dict(r.headers);data=r.read()
 except urllib.error.HTTPError as e:status=e.code;headers=dict(e.headers);data=e.read()
 except Exception as e:status=0;headers={};data=str(e).encode()
 body.write_bytes(data);m={'url':url,'status':status,'headers':headers,'bytes':len(data),'retrieved':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'body':str(body.relative_to(ROOT))};meta.write_text(json.dumps(m,indent=2));return m,body
if __name__=='__main__':
 urls=['https://parlay-api.com/datasets','https://api.parlay-api.com/datasets','https://parlay-api.com/v1/historical/closing-lines.csv?date=2025-11-01','https://api.github.com/search/repositories?q=nba+player+props+historical+data','https://api.github.com/search/repositories?q=nhl+player+props+odds+data','https://api.github.com/search/repositories?q=nfl+player+props+historical+csv']
 for u in urls:
  m,p=fetch(u);print(m['status'],m['bytes'],u,flush=True)
