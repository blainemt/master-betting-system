import pandas as pd
from pathlib import Path
I=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_inputs')
for n in ['kalshi.parquet','books.parquet','events.parquet','canonical_tipoff_utc.parquet']:
 import pyarrow.parquet as pq
 cols=pq.read_schema(I/n).names
 print(n,cols)
 use=[c for c in ['sport','game_date','game_key','gid','market','bookmaker','t','ask','ticker','side'] if c in cols]
 d=pd.read_parquet(I/n,columns=use)
 if 'game_date' in d:d=d[d.game_date.astype(str)>='2026-08-01']
 print(d.groupby('sport',observed=True).size().to_dict())
 if 'sport' in d:print(d[d.sport=='NCAAF'].head(4).to_string())
