from pathlib import Path
import requests,json,datetime as dt,time
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[3]; CACHE=ROOT/'data/raw/games_v2';CACHE.mkdir(exist_ok=True,parents=True)
def get(url,path):
 p=CACHE/path
 if p.exists():return json.loads(p.read_text())
 for i in range(3):
  try:
   r=requests.get(url,timeout=30);r.raise_for_status();j=r.json();p.write_text(json.dumps(j));return j
  except Exception:
   if i==2:raise
   time.sleep(1+i)
def espn(league,date):
 sport={'nba':'basketball','nfl':'football','nhl':'hockey'}[league]
 return get(f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard?dates={date.replace("-", "")}&limit=1000',f'espn_{league}_{date}.json')
def fetchall():
 # SBR-derived flancast90 mirror removed 2026-10-21 (SBR terms forbid reuse); never re-fetch.
 jobs=[]
 for year in range(2021,2027):
  start=dt.date(year,10,1);end=min(dt.date(year+1,7,1),dt.date(2026,10,22))
  d=start
  while d<end:
   jobs.append(('nba',d.isoformat()));d+=dt.timedelta(days=1)
  d=start
  while d<end:
   jobs.append(('nhl',d.isoformat()));d+=dt.timedelta(days=7)
 def run(job):
  l,d=job
  try:
   if l=='nba':espn(l,d)
   else:get(f'https://api-web.nhle.com/v1/schedule/{d}',f'nhl_schedule_{d}.json')
   return True
  except Exception as e:print('FAILED',job,str(e),flush=True);return False
 with ThreadPoolExecutor(max_workers=6) as ex:
  for i,ok in enumerate(ex.map(run,jobs)):
   if i%100==0:print(i,len(jobs),flush=True)
if __name__=='__main__':fetchall()
