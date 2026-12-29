
import os,sys,json,shutil,collections
from pathlib import Path
import pandas as pd,numpy as np,pyarrow.parquet as pq
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
from afl14_pack_cloud import put,safe
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs';I=J/'afl14_inputs'
src=F/'outputs/afl14_staging_build_16b/000/output'
for n in ['books.parquet','events.parquet','features.parquet','kalshi.parquet','build_meta.json','inventory.parquet']:
 put(I,src/n,n)

put(I,F/'outputs/afl14_staging_weekly/000/output/books.parquet','books.parquet')
Q=pd.read_parquet(I/'books.parquet',columns=['sport','gid','market','phase','game_date','source','t'])
build=json.load(open(I/'build_meta.json'))
coverage={}
for sp in ['NFL','NBA','NHL','MLB','NCAAF','NCAAB']:
 z=Q[Q.sport==sp]
 m=build['matching'].get(sp,{})
 op=z[z.phase=='open'];cl=z[z.phase=='close']
 pairs=set(zip(op.gid,op.market))&set(zip(cl.gid,cl.market))
 coverage[sp]=dict(events=m.get('events',0),matched_events=m.get('matched',0),
  opening_games=int(op.gid.nunique()),paired_games=len({g for g,k in pairs}),
  supplemental_games=int(z.loc[z.source=='espn_recorded_untimestamped','gid'].nunique()),
  opening_games_by_market={str(k):int(v) for k,v in op.groupby('market').gid.nunique().items()})

inv=pd.read_parquet(I/'inventory.parquet')
existing=inv[~inv.path.str.startswith('nfl_open_afl14/')]
inventory=dict(existing_files=int(len(existing)),fetched_files=int(len(inv)-len(existing)),
 errors=int(inv['error'].notna().sum()) if 'error' in inv else 0,
 rows_dropped_cutoff=int(existing.dropped_cutoff.sum()),
 by_kind={str(k):int(v) for k,v in existing.kind.value_counts().items()},
 by_directory={str(k):int(v) for k,v in existing.path.str.split('/').str[0].value_counts().items()})

logs=[json.loads(l) for l in open(R/'data/odds_api_historical/nfl_open_afl14/credits_log.jsonl')]
odds=dict(credits_used=sum(x['credits'] for x in logs),credits_remaining=logs[-1]['remaining'],
 requests=len(logs),successful_requests=sum(x['status']==200 for x in logs),
 opening_requests=sum(x['phase']=='open' for x in logs),closing_requests=sum(x['phase']=='close' for x in logs),
 cap=150000,saved_to=str(R/'data/odds_api_historical/nfl_open_afl14'))

# Save a consolidated parquet copy of newly fetched NFL odds.
import pyarrow as pa
writer=None;saved=0
dest=R/'data/odds_api_historical/nfl_open_afl14/nfl_open_close_afl14.parquet'
for p in sorted((J/'afl14_stage/build').glob('pairs_*.parquet')):
 d=pd.read_parquet(p,filters=[('source','==','fetched_afl14')])
 if not len(d):continue
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(str)
 assert (d.game_date>='2026-12-27').sum()==0
 tab=pa.Table.from_pandas(d,preserve_index=False).replace_schema_metadata(None)
 if writer is None:writer=pq.ParquetWriter(dest,tab.schema,compression='zstd')
 writer.write_table(tab.cast(writer.schema));saved+=len(d)
 del d,tab
if writer is not None:
 writer.close();odds['saved_paired_rows']=saved

json.dump(odds,open(R/'data/odds_api_historical/nfl_open_afl14/credits_summary.json','w'),indent=1)

files={};dates=[]
for p in sorted(I.iterdir()):
 if not p.is_file() or p.name=='inputs_meta.json':continue
 safe(p)
 info=dict(bytes=p.stat().st_size)
 if p.suffix=='.parquet':
  pf=pq.ParquetFile(p);info['rows']=pf.metadata.num_rows
  if 'game_date' in pf.schema_arrow.names:
   d=pd.read_parquet(p,columns=['game_date']).game_date.dropna().astype(str)
   bad=int((d>='2026-12-27').sum());assert bad==0,p
   info['max_game_date']=str(d.max()) if len(d) else None
   info['rows_ge_2026_12_27']=bad
   if len(d):dates.append(str(d.max()))
  if 'sport' in pf.schema_arrow.names:
   sports=set(pd.read_parquet(p,columns=['sport']).sport.dropna().astype(str))
   assert sports<={'NBA','NFL','NHL','NCAAB','NCAAF','MLB'}
 files[p.name]=info
meta=dict(files=files,protected_databases_staged=0,max_game_date=max(dates),rows_ge_2026_12_27=0,
 inventory=inventory,coverage=coverage,odds_api=odds,build=build)
json.dump(meta,open(I/'inputs_meta.json','w'),indent=1)

jobs=[]
for s in range(36):
 if s<12:names=['books.parquet','events.parquet','nfl_train.parquet','nfl_plays.parquet']
 elif s<22:names=['books.parquet','events.parquet','features.parquet']+(['mlb_supplement.parquet'] if s==19 else [])
 elif s<30:names=['books.parquet','events.parquet']
 else:names=['books.parquet','kalshi.parquet']
 jobs.append(dict(name=f'{s:03d}_T{1 if s<12 else 2 if s<22 else 3 if s<30 else 4}',
  script=str(J/'afl14_worker.py'),args=['--shard',str(s)],inputs=[str(I/n) for n in names+['preregistration.json']]))
json.dump(dict(jobs=jobs),open(J/'afl14_manifest.json','w'),indent=1)
print(json.dumps(dict(coverage=coverage,inventory=inventory,odds_api=odds,kalshi=build['kalshi'],
 unmatched=build['unmatched_examples'],max_game_date=meta['max_game_date']),indent=1))
