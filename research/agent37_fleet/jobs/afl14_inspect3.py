
import os,glob,json,sys
import pyarrow.parquet as pq
import pandas as pd
F='/workspace/master-betting/research/agent37_fleet'
for p in sys.argv[1:]:
 p=p if p.startswith('/') else F+'/'+p
 assert p.endswith(('.parquet','.jsonl','.json','.csv'))
 print('==',p,os.path.getsize(p))
 if p.endswith('.parquet'):
  f=pq.ParquetFile(p)
  print(f.metadata.num_rows,', '.join(f'{x.name}:{x.type}' for x in f.schema_arrow))
  if f.metadata.num_rows:
   print(next(f.iter_batches(batch_size=1)).to_pandas().to_dict('records'))
 elif p.endswith('.jsonl'):
  with open(p) as f:
   for i in range(2):
    print(f.readline()[:1800].strip())
 elif p.endswith('.csv'):
  print(pd.read_csv(p,nrows=1).to_dict('records'))
 else:
  print(open(p).read()[:2500])
