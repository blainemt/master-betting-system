import os,json,glob,re,collections
from pathlib import Path
import pandas as pd,numpy as np,pyarrow.parquet as pq,pyarrow as pa
pa.set_cpu_count(2)
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs'
W=J/'afl18_work';W.mkdir(exist_ok=True)
MAX='2026-12-26'

def season(sp,dates):
 d=pd.to_datetime(pd.Series(dates).astype(str).str[:10])
 if sp=='MLB':return d.dt.year.to_numpy()
 return np.where(d.dt.month>=7,d.dt.year,d.dt.year-1)

def scores():
 out=[]
 for sp in ['NBA','NHL']:
  d=pd.read_parquet(R/f'research/runpod_gpu/batch16_build/data/{sp.lower()}_games.parquet',filters=[('date','<=',MAX)])
  d=d[d.date.astype(str)<=MAX]
  out.append(pd.DataFrame(dict(sport=sp,gid=d.gid.astype(str),game_date=d.date.astype(str).str[:10],start_utc=d.start_utc.astype(str),home=d.home.astype(str),away=d.away.astype(str),hs=d.home_score,away_score=d.away_score)))
 d=pd.read_parquet(R/'research/freebuff_runs/fbq530_work/games_panel.parquet',columns=['game_pk','official_date','game_utc','game_number','double_header','settled','home_abbr','away_abbr','home_name','away_name','home_score','away_score'],filters=[('official_date','<=',MAX)])
 d=d[(d.official_date.astype(str)<=MAX)&(d.settled==1)]
 out.append(pd.DataFrame(dict(sport='MLB',gid=d.game_pk.astype(str),game_date=d.official_date.astype(str).str[:10],start_utc=d.game_utc.astype(str),home=d.home_abbr.astype(str),away=d.away_abbr.astype(str),hs=d.home_score,away_score=d.away_score)))
 S=pd.concat(out,ignore_index=True)
 S=S[S.hs.notna()&S.away_score.notna()].copy()
 assert (S.game_date>='2026-12-27').sum()==0
 S['season']=0
 for sp in S.sport.unique():
  m=S.sport==sp;S.loc[m,'season']=season(sp,S.loc[m,'game_date'])
 return S.drop_duplicates(['sport','gid'])

if __name__=='__main__':
 S=scores();S.to_parquet(W/'scores.parquet',index=False)
 print(S.head(3).to_string());print(S[S.sport=='MLB'].head(3).to_string())
 print('SCORES')
 print(S.groupby(['sport','season']).agg(games=('gid','size'),days=('game_date','nunique'),min=('game_date','min'),max=('game_date','max')).to_string())
 E=pd.read_parquet(J/'afl15_inputs/events.parquet',columns=['sport','event_id','game_date','gid'])
 E=E[E.game_date.astype(str)<=MAX]
 print('EVENTS')
 rows=[]
 for sp,g in E.groupby('sport'):
  g=g.copy();g['season']=season(sp,g.game_date)
  for se,z in g.groupby('season'):
   rows.append(dict(sport=sp,season=se,events=len(z),days=z.game_date.nunique(),min=z.game_date.min(),max=z.game_date.max()))
 print(pd.DataFrame(rows).to_string())
 A=R/'data/odds_api_historical'
 for kind in ['game_snapshots','events','event_odds','targets']:
  for sp in ['nba','nhl','mlb']:
   p=A/kind/f'sport={sp}'
   if not p.exists():
    print(kind,sp,'MISSING');continue
   fs=[x for x in p.rglob('*') if x.is_file()]
   c=collections.Counter()
   for x in fs:
    m=re.search(r'(20\d{2})-?(\d{2})',x.name)
    if m:c[m.group(1)]+=1
    else:c['other']+=1
   print(kind,sp,len(fs),dict(sorted(c.items())))
