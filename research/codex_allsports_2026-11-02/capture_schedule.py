"""Explicit public GETs; cache only in this research run."""
import hashlib,json,urllib.request
from datetime import datetime,timezone
from pathlib import Path
OUT=Path(__file__).resolve().parent/'sources'
OUT.mkdir(exist_ok=True)
queries=[('nhl_2026-11-03','https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261103'),
         ('nfl_2026-11-05','https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261105')]
queries += [(f'cfb_2026-11-{d:02d}',f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates=202611{d:02d}&groups=80&limit=1000') for d in range(3,8)]
for name,url in queries:
 path=OUT/(name+'.json')
 if path.exists():continue
 if (OUT/(name+'.receipt.json')).exists():continue
 meta=dict(url=url,fetched_at=datetime.now(timezone.utc).isoformat())
 try:
  with urllib.request.urlopen(url,timeout=25) as response:body=response.read();meta['status']=response.status
  obj=json.loads(body);path.write_bytes(body);meta.update(sha256=hashlib.sha256(body).hexdigest(),events=len(obj.get('events',[])))
 except Exception as e:meta['error']=str(e)
 (OUT/(name+'.receipt.json')).write_text(json.dumps(meta,indent=2))
 print(name,meta.get('events'),meta.get('error'),flush=True)
