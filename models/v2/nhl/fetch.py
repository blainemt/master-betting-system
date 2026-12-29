import json,time, pathlib,requests,concurrent.futures
ROOT=pathlib.Path(__file__).resolve().parents[3]; CACHE=ROOT/'data/raw/nhl_v2'
def get(url,path):
 path=CACHE/path;path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists(): return json.loads(path.read_text())
 for i in range(3):
  try:
   r=requests.get(url,timeout=40);r.raise_for_status();d=r.json();path.write_text(json.dumps(d));return d
  except Exception:
   if i==2: raise
   time.sleep(i+1)
def fetch():
 jobs=[(f'https://api-web.nhle.com/v1/gamecenter/{2023020000+i}/boxscore',f'box/{2023020000+i}.json') for i in range(1,1313)]
 # Paginated season queries avoid thousands of per-game REST calls.
 def fetch_chunk(args):
  season,report,chunk=args
  start=0
  while True:
   expr=f'seasonId={season}{season+1}%20and%20gameTypeId=2%20and%20gameId%3E={season}02{chunk:04d}%20and%20gameId%3C={season}02{min(chunk+199,1312):04d}'
   url=f'https://api.nhle.com/stats/rest/en/skater/{report}?isAggregate=false&isGame=true&start={start}&limit=100&sort=%5B%7B%22property%22:%22gameId%22,%22direction%22:%22ASC%22%7D,%7B%22property%22:%22playerId%22,%22direction%22:%22ASC%22%7D%5D&cayenneExp={expr}'
   d=get(url,f'complete_stats/{season}_{report}_{chunk}_{start}.json')
   if start+len(d.get('data',[]))>=d.get('total',0) or not d.get('data'):break
   start+=len(d['data'])
  print('stats',season,report,chunk,start,flush=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  list(pool.map(fetch_chunk,[(s,r,c) for s in (2023,2024,2025,2026) for r in ('timeonice','summary') for c in range(1,1313,200)]))
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  for i,_ in enumerate(pool.map(lambda j:get(*j),jobs)):
   if i%200==0:print('boxes',i,flush=True)
if __name__=='__main__':fetch()
