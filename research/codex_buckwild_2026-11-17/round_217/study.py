#!/usr/bin/env python3
"""Frozen R209 outcome-free four-game research forecasts; no network."""
import datetime as dt, gzip, hashlib, json, math, time, sys
from pathlib import Path
from zoneinfo import ZoneInfo
from scipy.optimize import brentq
H=Path(__file__).resolve().parent
P=H.parent/'round_209'
PT=ZoneInfo('America/Los_Angeles'); UTC=dt.timezone.utc

def now(): return dt.datetime.now(UTC)
def parse(s):
 x=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
 if x.tzinfo is None: raise ValueError('naive timestamp')
 return x.astimezone(UTC)
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def paths(): return [H/'PREREG.md',H/'study.py',P/'PREREG.md',P/'study.py',P/'manifest.json']
def hashes(): return {str(p):digest(p) for p in paths()}
def freeze():
 with (H/'manifest.json').open('x') as f: json.dump({'created':now().isoformat(),'hashes':hashes()},f,indent=2,sort_keys=True)
def check():
 if json.loads((H/'manifest.json').read_text())['hashes'] != hashes(): raise ValueError('frozen input changed')
def joint(a,b,theta):
 if theta==0: return a*b
 low=max(0.,a+b-1.); high=min(a,b); odds=math.exp(theta)
 return brentq(lambda x:x*(1-a-b+x)-odds*(a-x)*(b-x),low,high,xtol=1e-14)
def basket(selection,at):
 valid=[]; exclusions=[]; seen=set(); tickers=set()
 for pair in selection:
  try:
   game=str(pair['game']); legs=pair['legs']; start=parse(pair['start']); end=parse(pair['book_end'])
   if game in seen: raise ValueError('duplicate game')
   seen.add(game)
   if not game or len(legs)!=2: raise ValueError('pair length')
   ids=[x['ticker'] for x in legs]
   if len(set(ids))!=2 or any(x in tickers for x in ids): raise ValueError('duplicate ticker')
   if len({x['player_token'] for x in legs})!=2: raise ValueError('duplicate player')
   a,b=[float(x['no_ask']) for x in legs]
   if not all(math.isfinite(x) and .75<=x<=.98 for x in (a,b)): raise ValueError('ask')
   if not all(math.isfinite(float(x['no_ask_size'])) and float(x['no_ask_size'])>=1 for x in legs): raise ValueError('depth')
   if not end<at<start: raise ValueError('timing')
   forecasts={k:joint(a,b,t) for k,t in [('negative',-.5),('independence',0),('positive',.5)]}
   if any(abs(forecasts[k]-float(pair['forecast'][k]))>1e-9 for k in forecasts): raise ValueError('pair forecast')
   tickers.update(ids); valid.append({'game':game,'start':pair['start'],'book_end':pair['book_end'],'tickers':ids,'asks':[a,b],'pair_forecasts':forecasts})
  except (KeyError,TypeError,ValueError,OverflowError) as e: exclusions.append({'game':str(pair.get('game','?')),'error':str(e)})
 valid.sort(key=lambda x:x['game']); chosen=valid[:4] if len(valid)>=4 else []
 predictions={k:math.prod(x['pair_forecasts'][k] for x in chosen) for k in ('negative','independence','positive')} if chosen else None
 return chosen,predictions,exclusions,len(valid)
def process(day,pilot=False):
 check(); local=now().astimezone(PT)
 if pilot:
  if day!=dt.date(2026,11,25) or local.date()!=dt.date(2026,11,24): raise ValueError('pilot window')
 else:
  if not (dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and local.date()==day and dt.time(13,16)<=local.time().replace(tzinfo=None)<dt.time(13,45)): raise ValueError('window')
 tag=('pilot_' if pilot else 'forward_')+str(day)
 with (H/(tag+'.claim')).open('x') as f:f.write(now().isoformat())
 src=P/(tag+'_results.json'); rec=P/(tag+'_receipts.json.gz')
 source=json.loads(src.read_text()); expected=json.loads((P/'manifest.json').read_text())['hashes']
 if source.get('protocol')!='R209-NBA-PAIR' or source.get('day')!=str(day) or source.get('pilot') is not pilot or source.get('cohort') is pilot or source.get('clock_valid') is not True or source.get('settlement_read') is not False: raise ValueError('parent run')
 if source.get('hashes')!=expected or source.get('receipt_sha256')!=digest(rec): raise ValueError('parent hashes')
 with gzip.open(rec,'rt') as f: receipt=json.load(f)
 copy=receipt['result']; saved=dict(source); saved.pop('receipt_sha256',None)
 if copy!=saved: raise ValueError('receipt/result mismatch')
 begin=now(); mono=time.monotonic(); chosen,forecast,excluded,count=basket(source.get('selection',[]),begin); end=now()
 if abs((end-begin).total_seconds()-(time.monotonic()-mono))>2:raise ValueError('clock jump')
 if any(end>=parse(x['start']) for x in chosen):raise ValueError('start reached')
 result={'protocol':'R217-NBA-FOUR-GAME-JOINT','day':str(day),'pilot':pilot,'created_utc':end.isoformat(),'parent_sha256':digest(src),'receipt_sha256':digest(rec),'valid_pairs':count,'excluded':excluded,'games':chosen,'joint_scenarios':forecast,'parent_coverage':source.get('coverage',[]),'parent_errors':source.get('errors',[]),'settlement_read':False,'calibrated':False,'ticket':False}
 with (H/(tag+'.json')).open('x') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
 print(json.dumps({'day':str(day),'pilot':pilot,'valid_pairs':count,'basket':bool(chosen)}),flush=True)
def daemon():
 check();print('R217 companion started '+now().isoformat(),flush=True)
 while True:
  local=now().astimezone(PT);day=local.date();t=local.time().replace(tzinfo=None)
  if day>dt.date(2026,12,8):break
  tag='forward_'+str(day)
  if dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and dt.time(13,16)<=t<dt.time(13,45) and (P/(tag+'_results.json')).exists() and not (H/(tag+'.claim')).exists():
   try:process(day)
   except Exception as e:print('FORECAST_FAILURE '+str(day)+' '+repr(e),flush=True)
  time.sleep(20)
 print('R217 window complete',flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['init']:freeze()
 elif sys.argv[1:]==['pilot']:process(dt.date(2026,11,25),True)
 elif sys.argv[1:]==['daemon']:daemon()
 else:raise SystemExit('usage: study.py init|pilot|daemon')
