
import os,json,shutil,sys
from pathlib import Path
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs'
B=R/'data/odds_api_historical';S=J/'afl14_stage'

def safe(p):
 p=Path(p)
 for z in [p,p.resolve()]:
  s=str(z).lower()
  assert not any(x in s for x in ['.db','.sqlite','-wal','-shm','api_key',':8787']),z
 assert p.suffix in ['.parquet','.json','.jsonl','.csv'],p
 return p

def put(root,src,dst):
 src=safe(src);dst=Path(root)/dst;dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():dst.unlink()
 try:os.link(src,dst)
 except OSError:shutil.copy2(src,dst)

if __name__=='__main__':
 files=[]
 for root,dirs,fs in os.walk(B):
  for f in fs:
   p=Path(root)/f
   if p.suffix in ['.parquet','.json','.jsonl','.csv']:
    files.append(safe(p))
 files.sort()
 bins=[];cur=[];size=0
 for p in files:
  n=p.stat().st_size
  if cur and size+n>35_000_000:
   bins.append(cur);cur=[];size=0
  cur.append(p);size+=n
 if cur:bins.append(cur)
 jobs=[]
 for i,b in enumerate(bins):
  root=S/f'raw_{i:02d}'
  root.mkdir(parents=True,exist_ok=True)
  for p in b:put(root,p,str(p.relative_to(B)))
  jobs.append(dict(name=f'extract_{i:02d}',script=str(J/'afl14_extract_cloud.py'),args=[],inputs=[str(root)]))
  print(i,len(b),round(sum(p.stat().st_size for p in b)/1e6,2))
 json.dump(dict(jobs=jobs),open(J/'afl14_extract_manifest.json','w'),indent=1)
