#!/usr/bin/env python3
"""Public-only PM acquisition. No strategy scoring. Restart uses URL cache."""
import os,json,time,hashlib,sqlite3,urllib.request,urllib.parse,urllib.error,datetime,argparse,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; DATA=Path(os.environ.get('MB_DATA_DIR','/workspace/master-betting/data')); RAW=DATA/'raw/pm'; RAW.mkdir(parents=True,exist_ok=True)
import sys
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from scripts.zst_file import read_json_maybe_zst
DB=sqlite3.connect(DATA/'pm.db',timeout=60); DB.execute('PRAGMA journal_mode=WAL'); DB.executescript('''
CREATE TABLE IF NOT EXISTS pm_markets(venue TEXT,market_id TEXT,event_id TEXT,sport TEXT,kind TEXT,team TEXT,side TEXT,line REAL,open_time TEXT,close_time TEXT,game_start TEXT,result TEXT,rules_url TEXT,source_url TEXT,fetched_at TEXT,season TEXT,metadata TEXT,PRIMARY KEY(venue,market_id));
CREATE TABLE IF NOT EXISTS pm_prices(venue TEXT,market_id TEXT,ts INTEGER,yes_bid REAL,yes_ask REAL,last REAL,volume REAL,open_interest REAL,source TEXT,interval INTEGER,PRIMARY KEY(venue,market_id,ts,source,interval));
CREATE TABLE IF NOT EXISTS pm_trades(venue TEXT,market_id TEXT,ts TEXT,price REAL,size REAL,taker_side TEXT,trade_id TEXT,PRIMARY KEY(venue,trade_id));
CREATE TABLE IF NOT EXISTS map_events(venue TEXT,market_id TEXT,sport TEXT,our_event_key TEXT,method TEXT,confidence REAL,reference TEXT,PRIMARY KEY(venue,market_id,reference));
CREATE TABLE IF NOT EXISTS requests(url TEXT,fetched_at TEXT,sha256 TEXT,status INTEGER,venue TEXT);
CREATE TABLE IF NOT EXISTS completed(task TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS pm_trades_market ON pm_trades(venue,market_id);
CREATE INDEX IF NOT EXISTS pm_markets_group ON pm_markets(venue,sport,kind,season);
'''); DB.commit()
COUNTS={'kalshi':0,'polymarket':0,'docs':0}; CAPS={'kalshi':30000,'polymarket':10000,'docs':80}; LAST=0
DONE_EV=set();DONE_COND=set()

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def get(url,venue='docs'):
 global LAST
 DB.commit() # Never hold a PM write transaction across a network request.
 key=hashlib.sha256(url.encode()).hexdigest(); path=RAW/(key+'.json')
 obj=read_json_maybe_zst(path)
 if obj is not None:
  body=bytes.fromhex(obj['body_hex'])
  if obj['status']==200:
   try:return json.loads(body)
   except:return body.decode(errors='replace')
  return None
 for attempt in range(5):
  if DB.execute('select count(*) from requests where venue=?',(venue,)).fetchone()[0]>=CAPS[venue]: raise RuntimeError('request cap '+venue)
  time.sleep(max(0,(1.0 if venue=='kalshi' else 0.8)-(time.monotonic()-LAST))); LAST=time.monotonic(); COUNTS[venue]+=1
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PMResearch/1.0 public historical data'}),timeout=40) as r: status=r.status; body=r.read()
  except urllib.error.HTTPError as e: status=e.code;body=e.read()
  except Exception as e: status=0;body=type(e).__name__.encode()
  stamp=now(); sha=hashlib.sha256(body).hexdigest()
  obj=dict(url=url,fetched_at=stamp,sha256=sha,status=status,body_hex=body.hex())
  (RAW/(key+f'.{time.time_ns()}.attempt{attempt}.json')).write_text(json.dumps(obj)); DB.execute('insert into requests values(?,?,?,?,?)',(url,stamp,sha,status,venue));DB.commit()
  if status==429 or status>=500 or status==0:
   time.sleep(min(32,2**(attempt+1)));continue
  path.write_text(json.dumps(obj))
  if status!=200:return None
  try:return json.loads(body)
  except:return body.decode(errors='replace')
 raise RuntimeError('transient retries exhausted: '+venue)

def api(base,path,params,venue): return get(base+path+'?'+urllib.parse.urlencode({k:v for k,v in params.items() if v is not None}),venue)
def epoch(x):
 try:return int(datetime.datetime.fromisoformat(x.replace('Z','+00:00')).timestamp())
 except:return None

