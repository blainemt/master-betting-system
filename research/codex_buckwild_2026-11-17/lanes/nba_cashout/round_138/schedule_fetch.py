#!/usr/bin/env python3
"""Save bounded public league-issued schedule sources, without credentials."""
import base64, datetime as dt, gzip, hashlib, json, urllib.error, urllib.request
from pathlib import Path
R=Path(__file__).resolve().parent
sources={
 'NBA':'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-11-30_03_15PM.pdf',
 'NFL':'https://media.nfl.com/content/dam/communications/football-communications/2026/news/05%2014%2026%20-%202026%20NFL%20Schedule%20-%20By%20Week.pdf',
}
def stamp(): return dt.datetime.now(dt.timezone.utc).isoformat()
for sport,url in sources.items():
 dst=R/('official_'+sport.lower()+'_schedule.json.gz')
 if dst.exists(): raise SystemExit('refusing overwrite')
 rec={'sport':sport,'url':url,'started_utc':stamp()}
 try:
  req=urllib.request.Request(url,headers={'Accept':'application/pdf','User-Agent':'paper-schedule-study/1'},method='GET')
  with urllib.request.urlopen(req,timeout=15) as res:
   rec['status']=res.status; data=res.read(8_000_001)
  if len(data)>8_000_000: rec['error']='size cap'
  elif not data.startswith(b'%PDF'): rec['error']='not PDF'
  else: rec['sha256']=hashlib.sha256(data).hexdigest(); rec['body_base64']=base64.b64encode(data).decode(); rec['bytes']=len(data)
 except urllib.error.HTTPError as e: rec['status']=e.code;rec['error']='HTTP error'
 except (urllib.error.URLError,TimeoutError,OSError) as e: rec['error']=type(e).__name__
 rec['ended_utc']=stamp()
 with dst.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(json.dumps(rec,sort_keys=True).encode())
 print(sport,rec.get('status'),rec.get('error'),rec.get('bytes'))
