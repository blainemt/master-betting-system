#!/usr/bin/env python3
"""Read-only CBB fatigue/spread forward observer; no account or order endpoints."""
import collections, datetime as dt, gzip, importlib.util, json, math, os, sys, time, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r790',H.parent/'round_790'/'capture.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r);s=r.s
PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York')
START=dt.date(2026,12,2); END=dt.date(2026,12,15)
def put(path,obj):
 with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
def teams(event):
 comps=event['competitions'][0]['competitors']
 if len(comps)!=2:raise ValueError('bad_team_count')
 ids=[str(c['team']['id']) for c in comps]
 if len(set(ids))!=2 or any(not i or i=='None' for i in ids):raise ValueError('bad_team_ids')
 return [(str(c['team']['id']),{s.norm(c['team'].get(k,'')) for k in ('displayName','shortDisplayName','location','name')}-{''}) for c in comps]
def prior_ids(events,cutoff,date):
 seen=set();counts=collections.Counter()
 for event in events:
  try:
   start=dt.datetime.fromisoformat(event['date'].replace('Z','+00:00'))
   if start.astimezone(ET).date()!=date or start>=cutoff:continue
   if event.get('status',{}).get('type',{}).get('state')!='post':counts['prior_not_final']+=1;continue
   for ident,_ in teams(event):seen.add(ident)
   counts['prior_final_events']+=1
  except (KeyError,IndexError,TypeError,ValueError):counts['prior_bad_event']+=1
 return seen,counts
def select(target,previous,spreads,games,cutoff,date):
 sch=s.schedule(target,date); sm=s.event_map(spreads,r.SERIES[0],date);gm=s.event_map(games,r.SERIES[1],date)
 prior,c=prior_ids(previous,cutoff,date-dt.timedelta(days=1));raw={str(e.get('id')):e for e in target}
 c.update(schedule_events=len(sch),spread_events=len(sm),game_events=len(gm),shared_events=len(sm.keys()&gm.keys()))
 out=[];used=set()
 for key in sorted(sm.keys()&gm.keys()):
  try:
   gr=s.rows(gm[key]);names=list(gr)
   if len(names)!=2:raise ValueError('two_winner_books')
   matches=[g for g in sch if s.same_teams(names,g['teams'])]
   if len(matches)!=1:raise ValueError('unique_schedule')
   g=matches[0]
   if g['id'] in used:raise ValueError('duplicate_game')
   if (g['start']-cutoff).total_seconds()<95*60:raise ValueError('too_near_tip')
   tids=teams(raw[g['id']]); named={}
   for n in names:
    hits=[i for i,aliases in tids if n in aliases]
    if len(hits)!=1:raise ValueError('ambiguous_team_id')
    named[n]=hits[0]
   if len(set(named.values()))!=2:raise ValueError('duplicate_team_id')
   fatigued={n for n,i in named.items() if i in prior}
   if len(fatigued)!=1:raise ValueError('not_asymmetric_prior_final')
   rows=r.spreads(sm[key],gr)
   pairs=[(a,b) for a in rows for b in rows if a['team']==b['team'] and a['strike']<b['strike'] and a['ask']-a['bid']<=.120000001 and b['ask']-b['bid']<=.120000001]
   if not pairs:raise ValueError('no_tight_pair')
   a,b=min(pairs,key=lambda x:(abs(x[0]['ask']-.5),-(x[1]['strike']-x[0]['strike']),x[0]['strike'],x[1]['strike'],x[0]['ticker'],x[1]['ticker']))
   mid=(a['bid']+a['ask'])/2;logit=math.log(mid/(1-mid))-(b['strike']-a['strike'])/7
   sigmoid=lambda v:1/(1+math.exp(-v))
   p0=sigmoid(logit);sign=-1 if a['team'] in fatigued else 1;p1=sigmoid(logit+sign*.12)
   askyes=b['ask'];askno=1-b['bid'];used.add(g['id'])
   out.append({'event_suffix':key,'schedule_id':g['id'],'start':g['start'].isoformat(),'prior_team_ids':sorted(named[n] for n in fatigued),'spread_team_prior':sign<0,'lower':a,'upper':b,'p0_yes':p0,'p1_yes':p1,'ask_yes':askyes,'ask_no':askno,'screen_yes':p1-askyes>=.05,'screen_no':1-p1-askno>=.05})
  except (ValueError,KeyError,TypeError) as e:c['excluded_'+str(e)]+=1
 c['selected_games']=len(out);c['yes_screens']=sum(x['screen_yes'] for x in out);c['no_screens']=sum(x['screen_no'] for x in out)
 return out,dict(c)
def capture(date,pilot=False):
 tag=('pilot_' if pilot else '')+date.isoformat(); reads=[];counts={};out=[];errors=[]
 try:
  schedules=[]
  for day in (date,date-dt.timedelta(days=1)):
   url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':day.strftime('%Y%m%d'),'limit':1000,'groups':50})
   z=s.get(url);reads.append(z);events=s.body(z).get('events')
   if not isinstance(events,list):raise ValueError('missing_schedule')
   schedules.append(events)
  inv={}
  for series in r.SERIES:
   events=[];cursor='';seen=set();done=False
   for _ in range(10):
    q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
    if cursor:q['cursor']=cursor
    z=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(z);body=s.body(z)
    if not isinstance(body.get('events'),list):raise ValueError('missing_market_events')
    events.extend(body['events']);cursor=body.get('cursor') or ''
    if not cursor:done=True;break
    if cursor in seen:raise ValueError('cursor_loop')
    seen.add(cursor)
   if not done:raise ValueError('incomplete_pagination')
   inv[series]=events
  out,counts=select(schedules[0],schedules[1],inv[r.SERIES[0]],inv[r.SERIES[1]],dt.datetime.fromisoformat(reads[-1]['end']),date)
 except Exception as e:errors.append(f'{type(e).__name__}: {e}'[:300]);out=[];counts={}
 receipt={'reads':reads,'prereg_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha((H.parent/'round_223'/'selector.py').read_bytes()),'spread_sha256':s.sha((H.parent/'round_790'/'capture.py').read_bytes())}
 path=H/f'receipt_{tag}.json.gz'
 with path.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,separators=(',',':'),sort_keys=True).encode())
 data={'date':str(date),'pilot_excluded':pilot,'counts':counts,'selected':out,'errors':errors,'receipt_sha256':s.sha(path.read_bytes()),'status':'WAITING' if out and not errors else 'COVERAGE_FAILURE'}
 put(H/f'cohort_{tag}.json',data);print(json.dumps({k:v for k,v in data.items() if k!='selected'}),flush=True)
def worker():
 for offset in range((END-START).days+1):
  day=START+dt.timedelta(days=offset); start=dt.datetime.combine(day,dt.time(5,30),PT);end=dt.datetime.combine(day,dt.time(5,45),PT)
  while dt.datetime.now(PT)<start:time.sleep(min(60,max(1,(start-dt.datetime.now(PT)).total_seconds())))
  now=dt.datetime.now(PT);path=H/f'slot_{day}.json'
  if path.exists():continue
  if now>=end:put(path,{'date':str(day),'status':'MISSED','observed_at':now.isoformat()});continue
  put(path,{'date':str(day),'status':'CLAIMED','observed_at':now.isoformat()})
  try:capture(day)
  except Exception as e:put(H/f'failure_{day}.json',{'error':str(e)[:300]})
if __name__=='__main__':
 if sys.argv[1:] == ['pilot']:capture(dt.date(2026,12,1),True)
 elif sys.argv[1:] == ['worker']:worker()
 else:raise SystemExit('usage: capture.py pilot|worker')
