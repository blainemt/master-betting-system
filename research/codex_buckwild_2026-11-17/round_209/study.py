#!/usr/bin/env python3
"""Forward-only NBA NO-pair public-book capture. No order or settlement endpoints."""
import base64, datetime as dt, gzip, hashlib, importlib.util, json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles'); UTC=dt.timezone.utc
PARENTS=['round_190/study.py','round_189/study.py','round_183/followup.py','round_37/watch.py','round_62/capture.py','round_55/probe.py']
s=importlib.util.spec_from_file_location('r190',H.parent/PARENTS[0]); r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
w,c=r.w,r.c

def now(): return dt.datetime.now(UTC)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {str(p):digest(p) for p in [H/'PREREG.md',H/'study.py']+[H.parent/x for x in PARENTS]}
def require_frozen():
 manifest=json.loads((H/'manifest.json').read_text())
 if hashes()!=manifest['hashes']:raise ValueError('frozen source mismatch')
 return manifest

def date_allowed(day,t,pilot):
 local=t.astimezone(PT)
 if pilot:return day==dt.date(2026,11,25) and local.date()==dt.date(2026,11,24)
 return dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and local.date()==day and dt.time(13)<=local.time().replace(tzinfo=None)<dt.time(13,15)

def forecasts(a,b):
 return {'negative':r.m.joint(a,b,-0.5),'independence':a*b,'positive':r.m.joint(a,b,0.5)}

def select_game(game,events,fetch):
 matches=[e for e in events if w.match(e,game,'KXNBAPTS')]
 if len(matches)!=1:raise ValueError('event match count '+str(len(matches)))
 rows=c.fields(matches[0],'KXNBAPTS',game)
 if not 1<=len(rows)<=100:raise ValueError('ticker coverage/cap')
 books=[]; receipts=[]
 for offset in range(0,len(rows),40):
  chunk=sorted(rows,key=lambda x:x['ticker'])[offset:offset+40]
  q=urllib.parse.urlencode([('tickers',x['ticker']) for x in chunk])
  obj,receipt=fetch('https://api.elections.kalshi.com/trade-api/v2/markets/orderbooks?'+q)
  if w.parse(receipt['end'])>=w.parse(game['start']):raise ValueError('book after start')
  books.extend(obj['orderbooks']);receipts.append(receipt)
 if (w.parse(receipts[-1]['end'])-w.parse(receipts[0]['start'])).total_seconds()>30:raise ValueError('batch span exceeds 30s')
 pair=r.m.select(rows,books)
 if not pair:raise ValueError('no qualifying pair')
 a,b=(x['no_ask'] for x in pair)
 return {'game':game['event_id'],'start':game['start'],'ticker_count':len(rows),'legs':pair,'book_start':receipts[0]['start'],'book_end':receipts[-1]['end'],'forecast':forecasts(a,b)}

def capture(day,pilot=False):
 require_frozen(); start=now(); monotonic=time.monotonic()
 if not date_allowed(day,start,pilot):raise ValueError('outside registered capture window')
 tag=('pilot_' if pilot else 'forward_')+day.isoformat()
 # A crash after claim is an explicit missing day: retry could bias the price.
 with (H/(tag+'.claim')).open('x') as f:f.write(start.isoformat()+'\n')
 reads=[];total=0
 result={'protocol':'R209-NBA-PAIR','day':str(day),'pilot':pilot,'cohort':not pilot,'started':start.isoformat(),'hashes':hashes(),'coverage':[],'selection':[],'errors':[],'settlement_read':False,'fill':None,'combo_quote':None}
 def fetch(url):
  nonlocal total
  begin=now();m=time.monotonic();receipt={'url':url,'start':begin.isoformat()}
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
   with urllib.request.urlopen(req,timeout=5) as response:raw=response.read(12000001);receipt['status']=response.status
   total+=len(raw)
   if len(raw)>12000000 or total>36000000:raise ValueError('byte cap')
   receipt.update(body=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest());obj=json.loads(raw)
  except Exception as exc:
   receipt['error']=type(exc).__name__+': '+str(exc)[:150];raise
  finally:
   receipt['end']=now().isoformat();receipt['seconds']=time.monotonic()-m;reads.append(receipt)
  if receipt['seconds']>5:raise ValueError('slow response')
  if abs((w.parse(receipt['end'])-begin).total_seconds()-receipt['seconds'])>2:raise ValueError('request clock discontinuity')
  return obj,receipt
 try:
  schedule,receipt=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+day.strftime('%Y%m%d')+'&limit=100')
  games,rejects=w.eligible_games(schedule,'nba',w.parse(receipt['end']));result['eligible_games']=games;result['schedule_rejects']=rejects
  # The pages helper requires a fetch returning the JSON object only.
  events,pages=w.pages('KXNBAPTS',lambda url:fetch(url)[0]);result['event_pages']=pages
  for game in sorted(games,key=lambda x:x['event_id']):
   entry={'game':game['event_id'],'start':game['start']};result['coverage'].append(entry)
   try:
    pair=select_game(game,events,fetch);result['selection'].append(pair);entry['selected']=True
   except Exception as exc:entry['error']=type(exc).__name__+': '+str(exc)[:150]
 except Exception as exc:result['errors'].append(type(exc).__name__+': '+str(exc)[:150])
 result['clock_valid']=abs((now()-start).total_seconds()-(time.monotonic()-monotonic))<=2
 if not result['clock_valid']:result['selection']=[];result['errors'].append('whole capture clock discontinuity')
 raw=json.dumps({'reads':reads,'result':result},sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 with (H/(tag+'_receipts.json.gz')).open('xb') as dest:
  with gzip.GzipFile(fileobj=dest,mode='wb',mtime=0) as z:z.write(raw)
 result['receipt_sha256']=digest(H/(tag+'_receipts.json.gz'))
 with (H/(tag+'_results.json')).open('x') as dest:json.dump(result,dest,indent=2,sort_keys=True,allow_nan=False);dest.write('\n')
 print(json.dumps({'day':str(day),'pilot':pilot,'games':len(result.get('eligible_games',[])),'selected':len(result['selection']),'errors':result['errors'],'coverage':result['coverage']},sort_keys=True),flush=True)

def daemon():
 require_frozen()
 print('R209 capture daemon started '+now().isoformat(),flush=True)
 while True:
  local=now().astimezone(PT);day=local.date()
  if day>dt.date(2026,12,8):break
  if date_allowed(day,now(),False):
   claim=H/('forward_'+str(day)+'.claim')
   if not claim.exists():
    try:capture(day)
    except Exception as exc:print('capture failed '+repr(exc),flush=True)
  time.sleep(30)
 print('R209 capture window finished '+now().isoformat(),flush=True)

if __name__=='__main__':
 if sys.argv[1:]==['init']:
  with (H/'manifest.json').open('x') as f:json.dump({'created_utc':now().isoformat(),'hashes':hashes()},f,indent=2,sort_keys=True);f.write('\n')
 elif sys.argv[1:]==['pilot']:capture(dt.date(2026,11,25),True)
 elif sys.argv[1:]==['daemon']:daemon()
 else:raise SystemExit('use init, pilot or daemon')
