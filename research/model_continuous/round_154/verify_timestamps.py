#!/usr/bin/env python3
"""Independently recount archived timestamp checks and re-fetch five games."""
import collections,datetime as dt,gzip,json
from pathlib import Path
import requests
root=Path('research/model_continuous/round_154')
with gzip.open(root/'timestamp_events.jsonl.gz','rt') as f: rows=[json.loads(x) for x in f]
snaps=json.loads((root/'timestamp_snapshots.json').read_text()); reported=json.loads((root/'timestamp_audit.json').read_text())
by=collections.defaultdict(list)
for row in rows:by[row['gid']].append(row)
def t(x):
 try:
  v=dt.datetime.fromisoformat(x.replace('Z','+00:00')); return v if v.utcoffset() is not None else None
 except (ValueError,AttributeError):return None
pairs=[(a,b) for game in by.values() for a,b in zip(game,game[1:]) if t(a['wallclock']) is not None and t(b['wallclock']) is not None]
ct=collections.Counter()
ct.update(events=len(rows),games=len(by),events_valid_timestamp=sum(t(x['wallclock']) is not None for x in rows),adjacent_valid_pairs=len(pairs),adjacent_inversions=sum(t(b['wallclock'])<t(a['wallclock']) for a,b in pairs),adjacent_equal=sum(t(b['wallclock'])==t(a['wallclock']) for a,b in pairs),games_with_inversions=len({a['gid'] for a,b in pairs if t(b['wallclock'])<t(a['wallclock'])}),snapshots=len(snaps),snapshot_unmatched=sum(x['match_count']==0 for x in snaps),snapshot_nonunique=sum(x['match_count']>1 for x in snaps))
for x in snaps:
 game=by[x['gid']]; matches=[e for e in game if e['key']==x['key']]; assert len(matches)==x['match_count']
 if len(matches)!=1:continue
 ct['snapshot_unique']+=1; event=matches[0]; assert event['i']==x['index'] and event['wallclock']==x['wallclock']
 stamp=t(event['wallclock']); assert (stamp is not None)==x['timestamp_valid']
 if stamp is None:continue
 ct['snapshot_valid_timestamp']+=1
 same=sum(t(e['wallclock'])==stamp for e in game[event['i']+1:] if t(e['wallclock']) is not None)
 earlier=sum(t(e['wallclock'])<stamp for e in game[event['i']+1:] if t(e['wallclock']) is not None)
 assert (same,earlier)==(x['subsequent_equal'],x['subsequent_earlier'])
 ct['later_equal_events']+=same; ct['later_earlier_events']+=earlier
 ct['snapshots_with_later_equal_timestamp']+=int(same>0); ct['snapshots_with_later_earlier_timestamp']+=int(earlier>0)
for k,v in ct.items(): assert reported['summary'][k]==v,(k,v,reported['summary'][k])
# Independently identify the original replay's four prefix markers in saved slim files.
for gid in by:
 slim=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']; expected={}
 for e in slim:
  p=e.get('p'); clock=e.get('c'); typ=e.get('t'); bucket=None
  if p in (1,2,3) and typ=='End Period':bucket='Q'+str(p)
  elif p==4 and isinstance(clock,str) and ':' in clock:
   mm,ss=clock.split(':'); seconds=60*int(mm)+float(ss)
   if 0<seconds<=360:bucket='Q4_last6'
  if bucket and bucket not in expected:
   a=e.get('ath') or []; expected[bucket]=[p,clock,e.get('x'),str(a[0]) if a else None]
 actual={x['bucket']:x['key'] for x in snaps if x['gid']==gid}
 assert expected==actual and len(expected)==4
ids=[r for r in reported['receipts'] if 'error' not in r]; selected=[ids[i]['gid'] for i in (0,9,19,29,38)]
for gid in selected:
 r=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary',params={'event':gid},timeout=25); r.raise_for_status(); full=r.json()['plays']; saved=by[gid]; assert len(full)==len(saved)
 for e,v in zip(full,saved):
  a=e.get('participants') or []; key=[e.get('period',{}).get('number'),e.get('clock',{}).get('displayValue'),e.get('text'),str(a[0].get('athlete',{}).get('id')) if a else None]
  assert (e.get('id'),key,e.get('wallclock'))==(v['id'],v['key'],v['wallclock'])
out={'counts_independently_verified':dict(ct),'rechecked_game_ids':selected,'rechecked_events':sum(len(by[g]) for g in selected),'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
(root/'timestamp_verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
