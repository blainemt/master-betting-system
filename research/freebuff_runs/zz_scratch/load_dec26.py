import pyarrow.parquet as pq, glob, os, sys, time
import pandas as pd, numpy as np
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
cols=['ticker','side','bid','ask','mid','model_p','game_start_utc','pregame','ask_valid','snapshot_ts_utc','series','market_type']
dfs=[]
for f in files:
    t=pq.read_table(f, columns=cols)
    d=t.to_pandas()
    d=d[(d['pregame']==True) & (d['model_p'].notna()) & (d['ask'].notna()) & (d['mid'].notna()) & (d['ask_valid']==True)]
    dfs.append(d)
q=pd.concat(dfs, ignore_index=True)
q['ts']=pd.to_datetime(q['snapshot_ts_utc'], utc=True, errors='coerce')
q=q.sort_values('ts').groupby('ticker', as_index=False).tail(1)
r=pd.read_json(base+'research/forward_tracker/results.jsonl', lines=True)
res=r.set_index('ticker')
m=q.join(res, on='ticker', how='left')
m['gs']=pd.to_datetime(m['game_start_utc'], utc=True, errors='coerce')
m['etdate']=(m['gs'].dt.tz_convert('America/New_York').dt.date)
m['hit']=(m['side']=='yes')==m['result'].eq('yes')
m=m[['ticker','side','bid','ask','mid','model_p','game_start_utc','etdate','result','hit','series','market_type']]
m.to_parquet(base+'research/freebuff_runs/zz_scratch/dec26_legs.parquet')
print('saved', len(m))
print(m.head(3).to_string())
