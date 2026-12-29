import pyarrow.parquet as pq, glob, os, sys, time
import pandas as pd
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
cols=['ticker','side','bid','ask','mid','model_p','game_start_utc','snapshot_ts_utc','pregame','ask_valid','game_id','series','market_type','event_ticker']
t0=time.time()
dfs=[]
for f in files:
    t=pq.read_table(f, columns=cols)
    d=t.to_pandas()
    dfs.append(d)
print('read+topd all', time.time()-t0, flush=True)
q=pd.concat(dfs, ignore_index=True)
print('total rows', len(q), flush=True)
print(q.head(5).to_string(), flush=True)