def insert_market(v,id,event,sport,kind,team,side,line,opened,closed,start,result,rules,url,meta):
 year=(start or closed or '')[:4]; season=str(int(year)-1) if sport in ('NBA','NHL') and (start or closed or '')[5:7]<'07' and year.isdigit() else year
 DB.execute('insert or replace into pm_markets values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(v,id,event,sport,kind,team,side,line,opened,closed,start,result,rules,url,now(),season,json.dumps(meta)))

def kalshi():
 base='https://api.elections.kalshi.com/trade-api/v2'
 series=api(base,'/series',{},'kalshi') or {}; selected=[]
 for s in series.get('series',[]):
  t=s['ticker']; sport=next((x for x in ('NBA','NFL','NHL') if t.startswith('KX'+x)),None)
  if sport and any(x in t for x in ('GAME','SPREAD','TOTAL','POINT','REBOUND','ASSIST','GOAL','PASS','RUSH','RECEIV')): selected.append((t,sport))
 selected.sort(key=lambda x:(not x[0].endswith('GAME'),x[0]))
 # Bounded discovery: full-game core series plus two prop series per sport.
 core={'KX'+sp+k for sp in ('NBA','NFL','NHL') for k in ('GAME','SPREAD','TOTAL')}
 props={sp:[t for t,ss in selected if ss==sp and t not in core][:2] for sp in ('NBA','NFL','NHL')}
 selected=[(t,sp) for t,sp in selected if t in core or t in props[sp]]
 for t,sport in selected:
  kind='outcome' if t.endswith('GAME') else 'spread' if 'SPREAD' in t else 'total' if 'TOTAL' in t else 'prop'
  for route in ('/historical/markets','/markets'):
   cursor=None; pages=0
   while True:
    pages+=1
    if pages>50:break
    d=api(base,route,dict(series_ticker=t,limit=1000,cursor=cursor,min_close_ts=1722470400), 'kalshi') or {}
    for m in d.get('markets',[]):
     id=m['ticker']; start=m.get('expected_expiration_time') # NOT game start: retained in metadata only
     insert_market('kalshi',id,m.get('event_ticker'),sport,kind,m.get('yes_sub_title'), 'YES',m.get('floor_strike'),m.get('open_time'),m.get('close_time'),m.get('occurrence_datetime') if kind=='outcome' else None,m.get('result'),'https://kalshi.com/markets/'+t,'https://kalshi.com/markets/'+t,m)
    DB.commit(); cursor=d.get('cursor')
    if not cursor:break
 global DONE_EV
 DONE_EV={json.loads(m).get('event_ticker') for (m,) in DB.execute("select m.metadata from completed c join pm_markets m on m.venue='kalshi' and c.task='kalshi-history:'||m.market_id")}
 for id,sport,meta in DB.execute("select market_id,sport,metadata from pm_markets where venue='kalshi' order by kind!='outcome',close_time>datetime('now'), row_number() over(partition by sport,substr(close_time,1,4) order by close_time),sport").fetchall():
  task='kalshi-history:'+id
  ev=json.loads(meta).get('event_ticker') or id.rsplit('-',1)[0]
  if ev in DONE_EV:continue
  DONE_EV.add(ev)
  if DB.execute('select 1 from completed where task=?',(task,)).fetchone():continue
  m=json.loads(meta); end=epoch(m.get('close_time','')); begin=epoch(m.get('open_time',''))
  if end and begin:
   # Hourly full-life plus minute final 24h; no false assertion that close is kickoff.
   for interval,b in ((1,max(begin,end-86400)),):  # minute candles, final 24h (covers all pregame decision times)
    for route in ('/historical/markets/'+id+'/candlesticks','/series/'+id.split('-')[0]+'/markets/'+id+'/candlesticks'):
     d=api(base,route,dict(start_ts=b,end_ts=end,period_interval=interval),'kalshi') or {}
     for c in d.get('candlesticks',[]):
      def val(k):
       obj=c.get(k) or {};x=obj.get('close_dollars');return float(x) if x is not None else (float(obj['close'])/100 if obj.get('close') is not None else None)
      DB.execute('insert or replace into pm_prices values(?,?,?,?,?,?,?,?,?,?)',('kalshi',id,c['end_period_ts'],val('yes_bid'),val('yes_ask'),val('price'),c.get('volume_fp',c.get('volume')),c.get('open_interest_fp',c.get('open_interest')),'candle',interval))
     if d.get('candlesticks'):break
  for route in ('/historical/trades','/markets/trades'):
   cursor=None; trade_pages=0
   while True:
    trade_pages+=1
    if trade_pages>10:break
    d=api(base,route,dict(ticker=id,limit=1000,cursor=cursor),'kalshi') or {}
    for tr in d.get('trades',[]):
     p=tr.get('yes_price_dollars');p=float(p) if p is not None else float(tr.get('yes_price',0))/100
     DB.execute('insert or ignore into pm_trades values(?,?,?,?,?,?,?)',('kalshi',id,tr.get('created_time'),p,tr.get('count_fp',tr.get('count')),tr.get('taker_side'),tr.get('trade_id',hashlib.sha256(json.dumps(tr,sort_keys=True).encode()).hexdigest())))
    DB.commit();cursor=d.get('cursor')
    if not cursor:break
   if d.get('trades'):break
  DB.execute('insert or ignore into completed values(?)',(task,));DB.commit()

def polymarket():
 base='https://gamma-api.polymarket.com'
 # League tag discovery avoids scanning unrelated political markets.
 sports=api(base,'/sports',{},'polymarket') or []
 tags={}
 for s in sports:
  sport=str(s.get('sport','')).upper()
  if sport in ('NBA','NFL','NHL'):tags[sport]=[str(s.get('primaryTagId'))]
 for sport,ids in tags.items():
  for tag in ids:
   for offset in range(0,2100,100):
    events=api(base,'/events',dict(tag_id=tag,closed='true',limit=100,offset=offset,order='id',ascending='true',end_date_min='2024-08-01T00:00:00Z'),'polymarket') or []
    if not isinstance(events,list) or not events:break
    for ev in events:
     for m in ev.get('markets',[]):
      
      if not m.get('slug','').startswith(sport.lower()+'-'):continue
      typ=m.get('sportsMarketType',''); kind={'moneyline':'outcome','spreads':'spread','totals':'total'}.get(typ,'prop' if typ else 'unclassified')
      if kind=='unclassified':continue
      tokens=m.get('clobTokenIds',[]); outcomes=m.get('outcomes',[])
      if isinstance(tokens,str):tokens=json.loads(tokens)
      if isinstance(outcomes,str):outcomes=json.loads(outcomes)
      for i,token in enumerate(tokens):
       insert_market('polymarket',token,str(ev['id']),sport,kind,outcomes[i] if i<len(outcomes) else None,'YES',m.get('line'),m.get('startDate'),m.get('endDate'),m.get('gameStartTime') or ev.get('startTime'),('yes' if float(json.loads(m.get('outcomePrices','[]'))[i])==1 else 'no') if m.get('umaResolutionStatus')=='resolved' and len(json.loads(m.get('outcomePrices','[]')))>i and float(json.loads(m.get('outcomePrices','[]'))[i]) in (0,1) else None,m.get('resolutionSource'),'https://polymarket.com/event/'+ev.get('slug',''),dict(m,event=ev.get('title'),condition_id=m.get('conditionId')))
    DB.commit()
 global DONE_COND
 DONE_COND={json.loads(m).get('condition_id') for (m,) in DB.execute("select m.metadata from completed c join pm_markets m on m.venue='polymarket' and c.task='poly-history:'||m.market_id")}
 for id,meta in DB.execute("select market_id,metadata from pm_markets where venue='polymarket' order by kind!='outcome',close_time>datetime('now'), row_number() over(partition by sport,substr(close_time,1,4) order by close_time),sport").fetchall():
  task='poly-history:'+id
  cond=json.loads(meta).get('condition_id')
  if cond in DONE_COND:continue
  DONE_COND.add(cond)
  if DB.execute('select 1 from completed where task=?',(task,)).fetchone():continue
  d=api('https://clob.polymarket.com','/prices-history',dict(market=id,interval='max',fidelity=1),'polymarket') or {}
  for h in d.get('history',[]):DB.execute('insert or replace into pm_prices values(?,?,?,?,?,?,?,?,?,?)',('polymarket',id,h['t'],None,None,h['p'],None,None,'history',1))
  condition=json.loads(meta).get('condition_id')
  for offset in range(0,1000,100):
   trades=api('https://data-api.polymarket.com','/trades',dict(market=condition,limit=100,offset=offset),'polymarket') or []
   if not isinstance(trades,list) or not trades:break
   for tr in trades:
    if str(tr.get('asset'))!=id:continue
    tid=hashlib.sha256(json.dumps(tr,sort_keys=True).encode()).hexdigest()
    DB.execute('insert or ignore into pm_trades values(?,?,?,?,?,?,?)',('polymarket',id,str(tr.get('timestamp')),tr.get('price'),tr.get('size'),tr.get('side'),tid))
   if len(trades)<100:break
  DB.execute('insert or ignore into completed values(?)',(task,));DB.commit()

def docs():
 urls=['https://'+host+'/robots.txt' for host in ['api.elections.kalshi.com','gamma-api.polymarket.com','clob.polymarket.com','data-api.polymarket.com']]+['https://docs.kalshi.com/getting_started/rate_limits','https://docs.kalshi.com/getting_started/historical_data','https://kalshi.com/docs/kalshi-fee-schedule.pdf','https://kalshi.com/developer-agreement','https://docs.polymarket.com/quickstart/introduction/rate-limits','https://docs.polymarket.com/trading/fees','https://polymarket.com/tos','https://docs.polymarket.com/api-reference/markets/get-prices-history']
 for u in urls:get(u)

def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['docs','kalshi','polymarket']);a=p.parse_args()
 try:globals()[a.mode]()
 finally: print(json.dumps(dict(at=now(),requests=COUNTS)),flush=True)
if __name__=='__main__':main()
