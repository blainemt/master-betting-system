
import os,glob,json,sys
import pyarrow.parquet as pq
import pandas as pd
pd.set_option('display.width',250);pd.set_option('display.max_columns',100)
mode=sys.argv[1]
if mode=='afl13':
 for n in ['nfl_games','contracts','canonical_tipoff_utc','sportsbook_events','quote_events','paid_MLB','paid_NBA']:
  p=f'/workspace/master-betting/research/agent37_fleet/jobs/afl13_inputs/{n}.parquet'
  f=pq.ParquetFile(p)
  print('==',n,f.metadata.num_rows)
  print(', '.join(f'{x.name}:{x.type}' for x in f.schema_arrow))
  d=next(f.iter_batches(batch_size=2)).to_pandas()
  print(d.to_dict('records'))
elif mode=='nfl':
 base='/workspace/master-betting/data/odds_api_historical'
 for p in sorted(glob.glob(base+'/targets/sport=*/game_snapshot_targets.parquet')):
  d=pd.read_parquet(p)
  d=d[d.commence_time.astype(str)<'2026-12-27']
  print('==',p,len(d),d.event_id.nunique())
  print(d.role.value_counts().to_dict())
  d['year']=d.commence_time.str[:4]
  print(pd.crosstab(d.year,d.role).to_string())
  lead=(pd.to_datetime(d.commence_time,utc=True)-pd.to_datetime(d.snapshot_ts,utc=True)).dt.total_seconds()/3600
  d['lead']=lead
  print(d.groupby('role').lead.describe().round(1).to_string())
