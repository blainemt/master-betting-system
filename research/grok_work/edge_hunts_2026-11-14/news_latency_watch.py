#!/usr/bin/env python3
"""PAPER-ONLY news-latency watcher (Hunt A forward test). Cron-friendly, single pass per invocation.

Each run:
  1. Polls ESPN injuries (NBA, NHL) and logs any new/changed (player, status, espn_date, shortComment) as a news row,
     with both ESPN's own publish timestamp (espn_date) and our first_seen.
  2. Polls Kalshi public markets for the NBA/NHL player-prop + spread/total series (status=open), one paginated call per
     series, and stores a quote row ONLY when (yes_bid, yes_ask, no_bid, no_ask) changed for that ticker (keeps disk small).
No orders, no auth, no writes to snapshots.db/master.db. Own DB: data/edge_watch/news_watch.db. Non-blocking lock so
overlapping cron runs exit immediately. Suggested cron (PT): */3 9-20 * * *  python3 <this file>
Use --report to print the pre-registered metric inputs (see PREREG_HUNT_A_2026-11-14.md).
"""
import json, os, sqlite3, sys, time, fcntl, hashlib, urllib.request
from datetime import datetime, timezone
ROOT = '/workspace/master-betting'
DB = os.environ.get('NEWS_WATCH_DB', f'{ROOT}/data/edge_watch/news_watch.db')
LOCK = DB + '.lock'
KAPI = 'https://api.elections.kalshi.com/trade-api/v2'
ESPN = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
SERIES = {'nba': ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASPREAD', 'KXNBATOTAL'],
          'nhl': ['KXNHLPTS', 'KXNHLGOAL', 'KXNHLSOG', 'KXNHLSPREAD', 'KXNHLTOTAL']}
MIN_FREE_GB = 8.0   # skip quote capture if the disk is tight
now = lambda: datetime.now(timezone.utc).isoformat()

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'paper-research/1.0'})
            with urllib.request.urlopen(req, timeout=25) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise err

def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, sport TEXT, team TEXT, player TEXT, athlete_id TEXT, status TEXT,
      espn_date TEXT, short_comment TEXT, prev_status TEXT, first_seen TEXT, prev_poll TEXT, h TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS news_state(athlete_key TEXT PRIMARY KEY, status TEXT, espn_date TEXT, h TEXT, seen TEXT);
    CREATE TABLE IF NOT EXISTS quote(id INTEGER PRIMARY KEY, ticker TEXT, event_ticker TEXT, series TEXT, subtitle TEXT,
      yes_bid REAL, yes_ask REAL, no_bid REAL, no_ask REAL, last REAL, close_time TEXT, fetched_at TEXT);
    CREATE INDEX IF NOT EXISTS quote_tk ON quote(ticker, fetched_at);
    CREATE TABLE IF NOT EXISTS quote_state(ticker TEXT PRIMARY KEY, sig TEXT, fetched_at TEXT);
    CREATE TABLE IF NOT EXISTS poll(id INTEGER PRIMARY KEY, kind TEXT, at TEXT, n INTEGER, err TEXT);
    """)

def num(m, k):
    v = m.get(k + '_dollars')
    if v is not None: return float(v)
    v = m.get(k)
    return float(v) / 100 if v is not None else None

def poll_news(c):
    t = now(); last = c.execute("SELECT max(at) FROM poll WHERE kind='news'").fetchone()[0]
    n = 0
    for sp, path in ESPN.items():
        try:
            j = get(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries')
        except Exception as e:
            c.execute('INSERT INTO poll(kind,at,n,err) VALUES(?,?,?,?)', ('news', t, 0, f'{sp}:{e}')); continue
        for team in j.get('injuries', []):
            for inj in team.get('injuries', []):
                a = inj.get('athlete', {}); key = f"{sp}:{inj.get('id') or a.get('displayName')}"
                status = inj.get('status'); sc = inj.get('shortComment') or ''
                h = hashlib.sha256(f"{key}|{status}|{inj.get('date')}|{sc}".encode()).hexdigest()
                prev = c.execute('SELECT status,h FROM news_state WHERE athlete_key=?', (key,)).fetchone()
                if prev and prev[1] == h: continue
                c.execute('INSERT OR IGNORE INTO news(sport,team,player,athlete_id,status,espn_date,short_comment,prev_status,first_seen,prev_poll,h) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                          (sp, team.get('displayName'), a.get('displayName'), str(inj.get('id')), status, inj.get('date'), sc,
                           prev[0] if prev else None, t, last, h))
                c.execute('INSERT OR REPLACE INTO news_state VALUES(?,?,?,?,?)', (key, status, inj.get('date'), h, t)); n += 1
    c.execute('INSERT INTO poll(kind,at,n,err) VALUES(?,?,?,?)', ('news', t, n, None))
    return n

def poll_kalshi(c):
    st = os.statvfs(os.path.dirname(DB))
    if st.f_bavail * st.f_frsize / 1e9 < MIN_FREE_GB:
        c.execute('INSERT INTO poll(kind,at,n,err) VALUES(?,?,?,?)', ('kalshi', now(), 0, 'skipped: low disk')); return 0
    n = 0
    for sp, sers in SERIES.items():
        for s in sers:
            cur = ''; t = now()
            try:
                while True:
                    j = get(f'{KAPI}/markets?series_ticker={s}&status=open&limit=1000' + (f'&cursor={cur}' if cur else ''))
                    for m in j.get('markets', []):
                        q = tuple(num(m, k) for k in ('yes_bid', 'yes_ask', 'no_bid', 'no_ask'))
                        sig = json.dumps(q)
                        old = c.execute('SELECT sig FROM quote_state WHERE ticker=?', (m['ticker'],)).fetchone()
                        if old and old[0] == sig: continue
                        c.execute('INSERT INTO quote(ticker,event_ticker,series,subtitle,yes_bid,yes_ask,no_bid,no_ask,last,close_time,fetched_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                                  (m['ticker'], m.get('event_ticker'), s, m.get('yes_sub_title'), *q, num(m, 'last_price'), m.get('close_time'), t))
                        c.execute('INSERT OR REPLACE INTO quote_state VALUES(?,?,?)', (m['ticker'], sig, t)); n += 1
                    cur = j.get('cursor')
                    if not cur or not j.get('markets'): break
            except Exception as e:
                c.execute('INSERT INTO poll(kind,at,n,err) VALUES(?,?,?,?)', ('kalshi', t, 0, f'{s}:{e}'))
            time.sleep(0.15)
    c.execute('INSERT INTO poll(kind,at,n,err) VALUES(?,?,?,?)', ('kalshi', now(), n, None))
    return n

def report(c):
    print('news rows', c.execute('SELECT count(*), min(first_seen), max(first_seen) FROM news').fetchone())
    print('quote rows', c.execute('SELECT count(*), count(distinct ticker), min(fetched_at), max(fetched_at) FROM quote').fetchone())
    print('polls', c.execute("SELECT kind, count(*), sum(err IS NOT NULL) FROM poll GROUP BY kind").fetchall())
    print('status changes', c.execute("SELECT sport, prev_status, status, count(*) FROM news WHERE prev_status IS NOT NULL GROUP BY 1,2,3").fetchall())

def main():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30); init(c)
    if '--report' in sys.argv: report(c); return
    lf = open(LOCK, 'w')
    try: fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: print('another run active; exiting'); return
    a = poll_news(c); c.commit()
    b = poll_kalshi(c); c.commit()
    print(f'{now()} news_changes={a} quote_changes={b}')

if __name__ == '__main__': main()
