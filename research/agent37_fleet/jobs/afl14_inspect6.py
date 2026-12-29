
import os,glob,json,collections
import pandas as pd,numpy as np
R='/workspace/master-betting';F=R+'/research/agent37_fleet'
base=R+'/data/odds_api_historical'
for sp in ['nba','nhl','ncaab','ncaaf']:
 fs=sorted(glob.glob(base+f'/game_snapshots/sport={sp}/*.parquet'))
 d=pd.read_parquet(fs[0])
 d=d[d.commence_time.str[:10]<='2026-12-26']
 print('==',sp,len(fs),d.market.value_counts().to_dict())
 print(d[['snapshot_ts','commence_time','home_team','away_team','bookmaker','market','outcome','point','price']].head(4).to_string())
for p in sorted(glob.glob(base+'/_probes/**/*.json',recursive=True)):
 try:
  x=json.load(open(p))
  print(os.path.relpath(p,base),list(x)[:8] if isinstance(x,dict) else type(x).__name__,x.get('timestamp') if isinstance(x,dict) else '')
 except Exception as e:print(p,type(e).__name__)
# CFB scoreboard teams
x=json.load(open(R+'/data/raw/cfb/scoreboard/20261026.json'))
ev=x.get('events',[])
print('cfb events',len(ev))
if ev:
 c=ev[0]['competitions'][0]['competitors'][0]
 print({k:c.get(k) for k in ['id','homeAway','score']}, {k:c['team'].get(k) for k in ['id','abbreviation','displayName','location','name','shortDisplayName']})
# MLB candidates
for p in glob.glob(R+'/research/freebuff_runs/fbq530_work/*'):
 if p.endswith(('.parquet','.jsonl','.csv','.json')):print('mlb',os.path.basename(p),os.path.getsize(p))
