#!/usr/bin/env python3
"""One pre-registered public GET-only discovery snapshot; never requests settlements."""
import collections, datetime as dt, gzip, hashlib, json, math, urllib.parse
from pathlib import Path
import selector as s
H=Path(__file__).resolve().parent
DATE=dt.date(2026,12,2); SERIES='KXNCAAMBGAME'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def price(m,key):
 try:
  v=m.get(key+'_dollars'); v=float(v) if v is not None else float(m[key])/100
  return v if math.isfinite(v) and 0<v<1 else None
 except (ValueError,TypeError,KeyError):return None
def size(m,key):
 try:
  v=float(m.get(key+'_size_fp',m.get(key+'_size')))
  return v if math.isfinite(v) and v>0 else None
 except (ValueError,TypeError):return None
def main():
 put(H/'claim_b.json',{'at_utc':s.now(),'sha256':{p:sha(H/p) for p in ('PREREG_B.md','capture_b.py','selector.py')}})
 reads=[];errors=[];selected=[]; counts={}
 try:
  url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':DATE.strftime('%Y%m%d'),'limit':1000,'groups':50})
  z=s.get(url);reads.append(z);schedule=s.schedule(s.body(z)['events'],DATE)
  inventory=[];cursor='';seen=set();complete=False
  for _ in range(10):
   q={'series_ticker':SERIES,'status':'open','with_nested_markets':'true','limit':200}
   if cursor:q['cursor']=cursor
   z=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(z);obj=s.body(z)
   if not isinstance(obj.get('events'),list):raise ValueError('missing_events')
   inventory.extend(obj['events']);cursor=obj.get('cursor') or ''
   if not cursor:complete=True;break
   if cursor in seen:raise ValueError('cursor_loop')
   seen.add(cursor)
  if not complete:raise ValueError('incomplete_pagination')
  cutoff=dt.datetime.fromisoformat(reads[-1]['end']);events=s.event_map(inventory,SERIES,DATE)
  c=collections.Counter(schedule_events=len(schedule),game_events=len(events));used=set()
  for key,event in sorted(events.items()):
   try:
    rr=s.rows(event);names=sorted(rr)
    if len(names)!=2:raise ValueError('two_valid_team_quotes_required')
    matches=[g for g in schedule if s.same_teams(names,g['teams'])]
    if len(matches)!=1:raise ValueError('unique_schedule_required')
    g=matches[0]
    if g['id'] in used:raise ValueError('duplicate_game')
    if (g['start']-cutoff).total_seconds()<95*60:raise ValueError('start_too_soon')
    raw={m.get('ticker'):m for m in event['markets']};out=[]
    for i,n in enumerate(names):
     own=rr[n];opp=rr[names[1-i]];ownm=raw[own['ticker']];oppm=raw[opp['ticker']]
     ya=price(ownm,'yes_ask');na=price(oppm,'no_ask');ys=size(ownm,'yes_ask');ns=size(oppm,'yes_bid')
     if None in (ya,na,ys,ns):c['excluded_side_missing_ask_or_size']+=1;continue
     if abs(1-opp['bid']-na)>0.000001:c['excluded_inconsistent_complement']+=1;continue
     ownmid=(own['bid']+own['ask'])/2;oppmid=(opp['bid']+opp['ask'])/2
     out.append({'team':n,'own_yes_ticker':own['ticker'],'opponent_no_ticker':opp['ticker'],'own_yes_ask':ya,'own_yes_ask_size':ys,'opponent_no_ask':na,'opponent_no_ask_size_from_yes_bid':ns,'own_yes_bid':own['bid'],'opponent_yes_bid':opp['bid'],'opponent_yes_ask':opp['ask'],'forecast':max(.01,min(.99,1-oppmid)),'own_mid':ownmid,'venue_update_own':ownm.get('last_updated_time',ownm.get('updated_time')),'venue_update_opponent':oppm.get('last_updated_time',oppm.get('updated_time'))})
    used.add(g['id'])
    if out:selected.append({'event':key,'schedule_id':g['id'],'start':g['start'].isoformat(),'cutoff_utc':cutoff.isoformat(),'sides':out})
   except (ValueError,KeyError,TypeError) as e:c['excluded_'+str(e)]+=1
  c['selected_games']=len(selected);c['selected_team_sides']=sum(len(g['sides']) for g in selected);counts=dict(c)
 except Exception as e:errors.append((type(e).__name__+': '+str(e))[:300]);selected=[];counts={}
 receipt={'reads':reads,'prereg_sha256':sha(H/'PREREG_B.md'),'code_sha256':sha(H/'capture_b.py'),'selector_sha256':sha(H/'selector.py')}
 with (H/'receipt_b.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,sort_keys=True,separators=(',',':')).encode())
 result={'date':str(DATE),'counts':counts,'games':selected,'errors':errors,'receipt_sha256':sha(H/'receipt_b.json.gz'),'status':'WAITING' if selected and not errors else 'COVERAGE_FAILURE'}
 put(H/'cohort_b.json',result);print(json.dumps({k:v for k,v in result.items() if k!='games'},sort_keys=True))
if __name__=='__main__':main()
