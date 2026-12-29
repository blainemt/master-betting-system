
import os,glob,json,collections
import pandas as pd,numpy as np,pyarrow.parquet as pq
R='/workspace/master-betting'
N=pd.read_csv(R+'/research/agent37_fleet/jobs/afl13_stage/market/nfl_games.csv')
N=N[N.gameday.astype(str)<='2026-12-26'].copy()
print('NFL columns',list(N.columns))
print(N.tail(2)[[c for c in ['game_id','season','game_type','week','gameday','weekday','gametime','away_team','home_team','home_score','away_score','stadium','roof'] if c in N]].to_string())
files=sorted(glob.glob(R+'/data/odds_api_historical/game_snapshots/sport=nfl/*.parquet'))
parts=[]
for p in files:
 d=pd.read_parquet(p,columns=['sport','phase','snapshot_ts','event_id','commence_time','home_team','away_team','bookmaker','market','outcome','point','price'])
 d=d[d.market.isin(['totals','spreads'])]
 d=d[(d.commence_time.str[:10]<='2026-12-26')&(d.snapshot_ts.str[:10]<='2026-12-26')]
 parts.append(d)
D=pd.concat(parts,ignore_index=True)
D['lead']=(pd.to_datetime(D.commence_time,utc=True)-pd.to_datetime(D.snapshot_ts,utc=True)).dt.total_seconds()/3600
print(D.head(3).to_string())
print('phases',D.phase.value_counts().to_dict())
print('books',D.bookmaker.value_counts().to_dict())
D['year']=D.commence_time.str[:4]
for name,m in {'pre':D.lead>0,'early48':D.lead>=48,'early72':D.lead>=72,'close6':(D.lead>0)&(D.lead<=6)}.items():
 print(name,D[m].groupby(['year','market']).event_id.nunique().unstack(fill_value=0).to_dict())
print('nfl seasons',N[N.season>=2020].groupby('season').size().to_dict())
