"""Bounded free public NFL metadata probe; serial, immutable receipts, no platforms."""
from pathlib import Path
import urllib.request,json,hashlib,time
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];CACHE=ROOT/'data/raw/matchup_P2';CACHE.mkdir(exist_ok=True)
SOURCES=[('P2_officials.csv','https://github.com/nflverse/nflverse-data/releases/download/officials/officials.csv'),('P2_coaches.csv','https://raw.githubusercontent.com/nflverse/nfldata/master/data/coaches.csv')]
def main():
 for name,url in SOURCES:
  p=CACHE/name;r=CACHE/(name+'.receipt.json')
  if p.exists() or r.exists():continue
  meta=dict(url=url,fetched_at=datetime.now(timezone.utc).isoformat())
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'NFL-research/1.0'}),timeout=25) as response:
    meta['status']=response.status
    with p.open('xb') as f:
     while True:
      b=response.read(65536)
      if not b:break
      f.write(b)
   meta.update(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  except Exception as e:meta['error']=str(e)
  r.write_text(json.dumps(meta,indent=2)+'\n');print(name,meta,flush=True);time.sleep(1)
if __name__=='__main__':main()
