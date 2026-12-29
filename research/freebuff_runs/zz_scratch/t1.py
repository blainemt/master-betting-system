import pyarrow.parquet as pq, glob, os, sys, time
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
t0=time.time()
frames=[]
for f in files:
    t=pq.read_table(f)
    frames.append(t.to_pandas())
    if len(frames)%100==0: print(len(frames), time.time()-t0, flush=True)
print('read done', time.time()-t0, flush=True)
import pandas as pd
q=pd.concat(frames, ignore_index=True)
print('total rows', len(q), flush=True)
print('cols', q.columns.tolist(), flush=True)
