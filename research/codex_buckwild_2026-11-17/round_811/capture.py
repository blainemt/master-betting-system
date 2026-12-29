#!/usr/bin/env python3
"""GET-only preregistered CBB observation; target outcomes must remain sealed."""
import collections, datetime as dt, gzip, importlib.util, json, math, sys, time, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('ladder',H.parent/'round_789'/'capture_followup.py')
l=importlib.util.module_from_spec(spec);spec.loader.exec_module(l);s=l.s
PT=ZoneInfo('America/Los_Angeles'); SERIES=('KXNCAAMBTOTAL','KXNCAAMBGAME')
START=dt.date(2026,12,2);END=dt.date(2026,12,24)
def put(path,obj):
 with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
def logit(p):return math.log(p/(1-p))
def predict(a,b,c):
 w=(b['strike']-a['strike'])/(c['strike']-a['strike'])
 p0=(1-w)*a['mid']+w*c['mid']
 z=(1-w)*logit(a['mid'])+w*logit(c['mid'])
 return p0,1/(1+math.exp(-z))
def select(schedule,totals,games,cutoff,date):
 sch=s.schedule(schedule,date);tm=s.event_map(totals,SERIES[0],date);gm=s.event_map(games,SERIES[1],date)
 cnt=collections.Counter(schedule=len(sch),total_events=len(tm),winner_events=len(gm),shared_events=len(tm.keys()&gm.keys()));out=[];used=set()
 for key in sorted(tm.keys()&gm.keys()):
  try:
   winners=s.rows(gm[key]);names=list(winners)
   if len(names)!=2:raise ValueError('two_winners_required')
   matches=[g for g in sch if s.same_teams(names,g['teams'])]
   if len(matches)!=1:raise ValueError('unique_schedule')
   game=matches[0]
   if game['id'] in used:raise ValueError('duplicate_game')
   if (game['start']-cutoff).total_seconds()<95*60:raise ValueError('near_tip')
   rows=l.ladder(tm[key]);triples=[]
   for a,b,c in zip(rows,rows[1:],rows[2:]):
    if not (2<=b['strike']-a['strike']<=15 and 2<=c['strike']-b['strike']<=15):continue
    if any(r['ask']-r['bid']>.120000001 for r in (a,b,c)):continue
    if a['mid']<c['mid']:continue
    p0,p1=predict(a,b,c)
    if .15<=p0<=.40:triples.append((a,b,c,p0,p1))
   if not triples:raise ValueError('no_eligible_triple')
   a,b,c,p0,p1=min(triples,key=lambda t:(abs(t[3]-.275),t[0]['strike'],t[1]['strike'],t[2]['strike'],t[1]['ticker']))
   ay=b['ask'];an=1-b['bid'];fy=.07*ay*(1-ay);fn=.07*an*(1-an);used.add(game['id'])
   out.append({'event_suffix':key,'schedule_id':game['id'],'start':game['start'].isoformat(),'lower':a,'target':b,'upper':c,'p0_yes':p0,'p1_yes':p1,'ask_yes':ay,'ask_no':an,'yes_screen':p1-ay-fy>=.05,'no_screen':1-p1-an-fn>=.05,'yes_screen_stress':p1-ay-fy-.01>=.05,'no_screen_stress':1-p1-an-fn-.01>=.05})
  except (ValueError,KeyError,TypeError) as e:cnt['excluded_'+str(e)]+=1
 cnt.update(selected_games=len(out),yes_screens=sum(x['yes_screen'] for x in out),no_screens=sum(x['no_screen'] for x in out),yes_stress=sum(x['yes_screen_stress'] for x in out),no_stress=sum(x['no_screen_stress'] for x in out))
 return out,dict(cnt)
def capture(date,pilot=False):
 tag=('pilot_' if pilot else '')+date.isoformat();reads=[];out=[];counts={};errors=[]
 try:
  url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000,'groups':50})
  z=s.get(url);reads.append(z);schedule=s.body(z).get('events')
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
 receipt={'reads':reads,'protocol_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha((H.parent/'round_223'/'selector.py').read_bytes()),'ladder_sha256':s.sha((H.parent/'round_789'/'capture_followup.py').read_bytes())}
 path=H/f'receipt_{tag}.json.gz'
 with path.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,separators=(',',':'),sort_keys=True).encode())
 data={'date':str(date),'pilot_excluded':pilot,'counts':counts,'selected':out,'errors':errors,'receipt_sha256':s.sha(path.read_bytes()),'status':'WAITING' if out and not errors else 'COVERAGE_FAILURE'}
 put(H/f'cohort_{tag}.json',data);print(json.dumps({k:v for k,v in data.items() if k!='selected'},sort_keys=True),flush=True)
def worker():
 for i in range((END-START).days+1):
  day=START+dt.timedelta(days=i);start=dt.datetime.combine(day,dt.time(5,30),PT);end=dt.datetime.combine(day,dt.time(5,45),PT)
  while dt.datetime.now(PT)<start:time.sleep(min(60,max(1,(start-dt.datetime.now(PT)).total_seconds())))
  now=dt.datetime.now(PT);path=H/f'slot_{day}.json'
  if path.exists():continue
  if now>=end:put(path,{'date':str(day),'status':'MISSED','observed_at':now.isoformat()});continue
  put(path,{'date':str(day),'status':'CLAIMED','observed_at':now.isoformat()})
  try:capture(day)
  except Exception as e:put(H/f'failure_{day}.json',{'error':str(e)[:300]})
if __name__=='__main__':
 if sys.argv[1:]==['pilot']:capture(dt.date(2026,12,1),True)
 elif sys.argv[1:]==['worker']:worker()
 else:raise SystemExit('usage: capture.py pilot|worker')
