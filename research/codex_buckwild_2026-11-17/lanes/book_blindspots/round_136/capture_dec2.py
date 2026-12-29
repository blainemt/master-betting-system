#!/usr/bin/env python3
"""One GET-only CBB pregame price snapshot. Never requests outcomes."""
import datetime as dt, gzip, hashlib, importlib.util, json, math, os, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
S=H.parents[2]/'round_223'/'selector.py'
spec=importlib.util.spec_from_file_location('r223selector',S)
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
target=dt.date(2026,12,2)
now=dt.datetime.now(ZoneInfo('America/New_York'))
if now.date()!=target-dt.timedelta(days=1): raise SystemExit('capture window closed')
reads=[];errors=[];selected=[];counts={}
try:
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261202','limit':1000,'groups':50})
 r=s.get(url);reads.append(r);schedule=s.body(r)['events']
 # Reject the entire response if any game has left the pregame state.
 if not isinstance(schedule,list) or any(e.get('status',{}).get('type',{}).get('state')!='pre' for e in schedule):raise ValueError('schedule not entirely pregame')
 events=[];cursor='';seen=set();complete=False
 for _ in range(10):
  q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
  if cursor:q['cursor']=cursor
  r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);d=s.body(r)
  if not isinstance(d.get('events'),list):raise ValueError('missing event list')
  events.extend(d['events']);cursor=d.get('cursor') or ''
  if not cursor:complete=True;break
  if cursor in seen:raise ValueError('repeated cursor')
  seen.add(cursor)
 if not complete:raise ValueError('incomplete pagination')
 end=dt.datetime.fromisoformat(reads[-1]['end']);games=s.schedule(schedule,target);evs=s.event_map(events,'KXNCAAMBGAME',target);used=set()
 counts={'schedule_games':len(games),'date_events':len(evs),'excluded':{}}
 for key,ev in sorted(evs.items()):
  try:
   rows=s.rows(ev)
   if len(rows)!=2:raise ValueError('not exactly two priced teams')
   matches=[g for g in games if s.same_teams(list(rows),g['teams'])]
   if len(matches)!=1:raise ValueError('not uniquely matched')
   game=matches[0]
   if game['id'] in used:raise ValueError('duplicate game')
   if (game['start']-end).total_seconds()<95*60:raise ValueError('too near start')
   team=sorted(rows.values(),key=lambda x:(-x['ask'],x['ticker']));a,b=team[0]['ask'],team[1]['ask'];m=a+b-1
   if not (.4<=a<=.95 and .05<=b<=.95 and -1e-10<=m<=.2+1e-10):raise ValueError('outside price bands')
   p=a/(a+b);logit=math.log(p/(1-p));sig=lambda z:1/(1+math.exp(-z))
   selected.append({'schedule_id':game['id'],'scheduled_start':game['start'].isoformat(),'event_ticker':ev['event_ticker'],'favorite':team[0],'underdog':team[1],'overround':m,'forecasts':{'baseline':p,'plus':sig(logit+.5*m),'minus':sig(logit-.5*m)},'displayed_size':'not authenticated'})
   used.add(game['id'])
  except (KeyError,ValueError,TypeError) as e:
   k=str(e);counts['excluded'][k]=counts['excluded'].get(k,0)+1
 counts['selected']=len(selected)
except Exception as e:errors.append(f'{type(e).__name__}: {str(e)[:200]}');selected=[]
receipt={'target':str(target),'reads':reads,'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture_dec2.py').read_bytes()),'selector_sha256':s.sha(S.read_bytes())}
raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
with (H/'receipt_dec2.json.gz').open('xb') as f:
 with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
result={'target':str(target),'counts':counts,'errors':errors,'selected':selected,'receipt_sha256':s.sha((H/'receipt_dec2.json.gz').read_bytes())}
with (H/'capture_dec2.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({'counts':counts,'errors':errors}))
