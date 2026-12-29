#!/usr/bin/env python3
"""Map the fixed candidates to league-issued schedule documents; no market reads."""
import base64,datetime as dt,gzip,hashlib,json,re,subprocess
from pathlib import Path
R=Path(__file__).resolve().parent
maps={'NBA':{'INDCLE':'2026-12-02T00:00:00Z','MEMPHI':'2026-12-02T00:00:00Z','ATLMIA':'2026-12-02T00:30:00Z','NYKCHI':'2026-12-02T01:00:00Z','TORHOU':'2026-12-02T01:30:00Z','LACPHX':'2026-12-02T02:00:00Z','UTAGSW':'2026-12-02T03:00:00Z','MINPOR':'2026-12-02T04:00:00Z'},'NFL':{'CINCLE':'2026-12-06T18:00:00Z','JACCHI':'2026-12-06T18:00:00Z'}}
expected={'NBA':['07:00 (ET)   IND@CLE','MEM@PHI','07:30 (ET)   ATL@MIA','08:00 (ET)   NYK@CHI','08:30 (ET)   TOR@HOU','09:00 (ET)   LAC@PHX','10:00 (ET)   UTA@GSW','11:00 (ET)   MIN@POR'],'NFL':['Sunday, December 06, 2026','Jacksonville Jaguars at Chicago Bears','Cincinnati Bengals at Cleveland Browns']}
source={}
for sport in maps:
 rec=json.loads(gzip.decompress((R/('official_'+sport.lower()+'_schedule.json.gz')).read_bytes()))
 raw=base64.b64decode(rec['body_base64'],validate=True)
 assert hashlib.sha256(raw).hexdigest()==rec['sha256']
 parsed=subprocess.run(['pdftotext','-layout','-','-'],input=raw,stdout=subprocess.PIPE,check=True).stdout.decode()
 if not all(x in parsed for x in expected[sport]): raise ValueError('schedule mismatch '+sport)
 if sport=='NFL':
  block=parsed.split('Sunday, December 06, 2026',1)[1].split('Monday, December 07, 2026',1)[0]
  for name in ('Jacksonville Jaguars at Chicago Bears','Cincinnati Bengals at Cleveland Browns'):
   line=next(x for x in block.splitlines() if name in x)
   if '1:00p' not in line: raise ValueError('unexpected NFL time')
 source[sport]={'url':rec['url'],'sha256':rec['sha256'],'receipt_started_utc':rec['started_utc'],'receipt_ended_utc':rec['ended_utc']}
candidates=json.loads((R/'candidate_roster.json').read_text())
out={'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'schedule_sources':source,'candidates':{},'note':'Dates and times from official schedule documents; game starts can change. This is not proof of settlement rules or a fill.'}
for sport,items in candidates['candidates'].items():
 out['candidates'][sport]=[]
 for c in items:
  starts={}
  for leg in c['legs']:
   m=re.search(r'26DEC(?:01|06)([A-Z]+)-',leg['ticker'])
   if not m or m.group(1) not in maps[sport]: raise ValueError('unmapped '+leg['ticker'])
   starts[leg['ticker']]=maps[sport][m.group(1)]
  out['candidates'][sport].append({**c,'leg_start_utc':starts})
with (R/'forward_roster.json').open('x') as f: json.dump(out,f,indent=2,sort_keys=True); f.write('\n')
print({s:len(v) for s,v in out['candidates'].items()})
