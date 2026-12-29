
import json,pandas as pd,numpy as np
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
B=F/'outputs/afl14_staging_build/000/output'
Q=pd.read_parquet(B/'books.parquet')
print('timing violations',int((Q.t>=Q.canonical_start).sum()))
O=Q[Q.phase=='open'].copy()
O['lead']=(O.start-O.t)/3600
N=O[O.sport=='NFL'].copy()
d=pd.to_datetime(N.game_date);N['season']=np.where(d.dt.month>=7,d.dt.year,d.dt.year-1)
print(N.groupby(['season','market']).agg(games=('gid','nunique'),median_lead=('lead','median'),p25=('lead',lambda x:x.quantile(.25)),p75=('lead',lambda x:x.quantile(.75))).to_string())
print(O.groupby(['sport','gid','market']).bookmaker.nunique().groupby('sport').describe().to_string())
K=pd.read_parquet(B/'kalshi.parquet')
print(K.head(8).to_string())
print(K.groupby(['sport','market']).agg(rows=('gid','size'),games=('gid','nunique')).to_string())
A=json.load(open(F/'jobs/afl14_stage/team_aliases.json'))['alias']
for n in ['denver broncos','miami dolphins','los angeles chargers','washington football team']:
 print(n,A['NFL'].get(n))
G=pd.read_parquet(F/'jobs/afl14_stage/games.parquet')
print(G[(G.sport=='NFL')&(G.game_date=='2020-10-18')].to_string())
