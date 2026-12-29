import pyarrow.parquet as pq, glob, os, json
import pandas as pd, numpy as np
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
frames=[]
for f in files:
    t=pq.read_table(f)
    frames.append(t.to_pandas())
q=pd.concat(frames, ignore_index=True)
print('total rows', len(q))
print('cols', q.columns.tolist())
print(q[['snapshot_ts_utc','ticker','side','bid','ask','mid','model_p','game_start_utc','pregame','ask_valid']].head(8).to_string())
print('n null model_p', q['model_p'].isna().sum(), 'n null ask', q['ask'].isna().sum(), 'n null mid', q['mid'].isna().sum())
print('pregame true count', q['pregame'].sum())
print('distinct tickers', q['ticker'].nunique())
# forward results
r=pd.read_json(base+'research/forward_tracker/results.jsonl', lines=True)
print('results rows', len(r), r.columns.tolist())
res=r.set_index('ticker')
m=q.merge(res[['result','settled','status']], left_on='ticker', right_index=True, how='left')
print('merged nulls result:', m['result'].isna().sum(), 'settled:', m['settled'].isna().sum())
m['gs']=pd.to_datetime(m['game_start_utc'], utc=True, errors='coerce')
m['etdate']=(m['gs'].dt.tz_convert('America/New_York').dt.normalize())
print('etdates', m['etdate'].dt.date.nunique())
print(m['etdate'].dt.date.value_counts().sort_index().tail(40).to_string())
