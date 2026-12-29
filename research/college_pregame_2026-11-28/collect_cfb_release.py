#!/usr/bin/env python3
"""Cache immutable SportsDataverse release bytes and make local parquet copies."""
import concurrent.futures,datetime as dt,gzip,hashlib,json,os,threading,time
from pathlib import Path
import requests
from collect import get,RAW,OUT
BASE='https://github.com/sportsdataverse/sportsdataverse-data/releases/download/'
SETS={'schedule':('espn_cfb_schedules','cfb_schedule'),'team_box':('espn_cfb_team_box','team_box'),'adv_team':('espn_cfb_adv_team','adv_team'),'betting':('espn_cfb_betting','betting')}
local=threading.local()
def fetch(job):
 kind,year=job;tag,stem=SETS[kind];url=f'{BASE}{tag}/{stem}_{year}.parquet';key=hashlib.sha256(url.encode()).hexdigest();receipt=RAW/'urls'/f'{key}.json'
 try:
  if receipt.exists():
   meta=json.loads(receipt.read_text());raw=gzip.decompress((RAW/'objects'/f"{meta['sha256']}.gz").read_bytes())
   if hashlib.sha256(raw).hexdigest()!=meta['sha256']:raise ValueError('checksum mismatch')
  else:
   if not hasattr(local,'session'):local.session=requests.Session()
   r=local.session.get(url,timeout=60,headers={'User-Agent':'CollegeResearch/1.0 public research'});r.raise_for_status();raw=r.content
   digest=hashlib.sha256(raw).hexdigest();obj=RAW/'objects'/f'{digest}.gz';obj.parent.mkdir(parents=True,exist_ok=True);receipt.parent.mkdir(parents=True,exist_ok=True)
   if not obj.exists():
    tmp=obj.with_name(obj.name+f'.{os.getpid()}.{threading.get_ident()}.tmp');tmp.write_bytes(gzip.compress(raw,mtime=0));os.replace(tmp,obj)
   meta={'url':url,'sha256':digest,'bytes':len(raw),'fetched_at':dt.datetime.now(dt.timezone.utc).isoformat(),'status':r.status_code};tmp=receipt.with_name(receipt.name+f'.{threading.get_ident()}.tmp');tmp.write_text(json.dumps(meta)+'\n');os.replace(tmp,receipt);time.sleep(.4)
  dest=OUT/f'cfb_{kind}_{year}.parquet';dest.write_bytes(raw)
  import pyarrow.parquet as pq
  pf=pq.ParquetFile(dest)
  return {'kind':kind,'season':year,'rows':pf.metadata.num_rows,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'error':None}
 except Exception as e:return {'kind':kind,'season':year,'error':str(e)}
def main():
 jobs=[(k,y) for k in SETS for y in range(2021,2027)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(fetch,jobs))
 (OUT/'cfb_release_coverage.json').write_text(json.dumps(results,indent=2)+'\n')
 print(json.dumps(results,indent=2))
if __name__=='__main__':main()
