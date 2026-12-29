#!/usr/bin/env python3
"""Assess event-order timestamps for the fixed historical replay sample."""
import collections, datetime as dt, gzip, hashlib, json, time
from pathlib import Path
import requests
root=Path('research/model_continuous/round_154')
sample=json.loads(Path('research/model_continuous/round_153/shot_crosscheck.json').read_text())['sample_game_ids']
def secs(c):
 try:
  a,b=c.split(':'); return 60*int(a)+float(b)
 except (ValueError,TypeError,AttributeError):
  try:return float(c)
  except (ValueError,TypeError):return None
def sk(e):
 a=e.get('ath') or []; return (e.get('p'),e.get('c'),e.get('x'),str(a[0]) if a else None)
def fk(e):
 a=e.get('participants') or []; return (e.get('period',{}).get('number'),e.get('clock',{}).get('displayValue'),e.get('text'),str(a[0].get('athlete',{}).get('id')) if a else None)
def timestamp(x):
 try:
  t=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
  if t.utcoffset() is None:return None
  return t
 except (AttributeError,ValueError):return None
s=requests.Session(); rows=[]; snaps=[]; receipts=[]
for gid in sample:
 try:
  resp=s.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary',params={'event':gid},timeout=25); resp.raise_for_status(); full=resp.json()['plays']
  slim=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 except (requests.RequestException,KeyError,ValueError,OSError) as e:
  receipts.append({'gid':gid,'error':str(e)}); continue
 receipts.append({'gid':gid,'sha256':hashlib.sha256(resp.content).hexdigest(),'fetched_at_utc':dt.datetime.now(dt.timezone.utc).isoformat()})
 index=collections.defaultdict(list); times=[]
 for i,e in enumerate(full):
  index[fk(e)].append(i); times.append(timestamp(e.get('wallclock')))
  rows.append({'gid':gid,'i':i,'id':e.get('id'),'key':fk(e),'wallclock':e.get('wallclock')})
 selected={}
 for e in slim:
  p=e.get('p'); typ=e.get('t'); t=secs(e.get('c')); k=None
  if p in (1,2,3) and typ=='End Period': k='Q'+str(p)
  elif p==4 and t is not None and 0<t<=360: k='Q4_last6'
  if k and k not in selected:selected[k]=e
 for bucket,e in selected.items():
  matches=index[sk(e)]; record={'gid':gid,'bucket':bucket,'key':sk(e),'match_count':len(matches)}
  if len(matches)==1:
   i=matches[0]; t=times[i]; rest=times[i+1:]
   record.update(index=i,wallclock=full[i].get('wallclock'),timestamp_valid=t is not None,subsequent_equal=sum(v==t for v in rest if v is not None) if t else None,subsequent_earlier=sum(v<t for v in rest if v is not None) if t else None)
  snaps.append(record)
 time.sleep(.1)
with gzip.open(root/'timestamp_events.jsonl.gz','wt') as f:
 for row in rows:f.write(json.dumps(row,sort_keys=True)+'\n')
(root/'timestamp_snapshots.json').write_text(json.dumps(snaps,indent=2)+'\n')
def summary(rows,snaps):
 by=collections.defaultdict(list)
 for r in rows:by[r['gid']].append(r)
 ordered=[v for rr in by.values() for v in zip(rr,rr[1:])]
 validpairs=[(timestamp(a['wallclock']),timestamp(b['wallclock'])) for a,b in ordered if timestamp(a['wallclock']) and timestamp(b['wallclock'])]
 unique=[x for x in snaps if x['match_count']==1]; valid=[x for x in unique if x['timestamp_valid']]
 return {'events':len(rows),'games':len(by),'events_valid_timestamp':sum(timestamp(x['wallclock']) is not None for x in rows),'adjacent_valid_pairs':len(validpairs),'adjacent_inversions':sum(b<a for a,b in validpairs),'adjacent_equal':sum(b==a for a,b in validpairs),'games_with_inversions':sum(any(timestamp(b['wallclock'])<timestamp(a['wallclock']) for a,b in zip(rr,rr[1:]) if timestamp(a['wallclock']) and timestamp(b['wallclock'])) for rr in by.values()),'snapshots':len(snaps),'snapshot_unmatched':sum(x['match_count']==0 for x in snaps),'snapshot_nonunique':sum(x['match_count']>1 for x in snaps),'snapshot_unique':len(unique),'snapshot_valid_timestamp':len(valid),'snapshots_with_later_equal_timestamp':sum(x['subsequent_equal']>0 for x in valid),'snapshots_with_later_earlier_timestamp':sum(x['subsequent_earlier']>0 for x in valid),'later_equal_events':sum(x['subsequent_equal'] for x in valid),'later_earlier_events':sum(x['subsequent_earlier'] for x in valid),'by_bucket':{bucket:{'n':len(v),'equal':sum(x.get('subsequent_equal',0)>0 for x in v if x.get('timestamp_valid')),'earlier':sum(x.get('subsequent_earlier',0)>0 for x in v if x.get('timestamp_valid'))} for bucket in ('Q1','Q2','Q3','Q4_last6') for v in [[x for x in snaps if x['bucket']==bucket]]}}
result={'method':'Full ESPN current historical archives; event timestamps are not proof of receipt time or synchronized Kalshi prices. Fixed sample from round 153. No outcomes or estimators scored.','sample_games':len(sample),'fetch_success':sum('error' not in x for x in receipts),'receipts':receipts,'summary':summary(rows,snaps)}
(root/'timestamp_audit.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps({k:v for k,v in result.items() if k!='receipts'},indent=2))
