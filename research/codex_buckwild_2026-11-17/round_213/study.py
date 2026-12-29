#!/usr/bin/env python3
"""Prospective public GET NBA opposite-side pairs. No settlement or trade endpoints."""
import base64, datetime as dt, gzip, hashlib, importlib.util, json, math, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent; ROOT=H.parent; PT=ZoneInfo('America/Los_Angeles'); UTC=dt.timezone.utc
PARENTS=['round_209/study.py','round_190/study.py','round_189/study.py','round_183/followup.py','round_183/study.py','round_37/watch.py','round_62/capture.py','round_55/probe.py']
spec=importlib.util.spec_from_file_location('r209',ROOT/PARENTS[0]);r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
w=r.w; c=r.c; m=r.r.m; f=m.f

def now():return dt.datetime.now(UTC)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {str(p.relative_to(ROOT)):sha(p) for p in [H/'PREREG.md',H/'study.py']+[ROOT/p for p in PARENTS]}
def frozen():
 if hashes()!=json.loads((H/'manifest.json').read_text())['hashes']:raise ValueError('frozen source mismatch')
def allowed(day,t,pilot):
 local=t.astimezone(PT)
 if pilot:return day==dt.date(2026,11,24) and local.date()==day
 return dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and local.date()==day and dt.time(13)<=local.time().replace(tzinfo=None)<dt.time(13,15)
def select(rows,books):
 by={b['ticker']:b for b in books}
 if len(by)!=len(books) or set(by)!={x['ticker'] for x in rows}:raise ValueError('book set mismatch')
 names={}; tokens={}
 for x in rows:
  names.setdefault(x['player_token'],set()).add(x['player'].casefold());tokens.setdefault(x['player'].casefold(),set()).add(x['player_token'])
 yes=[];no=[]
 for x in sorted(rows,key=lambda x:x['ticker']):
  if len(names[x['player_token']])!=1 or len(tokens[x['player'].casefold()])!=1:continue
  try:
   y,ys=f.best(by[x['ticker']],'no');n,ns=f.best(by[x['ticker']],'yes')
   if y+n<1-1e-9:continue
  except (KeyError,TypeError,ValueError,OverflowError):continue
  if .40-1e-9<=y<=.90+1e-9 and ys>=1:yes.append({**x,'side':'yes','ask':y,'size':ys})
  if .40-1e-9<=n<=.90+1e-9 and ns>=1:no.append({**x,'side':'no','ask':n,'size':ns})
 for a in yes:
  for b in no:
   if a['player_token']!=b['player_token'] and a['player'].casefold()!=b['player'].casefold():return [a,b]
 return None

