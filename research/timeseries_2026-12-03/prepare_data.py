#!/usr/bin/env python3
"""Export permitted local logs using the system pandas that wrote their pickles."""
from pathlib import Path
import hashlib, json
import pandas as pd
R=Path('/workspace/master-betting'); O=Path('/tmp/timeseries_2026_12_03'); O.mkdir(exist_ok=True)
choices=[('nba','points'),('nba','rebounds'),('nba','assists'),('nba','threes'),('nhl','points'),('nhl','sog')]
for sport in ('nba','nhl'):
 df=pd.read_pickle(R/f'data/projection_cache/{sport}_raw.pkl')
 df.to_csv(O/f'{sport}_raw.csv',index=False)
parts=[]
for sport,stat in choices:
 df=pd.read_pickle(R/f'data/projection_cache/{sport}_{stat}_scored.pkl')
 df=df[(df['date'].astype(str)>='2025-01-01') & (df['asof'].astype(str)<df['date'].astype(str))].copy()
 df=df[df['actual'].notna() & df['line'].notna() & df['C1'].notna()]
 df=df.drop_duplicates(['gid','pid','line'])
 df['hash']=df.apply(lambda r:hashlib.sha256(f"{sport}|{stat}|{r['gid']}|{r['pid']}|{r['line']}".encode()).hexdigest(),axis=1)
 df=df.sort_values('hash').head(160).copy();df['sport']=sport;df['stat_name']=stat
 parts.append(df[['sport','stat_name','gid','pid','date','line','actual','C1','market_p','asof','block','player','hash']])
out=pd.concat(parts).sort_values(['date','sport','gid','pid']);out.to_csv(O/'candidates.csv',index=False)
print('candidates',len(out),'range',out.date.min(),out.date.max())
