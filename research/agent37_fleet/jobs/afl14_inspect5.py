
import pandas as pd,numpy as np,json,glob,os
R='/workspace/master-betting';F=R+'/research/agent37_fleet'
C=pd.read_parquet(F+'/jobs/afl13_inputs/contracts.parquet')
print(pd.crosstab(C.sport,C.family).to_string())
G=C[C.family.isin(['Total','Spread','ML','Moneyline','Game','Winner'])]
for (sp,fa),d in G.groupby(['sport','family']):
 print(sp,fa,d.ticker.head(3).tolist(),d.side.head(3).tolist())
Q=pd.read_parquet(F+'/jobs/afl13_inputs/quote_events.parquet')
print(Q.describe().to_string())
X=pd.read_parquet(F+'/jobs/afl13_stage/market/crossbook.parquet')
print(X.groupby(['sport','family']).size().to_string())
for fa,d in X.groupby('family'):
 print(d[['ticker','side','family','home_line','event_id','game_key']].head(4).to_string())
print(open(F+'/jobs/afl13_inputs/team_mapping.json').read()[2400:])
