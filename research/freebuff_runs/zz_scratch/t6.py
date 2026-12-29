import pyarrow.parquet as pq, glob, os, sys, time
import pandas as pd, numpy as np
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
cols=['ticker','side','bid','ask','mid','model_p','game_start_utc','pregame','ask_valid']
dfs=[]
tot=0
for f in files:
    t=pq.read_table(f, columns=cols)
    d=t.to_pandas()
    tot+=len(d)
    d=d[d['pregame']==True]
    dfs.append(d)
print('tot rows', tot, flush=True)
q=pd.concat(dfs, ignore_index=True)
print('pregame rows', len(q), flush=True)
m=q[q['model_p'].notna() & q['ask'].notna() & q['mid'].notna() & q['ask_valid']==True]
print('model rows', len(m), flush=True)
print('sides', m['side'].value_counts().to_dict(), flush=True)
print('distinct tickers in model rows', m['ticker'].nunique(), flush=True)
g=m['game_start_utc'].dropna()
print('game_start null frac', g.isna().mean(), flush=True)
import collections
c=collections.Counter(x[:10] for x in g.astype(str))
print(sorted(c.items())[:40], flush=True)
