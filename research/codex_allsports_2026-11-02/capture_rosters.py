"""Read current public NHL rosters into research-only cache."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib,json,urllib.request
from pathlib import Path
OUT=Path(__file__).resolve().parent/'sources'
source=json.loads((OUT/'nhl_2026-11-03.json').read_text())
teams=set()
for e in source.get('events',[]):
 for t in e['competitions'][0]['competitors']:teams.add(t['team']['abbreviation'])
FIX={'LA':'LAK','SJ':'SJS','TB':'TBL','NJ':'NJD'}
def capture(team):
 url=f'https://api-web.nhle.com/v1/roster/{FIX.get(team,team)}/20262027'
 path=OUT/f'roster_nhl_{team}.json'
 if path.exists():return team,'cached'
 if (OUT/f'roster_nhl_{team}.receipt.json').exists():return team,'cached failure; no retry'
 meta=dict(url=url,fetched_at=datetime.now(timezone.utc).isoformat())
 try:
  with urllib.request.urlopen(url,timeout=25) as response:body=response.read();meta['status']=response.status
  json.loads(body);path.write_bytes(body);meta['sha256']=hashlib.sha256(body).hexdigest()
 except Exception as e:meta['error']=str(e)
 (OUT/f'roster_nhl_{team}.receipt.json').write_text(json.dumps(meta,indent=2))
 return team,meta.get('error','ok')
with ThreadPoolExecutor(max_workers=5) as pool:
 for r in pool.map(capture,sorted(teams)):print(*r,flush=True)
