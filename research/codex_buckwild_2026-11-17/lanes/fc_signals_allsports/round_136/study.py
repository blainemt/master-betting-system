#!/usr/bin/env python3
"""Read-only fixed NHL cohort recovery; no account, trade, or held-out access."""
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from collections import Counter, defaultdict
import hashlib, json, math, urllib.request, urllib.error
R=Path('/workspace/master-betting'); O=R/'research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_136'
Q=R/'research/codex_nov3_nhl/capture_20261103/markets_KXNHLTOTAL.json'; S=R/'research/codex_nov3_nhl/context_20261103/nhl_schedule.json'; D=R/'research/catchup_recovery_2026_11_03/grading_v1/kalshi'
def sha(b): return hashlib.sha256(b).hexdigest()
def dt(x):
 try:
  v=datetime.fromisoformat(x.replace('Z','+00:00')); return v if v.tzinfo and v.utcoffset() is not None else None
 except (ValueError,TypeError,AttributeError):return None
def n(x):
 try:
  x=float(x);return x if math.isfinite(x) else None
 except (TypeError,ValueError):return None
idx=defaultdict(list)
for day in json.loads(S.read_bytes())['gameWeek']:
 if day.get('date')!='2026-11-03':continue
 for g in day['games']:
  t=dt(g.get('startTimeUTC'))
  if t and t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()=='2026-11-03':idx[g['awayTeam']['abbrev']+g['homeTeam']['abbrev']].append(g)
selected=[]
for q in json.loads(Q.read_bytes()):
 if n(q.get('floor_strike'))!=5.5 or q.get('strike_type')!='greater' or q.get('status')!='active':continue
 ev=q.get('event_ticker',''); ticker=q.get('ticker',''); t=dt(q.get('_capture_utc')); occurrence=dt(q.get('occurrence_datetime'))
 if not ticker.startswith(ev+'-') or not ev.startswith('KXNHLTOTAL-26NOV03') or not t or not occurrence or not t<occurrence:continue
 gs=idx.get(ev.removeprefix('KXNHLTOTAL-26NOV03'),[])
 if len(gs)!=1 or not t<dt(gs[0]['startTimeUTC']):continue
 a,b,na,az,bz=[n(q.get(k)) for k in ('yes_ask_dollars','yes_bid_dollars','no_ask_dollars','yes_ask_size_fp','yes_bid_size_fp')]
 if any(x is None for x in (a,b,na,az,bz)) or not (0<b<=a<1 and az>0 and bz>0 and abs(na-(1-b))<=1e-6):continue
 selected.append((q,gs[0],a,b,t))
c=Counter(x[0]['event_ticker'] for x in selected);selected=[x for x in selected if c[x[0]['event_ticker']]==1]
assert len(selected)==9 and len({x[0]['ticker'] for x in selected})==9

def get(url, filename):
 stamp=datetime.now(timezone.utc).isoformat(); status=None; raw=b''; error=None
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'research-read-only/1.0','Accept':'application/json'},method='GET')
  with urllib.request.urlopen(req,timeout=7) as resp: status=resp.status; raw=resp.read(2_000_001)
 except urllib.error.HTTPError as e:
  status=e.code;raw=e.read(10000)
 except Exception as e:error=type(e).__name__
 if len(raw)>2_000_000:return {'url':url,'at_utc':stamp,'status':status,'error':'oversized response'},None
 rec={'url':url,'at_utc':stamp,'status':status,'sha256':sha(raw) if raw else None,'error':error}
 # Save official 200 bodies only; failures are represented by status/hash.
 obj=None
 if status==200:
  try:obj=json.loads(raw)
  except (ValueError,UnicodeDecodeError):rec['error']='non-JSON response'
  (O/filename).write_bytes(raw);rec['file']=filename
 return rec,obj
