import pyarrow.parquet as pq, glob, os, json
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
print('n parquet files:', len(files))
for f in files[:3]:
    pf=pq.ParquetFile(f)
    print('FILE', os.path.basename(f), 'rows', pf.metadata.num_rows, 'cols', pf.schema_arrow.names)
    print(pf.schema_arrow)
    t=pf.read()
    print(t.slice(0,3).to_pandas().to_string())
    break
# forward results
import pandas as pd
r=pd.read_json(base+'research/forward_tracker/results.jsonl', lines=True)
print('forward rows', len(r)); print(r.columns.tolist()); print(r.head(2).to_string())
# fs_parlay_legs
d=pd.read_parquet(base+'research/freebuff_runs/fs_parlay_legs.parquet')
print('fs_parlay_legs shape', d.shape); print(d.columns.tolist()); print(d.head(3).to_string())
