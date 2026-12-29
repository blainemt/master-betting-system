import pyarrow.parquet as pq, glob, os, sys, time, collections
import pandas as pd, numpy as np
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
cols=['ticker','side','bid','ask','mid','model_p','game_start_utc','pregame','ask_valid','snapshot_ts_utc']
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
m['hit']=(m['side']=='yes')==(m['result'].eq('yes'))
ok=m[m['result'].notna() & m['settled'].eq(True) & (m['settle_kind'].astype(str)!='scalar')]
print('total dedup legs', len(m))
print('with result', m['result'].notna().sum(), 'settled', m['settled'].eq(True).sum())
print('ok legs', len(ok))
print('settle_kind vals', m['settle_kind'].value_counts(dropna=False).to_dict())
print('result vals', m['result'].value_counts(dropna=False).to_dict())
print('etdate count', ok['etdate'].nunique())
c=collections.Counter(ok['etdate'])
print(sorted(c.items()))
print('sport counts (ticker prefix):')
c2=collections.Counter(t.split('-')[0] for t in ok['ticker'])
print(c2)
# check hit consistency
print('hit rate', ok['hit'].mean())
# for side no, hit should be result=='no'
bad=ok[(ok['side']=='no') & (ok['hit']!=(ok['result']=='no'))]
print('bad no hits', len(bad))
