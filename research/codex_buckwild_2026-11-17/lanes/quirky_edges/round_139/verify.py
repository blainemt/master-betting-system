#!/usr/bin/env python3
"""Verify custody and count, without inspecting game scores or settlement."""
import base64, datetime as dt, gzip, hashlib, json, subprocess
from pathlib import Path
P=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
d=json.loads(gzip.decompress((P/'receipt.json.gz').read_bytes()))
commit='670cfc688'
protocol=subprocess.check_output(['git','show',commit+':'+str((P/'PREREG.md').relative_to(Path.cwd()))])
code=subprocess.check_output(['git','show',commit+':'+str((P/'capture.py').relative_to(Path.cwd()))])
assert sha(protocol)==d['prereg_sha256'] and sha(code)==d['code_sha256']
committed=dt.datetime.fromisoformat(subprocess.check_output(['git','show','-s','--format=%cI',commit],text=True).strip())
results=[]
for r in d['receipts']:
 b=base64.b64decode(r['body_b64'],validate=True);assert sha(b)==r['sha256']
 assert committed < dt.datetime.fromisoformat(r['start_utc']) <= dt.datetime.fromisoformat(r['end_utc'])
 assert r['status']==200
 results.append((r,json.loads(b)))
schedules=[v for r,v in results if '/scoreboard?' in r['url']]
event_pages=[v for r,v in results if '/events?' in r['url']]
assert len(schedules)==1 and len(event_pages)==1 and d['pagination_complete'] and not d['errors']
eligible=0
for e in schedules[0].get('events',[]):
 if e.get('status',{}).get('type',{}).get('state')!='pre':continue
 for c in e.get('competitions',[]):
  if any(t.get('homeAway')=='home' and t.get('team',{}).get('abbreviation') in {'UTA','BKN','MIL','DEN','HOU','IND','ORL','DET'} for t in c.get('competitors',[])):eligible+=1
summary={'protocol_commit':commit,'commit_time':committed.isoformat(),'first_request':d['receipts'][0]['start_utc'],'last_response':d['receipts'][-1]['end_utc'],'receipt_sha256':sha((P/'receipt.json.gz').read_bytes()),'receipt_hashes_valid':True,'scoreboard_games':len(schedules[0].get('events',[])),'eligible_venue_pregame_games':eligible,'event_pages':len(event_pages),'open_events_in_queried_series':sum(len(p.get('events',[])) for p in event_pages),'books_requested':d['books_requested'],'selected_legs':0,'settled_legs':0,'errors':d['errors']}
(P/'verification.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,sort_keys=True))
