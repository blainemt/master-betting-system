import pandas as pd,numpy as np,json,sys
from pathlib import Path
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';C=F/'jobs/afl4_priced_inputs/track_c'
b=pd.read_parquet(C/'box_pg.parquet',columns=['gid','pid','date_et','season_label','team','opp','name','min','starter','dnp','played'],filters=[('date_et','<=','2026-12-26')])
b=b[b.season_label=='2026-27']
print('nba teams',sorted(b.team.dropna().unique()))
print(b[['starter','dnp','played']].describe().to_string())
print('dup',b.duplicated(['pid','date_et']).sum(),b.name.nunique(),b.pid.nunique())
n=pd.read_parquet(C/'fs_nhl_dataset.parquet',columns=['gid','pid','name','team','date','season','cur_toi'],filters=[('date','<=','2026-12-26')])
n=n[n.season=='2026-27'];print('nhl teams',sorted(n.team.dropna().unique()));print(n.name.head(10).tolist());print('dup',n.duplicated(['pid','date']).sum())
t=pd.read_parquet(C/'box_team.parquet',filters=[('date_et','<=','2026-12-26')]);print(t.tail(2).to_string())
g=pd.read_csv(R/'data/raw/nfl_games.csv',usecols=['game_id','season','game_type','week','gameday','away_team','home_team','spread_line','total_line'])
g=g[(g.season==2026)&(g.gameday<='2026-12-26')];print(g.head());print(g.groupby('week').gameday.agg(['min','max']).to_string())
A=pd.read_parquet(F/'jobs/afl8_inputs/rfq_fills.parquet');print(A.head(3).to_string());print(A.date.min(),A.date.max())
B=pd.read_parquet(F/'jobs/afl8_inputs/fullboard_legs.parquet')
B=B[(B.timing=='pregame')&(B.ask>=.8)]
print(B.groupby('sport').game_date.agg(['min','max','nunique']))
print(B[B.sport=='NBA'].groupby('family').line.describe().to_string())
print(B[B.sport=='NHL'].groupby('family').line.describe().to_string())
print(B[B.sport=='NFL'].ticker.str.split('-').str[0].value_counts())
print(B.ticker.str.split('-').str.len().value_counts())
