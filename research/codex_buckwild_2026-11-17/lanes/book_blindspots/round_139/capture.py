#!/usr/bin/env python3
"""Precommitted, single GET-only CBB listing snapshot; no outcome queries."""
import collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
S=H.parents[2]/'round_223'/'selector.py'
spec=importlib.util.spec_from_file_location('selector',S); s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
TARGET=dt.date(2026,12,1)
SERIES=('KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL')
if dt.datetime.now(ZoneInfo('America/New_York')).date()!=TARGET:raise SystemExit('capture window closed')
reads=[];cnt=collections.Counter();out=[];errors=[]
try:
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50})
 r=s.get(url); original=s.body(r)['events']
 if not isinstance(original,list):raise ValueError('missing schedule')
 schedule=[]
 for e in original:
  if e.get('status',{}).get('type',{}).get('state')!='pre':continue
  try:
   c=e['competitions'][0]['competitors']; teams=[{'team':{k:x['team'].get(k,'') for k in ('displayName','shortDisplayName','location','name')}} for x in c]
   schedule.append({'id':e['id'],'date':e['date'],'status':{'type':{'state':'pre'}},'competitions':[{'competitors':teams}]})
  except (KeyError,IndexError,TypeError):cnt['schedule_sanitize_excluded']+=1
 reads.append({'url':r['url'],'start':r['start'],'end':r['end'],'status':r['status'],'sha256':r['sha256'],'sanitized_pregame_events':schedule})
 del original,r
 games=s.schedule(schedule,TARGET);events={}
 for series in SERIES:
  evs=[];cursor='';seen=set();complete=False
  for _ in range(10):
   q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
   if cursor:q['cursor']=cursor
   r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));d=s.body(r)
   if not isinstance(d.get('events'),list):raise ValueError('missing events '+series)
   if any(m.get('result') for ev in d['events'] for m in ev.get('markets',[])):raise ValueError('open market result populated; response not retained')
   reads.append(r)
   evs.extend(d['events']);cursor=d.get('cursor') or ''
   if not cursor:complete=True;break
   if cursor in seen:raise ValueError('repeating cursor '+series)
   seen.add(cursor)
  if not complete:raise ValueError('incomplete pages '+series)
  events[series]=s.event_map(evs,series,TARGET);cnt[series+'_events']=len(events[series])
 end=dt.datetime.fromisoformat(reads[-1]['end']);matched={};used=set()
 for suffix,ev in sorted(events[SERIES[0]].items()):
  try:
   rows=s.rows(ev)
   if len(rows)!=2:raise ValueError('winner_not_two_priced_teams')
   found=[g for g in games if s.same_teams(list(rows),g['teams'])]
   if len(found)!=1:raise ValueError('schedule_ambiguous')
   g=found[0]
   if g['id'] in used:raise ValueError('duplicate_game')
   if (g['start']-end).total_seconds()<95*60:raise ValueError('late')
   used.add(g['id']);matched[suffix]=g
  except (ValueError,KeyError,TypeError) as e:cnt['winner_excluded_'+str(e)]+=1
 cnt['schedule_games']=len(games);cnt['matched_games']=len(matched)
 def row(m,series,ev):
  if m.get('event_ticker')!=ev or m.get('status') not in ('active','open') or m.get('strike_type')!='greater' or m.get('cap_strike') is not None:raise ValueError('market_metadata')
  z=float(m['floor_strike']);sub=m.get('yes_sub_title','')
  if not math.isfinite(z) or abs((z-math.floor(z))-.5)>1e-7:raise ValueError('strike')
  pat=r'(.+?) wins by over (-?\d+(?:\.\d+)?) points' if series==SERIES[1] else r'Over (-?\d+(?:\.\d+)?) points'
  a=re.fullmatch(pat,sub)
  if not a:raise ValueError('subtitle')
  key=a.group(1) if series==SERIES[1] else 'total';st=float(a.group(2) if series==SERIES[1] else a.group(1))
  if abs(st-z)>1e-7:raise ValueError('subtitle_strike')
  primary=m.get('rules_primary');secondary=m.get('rules_secondary')
  if not primary or not secondary:raise ValueError('missing_rules')
  bid=float(m['yes_bid_dollars']);ask=float(m['yes_ask_dollars'])
  if not (math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1):raise ValueError('quote')
  if m.get('no_ask_dollars') is not None and abs(float(m['no_ask_dollars'])-(1-bid))>1e-8:raise ValueError('no_ask_mismatch')
  return {'ticker':m['ticker'],'strike':z,'key':key,'primary':re.sub(r'-?\d+(?:\.\d+)?','#',primary),'secondary':secondary,'yes_bid':bid,'yes_ask':ask}
 def price(a,b):
  def fee(p):return .07*p*(1-p)
  c=a+b+fee(a)+fee(b)
  if a+.01>1 or b+.01>1:stress=None
  else:stress=1-(a+.01+b+.01+fee(a+.01)+fee(b+.01))
  return {'asks':[a,b],'cost':c,'margin':1-c,'stress_margin':stress}
 for series in SERIES[1:]:
  for suffix,ev in sorted(events[series].items()):
   if suffix not in matched:cnt[series+'_no_matched_winner']+=1;continue
   groups=collections.defaultdict(list)
   for m in ev.get('markets',[]):
    try:
     rr=row(m,series,ev['event_ticker']);groups[rr['key']].append(rr)
    except (KeyError,ValueError,TypeError) as e:cnt[series+'_market_excluded_'+str(e)]+=1
   for key,rows in groups.items():
    rows.sort(key=lambda x:(x['strike'],x['ticker']))
    if len({x['strike'] for x in rows})!=len(rows):cnt[series+'_duplicate_strike']+=1;continue
    for i in range(0,len(rows)-1,2):
     lo,hi=rows[i:i+2]
     if lo['primary']!=hi['primary'] or lo['secondary']!=hi['secondary']:cnt[series+'_rule_mismatch']+=1;continue
     out.append({'family':series,'game_id':matched[suffix]['id'],'start':matched[suffix]['start'].isoformat(),'event':ev['event_ticker'],'group':key,'lower':lo,'higher':hi,'A':price(lo['yes_ask'],1-hi['yes_bid']),'B':price(hi['yes_ask'],1-lo['yes_bid'])})
 cnt['pairs']=len(out)
except Exception as e:errors.append(type(e).__name__+': '+str(e)[:180]);out=[]
receipt={'target':str(TARGET),'reads':reads,'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha(S.read_bytes())}
raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
with (H/'receipt.json.gz').open('xb') as f:
 with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
result={'target':str(TARGET),'counts':dict(cnt),'errors':errors,'pairs':out,'receipt_sha256':s.sha((H/'receipt.json.gz').read_bytes())}
with (H/'capture.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({'counts':dict(cnt),'errors':errors,'receipt_bytes':(H/'receipt.json.gz').stat().st_size}))
