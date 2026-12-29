#!/usr/bin/env python3
import os,shutil
from pathlib import Path
import pandas as pd,pyarrow as pa,pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs'
A=J/'afl13_stage/timing';B=J/'afl13_stage/compact/timing';B.mkdir(parents=True,exist_ok=True)
cols={
 'contracts.parquet':['ticker','game_key','sport','game_date','tip'],
 'original_panel.parquet':['ticker','ts','minutes_to_tip','slate_et','model_source'],
 'original_nfl_candles.parquet':['ticker','kick','date'],
 'original_college.parquet':['ticker','scheduled_start_utc','yes_sub_title'],
 'original_nightly.parquet':['ticker','start_utc','date','fetched_at'],
 'quote_metadata.parquet':['ticker','tip','game_date'],
 'event_consensus.parquet':['sport','event_id','commence','home_team','away_team','snap'],
 'snapshot_consensus.parquet':['sport','event_id','commence','home_team','away_team','snap'],
 'sportsbook_sequences.parquet':['game_key','game_date','sb_ts','commence','sb_source'],
 'crossbook.parquet':['game_key','game_date','sport','event_id'],
 'game_context.parquet':['game_key','game_date','event_id']}
tick=set(pq.read_table(A/'contracts.parquet',columns=['ticker']).column('ticker').to_pylist())
for p in sorted(A.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(A);q=B/rel;q.parent.mkdir(parents=True,exist_ok=True)
 if str(rel)=='quote_events.parquet':continue
 if q.exists():q.unlink()
 if str(rel) in cols:
  parts=[]
  for b in pq.ParquetFile(p).iter_batches(batch_size=100000,columns=cols[str(rel)]):
   d=b.to_pandas()
   if str(rel).startswith('original_'):d=d[d.ticker.astype(str).isin(tick)]
   if 'game_date' in d:d=d[d.game_date.astype(str)<='2026-12-26']
   if len(d):parts.append(d.drop_duplicates())
  if parts:d=pd.concat(parts,ignore_index=True).drop_duplicates()
  else:d=pq.read_schema(p).empty_table().select(cols[str(rel)]).to_pandas()
  d.to_parquet(q,index=False,compression='zstd')
 elif rel.parts[0]=='event_odds':
  f=pq.ParquetFile(p)
  cs=['snapshot_ts','event_id','commence_time','home_team','away_team','bookmaker','market','outcome','point','price']
  ct=f.read(columns=['commence_time']).to_pandas()
  if not len(ct):continue
  t=pd.to_datetime(ct.commence_time.iloc[0],utc=True,errors='coerce')
  if pd.isna(t) or t.tz_convert('America/New_York').strftime('%Y-%m-%d')>'2026-12-26':continue
  if rel.parts[1]=='nfl':
   d=f.read(columns=cs).to_pandas()
   meta=d[cs[:5]].drop_duplicates()
   d=d[d.market.isin(['h2h','spreads','totals','alternate_spreads','alternate_totals'])]
   d=pd.concat([d,meta],ignore_index=True)
  else:
   d=f.read(columns=cs[:5]).to_pandas().drop_duplicates()
  d.to_parquet(q,index=False,compression='zstd')
 else:
  try:os.link(p,q)
  except OSError:shutil.copy2(p,q)
print('bytes',sum(p.stat().st_size for p in B.rglob('*') if p.is_file()))
