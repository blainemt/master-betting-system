"""Resumable public Kalshi history acquisition only. No outcome/return analysis."""
import argparse
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import random
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from recorder.http import Client
from recorder.storage import connect as snapshot_connect
from recorder.kalshi_alt import BASE,SERIES,match_event
from recorder.schedule import utc

LOG=logging.getLogger('pm_alt')
SEED=20261021
CAP=15000

def migrate(path):
    """Short WAL-safe transactions; no changes to other collectors' tables."""
    c=sqlite3.connect(path,timeout=30);c.row_factory=sqlite3.Row
    c.execute('PRAGMA busy_timeout=30000');c.execute('PRAGMA journal_mode=WAL')
    with c:
        c.execute('CREATE TABLE IF NOT EXISTS pm_alt_markets(ticker TEXT PRIMARY KEY,series TEXT,league TEXT,event_id TEXT,start_utc TEXT,kalshi_event TEXT,market TEXT,player TEXT,line REAL,threshold REAL,raw_json TEXT,fetched_at TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS pm_alt_prices(ticker TEXT,end_period_ts INTEGER,decision_minutes INTEGER,decision_ts INTEGER,yes_bid REAL,yes_ask REAL,no_bid REAL,no_ask REAL,fill_verified INTEGER,raw_json TEXT,fetched_at TEXT,PRIMARY KEY(ticker,end_period_ts,decision_minutes))')
        c.execute('CREATE TABLE IF NOT EXISTS pm_alt_state(key TEXT PRIMARY KEY,value TEXT)')
    return c

def subset(games):
    rng=random.Random(SEED);chosen=[]
    for sport in ('nba','nfl'):
        rows=sorted((e for e in games if e['league']==sport),key=lambda e:(e['start_utc'],e['event_id']))
        chosen.extend(rng.sample(rows,min(50,len(rows))))
    return sorted(chosen,key=lambda e:(e['league'],e['start_utc'],e['event_id']))

def games(root):
    with sqlite3.connect('file:'+str(root/'odds_hist.db')+'?mode=ro',uri=True) as c:
        rows=c.execute("SELECT sport,event_id,commence_time,home,away FROM events WHERE (sport='basketball_nba' AND commence_time>='2025-10-01' AND commence_time<'2026-05-01') OR (sport='americanfootball_nfl' AND commence_time>='2025-08-01' AND commence_time<'2026-03-01')").fetchall()
    return [dict(league={'basketball_nba':'nba','americanfootball_nfl':'nfl'}[r[0]],event_id=r[1],start_utc=r[2],home=r[3],away=r[4]) for r in rows]

class Fetcher:
    def __init__(self,root,cache,state,snapshots):
        self.root=root;self.cache=cache;self.state=state;self.snapshots=snapshots
        self.used=int(self.read('requests','0'))
        self.client=Client(limit=CAP,backoff=snapshots)
        original=self.client._open
        def bounded(url):
            # Counts robots and retry attempts, persisted before each network attempt.
            if self.used>=CAP:raise RuntimeError('persistent 15000 request cap reached')
            self.used+=1;self.write('requests',str(self.used))
            LOG.info('request %s %s',self.used,url)
            return original(url)
        self.client._open=bounded
    def read(self,key,default=None):
        row=self.state.execute('SELECT value FROM pm_alt_state WHERE key=?',(key,)).fetchone()
        return row[0] if row else default
    def write(self,key,value):
        with self.state:self.state.execute('INSERT OR REPLACE INTO pm_alt_state VALUES(?,?)',(key,value))
    def wait_priority(self):
        # Yield near tonight's critical forward decisions, regardless of collector series.
        path=self.root/'master.db'
        if not path.exists():return
        with sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True) as c:
            starts=[r[0] for r in c.execute("SELECT start_utc FROM events WHERE league IN ('nba','nhl') AND start_utc>?",(datetime.now(timezone.utc).isoformat(),))]
        now=datetime.now(timezone.utc)
        while any(abs((utc(s)-now).total_seconds()-m*60)<=180 for s in starts for m in (60,15)):
            time.sleep(30);now=datetime.now(timezone.utc)
    def get(self,endpoint,**params):
        url=BASE+endpoint+('?' +urlencode(params) if params else '')
        target=self.cache/(hashlib.sha256(url.encode()).hexdigest()+'.json')
        if target.exists():return json.loads(target.read_text())
        while True:
            row=self.snapshots.execute('SELECT blocked_until FROM http_backoff WHERE origin=?',('https://api.elections.kalshi.com',)).fetchone()
            if row and row[0]>time.time():
                LOG.info('HTTP backoff until %s',row[0]);time.sleep(min(30,max(1,row[0]-time.time())));continue
            self.wait_priority()
            try:
                # Fresh cache/robots as needed after a prior 429; shared file reservation
                # in Client enforces >=2s spacing across this code's Kalshi processes.
                self.client.errors.clear()
                data=self.client.json(url)
                temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(data));temporary.replace(target)
                self.client.cache.clear()
                return data
            except HTTPError as ex:
                if ex.code in (403,429):continue  # Client persisted the existing mandatory backoff
                if ex.code in (400,404):
                    data={'_http_status':ex.code,'_endpoint':endpoint};target.write_text(json.dumps(data));return data
                raise

