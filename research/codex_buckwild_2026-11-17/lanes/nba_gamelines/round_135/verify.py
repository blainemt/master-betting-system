#!/usr/bin/env python3
"""Independent receipt, fixed mapping, score and aggregate cross-check."""
import base64,gzip,hashlib,json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
with gzip.open(P/'receipts.json.gz','rt') as f: receipts=json.load(f)
byurl={r['url']:r for r in receipts};assert len(byurl)==len(receipts)
for r in receipts:
 if 'body' in r:assert hashlib.sha256(base64.b64decode(r['body'])).hexdigest()==r['sha256']
def doc(r):return json.loads(base64.b64decode(r['body']))
res=json.loads((P/'results.json').read_text());assert len(res['rows'])==9
z={'POR':'America/Los_Angeles','LAL':'America/Los_Angeles','LAC':'America/Los_Angeles','ATL':'America/New_York','NOP':'America/Chicago','UTA':'America/Denver','SAS':'America/Chicago','WAS':'America/New_York'}
for row in res['rows']:
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+row['date'].replace('-','')+'&limit=200';d=doc(byurl[url]);ids=[]
 for e in d['events']:
  try:
   c=e['competitions'][0];codes={x['homeAway']:('SAS' if x['team']['abbreviation']=='SAN' else x['team']['abbreviation']) for x in c['competitors']};dt=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo(z[row['expected']['home']])).date().isoformat()
   if codes==row['expected'] and dt==row['date'] and e['status']['type']['completed'] is True:ids.append(str(e['id']))
  except (KeyError,TypeError,ValueError):pass
 assert len(ids)==row['scoreboard_matches']
 if ids:assert ids==[row['event_id']]
 if row['usable']:
  d=doc(byurl['https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+row['event_id']]);scores=row['validated']['scores']
  for section in d['boxscore']['players']:
   team=section['team']['abbreviation'];v=row['validated']['teams'][team];group=section['statistics'][0];names=group['names'];ath=[a for a in group['athletes'] if not a.get('didNotPlay') and a.get('stats')];
   ps=sum(int(a['stats'][names.index('PTS')]) for a in ath);minutes=sum(int(a['stats'][names.index('MIN')]) for a in ath);assert ps==scores[v['side']] and ps==v['sums']['PTS'] and minutes==v['minutes'] and len(ath)==v['players']
a=[x for x in res['rows'] if x['reason']=='A'];assert len(a)==7 and sum(x['usable'] for x in a)==2 and sum(x['summary_retrieved'] for x in a)==3
s=[x for x in res['rows'] if x['reason']=='S'];assert len(s)==2 and not any(x['usable'] for x in s)
assert sorted(x['validation'] for x in a).count('reject:minute_format')==1
result={'checks_passed':True,'receipts':len(receipts),'mapped_scoreboards':3,'valid_absent':2,'invalid_absent':1,'unmapped_absent':4,'conflict_unmapped':2,'scope':'Recomputed hashes, strict team/date/final scoreboard mappings, and participant point/minute totals in passed boxes; does not reproduce full validator or prove provider independence, publication time, true score or any market edge.'}
(P/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