def capture(day,pilot=False):
 frozen();start=now();mono=time.monotonic()
 if not allowed(day,start,pilot):raise ValueError('outside capture window')
 tag=('pilot_' if pilot else 'forward_')+str(day)
 with (H/(tag+'.claim')).open('x') as h:h.write(start.isoformat()+'\n')
 reads=[];total=0
 result={'protocol':'R213-OPPOSITE-PAIR','day':str(day),'pilot':pilot,'started':start.isoformat(),'hashes':hashes(),'coverage':[],'selection':[],'errors':[],'settlement_read':False,'fill':None,'combo_quote':None}
 def fetch(url):
  nonlocal total
  begin=now();tm=time.monotonic();rec={'url':url,'start':begin.isoformat()}
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
   with urllib.request.urlopen(req,timeout=5) as response:raw=response.read(12000001);rec['status']=response.status
   total+=len(raw)
   if len(raw)>12000000 or total>36000000:raise ValueError('byte cap')
   rec.update(body=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest());obj=json.loads(raw)
  except Exception as exc:rec['error']=type(exc).__name__+': '+str(exc)[:150];raise
  finally:rec['end']=now().isoformat();rec['seconds']=time.monotonic()-tm;reads.append(rec)
  if rec['seconds']>5 or abs((w.parse(rec['end'])-begin).total_seconds()-rec['seconds'])>2:raise ValueError('slow response or clock discontinuity')
  return obj,rec
 try:
  schedule,rec=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+day.strftime('%Y%m%d')+'&limit=100')
  games,rejects=w.eligible_games(schedule,'nba',w.parse(rec['end']));result['eligible_games']=games;result['schedule_rejects']=rejects
  events,pages=w.pages('KXNBAPTS',lambda url:fetch(url)[0]);result['event_pages']=pages
  for game in sorted(games,key=lambda x:x['event_id']):
   entry={'game':game['event_id'],'start':game['start']};result['coverage'].append(entry)
   try:
    matches=[e for e in events if w.match(e,game,'KXNBAPTS')]
    if len(matches)!=1:raise ValueError('event match count '+str(len(matches)))
    rows=c.fields(matches[0],'KXNBAPTS',game)
    if not 1<=len(rows)<=100:raise ValueError('ticker coverage/cap')
    books=[];book_receipts=[]
    for offset in range(0,len(rows),40):
     chunk=sorted(rows,key=lambda x:x['ticker'])[offset:offset+40]
     query=urllib.parse.urlencode([('tickers',x['ticker']) for x in chunk])
     obj,rec=fetch('https://api.elections.kalshi.com/trade-api/v2/markets/orderbooks?'+query)
     if w.parse(rec['end'])>=w.parse(game['start']):raise ValueError('book after start')
     books.extend(obj['orderbooks']);book_receipts.append(rec)
    if (w.parse(book_receipts[-1]['end'])-w.parse(book_receipts[0]['start'])).total_seconds()>30:raise ValueError('batch span')
    pair=select(rows,books)
    if not pair:raise ValueError('no qualifying pair')
    a,b=[x['ask'] for x in pair]
    result['selection'].append({'game':game['event_id'],'start':game['start'],'legs':pair,'book_start':book_receipts[0]['start'],'book_end':book_receipts[-1]['end'],'forecasts':{'negative':m.joint(a,b,-.5),'independence':a*b,'positive':m.joint(a,b,.5)}});entry['selected']=True
   except Exception as exc:entry['error']=type(exc).__name__+': '+str(exc)[:150]
 except Exception as exc:result['errors'].append(type(exc).__name__+': '+str(exc)[:150])
 result['clock_valid']=abs((now()-start).total_seconds()-(time.monotonic()-mono))<=2
 if not result['clock_valid']:result['selection']=[];result['errors'].append('capture clock discontinuity')
 raw=json.dumps({'reads':reads,'result':result},sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 with (H/(tag+'_receipts.json.gz')).open('xb') as out:
  with gzip.GzipFile(fileobj=out,mode='wb',mtime=0) as z:z.write(raw)
 result['receipt_sha256']=sha(H/(tag+'_receipts.json.gz'))
 with (H/(tag+'_results.json')).open('x') as out:json.dump(result,out,indent=2,sort_keys=True);out.write('\n')
 print(json.dumps({'day':str(day),'pilot':pilot,'games':len(result.get('eligible_games',[])),'coverage':result['coverage'],'selected':len(result['selection']),'errors':result['errors']},sort_keys=True),flush=True)

def daemon():
 frozen();print('R213 daemon started '+now().isoformat(),flush=True)
 while now().astimezone(PT).date()<=dt.date(2026,12,8):
  day=now().astimezone(PT).date()
  if allowed(day,now(),False) and not (H/('forward_'+str(day)+'.claim')).exists():
   try:capture(day)
   except Exception as exc:print('capture failed '+repr(exc),flush=True)
  time.sleep(30)
 print('window finished '+now().isoformat(),flush=True)
if __name__=='__main__':
 import sys
 if sys.argv[1:]==['init']:
  with (H/'manifest.json').open('x') as out:json.dump({'created_utc':now().isoformat(),'hashes':hashes()},out,indent=2,sort_keys=True);out.write('\n')
 elif sys.argv[1:]==['pilot']:capture(dt.date(2026,11,24),True)
 elif sys.argv[1:]==['daemon']:daemon()
 else:raise SystemExit('use init, pilot, or daemon')
