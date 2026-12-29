import pandas as pd, numpy as np
base='/workspace/master-betting/'
d=pd.read_parquet(base+'research/freebuff_runs/fs_parlay_legs.parquet')
print('shape', d.shape)
for c in ['season','raw_season','price_source','side','market']:
    print(c, d[c].value_counts(dropna=False).to_dict())
print('date min/max', d['date'].min(), d['date'].max())
print('gid count', d['gid'].nunique())
g=d.groupby('season')['gid'].nunique()
print(g)
for c in ['ask','fair','hit','f_p_model','f_p_market','actual']:
    print(c, 'nulls', d[c].isna().sum())
print(d[['season','date','gid','market','side','line','ask','fair','hit','price_source','f_p_model','f_p_market']].head(8).to_string())
