import pandas as pd,numpy as np
from pathlib import Path
I=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_inputs')
L=pd.read_parquet(I/'ticket_legs.parquet')
P=pd.read_parquet(I/'ticket_times.parquet')
L=L.merge(P[['combo','placed_t']],on='combo')
E=pd.read_parquet(I/'events.parquet')
d=L[L.game_date=='2026-12-26']
print(d[['combo','sport','game','game_date','placed_t','timing','leg_live_placement','outcome']].head(12).to_string())
print(pd.to_datetime(d.placed_t,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').describe())
print(E[E.game_date=='2026-12-26'][['sport','gid','home','away','start']].head(30).to_string())
C=pd.read_parquet(I/'canonical_tipoff_utc.parquet')
L['gk']=L.sport+':'+L.game.astype(str)
print('missing canonical by date')
m=~L.gk.isin(set(C.game_key))
print(L[m].groupby('game_date').size().tail(12).to_dict())
print('timing missing',L[m].timing.value_counts(dropna=False).to_dict())
