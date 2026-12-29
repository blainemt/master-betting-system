"""Refresh missing completed CFB games with public GETs, research cache only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import hashlib,json,urllib.request
from pathlib import Path
OUT=Path(__file__).resolve().parent/'sources'
BOX=OUT/'cfb_summary';BOX.mkdir(exist_ok=True)

def capture(path,url):
 if path.exists():return json.loads(path.read_text())
 receipt=path.with_name(path.name+'.receipt.json')
 if receipt.exists():return {}
 meta=dict(url=url,fetched_at=datetime.now(timezone.utc).isoformat())
 try:
  with urllib.request.urlopen(url,timeout=25) as response:body=response.read();meta['status']=response.status
  result=json.loads(body);path.write_bytes(body);meta['sha256']=hashlib.sha256(body).hexdigest()
 except Exception as e:result={};meta['error']=str(e)
 receipt.write_text(json.dumps(meta,indent=2))
 return result

events={}
for j in range(9):
 day=(datetime(2026,10,25)+timedelta(days=j)).strftime('%Y%m%d')
 obj=capture(OUT/f'cfb_recent_{day}.json',f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates={day}&groups=80&limit=1000')
 for e in obj.get('events',[]):
  if e.get('status',{}).get('type',{}).get('completed'):events[e['id']]=e
print('completed games discovered',len(events),flush=True)
def summary(event):
 eid=event['id'];obj=capture(BOX/f'{eid}.json',f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/summary?event={eid}')
 return eid,bool(obj.get('boxscore'))
with ThreadPoolExecutor(max_workers=5) as pool:
 for eid,success in pool.map(summary,events.values()):print(eid,success,flush=True)
