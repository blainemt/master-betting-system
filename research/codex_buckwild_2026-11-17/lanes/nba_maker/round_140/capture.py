#!/usr/bin/env python3
"""GET-only one-slate NCAAB quote research. No account access, execution, or settlement."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, os, time, urllib.parse, urllib.request
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
ROOT=P.parents[2]
SFILE=ROOT/'round_223'/'selector.py'
spec=importlib.util.spec_from_file_location('r223_selector',SFILE); s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
BASE='https://api.elections.kalshi.com/trade-api/v2/'
TARGET=dt.date(2026,12,1); PT=ZoneInfo('America/Los_Angeles')
def now(): return dt.datetime.now(dt.timezone.utc)
def get(url):
 r={'url':url,'start_utc':now().isoformat(),'start_mono_ns':time.monotonic_ns()}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
  with urllib.request.urlopen(req,timeout=15) as f:
   r['status']=f.status;raw=f.read(12*1024*1024+1)
  if len(raw)>12*1024*1024:raise ValueError('response exceeds 12 MiB')
  r.update(raw_b64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest())
 except Exception as e:r['error']=f'{type(e).__name__}: {e}'[:200]
 r['end_mono_ns']=time.monotonic_ns();r['end_utc']=now().isoformat();return r
def body(r):
 if r.get('status')!=200 or r.get('error'):raise ValueError('GET failed')
 b=base64.b64decode(r['raw_b64'],validate=True)
 if hashlib.sha256(b).hexdigest()!=r['sha256']:raise ValueError('hash mismatch')
 return json.loads(b)
def book(b):
 out={}
 for side in ('yes','no'):
  try:
   pairs=[(Decimal(str(p)),Decimal(str(q))) for p,q in (b['orderbook_fp'].get(side+'_dollars') or [])]
   pairs=[(p,q) for p,q in pairs if p.is_finite() and q.is_finite() and Decimal(0)<p<Decimal(1) and q>=1 and p*100==(p*100).to_integral_value()]
   if not pairs:return None
   price=max(x[0] for x in pairs);size=sum(q for p,q in pairs if p==price);out[side]=(int(price*100),float(size))
  except (ValueError,TypeError,KeyError,ArithmeticError):return None
 if sum(out[x][0] for x in ('yes','no'))>=100:return None
 return out
def batch(ticks,starts,receipts):
 results={}; errors=[]
 for i in range(0,len(ticks),40):
  chunk=ticks[i:i+40];r=get(BASE+'markets/orderbooks?'+urllib.parse.urlencode([('tickers',t) for t in chunk]));receipts.append(r)
  try:
   data=body(r)['orderbooks'];bs={v['ticker']:v for v in data}
   if len(bs)!=len(data) or set(bs)!=set(chunk):raise ValueError('incomplete or duplicate book batch')
   end=dt.datetime.fromisoformat(r['end_utc']);elapsed=(r['end_mono_ns']-r['start_mono_ns'])/1e9
   if elapsed>15 or abs((end-dt.datetime.fromisoformat(r['start_utc'])).total_seconds()-elapsed)>2:raise ValueError('timing failure')
   for tick in chunk:
    if (starts[tick]-end).total_seconds()<3600:continue
    b=book(bs[tick])
    if b:results[tick]={'book':b,'end':r['end_utc'],'mono':r['end_mono_ns'],'sha256':r['sha256']}
  except (ValueError,TypeError,KeyError) as e: errors.append(str(e))
 return results,errors
def main():
 if dt.datetime.now(PT).date()!=TARGET:raise SystemExit('Outside Dec 1 PT capture day')
 with (P/'capture.claimed.json').open('x') as f:json.dump({'at':now().isoformat()},f)
 receipts=[];counts=collections.Counter();errors=[];games=[];selected={}
 try:
  u='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50})
  r=get(u);receipts.append(r);sched=s.schedule(body(r)['events'],TARGET)
  events=[];cursor='';seen=set()
  for _ in range(10):
   q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
   if cursor:q['cursor']=cursor
   r=get(BASE+'events?'+urllib.parse.urlencode(q));receipts.append(r);d=body(r);events.extend(d['events']);cursor=d.get('cursor') or ''
   if not cursor:break
   if cursor in seen:raise ValueError('repeated pagination cursor')
   seen.add(cursor)
  else:raise ValueError('pagination incomplete')
  mapped=s.event_map(events,'KXNCAAMBGAME',TARGET);counts['date_events']=len(mapped);counts['schedule_pregame']=len(sched)
  used=set()
  for ev in mapped.values():
   try:
    rows=s.rows(ev)
    if len(rows)!=2:raise ValueError('not_two_priced_markets')
    matches=[g for g in sched if s.same_teams(list(rows),g['teams'])]
    if len(matches)!=1:raise ValueError('nonunique_game')
    game=matches[0]
    if game['id'] in used:raise ValueError('duplicate_game')
    if (game['start']-now()).total_seconds()<3600:raise ValueError('too_near_tip')
    used.add(game['id']);games.append(game['id'])
    for row in rows.values():selected[row['ticker']]={'game':game['id'],'start':game['start'].isoformat()}
   except (ValueError,TypeError,KeyError) as e:counts['excluded_'+str(e)]+=1
 except Exception as e:errors.append(f'{type(e).__name__}: {e}'[:200])
 ticks=sorted(selected);counts['candidate_games']=len(games);counts['candidate_markets']=len(ticks)
 starts={t:dt.datetime.fromisoformat(v['start']) for t,v in selected.items()}
 first,err=batch(ticks,starts,receipts);errors.extend(err);counts['first_books']=len(first)
 batches=[first]
 for k in range(6):
  if not first: break
  target=max(v['mono'] for v in first.values())+(k+1)*30_000_000_000
  while time.monotonic_ns()<target:time.sleep(min(3,max(0,(target-time.monotonic_ns())/1e9)))
  batch_k,err=batch(sorted(first),starts,receipts);errors.extend(err);batches.append(batch_k)
 counts['batch_books']=[len(b) for b in batches]
 intentions=[]
 for tick in sorted(first):
  initial=first[tick]['book']
  for side,opp in (('yes','no'),('no','yes')):
   bid=initial[side][0];ask=100-initial[opp][0];mid=Decimal(bid+ask)/2
   for label,p in [('mid',int(mid.to_integral_value(rounding=ROUND_FLOOR))),('mid-1',int(mid.to_integral_value(rounding=ROUND_FLOOR))-1),('mid-2',int(mid.to_integral_value(rounding=ROUND_FLOOR))-2),('bid+1',bid+1)]:
    if not (1<=p<ask and Decimal(p)<=mid):continue
    ps=p+1;stress_ok=1<=ps<ask and Decimal(ps)<=mid
    a=ask/100;x=p/100;xs=ps/100
    record={'ticker':tick,'game':selected[tick]['game'],'side':side,'rule':label,'bid_cents':bid,'ask_cents':ask,'paper_bid_cents':p,'mid_cents':float(mid),'own_size':initial[side][1],'ask_size':initial[opp][1],'depth_bucket':'small' if initial[side][1]<100 else 'large','saving':a-x,'fee_stress_saving':a-x-.07*x*(1-x),'plus1_saving':a-xs-.07*xs*(1-xs) if stress_ok else None,'first_end':first[tick]['end'],'path':[],'through':False,'first_through_seconds':None,'censor':'end_of_short_observation'}
    prev=first[tick]['mono']
    for subsequent in batches[1:]:
     v=subsequent.get(tick)
     if not v:
      record['censor']='missing_endpoint';break
     if (v['mono']-prev)/1e9>45:
      record['censor']='gap_gt_45_seconds';break
     ask2=100-v['book'][opp][0];delta=(v['mono']-first[tick]['mono'])/1e9
     record['path'].append({'end':v['end'],'ask_cents':ask2,'seconds':delta,'sha256':v['sha256']})
     if ask2<p and not record['through']:
      record['through']=True;record['first_through_seconds']=delta
     prev=v['mono']
    intentions.append(record)
 counts['intentions']=len(intentions)
 out={'at':now().isoformat(),'counts':dict(counts),'errors':errors,'markets':selected,'intentions':intentions,'outcomes_accessed':False,'protocol_sha256':hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest(),'code_sha256':hashlib.sha256((P/'capture.py').read_bytes()).hexdigest(),'selector_sha256':hashlib.sha256(SFILE.read_bytes()).hexdigest()}
 payload={'receipts':receipts,'result':out}
 with (P/'receipt.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
 with (P/'cohort.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False)
 print(json.dumps({'counts':dict(counts),'errors':errors}),flush=True)
if __name__=='__main__':main()
