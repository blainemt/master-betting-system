#!/usr/bin/env python3
import json,hashlib,sys
from pathlib import Path
import pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
I=F/'jobs/afl10_inputs'
meta=json.load(open(I/'inputs_meta.json'))
pre=dict(version='AFL-10',research_only=True,cutoff_inclusive='2026-12-26',shards=36,
 primary_model='POOLED pregame-only mid-anchored residual logistic, C=0.02',
 regularization_C=[.005,.02,.1,.5],
 notes=['All dates through December 26 were available to earlier research; forward splits are internal.',
 'Primary models exclude sportsbook closing features; closing features are a separate benchmark.',
 'Passive fills are hypothetical and are not eligible for promotion without observed fills.',
 'NCAAB is shadow-only.'])
json.dump(pre,open(I/'preregistration.json','w'),indent=2)
v={}
for p in sorted(I.iterdir()):
 assert p.is_file() and not p.is_symlink()
 assert p.suffix in ['.parquet','.json']
 if p.suffix!='.parquet':continue
 d=pd.read_parquet(p)
 info=dict(rows=len(d),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),dates={})
 for c in ['game_date','history_date','sb_date','date','max_game_date']:
  if c in d:
   s=d[c].dropna().astype(str).str[:10]
   bad=int((s>='2026-12-27').sum());assert bad==0
   info['dates'][c]=dict(max=str(s.max()) if len(s) else None,rows_ge_2026_12_27=bad)
 if 'sport' in d:assert set(d.sport)<=set(['NBA','NFL','NHL','NCAAB','NCAAF','MLB'])
 v[p.name]=info
meta['verification']=v;meta['protected_databases_staged']=0
meta['total_bytes']=sum(p.stat().st_size for p in I.iterdir())
json.dump(meta,open(I/'inputs_meta.json','w'),indent=2,default=str)
jobs=[]
for s in range(36):
 if s<12:files=['favorites.parquet'];tr=1
 elif s<20:files=['fullboard.parquet'];tr=2
 elif s<24:files=['favorites.parquet'];tr=3
 elif s<28:files=['favorites.parquet','rfq_fills.parquet'];tr=3
 else:files=['crossbook.parquet','fullboard.parquet'];tr=4
 jobs.append(dict(name=f'{s:03d}_T{tr}',script='afl10_worker.py',args=['--shard',str(s)],inputs=[f'afl10_inputs/{f}' for f in files]))
json.dump(dict(jobs=jobs),open(F/'jobs/afl10_manifest.json','w'),indent=2)
print(json.dumps(v,indent=1))
print('total bytes',meta['total_bytes'])
