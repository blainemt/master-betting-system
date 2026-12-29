#!/usr/bin/env python3
"""GET-only home first-half cohort; no outcome access."""
import collections, datetime as dt, gzip, importlib.util, json, math, sys, time, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r223',H.parent/'round_223'/'selector.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
PT=ZoneInfo('America/Los_Angeles');SERIES=('KXNCAAMB1H','KXNCAAMBGAME')
START=dt.date(2026,12,2);END=dt.date(2026,12,24)
def put(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def forecast(mid):
 z=math.log(mid/(1-mid))+.12
 return 1/(1+math.exp(-z))
def select(schedule,half,full,cutoff,date):
 sch=s.schedule(schedule,date);hm=s.event_map(half,SERIES[0],date);fm=s.event_map(full,SERIES[1],date)
 home={}
 for e in schedule:
  try:
   comp=e['competitions'][0]
   if comp.get('neutralSite') is not False:continue
   hs=[c for c in comp['competitors'] if c.get('homeAway')=='home']
   if len(hs)!=1:continue
   t=hs[0]['team']; aliases={s.norm(t.get(k,'')) for k in ('displayName','shortDisplayName','location','name')};aliases.discard('')
   home[str(e['id'])]=aliases
  except (KeyError,IndexError,TypeError):continue
 cnt=collections.Counter(schedule=len(sch),half_events=len(hm),full_events=len(fm),shared_events=len(hm.keys()&fm.keys()));out=[];used=set()
 for key in sorted(hm.keys()&fm.keys()):
  try:
   fr=s.rows(fm[key]); hr=s.rows(hm[key]);names=list(fr)
   if len(names)!=2:raise ValueError('two_winner_books')
   matches=[g for g in sch if s.same_teams(names,g['teams'])]
   if len(matches)!=1:raise ValueError('unique_schedule')
   g=matches[0]
   if g['id'] in used:raise ValueError('duplicate_game')
   if (g['start']-cutoff).total_seconds()<5700:raise ValueError('near_tip')
   matches_home=[n for n in names if n in home.get(g['id'],set())]
   if len(matches_home)!=1:raise ValueError('not_unique_nonneutral_home')
   n=matches_home[0]
   if n not in hr:raise ValueError('half_quote_missing')
   a=hr[n]; mid=(a['bid']+a['ask'])/2
   if a['ask']-a['bid']>.120000001 or not .15<=mid<=.85:raise ValueError('half_price_filter')
   p=forecast(mid);qy=a['ask'];qn=1-a['bid']; fy=.07*qy*(1-qy);fn=.07*qn*(1-qn)
   raw={m['ticker']:m for e in (hm[key],fm[key]) for m in e.get('markets',[]) if m.get('ticker')}
   def fields(t):return {k:raw[t][k] for k in ('yes_bid_size_fp','yes_ask_size_fp','yes_bid_size','yes_ask_size','updated_time','last_updated_time') if k in raw[t]}
   out.append({'event_suffix':key,'schedule_id':g['id'],'start':g['start'].isoformat(),'team_key':n,'neutral_site':False,'half':a,'full':fr[n],'half_fields':fields(a['ticker']),'full_fields':fields(fr[n]['ticker']),'p0_yes':mid,'p1_yes':p,'ask_yes':qy,'ask_no':qn,'fee_proxy_yes':fy,'fee_proxy_no':fn,'screen_yes':p-qy-fy>=.05,'screen_no':1-p-qn-fn>=.05,'stress_yes':p-qy-fy-.01>=.05,'stress_no':1-p-qn-fn-.01>=.05});used.add(g['id'])
  except (ValueError,KeyError,TypeError,IndexError) as e:cnt['excluded_'+str(e)]+=1
 cnt['selected_games']=len(out);cnt['yes_screens']=sum(x['screen_yes'] for x in out);cnt['no_screens']=sum(x['screen_no'] for x in out)
 return out,dict(cnt)
def capture(date,pilot=False):
 tag=('pilot_' if pilot else '')+date.isoformat();reads=[];out=[];counts={};errors=[]
 try:
  u='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000,'groups':50})
  z=s.get(u);reads.append(z);schedule=s.body(z).get('events')
  if not isinstance(schedule,list):raise ValueError('missing_schedule')
  inv={}
  for series in SERIES:
   ev=[];cursor='';seen=set();done=False
   for _ in range(10):
    q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
    if cursor:q['cursor']=cursor
    z=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(z);body=s.body(z)
    if not isinstance(body.get('events'),list):raise ValueError('missing_events')
    ev.extend(body['events']);cursor=body.get('cursor') or ''
    if not cursor:done=True;break
    if cursor in seen:raise ValueError('cursor_loop')
    seen.add(cursor)
   if not done:raise ValueError('incomplete_pagination')
   inv[series]=ev
  out,counts=select(schedule,inv[SERIES[0]],inv[SERIES[1]],dt.datetime.fromisoformat(reads[-1]['end']),date)
 except Exception as e:errors.append(f'{type(e).__name__}: {e}'[:300]);out=[];counts={}
 receipt={'reads':reads,'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha((H.parent/'round_223'/'selector.py').read_bytes())}
 path=H/f'receipt_{tag}.json.gz'
 with path.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,separators=(',',':'),sort_keys=True).encode())
 data={'date':str(date),'pilot_excluded':pilot,'counts':counts,'selected':out,'errors':errors,'receipt_sha256':s.sha(path.read_bytes()),'status':'WAITING' if out and not errors else 'COVERAGE_FAILURE'}
 put(H/f'cohort_{tag}.json',data);print(json.dumps({k:v for k,v in data.items() if k!='selected'},sort_keys=True),flush=True)
def worker():
 for i in range((END-START).days+1):
  day=START+dt.timedelta(days=i);start=dt.datetime.combine(day,dt.time(5,30),PT);end=dt.datetime.combine(day,dt.time(5,45),PT)
  while dt.datetime.now(PT)<start:time.sleep(min(60,max(1,(start-dt.datetime.now(PT)).total_seconds())))
  now=dt.datetime.now(PT);slot=H/f'slot_{day}.json'
  if slot.exists():continue
  if now>=end:put(slot,{'date':str(day),'status':'MISSED','observed_at':now.isoformat()});continue
  put(slot,{'date':str(day),'status':'CLAIMED','observed_at':now.isoformat()})
  try:capture(day)
  except Exception as e:put(H/f'failure_{day}.json',{'error':str(e)[:300]})
if __name__=='__main__':
 if sys.argv[1:]==['pilot']:capture(dt.date(2026,12,1),True)
 elif sys.argv[1:]==['worker']:worker()
 else:raise SystemExit('usage: capture.py pilot|worker')
