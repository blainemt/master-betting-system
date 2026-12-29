import os,json,collections,re
from pathlib import Path
import pandas as pd,numpy as np,pyarrow.parquet as pq,pyarrow as pa
pa.set_cpu_count(2)
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs';W=J/'afl18_work'
A=R/'data/odds_api_historical'
def season(sp,dates):
 d=pd.to_datetime(pd.Series(list(dates)).astype(str).str[:10],errors='coerce')
 if sp=='MLB':return d.dt.year.to_numpy()
 return np.where(d.dt.month>=8,d.dt.year,d.dt.year-1)

if __name__=='__main__':
 inv=pd.read_parquet(F/'outputs/afl14_staging_build_16b/000/output/inventory.parquet')
 print(inv.kind.value_counts(dropna=False).to_string())
 print(inv.assign(root=inv.path.astype(str).map(lambda p:'/'.join(p.split('/')[:5]))).root.value_counts().head(30).to_string())
 # Additional AFL13 market files
 for p in sorted((J/'afl13_stage/market').glob('*.parquet')):
  f=pq.ParquetFile(p);print(p.name,f.metadata.num_rows,f.schema_arrow.names)
 # Existing AFL15 events are the canonical previous sportsbook universe.
 E=pd.read_parquet(J/'afl15_inputs/events.parquet',columns=['sport','event_id','game_date','gid','home_team','away_team'])
 E=E[E.game_date.astype(str)<='2026-12-26'].copy()
 E.to_parquet(W/'previous_events.parquet',index=False)
 # Scan raw archive metadata only for dates and sports, streaming one file at a time.
 rows=collections.Counter()
 seen=set()
 for kind in ['game_snapshots','event_odds','events']:
  for sp in ['nba','nhl','mlb']:
   root=A/kind/f'sport={sp}'
   if not root.exists():continue
   for p in root.rglob('*.parquet'):
    f=pq.ParquetFile(p);cols=f.schema_arrow.names
    c='commence_time' if 'commence_time' in cols else None
    if not c:continue
    d=f.read(columns=[c]).to_pandas()
    ts=pd.to_datetime(d[c].drop_duplicates(),utc=True,errors='coerce',format='mixed').dropna()
    for t in ts:
     date=t.tz_convert('America/New_York').strftime('%Y-%m-%d')
     if date>'2026-12-26':continue
     seen.add((sp.upper(),kind,date))
   print('scanned',kind,sp,flush=True)
 D=pd.DataFrame(sorted(seen),columns=['sport','kind','game_date'])
 D.to_parquet(W/'existing_archive_dates.parquet',index=False)
 out=[]
 for (sp,kind),g in D.groupby(['sport','kind']):
  g=g.copy();g['season']=season(sp,g.game_date)
  for se,z in g.groupby('season'):
   out.append(dict(sport=sp,kind=kind,season=int(se),days=len(z),lo=z.game_date.min(),hi=z.game_date.max()))
 print(pd.DataFrame(out).to_string())
