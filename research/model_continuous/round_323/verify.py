#!/usr/bin/env python3
import collections, datetime, hashlib, json
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path('research/model_continuous/round_323'); result=json.loads((P/'results.json').read_text())
for name,digest in result['inputs_sha256'].items():
 assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest, name
src=[json.loads(x) for x in Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines()]
assert len(src)==84 and not (P/'rows.jsonl').read_text()
recognized={'personal foul','shooting foul','loose ball foul','personal take foul'}
cache={}; causes=collections.Counter()
def norm(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def sec(t):
 try:
  x=str(t).split(':')
  if len(x)==1:
   n=float(x[0]);return n if 0<=n<60 else None
  if len(x)!=2 or not 0<=float(x[1])<60:return None
  n=60*int(x[0])+float(x[1]);return n if 0<=n<=720 else None
 except (ValueError, TypeError):return None
def hist(gid):
 if gid in cache:return cache[gid]
 obj=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())
 day=datetime.datetime.fromisoformat(obj['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 ids={str(c['id']):norm(c['abbr']) for c in obj['competitors']}; stats={v:[0,0] for v in ids.values()}; q=[p for p in obj['plays'] if p.get('p')==4]
 quarter=collections.Counter(); late=collections.Counter(); last=721;reason=None
 for i,e in enumerate(q):
  t=sec(e.get('c'));kind=str(e.get('t','')).lower();team=ids.get(str(e.get('tm')))
  if t is None or t>last:reason='clock';break
  last=t
  if 'foul' in kind:
   if kind not in recognized or team is None:reason='unrecognized_foul_or_team';break
   quarter[team]+=1
   if t<=120:late[team]+=1
  if 'timeout' not in kind or t>120:continue
  if team is None:reason='timeout_team';break
  defense=next(a for a in stats if a!=team)
  valid=True
  for f in q[i+1:]:
   u=sec(f.get('c')); k=str(f.get('t','')).lower(); text=str(f.get('x','')).lower(); fteam=ids.get(str(f.get('tm')))
   if u is None or u>t:valid=False;break
   if t-u>24 or any(v in k for v in ('timeout','turnover','end period','end of')):break
   if 'foul' in k:
    if k not in recognized or fteam is None:valid=False
    break
   shot=any(v in k for v in ('shot','jumper','layup','dunk','hook')) and 'free throw' not in text and any(v in text for v in (' makes ',' misses ',' blocks '))
   if shot:
    if fteam is None:valid=False
    break
  if not valid:reason='sequence';break
  if quarter[defense]<4 and late[defense]==0:stats[defense][0]+=1
  stats[team][1]+=1
 if reason:causes[reason]+=1;cache[gid]=None
 else:cache[gid]=(day,stats)
 return cache[gid]
exc=collections.Counter()
for row in src:
 assert row['game_date']<'2026-11-29'
 groups=[]
 for field,team,which in [('player_history',row['team'],0),('opponent_history',row['opponent'],1)]:
  seen=set();valid=[]
  for day,gid,*_ in row[field]:
   gid=str(gid);day=str(day)
   if day>=row['game_date'] or gid in seen:continue
   seen.add(gid);v=hist(gid)
   if v is not None and v[0]==day and norm(team) in v[1]:valid.append(v[1][norm(team)][which])
  groups.append(valid)
 if any(len(g)<5 for g in groups):exc['fewer_than_5_games']+=1
 elif any(sum(g)<5 for g in groups):exc['fewer_than_5_timeouts']+=1
 else:raise AssertionError('independent verifier found eligible row')
assert dict(exc)==result['excluded'] and result['scored']==0
assert sum(causes.values())==result['history_problems']['excluded_q4_invalid_foul_or_clock']
output={'source_sides':len(src),'independently_eligible':0,'exclusions':dict(exc),'unique_games_read':len(cache),'invalid_q4_by_first_reason':dict(causes),'input_hashes_checked':len(result['inputs_sha256'])}
(P/'verification.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n');print(json.dumps(output,indent=2))
