#!/usr/bin/env python3
"""One public GET-only prospective college half/full joint cohort."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
BASE='https://api.elections.kalshi.com/trade-api/v2/'
ESPN='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261125&limit=1000&groups=50'
SERIES=('KXNCAAMB1H','KXNCAAMBGAME')
def sha(x):return hashlib.sha256(x).hexdigest()
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def norm(x):return re.sub(r'[^a-z0-9]','',str(x).casefold())
def get(url):
 r={'url':url,'start':now(),'mono_start_ns':time.monotonic_ns()}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
  with urllib.request.urlopen(req,timeout=12) as f:r['status']=f.status;raw=f.read(12*1024*1024+1)
  if len(raw)>12*1024*1024:raise ValueError('response too large')
  r.update(body_b64=base64.b64encode(raw).decode(),sha256=sha(raw),bytes=len(raw))
 except Exception as e:r['error']=f'{type(e).__name__}: {e}'[:250]
 r['mono_end_ns']=time.monotonic_ns();r['end']=now();return r
def body(r):
 if r.get('status')!=200 or 'error'in r:raise ValueError('request failed')
 b=base64.b64decode(r['body_b64'],validate=True)
 if sha(b)!=r['sha256']:raise ValueError('hash mismatch')
 return json.loads(b)
def event_map(events,series,game_date):
 result={}
 for ev in events:
  t=ev.get('event_ticker','');prefix=series+'-'
  if not t.startswith(prefix+game_date.strftime('%y%b%d').upper()):continue
  k=t[len(prefix):]
  if k in result:raise ValueError('duplicate event')
  result[k]=ev
 return result
def rows(event):
 t=event['event_ticker'];ms=event.get('markets')
 if not isinstance(ms,list):raise ValueError('missing markets')
 seen=set();out={}
 for m in ms:
  if m.get('status') not in ('active','open'):continue
  name=norm(m.get('yes_sub_title',''));tick=m.get('ticker','')
  if not name or name in seen or not tick.startswith(t+'-') or m.get('event_ticker',t)!=t:raise ValueError('ambiguous market identity')
  seen.add(name)
  try:
   bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
   ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
  except (KeyError,TypeError,ValueError):continue
  if not(math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1):continue
  out[name]={'ticker':tick,'subtitle':m['yes_sub_title'],'bid':bid,'ask':ask}
 return out
def schedule(events,game_date):
 out=[];ids=set()
 for e in events:
  try:
   eid=str(e['id']); when=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
   if eid in ids:raise ValueError('duplicate schedule event')
   ids.add(eid)
   if when.astimezone(ZoneInfo('America/New_York')).date()!=game_date:continue
   if e.get('status',{}).get('type',{}).get('state') != 'pre':continue
   comps=e['competitions'][0]['competitors']
   if len(comps)!=2:continue
   teams=[]
   for c in comps:
    t=c['team'];aliases={norm(t.get(k,'')) for k in ('displayName','shortDisplayName','location','name')};aliases.discard('')
    teams.append(aliases)
   out.append({'id':eid,'start':when,'teams':teams})
  except (KeyError,IndexError,TypeError):continue
 return out
def same_teams(names,teams):
 if len(names)!=2:return False
 a,b=names;return (a in teams[0] and b in teams[1]) or (a in teams[1] and b in teams[0])
def joint(a,b,theta):
 lo=max(0.,a+b-1);hi=min(a,b); odds=math.exp(theta)
 for _ in range(100):
  x=(lo+hi)/2;v=x*(1-a-b+x)-odds*(a-x)*(b-x)
  if v>0:hi=x
  else:lo=x
 return (hi+lo)/2
def select(sd,first,full,cutoff,game_date):
 sch=schedule(sd,game_date);f=event_map(first,SERIES[0],game_date);g=event_map(full,SERIES[1],game_date);cnt=collections.Counter();selected=[];used=set()
 cnt['half_date_events']=len(f);cnt['full_date_events']=len(g);cnt['matching_suffixes']=len(f.keys()&g.keys());cnt['schedule_date_events']=len(sch)
 for key in sorted(f.keys()&g.keys()):
  try:
   fr=rows(f[key]);gr=rows(g[key]);names=list(gr)
   if len(names)!=2:raise ValueError('full_game_not_two_valid_team_quotes')
   match=[x for x in sch if same_teams(names,x['teams'])]
   if len(match)!=1:raise ValueError('schedule_match_not_unique')
   game=match[0]
   if game['id'] in used:raise ValueError('duplicate_physical_game')
   if (game['start']-cutoff).total_seconds()<95*60:raise ValueError('too_near_start')
   shared=sorted(n for n in fr.keys()&gr.keys() if .4<=fr[n]['ask']<=.9 and .4<=gr[n]['ask']<=.9)
   if not shared:raise ValueError('no_shared_team_in_price_band')
   n=shared[0];a=fr[n]['ask'];b=gr[n]['ask'];used.add(game['id'])
   selected.append({'event_suffix':key,'schedule_id':game['id'],'scheduled_start':game['start'].isoformat(),'team_key':n,'first_half':fr[n],'full_game':gr[n],'forecasts':{'independence':a*b,'theta_minus_0_5':joint(a,b,-.5),'theta_plus_0_5':joint(a,b,.5),'theta_plus_1_0':joint(a,b,1.)}})
  except (ValueError,KeyError,TypeError) as e:cnt['excluded_'+str(e)]+=1
 cnt['selected_pairs']=len(selected)
 return selected,dict(cnt)
