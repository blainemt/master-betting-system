
from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl14_finalize_inputs.py')
s=p.read_text()
a="Q=pd.read_parquet(I/'books.parquet'"
assert a in s
s=s.replace(a,"put(I,F/'outputs/afl14_staging_weekly/000/output/books.parquet','books.parquet')\n"+a,1)
# Stream fetched data to reduce local memory.
a=s.index("parts=[]\nfor p in sorted((J/'afl14_stage/build')")
b=s.index("json.dump(odds,open(R/'data/odds_api_historical/nfl_open_afl14/credits_summary.json'")
new="""import pyarrow as pa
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

"""
s=s[:a]+new+s[b:]
p.write_text(s)
