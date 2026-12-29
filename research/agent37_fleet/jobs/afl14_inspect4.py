
import pandas as pd,glob,json,os,collections
R='/workspace/master-betting';F=R+'/research/agent37_fleet'
for sp in ['nba','nhl']:
 d=pd.read_parquet(f'{R}/research/runpod_gpu/batch16_build/data/{sp}_games.parquet')
 d=d[d.date.astype(str)<='2026-12-26']
 print(sp,len(d),d.date.min(),d.date.max());print(d.head(2).to_dict('records'))
d=pd.read_parquet(R+'/data/cbb/games.parquet',columns=['game_id','game_day','home_name','home_display','away_name','away_display','home_score','away_score','final','neutral','home_abbr','away_abbr'])
d=d[d.game_day.astype(str)<='2026-12-26']
print('cbb',len(d),d.game_day.min(),d.game_day.max());print(d.head(2).to_dict('records'))
with open(R+'/data/raw/cfb/games.jsonl') as f:
 x=json.loads(f.readline())
 print('cfb keys',list(x))
 for k in ['teams','home','away','home_score','away_score','scores','odds']:
  if k in x:print(k,str(x[k])[:1800])
for p in sorted(glob.glob(F+'/jobs/afl13_inputs/paid_*.parquet')):
 d=pd.read_parquet(p,columns=['sport','dataset','market','game_date','price_type','price_source'])
 d=d[d.game_date<='2026-12-26']
 print('==',os.path.basename(p))
 print(d.groupby(['dataset','market','price_type','price_source'],dropna=False).game_date.agg(['size','min','max']).to_string())
