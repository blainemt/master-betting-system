"""Small sequential unauthenticated source probe, cached; never buys access."""
import gzip,json,time,urllib.request,urllib.error,hashlib
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'data/raw/gap_i_sources';OUT.mkdir(exist_ok=True,parents=True)
urls={
 'tog_robots.txt':'https://theoddsgap.com/robots.txt',
 'tog_data.html':'https://theoddsgap.com/data',
 'cfbd_availability.html':'https://api.collegefootballdata.com/data-availability',
 'endzone_cfb.html':'https://endzoneapi.com/college-football',
}
receipts=[]
def fetch(name,url):
 p=OUT/name
 if p.exists():return p.read_bytes()
 if Path(str(p)+'.gz').exists():return gzip.open(str(p)+'.gz','rb').read()
 req=urllib.request.Request(url,headers={'User-Agent':'ResearchAudit/1.0 (public data; no authentication)'})
 try:
  with urllib.request.urlopen(req,timeout=40) as r:body=r.read();status=r.status;headers=dict(r.headers)
 except urllib.error.HTTPError as e:body=e.read();status=e.code;headers=dict(e.headers)
 except Exception as e:body=str(e).encode();status=None;headers={}
 p.write_bytes(body);receipt=dict(url=url,status=status,headers=headers,fetched_at=datetime.now(timezone.utc).isoformat(),sha256=hashlib.sha256(body).hexdigest(),bytes=len(body))
 (OUT/(name+'.receipt.json')).write_text(json.dumps(receipt,indent=2));receipts.append(receipt);time.sleep(1.1);return body
for name,url in urls.items():fetch(name,url)
import urllib.robotparser
robot=urllib.robotparser.RobotFileParser();robot.parse((OUT/'tog_robots.txt').read_text().splitlines())
for name,path in [('tog_cfb_props.json','/api/props-export?market=player_rush_yds&anchor=first_seen&format=json'),('tog_cfb_games.json','/api/odds-export.json?sport=americanfootball_ncaaf'),('tog_cfb_logs.json','/api/player-game-logs-export?league=cfb&format=json')]:
 url='https://theoddsgap.com'+path
 if robot.can_fetch('ResearchAudit',url):fetch(name,url)
 else:receipts.append(dict(url=url,skip='robots disallows'))
(ROOT/'research/loop_runs/gap_register_2026-10-30/I_SOURCE_PROBE.json').write_text(json.dumps(receipts,indent=2))
print('Free source probe complete',flush=True)
