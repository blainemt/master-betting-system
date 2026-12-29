#!/usr/bin/env python3
"""One public GET-only CBB quote snapshot, never intentionally request outcomes."""
import datetime as dt, gzip, importlib.util, json, math, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
S=H.parents[2]/'round_223'/'selector.py'
spec=importlib.util.spec_from_file_location('r223selector', S)
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
target=dt.date(2026,12,2)
if dt.datetime.now(ZoneInfo('America/New_York')).date()!=target-dt.timedelta(days=1):
 raise SystemExit('capture window closed')
reads=[]; selected=[]; counts={}; errors=[]; pregame=False
try:
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261202','limit':1000,'groups':50})
 r=s.get(url); reads.append(r); schedule=s.body(r)['events']
 if not isinstance(schedule,list) or any(e.get('status',{}).get('type',{}).get('state')!='pre' for e in schedule):
  raise ValueError('schedule not entirely pregame; raw receipt excluded')
 pregame=True
 events=[];cursor='';seen=set();complete=False
 for _ in range(10):
  q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
  if cursor:q['cursor']=cursor
  r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r); d=s.body(r)
  if not isinstance(d.get('events'),list):raise ValueError('missing event list')
  events.extend(d['events']);cursor=d.get('cursor') or ''
  if not cursor:complete=True;break
  if cursor in seen:raise ValueError('repeated cursor')
  seen.add(cursor)
 if not complete:raise ValueError('incomplete pagination')
 end=dt.datetime.fromisoformat(reads[-1]['end']);games=s.schedule(schedule,target);evs=s.event_map(events,'KXNCAAMBGAME',target);used=set()
 counts={'schedule_games':len(games),'date_events':len(evs),'excluded':{}}
 def cost(p):return p+0.07*p*(1-p)
 def pair(ps):
  total=sum(cost(x) for x in ps)
  stress=None if any(x+.01>1 for x in ps) else sum(cost(x+.01) for x in ps)
  return {'asks':ps,'cost':total,'bound':1-total,'stress_cost':stress,'stress_bound':None if stress is None else 1-stress}
 for key,ev in sorted(evs.items()):
  try:
   rows=s.rows(ev)
   if len(rows)!=2:raise ValueError('not exactly two priced teams')
   matches=[g for g in games if s.same_teams(list(rows),g['teams'])]
   if len(matches)!=1:raise ValueError('not uniquely matched')
   game=matches[0]
   if game['id'] in used:raise ValueError('duplicate game')
   if (game['start']-end).total_seconds()<95*60:raise ValueError('too near start')
   teams=sorted(rows.values(),key=lambda x:x['ticker'])
   raw_by={m.get('ticker'):m for m in ev['markets']}
   flags=[]
   for t in teams:
    raw=raw_by[t['ticker']]; v=raw.get('no_ask_dollars')
    if v is None and raw.get('no_ask') is not None:v=float(raw['no_ask'])/100
    if v is not None:
     try:
      f=float(v)
      if math.isfinite(f) and abs(f-(1-t['bid']))>1e-8:flags.append(t['ticker'])
     except (TypeError,ValueError):flags.append(t['ticker'])
   if flags:raise ValueError('direct NO ask disagrees with complement')
   selected.append({'schedule_id':game['id'],'scheduled_start':game['start'].isoformat(),'event_ticker':ev['event_ticker'],'teams':teams,'yes_pair':pair([t['ask'] for t in teams]),'no_pair_derived':pair([1-t['bid'] for t in teams]),'displayed_size':'not authenticated'})
   used.add(game['id'])
  except (KeyError,ValueError,TypeError) as e:
   k=str(e);counts['excluded'][k]=counts['excluded'].get(k,0)+1
 counts['selected']=len(selected)
 for side in ['yes_pair','no_pair_derived']:
  counts[side+'_positive']=sum(x[side]['bound']>1e-10 for x in selected)
  counts[side+'_stress_positive']=sum(x[side]['stress_bound'] is not None and x[side]['stress_bound']>1e-10 for x in selected)
except Exception as e:errors.append(f'{type(e).__name__}: {str(e)[:200]}');selected=[]
receipt={'target':str(target),'reads':reads,'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha(S.read_bytes())}
raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
with (H/'receipt.json.gz').open('xb') as f:
 with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
result={'target':str(target),'counts':counts,'errors':errors,'selected':selected,'receipt_sha256':s.sha((H/'receipt.json.gz').read_bytes()),'all_schedule_events_pregame':pregame}
with (H/'capture.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({'counts':counts,'errors':errors}))
