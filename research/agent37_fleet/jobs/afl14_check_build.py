
import json,pandas as pd,numpy as np
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
B=F/'outputs/afl14_staging_build/000/output'
Q=pd.read_parquet(B/'books.parquet')
print(Q.head(3).to_string())
print(Q.groupby(['sport','phase','source']).gid.nunique().to_string())
O=Q[Q.phase=='open'].copy()
O['lead']=(O.start-O.t)/3600
print(O.groupby('sport').lead.describe().to_string())
print(pd.crosstab(O.sport,O.bookmaker).to_string())
N=O[O.sport=='NFL'].copy()
d=pd.to_datetime(N.game_date);N['season']=np.where(d.dt.month>=7,d.dt.year,d.dt.year-1)
print(pd.crosstab(N.season,N.market,values=N.gid,aggfunc='nunique').to_string())
K=pd.read_parquet(B/'kalshi.parquet')
print(K.head(8).to_string())
print(K.groupby(['sport','market']).agg(rows=('gid','size'),games=('gid','nunique')).to_string())
A=json.load(open(F/'jobs/afl14_stage/team_aliases.json'))['alias']
for n in ['denver broncos','miami dolphins','los angeles chargers','washington football team']:
 print(n,A['NFL'].get(n))
G=pd.read_parquet(F/'jobs/afl14_stage/games.parquet')
print(G[(G.sport=='NFL')&(G.game_date=='2020-10-18')].to_string())
C=pd.read_parquet(F/'jobs/afl14_stage/build/canonical_tipoff_utc.parquet')
print(C.groupby('sport').head(3).to_string())
print(C.groupby('sport').game_date.agg(['size','min','max']).to_string())
