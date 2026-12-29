#!/usr/bin/env python3
"""Resumable hourly price collection; public GET only; max four workers.

Historic tier has no working batch endpoint. Last/open/T-6/T-24 each select
an entire candle ending strictly before both cutoff and ESPN's start timestamp.
The raw response URL is cached by collect.get and its body by SHA-256.
"""
import argparse, concurrent.futures, datetime as dt,hashlib,json,math,sys,time
from collections import defaultdict
from pathlib import Path
import pandas as pd
from collect import get,K
HERE=Path(__file__).resolve().parent

def sec(s):return int(pd.Timestamp(s).timestamp())
def number(obj,key):
 x=(obj or {}).get(key+'_dollars',(obj or {}).get(key))
 try:return float(x) if x is not None else None
 except (ValueError,TypeError):return None

def select(m,candles):
 start=sec(m['start_utc']); valid=sorted((c for c in candles if c.get('end_period_ts',start)>=sec(m['open_utc']) and c.get('end_period_ts',start)<start),key=lambda c:c['end_period_ts'])
 output={}
 for label,cut in [('open',start),('t24',start-86400),('t6',start-21600),('last',start)]:
  subset=[c for c in valid if c['end_period_ts']<cut]
  if not subset:output[label]=None;continue
  c=subset[0] if label=='open' else subset[-1]
  output[label]={'end_period_ts':int(c['end_period_ts']),'yes_bid':number(c.get('yes_bid'),'close'),'yes_ask':number(c.get('yes_ask'),'close'),'last':number(c.get('price'),'close'),'previous_trade_price':number(c.get('price'),'previous'),'volume':float(c.get('volume_fp',c.get('volume',0)) or 0)}
 return output

def fetch_one(task):
 mode,group=task
 try:
  if mode=='historical':
   m=group[0]; start=sec(m['open_utc'])-3600;end=sec(m['start_utc'])
   x=get(K+'/historical/markets/'+m['ticker']+'/candlesticks',{'start_ts':start,'end_ts':end,'period_interval':60})
   return [{'ticker':m['ticker'],'event_ticker':m['event_ticker'],'tier':mode,'candles_returned':len(x.get('candlesticks',[])),'prices':select(m,x.get('candlesticks',[])),'error':None}]
  m=group[0];first=min(sec(q['open_utc']) for q in group)-3600;end=sec(m['start_utc']);cursor=first;all_candles=defaultdict(list)
  if mode=='batch_live':
   x=get(K+'/markets/candlesticks',{'market_tickers':','.join(q['ticker'] for q in group),'start_ts':first,'end_ts':end,'period_interval':60})
   for item in x.get('markets',[]):all_candles[item['market_ticker']].extend(item.get('candlesticks',[]))
   return [{'ticker':q['ticker'],'event_ticker':q['event_ticker'],'tier':'live','candles_returned':len(all_candles[q['ticker']]),'prices':select(q,all_candles[q['ticker']]),'error':None} for q in group]

  # Event API can return an adjusted end when the result limit is reached.
  for _ in range(40):
   x=get(K+'/series/'+m['series']+'/events/'+m['event_ticker']+'/candlesticks',{'start_ts':cursor,'end_ts':end,'period_interval':60})
   for ticker,candles in zip(x.get('market_tickers',[]),x.get('market_candlesticks',[])):all_candles[ticker].extend(candles)
   adjusted=int(x.get('adjusted_end_ts') or end)
   if adjusted>=end:break
   if adjusted<=cursor:raise ValueError('non-advancing adjusted_end_ts')
   cursor=adjusted
  else:raise ValueError('too many event candle pages')
  return [{'ticker':q['ticker'],'event_ticker':q['event_ticker'],'tier':mode,'candles_returned':len(all_candles[q['ticker']]),'prices':select(q,all_candles[q['ticker']]),'error':None} for q in group]
 except Exception as e:return [{'ticker':q['ticker'],'event_ticker':q['event_ticker'],'tier':mode,'prices':None,'error':str(e)} for q in group]

def main():
 p=argparse.ArgumentParser();p.add_argument('--tier',choices=['live','historical'],required=True);p.add_argument('--series',nargs='+');p.add_argument('--limit',type=int,default=0);p.add_argument('--one-per-event',action='store_true');p.add_argument('--batch-live',action='store_true');a=p.parse_args()
 df=pd.read_parquet(HERE/'eligible_markets.parquet');df=df[df.tier==a.tier]
 if a.series:df=df[df.series.isin(a.series)]
 if a.one_per_event:
  df=df.assign(_hash=df.ticker.map(lambda t:hashlib.sha256(t.encode()).hexdigest())).sort_values('_hash').drop_duplicates(['series','event_ticker']).drop(columns=['_hash'])
 path=HERE/f'candle_results_{a.tier}.jsonl';done=set()
 if path.exists():
  for line in path.open():
   r=json.loads(line)
   if not r.get('error'):done.add(r['ticker'])
 df=df[~df.ticker.isin(done)].sort_values(['start_utc','ticker'])
 tasks=[]
 if a.tier=='historical':tasks=[('historical',[r]) for r in df.to_dict('records')]
 elif a.batch_live:
  for _,day in df.groupby('start_utc',sort=True):
   batch=[];earliest=None;end=sec(day.iloc[0].start_utc)
   for m in day.sort_values('open_utc',ascending=False).to_dict('records'):
    low=min(earliest if earliest is not None else sec(m['open_utc'])-3600,sec(m['open_utc'])-3600)
    hours=math.ceil((end-low)/3600)
    if batch and (len(batch)>=100 or hours*(len(batch)+1)>9500):
     tasks.append(('batch_live',batch));batch=[];earliest=None;low=sec(m['open_utc'])-3600
    batch.append(m);earliest=low
   if batch:tasks.append(('batch_live',batch))
 else:
  for _,d in df.groupby(['series','event_ticker'],sort=True):tasks.append(('live',d.to_dict('records')))
 if a.limit:tasks=tasks[:a.limit]
 print(f'{a.tier}: {len(tasks)} pending tasks, {len(done)} cached results',flush=True)
 completed=errors=written=0;it=iter(tasks)
 with path.open('a') as output,concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  pending={pool.submit(fetch_one,t) for t in [next(it,None) for _ in range(4)] if t is not None}
  while pending:
   done_f,pending=concurrent.futures.wait(pending,return_when=concurrent.futures.FIRST_COMPLETED)
   for future in done_f:
    batch=future.result();completed+=1
    for row in batch:output.write(json.dumps(row,separators=(',',':'))+'\n');written+=1;errors+=bool(row['error'])
    nxt=next(it,None)
    if nxt:pending.add(pool.submit(fetch_one,nxt))
   if completed%100<4:
    output.flush();print(f'{a.tier} tasks={completed}/{len(tasks)} rows={written} errors={errors}',flush=True)
  output.flush()
 print(json.dumps({'tasks':completed,'rows':written,'errors':errors}),flush=True)
if __name__=='__main__':main()
