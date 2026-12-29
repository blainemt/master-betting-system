#!/usr/bin/env python3
"""Compare future schedule fields only; do not inspect outcomes or market bodies."""
import base64, collections, csv, datetime as dt, gzip, hashlib, json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
receipt = HERE.parent/'round_143/attempts/20261201T122820702303Z.json.gz'
archive = ROOT/'data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'
PT, ET = ZoneInfo('America/Los_Angeles'), ZoneInfo('America/New_York')
lo, hi = dt.date(2026,12,3), dt.date(2026,12,28)
alias = {'JAC':'JAX', 'WSH':'WAS', 'LA':'LAR', 'ARZ':'ARI'}
def team(x): return alias.get(x, x)
def iso(x): return x.astimezone(dt.timezone.utc).isoformat()
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def fileinfo(p):
 s=p.stat()
 return {'path':str(p.relative_to(ROOT)), 'sha256':sha(p), 'mtime_utc':dt.datetime.fromtimestamp(s.st_mtime,dt.timezone.utc).isoformat()}

a = []
with archive.open(newline='') as f:
 for row in csv.DictReader(f):
  if row['season'] != '2026' or row['game_type'] != 'REG': continue
  date = dt.date.fromisoformat(row['gameday'])
  if not lo-dt.timedelta(days=1) <= date <= hi+dt.timedelta(days=1): continue
  if not row['gametime']:
   a.append({'game_id':row['game_id'],'error':'missing_gametime'}); continue
  kickoff = dt.datetime.fromisoformat(row['gameday']+'T'+row['gametime']).replace(tzinfo=ET)
  if lo <= kickoff.astimezone(PT).date() <= hi:
   a.append({'game_id':row['game_id'],'away':team(row['away_team']),'home':team(row['home_team']),'utc':iso(kickoff)})

with gzip.open(receipt,'rt') as f: reads=json.load(f)['reads']
e = {}; conflicts=[]; statuses=[]
for read in reads:
 if 'site.api.espn.com/' not in read['url']: continue
 statuses.append({'url':read['url'],'status':read.get('http_status'), 'start':read['start'], 'end':read['end']})
 if read.get('http_status') != 200: continue
 raw=base64.b64decode(read['body_b64'])
 if hashlib.sha256(raw).hexdigest()!=read['sha256']: raise ValueError('receipt hash mismatch')
 body=json.loads(raw)
 for event in body.get('events',[]):
  kickoff=dt.datetime.fromisoformat(event['date'].replace('Z','+00:00'))
  if not lo <= kickoff.astimezone(PT).date() <= hi: continue
  for c in event.get('competitions',[]):
   sides={x.get('homeAway'):team(x['team']['abbreviation']) for x in c.get('competitors',[])}
   if set(sides)!={'home','away'}: raise ValueError('invalid competitors')
   obj={'event_id':event['id'],'away':sides['away'],'home':sides['home'],'utc':iso(kickoff),'time_valid':c.get('timeValid')}
   if event['id'] in e and e[event['id']]!=obj: conflicts.append(event['id'])
   e[event['id']]=obj

def index(rows):
 out=collections.defaultdict(list)
 for row in rows:
  if 'error' not in row: out[(row['away'],row['home'])].append(row)
 return out
ai, ei=index(a),index(e.values())
pairs=sorted(set(ai)|set(ei)); rows=[]
for pair in pairs:
 x,y=ai.get(pair,[]),ei.get(pair,[])
 if len(x)!=1 or len(y)!=1:
  status='archive_only' if len(x)==1 and not y else 'espn_only' if len(y)==1 and not x else 'duplicate_pair'
 elif x[0]['utc']==y[0]['utc']: status='match'
 else: status='kickoff_mismatch'
 rows.append({'away':pair[0], 'home':pair[1], 'status':status, 'archive':x, 'espn':y})
summary_path = HERE.parent/'round_143/attempts/20261201T122820702303Z.summary.json'
summary = json.loads(summary_path.read_text())
reported = {row['game']['event_id']:row['reason'] for row in summary['games']}
summary_check = {'only_summary': sorted(set(reported)-set(e)), 'only_reconstructed': sorted(set(e)-set(reported)), 'reason_for_disagreements': {row['espn'][0]['event_id']:reported.get(row['espn'][0]['event_id']) for row in rows if row['status']=='kickoff_mismatch' and len(row['espn'])==1}}
out={'inputs':[fileinfo(receipt),fileinfo(archive),fileinfo(summary_path)], 'original_matcher_comparison':summary_check, 'espn_schedule_requests':statuses,
     'archive_count':len(a),'espn_count':len(e),'espn_conflicts':conflicts,
     'archive_invalid':[x for x in a if 'error' in x],
     'counts':dict(collections.Counter(r['status'] for r in rows)), 'pairs':rows,
     'limitations':['Archive mtime is not an authenticated publication timestamp.', 'Archive gametime is assumed Eastern; verify independently.', 'A shared upstream source or later schedule revision can defeat source independence.', 'No quote freshness, execution, market eligibility, outcomes or final schedule are established.']}
with (HERE/'schedule_comparison_v2.json').open('x') as f: json.dump(out,f,indent=2,sort_keys=True); f.write('\n')
print(json.dumps({k:out[k] for k in ('archive_count','espn_count','counts','espn_conflicts','archive_invalid')}))
