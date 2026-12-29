"""Bounded serial unauthenticated NHL PBP freshness fill; cache only O2 directory."""
import sys,json,time,urllib.request,gzip,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/raw/matchup_O2/pbp';OUT.mkdir(parents=True,exist_ok=True)
report=[];jobs={}
for root in (ROOT/'data/raw/nhl_box',ROOT/'data/raw/nhl_v2/box'):
 for p in root.glob('202602*.json'):
  d=json.load(open(p));day=datetime.fromisoformat(d['startTimeUTC'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  if '2026-10-01'<=day<='2026-10-28' and d.get('gameState') in ('OFF','FINAL'):jobs[d['id']]=day
for gid,day in sorted(jobs.items()):
 dest=OUT/f'{gid}.json.gz';original=ROOT/f'data/raw/nhl_pbp/{gid}.json.gz'
 if dest.exists() or original.exists():continue
 url=f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play'
 row=dict(gid=gid,day=day,url=url,receipt_utc=datetime.now(ZoneInfo('UTC')).isoformat())
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'NHL historical research (public unauthenticated)'})
  with urllib.request.urlopen(req,timeout=25) as response:raw=response.read(8_000_000)
  d=json.loads(raw)
  if d.get('id')!=gid or d.get('gameState') not in ('OFF','FINAL') or not d.get('plays'):raise ValueError('not complete native game')
  with gzip.open(dest,'wb') as f:f.write(raw)
  row.update(status='cached',sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
 except Exception as e:row.update(status='unavailable',error=str(e)[:200])
 report.append(row);print(gid,row['status'],flush=True);time.sleep(1)
 if len(report)>=160:break
(ROOT/'research/loop_runs/matchup_2026-10-30/O2_FETCH.json').write_text(json.dumps(report,indent=2))
print('fresh PBP',sum(r['status']=='cached' for r in report),'/',len(report),flush=True)
