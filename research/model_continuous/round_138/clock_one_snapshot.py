#!/usr/bin/env python3
import collections, csv, gzip, hashlib, json, math
from pathlib import Path
import numpy as np

root=Path('research/model_continuous')
source=root/'round_125/live_clock_rows.csv.gz'
buckets=('Q1','Q2','Q3','Q4_last6')
seen=collections.defaultdict(set); chosen=[]
with gzip.open(source,'rt',newline='') as f:
 for r in csv.DictReader(f):
  key=(r['gid'],r['pid'],r['market'])
  assert r['bucket'] not in seen[key]
  seen[key].add(r['bucket'])
  index=int.from_bytes(hashlib.sha256('|'.join(key).encode()).digest()[:8],'big')%4
  if r['bucket']==buckets[index]: chosen.append(r)
assert len(chosen)==len(seen) and all(v==set(buckets) for v in seen.values())
def loss(p,y):
 p=min(.999,max(.001,p)); return -math.log(p if y else 1-p)
games=collections.defaultdict(lambda: [0,0.,0.])
for r in chosen:
 y=int(r['y']); pc=float(r['p_clock']); pi=float(r['p_ignore'])
 g=games[r['gid']]; g[0]+=1; g[1]+=(pc-y)**2-(pi-y)**2; g[2]+=loss(pc,y)-loss(pi,y)
a=np.array(list(games.values())); n=int(a[:,0].sum()); point=a[:,1:].sum(axis=0)/n
rng=np.random.default_rng(138); draws=[]
for _ in range(2000):
 sample=a[rng.integers(0,len(a),len(a))].sum(axis=0); draws.append(sample[1:]/sample[0])
ci=np.quantile(np.array(draws),[.025,.975],axis=0)
result={'source':str(source),'method':'SHA-256 first 8 bytes big endian of gid|pid|market modulo four selects Q1,Q2,Q3,Q4; one per combination; game cluster bootstrap seed 138 2000 draws','n':n,'games':len(games),'dates':len({r['date'] for r in chosen}),'bucket_counts':dict(collections.Counter(r['bucket'] for r in chosen)),'hits':sum(int(r['y']) for r in chosen),'n_ask':0,'clock_minus_ignore_brier':float(point[0]),'brier_ci':ci[:,0].tolist(),'clock_minus_ignore_log_loss':float(point[1]),'log_loss_ci':ci[:,1].tolist()}
(root/'round_138/clock_one_snapshot.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
