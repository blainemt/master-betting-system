#!/usr/bin/env python3
"""Single public, read-only pregame capture; no retry and no account endpoint."""
import collections,datetime as dt,gzip,hashlib,importlib.util,json,math,re,sys,urllib.parse
from pathlib import Path
sys.dont_write_bytecode=True
H=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('r223',H.parent/'round_223'/'selector.py');s=importlib.util.module_from_spec(sp);sp.loader.exec_module(s)
DATE=dt.date(2026,12,1); SERIES=('KXNCAAMBSPREAD','KXNCAAMBGAME')
def put(path,obj):
 with path.open('x') as f:json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def spreads(event,game_rows):
 out=[];seen=set()
 if not isinstance(event.get('markets'),list):raise ValueError('missing_spread_markets')
 for m in event['markets']:
  if m.get('status') not in ('active','open'):continue
  tick=m.get('ticker','');sub=str(m.get('yes_sub_title','')).strip()
  if not tick.startswith(event['event_ticker']+'-') or m.get('event_ticker',event['event_ticker'])!=event['event_ticker']:raise ValueError('spread_identity')
  match=re.fullmatch(r'(.+?)\s+wins\s+by\s+over\s+(\d+(?:\.\d+)?)\s+points',sub,re.I)
  if not match or m.get('strike_type')!='greater' or m.get('cap_strike') is not None:continue
  team=s.norm(match.group(1))
  if team not in game_rows:continue
  try:
   k=float(m['floor_strike']);shown=float(match.group(2))
   bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
   ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
  except (KeyError,TypeError,ValueError):continue
  if not all(map(math.isfinite,(k,bid,ask))) or k!=shown or not .5<=k<=9.5 or not 0<bid<=ask<1:continue
  if (team,k) in seen:raise ValueError('duplicate_team_strike')
  seen.add((team,k))
  out.append({'ticker':tick,'subtitle':sub,'team':team,'strike':k,'bid':bid,'ask':ask,'yes_ask_size':m.get('yes_ask_size_fp',m.get('yes_ask_size')),'quote_time':m.get('last_updated_time',m.get('updated_time'))})
 return out
def select(sd,ss,gs,cutoff):
 sch=s.schedule(sd,DATE);se=s.event_map(ss,SERIES[0],DATE);ge=s.event_map(gs,SERIES[1],DATE)
 counts=collections.Counter(schedule_events=len(sch),spread_events=len(se),game_events=len(ge),shared_events=len(se.keys()&ge.keys()));out=[];used=set()
 for key in sorted(se.keys()&ge.keys()):
  try:
   gr=s.rows(ge[key]);names=list(gr)
   if len(names)!=2:raise ValueError('two_moneylines_required')
   matches=[g for g in sch if s.same_teams(names,g['teams'])]
   if len(matches)!=1:raise ValueError('unique_schedule_required')
   g=matches[0]
   if g['id'] in used:raise ValueError('duplicate_game')
   if (g['start']-cutoff).total_seconds()<95*60:raise ValueError('start_too_soon')
   rr=spreads(se[key],gr)
   if not rr:raise ValueError('no_eligible_spread')
   row=min(rr,key=lambda x:(abs(x['ask']-.5),x['strike'],x['ticker']));m=gr[row['team']];p=max(.01,min(.99,.8*(m['bid']+m['ask'])/2));used.add(g['id'])
   out.append({'event_suffix':key,'schedule_id':g['id'],'start':g['start'].isoformat(),'spread':row,'moneyline':m,'forecast':p,'ask':row['ask'],'gap':p-row['ask'],'candidate':p-row['ask']>=.05})
  except (ValueError,KeyError,TypeError) as e:counts['excluded_'+str(e)]+=1
 counts['selected_games']=len(out);return out,dict(counts)
def capture():
 put(H/'claim.json',{'at_utc':s.now(),'target':str(DATE),'prereg_sha256':s.sha((H/'PREREG.md').read_bytes())})
 reads=[];errors=[];out=[];counts={}
 try:
  url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':DATE.strftime('%Y%m%d'),'limit':1000,'groups':50})
  r=s.get(url);reads.append(r);schedule=s.body(r)['events'];inv={}
  for series in SERIES:
   events=[];cursor='';seen=set();done=False
   for _ in range(10):
    q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
    if cursor:q['cursor']=cursor
    r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);body=s.body(r)
    if not isinstance(body.get('events'),list):raise ValueError('missing_events')
    events.extend(body['events']);cursor=body.get('cursor') or ''
    if not cursor:done=True;break
    if cursor in seen:raise ValueError('cursor_loop')
    seen.add(cursor)
   if not done:raise ValueError('incomplete_pagination')
   inv[series]=events
  out,counts=select(schedule,inv[SERIES[0]],inv[SERIES[1]],dt.datetime.fromisoformat(reads[-1]['end']))
 except Exception as e:errors.append(f'{type(e).__name__}: {e}'[:300]);out=[];counts={}
 receipt={'reads':reads,'prereg_sha256':s.sha((H/'PREREG.md').read_bytes()),'code_sha256':s.sha((H/'capture.py').read_bytes()),'selector_sha256':s.sha((H.parent/'round_223'/'selector.py').read_bytes())}
 raw=json.dumps(receipt,separators=(',',':'),sort_keys=True).encode()
 with (H/'receipt.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
 summary={'target':str(DATE),'counts':counts,'selected':out,'errors':errors,'receipt_sha256':s.sha((H/'receipt.json.gz').read_bytes()),'status':'COVERAGE_FAILURE' if errors or not out else 'WAITING'}
 put(H/'cohort.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='selected'},sort_keys=True))
if __name__=='__main__':capture()