out={'input_sha256':{str(p.relative_to(R)):sha(p.read_bytes()) for p in (Q,S)},'selection_n':len(selected),'rows':[],'requests':[]}
for q,g,a,b,t in selected:
 ticker=q['ticker']; ev=q['event_ticker']; gid=g['id']; row={'ticker':ticker,'game_id':gid,'captured_utc':t.isoformat(),'scheduled_start_utc':g['startTimeUTC'],'yes_ask':a,'no_ask':1-b}
 local=D/(ticker+'.json'); candidates=[]
 if local.is_file():
  raw=local.read_bytes(); row['local_settlement_sha256']=sha(raw)
  try:candidates.append(('local',json.loads(raw).get('market',{})))
  except (ValueError,AttributeError):pass
 rec,obj=get('https://external-api.kalshi.com/trade-api/v2/markets/'+ticker,'kalshi_'+ticker+'.json');out['requests'].append(rec)
 if isinstance(obj,dict) and isinstance(obj.get('market'),dict):candidates.append(('current',obj['market']))
 if rec['status']==404:
  rec,obj=get('https://external-api.kalshi.com/trade-api/v2/historical/markets/'+ticker,'kalshi_historical_'+ticker+'.json');out['requests'].append(rec)
  if isinstance(obj,dict) and isinstance(obj.get('market'),dict):candidates.append(('historical',obj['market']))
 matches=[]
 for source,z in candidates:
  checks={'ticker':z.get('ticker')==ticker,'event':z.get('event_ticker')==ev,'floor':n(z.get('floor_strike'))==5.5,'strike_type':z.get('strike_type')=='greater','rules':bool(q.get('rules_primary')) and z.get('rules_primary')==q.get('rules_primary'),'final_status':z.get('status') in ('settled','finalized'),'result':z.get('result') in ('yes','no'),'timestamp':bool(dt(z.get('settlement_ts')) and dt(z.get('settlement_ts'))>t)}
  matches.append({'source':source,'checks':checks,'pass':all(checks.values())})
 row['settlement_candidates']=matches;row['verified_settlement']=any(x['pass'] for x in matches)
 # Both explicitly scoped endpoints; absolute actual start must be unambiguous and same game.
 starts=[]
 for endpoint in ('boxscore','play-by-play'):
  rec,obj=get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/{endpoint}',f'nhl_{gid}_{endpoint}.json');out['requests'].append(rec)
  if isinstance(obj,dict) and obj.get('id')==gid:
   # Only literal actual start fields are accepted, never scheduled startTimeUTC.
   for key in ('actualStartTimeUTC','actualStartTime','puckDropTimeUTC'):
    val=dt(obj.get(key))
    if val:starts.append({'field':key,'time':val.isoformat(),'after_capture':val>t,'endpoint':endpoint})
 row['actual_starts']=starts;row['verified_actual_start']=bool(starts) and all(x['after_capture'] for x in starts) and len({x['time'] for x in starts})==1
 row['strictly_eligible']=row['verified_settlement'] and row['verified_actual_start']
 out['rows'].append(row)
 if len(out['rows'])==1 and all(x['status'] is None for x in out['requests']):
  # Avoid repeatedly waiting on a network that is wholly unavailable. Record skipped rows explicitly.
  out['network_early_stop']='all first-game connections failed; remaining requests skipped';break
if len(out['rows'])<len(selected):
 done={x['ticker'] for x in out['rows']}
 for q,g,a,b,t in selected:
  if q['ticker'] not in done:out['rows'].append({'ticker':q['ticker'],'game_id':g['id'],'captured_utc':t.isoformat(),'scheduled_start_utc':g['startTimeUTC'],'yes_ask':a,'no_ask':1-b,'verified_settlement':False,'verified_actual_start':False,'strictly_eligible':False,'reason':'network unavailable; no new retrieval attempted'})
out['summary']={'verified_settlements':sum(x['verified_settlement'] for x in out['rows']),'verified_actual_start':sum(x['verified_actual_start'] for x in out['rows']),'strictly_eligible':sum(x['strictly_eligible'] for x in out['rows']),'directional_slots':2,'estimable_slots':0 if not any(x['strictly_eligible'] for x in out['rows']) else None}
(O/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out['summary'],indent=2));print('network',Counter(str(x['status'])+':'+str(x['error']) for x in out['requests']))
