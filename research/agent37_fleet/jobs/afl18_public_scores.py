import json,urllib.request,time,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pandas as pd,numpy as np
W=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl18_work')
MAX='2026-12-26'
def get(url):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as r:return json.loads(r.read())
  except Exception as e:
   err=e;time.sleep(1+i)
 raise RuntimeError(f'{url}: {type(err).__name__}')

def espn(job):
 sp,path,month=job
 url=f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={month}&limit=1000'
 d=get(url);rows=[]
 for e in d.get('events',[]):
  st=pd.Timestamp(e['date'])
  if st.tzinfo is None:st=st.tz_localize('UTC')
  date=st.tz_convert('America/New_York').strftime('%Y-%m-%d')
  if date>MAX:continue
  if e.get('season',{}).get('type') not in [2,3,5]:continue
  c=e['competitions'][0]
  if not c.get('status',e.get('status',{})).get('type',{}).get('completed'):continue
  ts={x['homeAway']:x for x in c['competitors']}
  if 'home' not in ts or 'away' not in ts:continue
  h,a=ts['home'],ts['away']
  try:hs=float(h['score']);aws=float(a['score'])
  except:continue
  rows.append(dict(sport=sp,gid=str(e['id']),game_date=date,start_utc=st.tz_convert('UTC').isoformat(),home=h['team']['displayName'],away=a['team']['displayName'],hs=hs,away_score=aws,source='ESPN public scoreboard'))
 return rows

def mlb(year):
 end=min(f'{year}-12-26',MAX)
 url=f'https://statsapi.mlb.com/api/v1/schedule?sportId=1&startDate={year}-03-01&endDate={end}&gameTypes=R,F,D,L,W'
 d=get(url);rows=[]
 for day in d.get('dates',[]):
  for g in day.get('games',[]):
   date=g.get('officialDate','')
   if not date or date>MAX:continue
   if g.get('status',{}).get('abstractGameState')!='Final':continue
   h=g['teams']['home'];a=g['teams']['away']
   if h.get('score') is None or a.get('score') is None:continue
   rows.append(dict(sport='MLB',gid=str(g['gamePk']),game_date=date,start_utc=g['gameDate'],home=h['team']['name'],away=a['team']['name'],hs=float(h['score']),away_score=float(a['score']),source='MLB StatsAPI public schedule'))
 return rows

if __name__=='__main__':
 jobs=[]
 for sp,path in [('NBA','basketball/nba'),('NHL','hockey/nhl')]:
  for se in range(2021,2025):
   for m in pd.period_range(f'{se}-09',f'{se+1}-07',freq='M'):
    jobs.append((sp,path,m.strftime('%Y%m')))
 rows=[];errors=[]
 with ThreadPoolExecutor(max_workers=4) as ex:
  fs=[(j,ex.submit(espn,j)) for j in jobs]+[(('MLB',y),ex.submit(mlb,y)) for y in range(2022,2027)]
  for j,f in fs:
   try:rows.extend(f.result())
   except Exception as e:errors.append(str(e));print('ERROR',e,flush=True)
 S=pd.DataFrame(rows).drop_duplicates(['sport','gid'])
 assert (S.game_date>='2026-12-27').sum()==0
 dt=pd.to_datetime(S.game_date)
 S['season']=np.where(S.sport=='MLB',dt.dt.year,np.where(dt.dt.month>=8,dt.dt.year,dt.dt.year-1))
 S.to_parquet(W/'public_scores.parquet',index=False)
 print(S.groupby(['sport','season']).agg(games=('gid','size'),days=('game_date','nunique'),lo=('game_date','min'),hi=('game_date','max')).to_string())
 print('errors',errors)
