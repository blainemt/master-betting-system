
import os, glob, json, collections
import pyarrow.parquet as pq
import pandas as pd
base='/workspace/master-betting/data/odds_api_historical'
def safe(p):
 n=os.path.basename(p).lower()
 return not any(x in n for x in ['master.db','pm.db','snapshots.db','odds_hist.db','checkpoint.sqlite','-wal','-shm']) and n.endswith(('.parquet','.json','.jsonl','.csv'))
cnt=collections.Counter()
sizes=collections.Counter()
samples={}
for root,dirs,files in os.walk(base):
 for f in files:
  p=os.path.join(root,f)
  if not safe(p): continue
  rel=os.path.relpath(root,base)
  cnt[rel]+=1; sizes[rel]+=os.path.getsize(p)
  samples.setdefault(rel,p)
for k in sorted(cnt):
 print('DIR',k,cnt[k],round(sizes[k]/1e6,2),'MB',samples[k])
 print(pq.read_schema(samples[k]) if samples[k].endswith('.parquet') else '')
