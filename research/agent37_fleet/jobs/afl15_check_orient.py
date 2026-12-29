import pandas as pd, numpy as np, json, re, collections, sys
from pathlib import Path
from functools import lru_cache
F=Path('/workspace/master-betting/research/agent37_fleet')
I=F/'jobs/afl15_inputs'
def find(n):return I/n
s=(F/'jobs/afl15_kalshi.py').read_text()
a=s.index('def parse_orientation');b=s.index('def shift1k')
exec(s[a:b])
E=pd.read_parquet(I/'events.parquet').drop_duplicates(['sport','gid'])
em={(r.sport,str(r.gid)):r for r in E.itertuples()}
K=pd.read_parquet(I/'kalshi.parquet',columns=['sport','gid','ticker','side','market','line','first']).drop_duplicates(['ticker','side'])
c=collections.Counter();bad=[]
for r in K.itertuples():
 o=parse_orientation(r.sport,str(r.gid),str(r.ticker),str(r.side),str(r.market),em)
 if o is None:c[(r.market,'none')]+=1
 elif abs(o[1]-float(r.line))<1e-6 and o[2]==bool(r.first):c[(r.market,'ok')]+=1
 else:
  c[(r.market,'bad')]+=1
  if len(bad)<8:bad.append((r,o))
print(c)
for x in bad:print(x)
