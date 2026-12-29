#!/usr/bin/env python3
"""Independent receipt arithmetic and matchup check; exposed historical event only."""
import base64,gzip,hashlib,json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent;old=P.parent/'round_135';r=json.loads((P/'results.json').read_text());changed=[x for x in r['rows'] if not x['old_usable'] and x['usable']]
assert len(changed)==1 and changed[0]['reason']=='S';x=changed[0]
with gzip.open(old/'receipts.json.gz','rt') as f:a=json.load(f)
with gzip.open(P/'new_receipts.json.gz','rt') as f:b=json.load(f)
assert len(b)==1
for z in a+b:
 if 'body' in z:assert hashlib.sha256(base64.b64decode(z['body'])).hexdigest()==z['sha256']
score_url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+x['date'].replace('-','')+'&limit=200'
score=[z for z in a if z['url']==score_url];summary=[z for z in b if z['url'].endswith('event='+x['event_id'])];assert len(score)==len(summary)==1
s=json.loads(base64.b64decode(score[0]['body']));d=json.loads(base64.b64decode(summary[0]['body']));events=[e for e in s['events'] if str(e['id'])==x['event_id']];assert len(events)==1
e=events[0];c=e['competitions'][0];norm=lambda a:{'GS':'GSW','SAN':'SAS'}.get(a,a)
assert e['status']['type']['completed'] is True and e['status']['period']==4
assert datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()==x['date']
assert {q['homeAway']:norm(q['team']['abbreviation']) for q in c['competitors']}==x['expected']
assert str(d['header']['id'])==x['event_id'];head=d['header']['competitions'][0];assert head['status']['type']['completed'] is True
scores={norm(t['team']['abbreviation']):int(t['score']) for t in head['competitors']};teams={}
for section in d['boxscore']['players']:
 code=norm(section['team']['abbreviation']);g=section['statistics'][0];names=g['names'];points=mins=players=0
 for player in g['athletes']:
  if player.get('didNotPlay'):continue
  stats=player['stats'];minutes=stats[names.index('MIN')]
  if ':' in minutes:
   m,s=minutes.split(':');m=int(m)+int(s)/60
  else:m=int(minutes)
  if m>0:players+=1;mins+=m;points+=int(stats[names.index('PTS')])
 assert points==scores[code] and abs(mins-240)<=2 and players>=5
 teams[code]={'players':players,'minutes':mins,'points':points}
assert {t['homeAway']:int(t['score']) for t in head['competitors']}==x['box_scores']
assert {t['homeAway']:int(t['score']) for t in head['competitors']}!=x['period_scores']
result={'checks':['sha256_previous_and_new_responses','unique_scoreboard_event','arena_local_date','both_teams_and_home_away','completed_regulation','summary_event_id','both_teams_minutes_points','conflict_agreement'], 'teams':teams,'old_box_score':x['box_scores'],'old_period_score':x['period_scores'],'limitations':'Does not independently check every player stat, provenance, or availability when past forecasts were made.'}
(P/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
