import pyarrow.parquet as pq, glob, os, sys, time
import pandas as pd, numpy as np
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
cols=['ticker','side','bid','ask','mid','model_p','game_start_utc','pregame','ask_valid']
dfs=[]
for f in files:
    t=pq.read_table(f, columns=cols)
    d=t.to_pandas()
    d=d[(d['pregame']==True) & (d['model_p'].notna()) & (d['ask'].notna()) & (d['mid'].notna()) & (d['ask_valid']==True)]
    dfs.append(d)
q=pd.concat(dfs, ignore_index=True)
print('model legs rows', len(q), flush=True)
# dedupe per ticker: keep latest snapshot? need snapshot col; use game_start + order. Add snapshot_ts_utc
cols2=cols+['snapshot_ts_utc']
dfs=[]
for f in files:
    t=pq.read_table(f, columns=cols2)
    d=t.to_pandas()
    d=d[(d['pregame']==True) & (d['model_p'].notna()) & (d['ask'].notna()) & (d['mid'].notna()) & (d['ask_valid']==True)]
    dfs.append(d)
q=pd.concat(dfs, ignore_index=True)
print('rows2', len(q), flush=True)
q['ts']=pd.to_datetime(q['snapshot_ts_utc'], utc=True, errors='coerce')
q=q.sort_values('ts').groupby('ticker', as_index=False).tail(1)
print('deduped legs', len(q), flush=True)
r=pd.read_json(base+'research/forward_tracker/results.jsonl', lines=True)
res=r.set_index('ticker')
m=q.join(res, on='ticker', how='left')
print('join result null', m['result'].isna().sum(), 'settled null', m['settled'].isna().sum(), flush=True)
m['gs']=pd.to_datetime(m['game_start_utc'], utc=True, errors='coerce')
m['etdate']=(m['gs'].dt.tz_convert('America/New_York').dt.date)
print('etdates', m['etdate'].nunique(), flush=True)
print(m['etdate'].value_counts().sort_index().tail(35).to_string(), flush=True)
# hit definition
m['hit']=np.where(m['side']=='yes', m['result'].eq('yes'), m['result'].eq('no'))
print('hit counts', m['hit'].value_counts(dropna=False).to_dict(), flush=True)
print(m[['ticker','side','model_p','ask','mid','result','settled','etdate']].head(10).to_string(), flush=True)
