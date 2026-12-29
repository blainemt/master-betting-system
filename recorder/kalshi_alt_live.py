"""Hot-upgrade companion; leaves live recorder and app untouched.
MB_DATA_DIR=... python3 -m recorder.kalshi_alt_live --loop
"""
import argparse
import fcntl
import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .storage import connect, path, ROOT
from .sources import Sources
from .http import Client
from .schedule import utc, due_slots
from .kalshi_alt import capture, BASE
from .kalshi_alt_paper import freeze
LOG=logging.getLogger('kalshi_alt')

def tick(c,a,initial=False):
    now=datetime.now(timezone.utc)
    client=Client(limit=120,backoff=c)
    with sqlite3.connect('file:'+a.DB+'?mode=ro',uri=True) as master:
        master.row_factory=sqlite3.Row
        events=[dict(e) for e in master.execute('SELECT * FROM events WHERE start_utc>? AND start_utc<?',(now.isoformat(),(now+timedelta(days=2)).isoformat())) if e['league'] in ('nba','nhl','nfl')]
        names={__import__('models.harness',fromlist=['norm_name']).norm_name(r[0]):r[0] for r in master.execute("SELECT DISTINCT player FROM quotes WHERE player IS NOT NULL AND player!=''")}
    blocked=c.execute('SELECT blocked_until FROM http_backoff WHERE origin=?',('https://api.elections.kalshi.com',)).fetchone()
    backoff=bool(blocked and blocked[0]>time.time())
    for lg in ('nba','nhl','nfl'):
        if backoff:continue
        games=[e for e in events if e['league']==lg]
        due=[]
        for e in games:
            delta=(utc(e['start_utc'])-now).total_seconds()
            previous=c.execute("SELECT body FROM kalshi_alt_cache WHERE key=?",('slots:'+e['event_id'],)).fetchone()
            done=json.loads(previous[0]) if previous else []
            slots=due_slots(e['start_utc'],now,done)
            # Align pre-decision observations within the preregistered 120s lookback.
            final=0<delta<=5400 and 60<=delta%300<120
            if initial or slots or final:due.append(e)

        if due:
            src=Sources(c,client,now,'alt-live:'+str(int(now.timestamp())//60));src.player_names=names
            try:
                counts=capture(src,lg,due)
                for e in (due if counts else []):
                    old=c.execute('SELECT body FROM kalshi_alt_cache WHERE key=?',('slots:'+e['event_id'],)).fetchone()
                    done=json.loads(old[0]) if old else []
                    slots=due_slots(e['start_utc'],now,done)
                    c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',('slots:'+e['event_id'],json.dumps(done+slots),now.isoformat()))
                c.commit()
                LOG.info('capture %s %s',lg,json.dumps(counts,sort_keys=True))
            except Exception as ex:
                LOG.warning('capture %s deferred: %s',lg,ex)
    n=freeze(c,a,datetime.now(timezone.utc));LOG.info('freeze legs=%s',n)
    # Settlement-only endpoint reads for held paper strikes. Bound per cycle, cache finals.
    with a.db() as master:
        rows=[dict(r) for r in master.execute("SELECT * FROM pick_log WHERE result IS NULL AND flags LIKE '%paper:kalshi_alt%' AND start_utc<?",((now-timedelta(hours=3)).isoformat(),))]
    tickers=set()
    for row in rows:
        tickers.update(f.split(':',1)[1] for f in json.loads(row['flags']) if f.startswith('kalshi-ticker:'))
    for ticker in sorted(tickers)[:20]:
        key='settlement:'+ticker
        if c.execute('SELECT 1 FROM kalshi_alt_cache WHERE key=?',(key,)).fetchone():continue
        data=client.json(BASE+'/markets/'+ticker);m=data.get('market',{})
        if m.get('status') in ('settled','finalized'):
            c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',(key,json.dumps(m),now.isoformat()));c.commit()

def main():
    p=argparse.ArgumentParser();p.add_argument('--loop',action='store_true');args=p.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    os.environ.setdefault('MB_DATA_DIR','/workspace/master-betting/data');os.environ['SCHEDULER']='0'
    import app as a
    # Only additive recorder migration and existing edge-log migration paths.
    import edge_log
    with a.db() as master:edge_log.init(master)
    c=connect()
    with open(str(path())+'.kalshi-alt.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('alt worker already running')
        initial=True
        while True:
            try:tick(c,a,initial);initial=False
            except Exception:LOG.exception('alt cycle failed')
            if not args.loop:break
            time.sleep(15)

if __name__=='__main__':main()