def close_price(candle,key):
    node=candle.get(key) or {}
    value=node.get('close_dollars')
    if value is not None:return float(value)
    value=node.get('close')
    if value is None:return None
    return float(value) if isinstance(value,str) and '.' in value else float(value)/100

def store_candles(db,ticker,candles,decision,minutes,stamp):
    rows=[]
    for candle in candles:
        end=candle.get('end_period_ts')
        if end is None or not decision-120<=end<=decision:continue
        bid,ask=close_price(candle,'yes_bid'),close_price(candle,'yes_ask')
        # Synthetic continuity candle has null bid/ask; never use previous trade price.
        if bid is None and ask is None:continue
        rows.append((ticker,end,minutes,decision,bid,ask,1-ask if ask is not None else None,1-bid if bid is not None else None,0,json.dumps(candle),stamp))
    for offset in range(0,len(rows),100):
        with db:db.executemany('INSERT OR IGNORE INTO pm_alt_prices VALUES(?,?,?,?,?,?,?,?,?,?,?)',rows[offset:offset+100])

def collect_prices(fetch,db,markets,game,batch):
    from recorder.kalshi_alt import parse_market
    markets=[m for m in markets if m.get('market_type')=='binary']
    stamp=datetime.now(timezone.utc).isoformat()
    for m in markets:
        parsed=parse_market(m,m['_series'])
        with db:db.execute('INSERT OR IGNORE INTO pm_alt_markets VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(m['ticker'],m['_series'],game['league'],game['event_id'],game['start_utc'],m.get('event_ticker'),parsed['market'] if parsed else 'unparsed',parsed['player'] if parsed else '',parsed['line'] if parsed else None,parsed['threshold'] if parsed else None,json.dumps(m),stamp))
    for minutes in (60,10):
        decision=int(utc(game['start_utc']).timestamp())-minutes*60
        if batch:
            for offset in range(0,len(markets),100):
                chunk=markets[offset:offset+100]
                data=fetch.get('/markets/candlesticks',market_tickers=','.join(m['ticker'] for m in chunk),start_ts=decision-120,end_ts=decision,period_interval=1)
                if data.get('_http_status') or not any(g.get('candlesticks') for g in data.get('markets',[])):
                    fetch.write('batch','unavailable');return False
                for group in data.get('markets',[]):store_candles(db,group['market_ticker'],group.get('candlesticks',[]),decision,minutes,stamp)
        else:
            for m in markets:
                data=fetch.get('/series/'+m['_series']+'/markets/'+m['ticker']+'/candlesticks',start_ts=decision-120,end_ts=decision,period_interval=1)
                if data.get('_http_status')==404:
                    data=fetch.get('/historical/markets/'+m['ticker']+'/candlesticks',start_ts=decision-120,end_ts=decision,period_interval=1)
                store_candles(db,m['ticker'],data.get('candlesticks',[]),decision,minutes,stamp)
    return True

def checkpoint(cache,db,fetch):
    """Also report partial coverage on request-budget exhaustion or a normal exception."""
    try:
        coverage=dict(requests=fetch.used,markets=db.execute('SELECT count(*) FROM pm_alt_markets').fetchone()[0],prices=db.execute('SELECT count(*) FROM pm_alt_prices').fetchone()[0],batch=fetch.read('batch','unknown'),depth_verified=False)
        coverage['combo_series']=[r[0] for r in db.execute("SELECT DISTINCT series FROM pm_alt_markets WHERE series LIKE 'KXMVE%' OR series='KXNFLCOMBO'")]
        coverage['combo_prices']=db.execute("SELECT count(*) FROM pm_alt_prices p JOIN pm_alt_markets m USING(ticker) WHERE m.series LIKE 'KXMVE%' OR m.series='KXNFLCOMBO'").fetchone()[0]
        (cache/'coverage.json').write_text(json.dumps(coverage,indent=2))
        report=Path(__file__).resolve().parents[2]/'research/edge_lab/PM_ALT_DATA.md'
        with report.open('a') as out:out.write('\nCollector exit coverage (possibly partial; no outcome analysis): '+json.dumps(coverage)+'\n')
    except Exception:LOG.exception('coverage checkpoint failed')

def main():
    p=argparse.ArgumentParser();p.add_argument('--data-dir',default=os.environ.get('MB_DATA_DIR','/workspace/master-betting/data'));args=p.parse_args()
    root=Path(args.data_dir);cache=root/'raw/pm_alt';cache.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    with (cache/'collector.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('pm_alt collector already running')
        db=migrate(root/'pm.db');snap=snapshot_connect(root/'snapshots.db')
        fetch=Fetcher(root,cache,db,snap)
        import atexit
        atexit.register(checkpoint,cache,db,fetch)
        allgames=games(root);sample=subset(allgames)
        manifest=dict(seed=SEED,fallback_rule='random.Random(20261021), NBA then NFL; sample min(50,N) per sport from (start,event_id)-sorted games',fallback_games=sample,eligible_games=len(allgames),rate_max_rps=.5,request_cap=CAP)
        manifest_path=cache/'subset.json'
        if manifest_path.exists():
            manifest=json.loads(manifest_path.read_text());sample=manifest['fallback_games']
        else:manifest_path.write_text(json.dumps(manifest,indent=2))
        catalog=fetch.get('/series',category='Sports').get('series',[])
        combo=[s['ticker'] for s in catalog if s.get('ticker','').startswith(('KXNFLCOMBO','KXMVE'))]
        if 'KXNFLCOMBO' not in combo:combo.append('KXNFLCOMBO')
        collected={}
        for lg in ('nba','nfl'):
            series=list(SERIES[lg])+(combo if lg=='nfl' else [])
            for series_ticker in series:
                pages=0
                cursor='';endpoint='/events/multivariate' if series_ticker in combo else '/events'
                while True:
                    params=dict(series_ticker=series_ticker,with_nested_markets='true',limit=200)
                    if endpoint=='/events':params['status']='settled'
                    if cursor:params['cursor']=cursor
                    data=fetch.get(endpoint,**params)
                    for event in data.get('events',[]):
                        game=match_event(event,[e for e in allgames if e['league']==lg])
                        if not game:continue
                        identity=(lg,game['event_id']);markets=event.get('markets',[])
                        if not markets:
                            archived_cursor=''
                            while True:
                                archived=fetch.get('/historical/markets',event_ticker=event['event_ticker'],limit=1000,**({'cursor':archived_cursor} if archived_cursor else {}))
                                markets.extend(archived.get('markets',[]));archived_cursor=archived.get('cursor')
                                if not archived_cursor:break
                        collected.setdefault(identity,dict(game=game,markets=[]))['markets'].extend(dict(m,_series=series_ticker) for m in markets)
                    cursor=data.get('cursor');pages+=1
                    if not cursor:break
                    if series_ticker in combo and pages>=10:
                        LOG.info('combo discovery capped at 10 pages: %s',series_ticker);break
        batch=fetch.read('batch','unknown')!='unavailable'
        fallback_ids={(e['league'],e['event_id']) for e in sample}
        for identity,group in sorted(collected.items()):
            if not batch and identity not in fallback_ids:continue
            if not collect_prices(fetch,db,group['markets'],group['game'],batch):
                batch=False
                if identity in fallback_ids:collect_prices(fetch,db,group['markets'],group['game'],False)
        # If batch support failed late, fill every fixed-subset game, including earlier ones.
        if not batch:
            for identity,group in sorted(collected.items()):
                if identity in fallback_ids:collect_prices(fetch,db,group['markets'],group['game'],False)
        fetch.write('batch','used' if batch else 'unavailable')
        coverage=dict(requests=fetch.used,batch='used' if batch else 'unavailable; fixed subset',markets=db.execute('SELECT count(*) FROM pm_alt_markets').fetchone()[0],prices=db.execute('SELECT count(*) FROM pm_alt_prices').fetchone()[0],combo_series=combo,combo_prices=db.execute("SELECT count(*) FROM pm_alt_prices p JOIN pm_alt_markets m USING(ticker) WHERE m.series LIKE 'KXMVE%' OR m.series='KXNFLCOMBO'").fetchone()[0],depth_verified=False)
        (cache/'coverage.json').write_text(json.dumps(coverage,indent=2));LOG.info('coverage %s',json.dumps(coverage))
        report=Path(__file__).resolve().parents[2]/'research/edge_lab/PM_ALT_DATA.md'
        with report.open('a') as out:out.write('\nHistorical acquisition coverage (no outcome analysis):\n```json\n'+json.dumps(coverage,indent=2)+'\n```\n')

if __name__=='__main__':main()
