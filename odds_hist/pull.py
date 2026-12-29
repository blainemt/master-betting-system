import hashlib
import json
import os
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from http.client import HTTPException


def data_dir():
    return Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parents[1] / 'data'))


def database(root, path=None):
    root=Path(root)
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path if path is not None else root / 'odds_hist.db')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS events(sport TEXT,event_id TEXT,commence_time TEXT,home TEXT,away TEXT,PRIMARY KEY(sport,event_id));
    CREATE INDEX IF NOT EXISTS events_day ON events(sport,commence_time);
    CREATE TABLE IF NOT EXISTS prop_lines(sport TEXT,event_id TEXT,commence_time TEXT,home TEXT,away TEXT,snapshot_ts TEXT,book TEXT,market TEXT,player TEXT,line REAL,over_price REAL,under_price REAL,PRIMARY KEY(event_id,book,market,player,snapshot_ts));
    CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY,sport TEXT,run_set TEXT);
    CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,run_id TEXT,ts TEXT,endpoint TEXT,cost INTEGER,remaining INTEGER,used INTEGER,used_delta INTEGER,status INTEGER);
    ''')
    return db


def iso(t):
    return t.isoformat().replace('+00:00', 'Z')


def event_save(db, sport, e):
    db.execute('INSERT OR REPLACE INTO events VALUES(?,?,?,?,?)', (sport,e['id'],e['commence_time'],e['home_team'],e['away_team']))


def parse(db, sport, payload):
    e = payload['data']
    event_save(db, sport, e)
    for b in e.get('bookmakers', []):
        for m in b.get('markets', []):
            pairs = {}
            for o in m.get('outcomes', []):
                if o.get('name') in ('Over','Under') and 'description' in o and 'point' in o:
                    pairs.setdefault((o['description'],o['point']), {})[o['name']] = o['price']
            for (player,line), prices in pairs.items():
                if len(prices) != 2:
                    continue
                db.execute('INSERT OR REPLACE INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                           (sport,e['id'],e['commence_time'],e['home_team'],e['away_team'],payload['timestamp'],b['key'],m['key'],player,line,prices['Over'],prices['Under']))
    db.commit()


class MissingEvent(Exception):
    pass


class StopBudget(Exception):
    pass


class Client:
    def __init__(self, root, db, max_spend, floor, opener=None, run_set=None, sport_cap=None, set_cap=None):
        self.root, self.db, self.cap, self.floor = Path(root), db, max_spend, floor
        self.opener = opener or urlopen
        self.spent = 0
        self.remaining = None
        self.used = None
        self.run = uuid.uuid4().hex
        self.run_set, self.sport_cap, self.set_cap = run_set, sport_cap, set_cap

    def get(self, sport, suffix, params, bound):
        endpoint = '/v4/historical/sports/' + sport + '/events' + suffix
        query = urlencode(sorted(params.items()))
        key = hashlib.sha256((endpoint+'?'+query).encode()).hexdigest()
        path = self.root/'raw'/'odds_hist'/sport/(key+'.json')
        if path.exists():
            if path.with_suffix('.status').exists():
                raise MissingEvent('Cached historical event unavailable (404)')
            return json.loads(path.read_text())
        if self.run_set:
            self.db.execute('INSERT OR IGNORE INTO runs VALUES(?,?,?)',(self.run,sport,self.run_set))
            self.db.commit()
            totals = self.db.execute('SELECT r.sport,SUM(l.cost) FROM ledger l JOIN runs r USING(run_id) WHERE r.run_set=? GROUP BY r.sport',(self.run_set,)).fetchall()
            totals = dict(totals)
            if self.set_cap is not None and sum(totals.values())+bound>self.set_cap:
                raise StopBudget('persistent run-set cap')
            if self.sport_cap is not None and totals.get(sport,0)+bound>self.sport_cap:
                raise StopBudget('persistent sport allocation cap')
        if self.spent + bound > self.cap:
            raise StopBudget('spend cap: next call worst case %s, run spent %s' % (bound,self.spent))
        if self.remaining is not None and self.remaining - bound < self.floor:
            raise StopBudget('remaining quota floor')
        key = os.environ.get('ODDS_API_KEY')
        if not key:
            raise ValueError('ODDS_API_KEY is required for uncached calls')
        url = 'https://api.the-odds-api.com'+endpoint+'?'+query+'&'+urlencode({'apiKey':key})
        try:
            try:
                response = self.opener(url, timeout=60)
            except HTTPError as exc:
                response = exc
            with response:
                headers = response.headers
                status = response.getcode()
                body = response.read()
        except (URLError, TimeoutError, OSError, HTTPException):
            # Unknown delivery: reserve the full possible cost and never retry automatically.
            self.spent += bound
            self.db.execute('INSERT INTO ledger VALUES(NULL,?,?,?,?,?,?,?,?)',(self.run,iso(datetime.now(timezone.utc)),endpoint+'?'+query,bound,self.remaining,None,None,0))
            self.db.commit()
            raise RuntimeError('HTTP transport failed; potential cost reserved in ledger; no automatic retry') from None
        def integer(name):
            v = headers.get(name)
            try:
                return int(float(v)) if v is not None else None
            except (TypeError, ValueError):
                return None
        last, remaining, used = map(integer, ('x-requests-last','x-requests-remaining','x-requests-used'))
        delta = max(0,used-self.used) if used is not None and self.used is not None else None
        cost = max(last if last is not None else bound, delta or 0)
        self.spent += cost
        self.remaining, self.used = remaining, used
        self.db.execute('INSERT INTO ledger VALUES(NULL,?,?,?,?,?,?,?,?)', (self.run,iso(datetime.now(timezone.utc)),endpoint+'?'+query,cost,remaining,used,delta,status))
        self.db.commit()
        print(json.dumps(dict(endpoint=endpoint,cost=cost,remaining=remaining,run_spent=self.spent)), flush=True)
        if status == 404:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(body)
            path.with_suffix('.status').write_text('404')
            if last is None or remaining is None or used is None or cost > bound:
                raise StopBudget('missing or unexpected usage headers on unavailable event')
            raise MissingEvent('Historical event unavailable at requested snapshot (404)')
        if status != 200:
            raise RuntimeError('Odds API HTTP %s; see ledger (no automatic retry)' % status)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_bytes(body)
        temp.replace(path)
        payload = json.loads(body)
        if last is None or remaining is None or used is None or cost > bound:
            raise StopBudget('missing or unexpected usage headers; response cached, stopping conservatively')
        return payload


# Known regular-season boundaries (2026-27 NHL is explicitly a to-date window).
# Other seasons require explicit dates,
# rather than silently including playoffs or guessing calendar-dependent schedules.
WINDOWS = {
 ('basketball_nba','2023-24'): ('2023-10-24','2024-04-14'),
 ('basketball_nba','2024-25'): ('2024-10-22','2025-04-13'),
 ('basketball_nba','2025-26'): ('2025-10-21','2026-04-12'),
 ('icehockey_nhl','2023-24'): ('2023-10-10','2024-04-18'),
 ('icehockey_nhl','2025-26'): ('2025-10-07','2026-04-16'),
 ('icehockey_nhl','2026-27'): ('2026-10-07','2026-10-20'),
 ('icehockey_nhl','2024-25'): ('2024-10-04','2025-04-17'),
 ('americanfootball_nfl','2023'): ('2023-09-07','2024-01-07'),
 ('americanfootball_nfl','2024'): ('2024-09-05','2025-01-05'),
 ('americanfootball_nfl','2025'): ('2025-09-04','2026-01-04'),
 ('americanfootball_nfl','2024-25'): ('2024-09-05','2025-01-05'),
}


def window(args):
    if bool(args.start_date)!=bool(args.end_date):
        raise ValueError('Supply both --start-date and --end-date')
    if args.start_date and args.end_date:
        return date.fromisoformat(args.start_date),date.fromisoformat(args.end_date)
    if (args.sport,args.season) not in WINDOWS:
        raise ValueError('Supply --start-date and --end-date for this regular season')
    return tuple(map(date.fromisoformat,WINDOWS[args.sport,args.season]))


def nhl_regular(game):
    """Compact legacy NHL boxes omit gameType; official IDs encode 02 for regular games."""
    if game.get('gameType') is not None:return str(game['gameType'])=='2'
    gid=str(game.get('id',''))
    return len(gid)==10 and gid[4:6]=='02'


def schedule_days(root,sport,start,end):
    """Use existing regular-game schedules/outcomes only to avoid off-day listing costs."""
    import csv
    from zoneinfo import ZoneInfo
    available=[]
    if sport=='americanfootball_nfl':
        path=root/'raw/nfl_games.csv'
        if path.exists():
            available=[r['gameday'] for r in csv.DictReader(path.open()) if r['game_type']=='REG']
    elif sport=='basketball_nba':
        for path in (root/'raw/nba_v2/scoreboard').glob('*.json'):
            for e in json.loads(path.read_text()).get('events',[]):
                if e.get('season',{}).get('type')==2:
                    available.append(datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat())
    elif sport=='icehockey_nhl':
        seen=set()
        for folder in ('nhl_v2/box','nhl_box'):
            for path in (root/'raw'/folder).glob('*.json'):
                d=json.loads(path.read_text())
                if nhl_regular(d) and d['id'] not in seen:
                    available.append(d['gameDate']);seen.add(d['id'])
    excluded={'2023-12-09','2024-12-17','2025-12-16'} if sport=='basketball_nba' else set()
    return sorted(date.fromisoformat(d) for d in available if str(start)<=d<=str(end) and d not in excluded)


def pull(args):
    start,end = window(args)
    markets = ','.join(sorted({x.strip() for x in args.markets.split(',') if x.strip()}))
    if not markets:
        raise ValueError('At least one market is required')
    if (args.sport_cap is not None or args.set_cap is not None) and not args.run_set:
        raise ValueError('--sport-cap/--set-cap require --run-set')
    if args.max_spend < 0 or args.floor < 0 or end < start or (args.sample_games is not None and args.sample_games < 1):
        raise ValueError('Invalid budget, dates or sample size')
    days = (end-start).days+1
    k = args.sample_games or days
    targets = [start+timedelta(days=round(i*(days-1)/max(1,k-1))) for i in range(k)]
    if args.schedule_dates and args.sample_games:
        available = schedule_days(data_dir(),args.sport,start,end)
        if available:
            k=min(k,len(available))
            targets = [available[round(i*(len(available)-1)/max(1,k-1))] for i in range(k)]
    if args.dry_run:
        print(json.dumps(dict(dates=list(map(str,targets)),max_spend=args.max_spend,odds_call_bound=10*len(markets.split(',')),listing_call_bound=1)))
        return
    if args.key_file:
        for text in Path(args.key_file).read_text().splitlines():
            key, sep, value = text.strip().removeprefix('export ').partition('=')
            if sep and key.strip() == 'ODDS_API_KEY':
                os.environ['ODDS_API_KEY'] = value.strip().strip('"').strip("'")
    root = data_dir()
    root.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock = (root/'odds_hist.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX)  # Serialize paid workers and their persistent budget checks.
    db = database(root)
    client = Client(root,db,args.max_spend,args.floor,run_set=args.run_set,sport_cap=args.sport_cap,set_cap=args.set_cap)
    selected = set()
    pulled = 0
    try:
        for target in targets:
            # Listings often include future games: reuse those IDs before buying another listing.
            known = db.execute('SELECT event_id,commence_time,home,away FROM events WHERE sport=? AND commence_time>=? AND commence_time<? ORDER BY commence_time,event_id',(args.sport,str(target)+'T00:00:00Z',str(target+timedelta(days=2))+'T00:00:00Z')).fetchall()
            def local_day(t):
                from zoneinfo import ZoneInfo
                return datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date()
            candidates = [r for r in known if local_day(r[1]) == target and r[0] not in selected]
            if not candidates or not args.sample_games or args.refresh_listings or args.sport in ('americanfootball_nfl','icehockey_nhl'):
                payload = client.get(args.sport,'',{'date':str(target)+'T10:00:00Z'},1)
                for e in payload['data']:
                    event_save(db,args.sport,e)
                db.commit()
                candidates = [(e['id'],e['commence_time'],e['home_team'],e['away_team']) for e in payload['data'] if local_day(e['commence_time']) == target and e['id'] not in selected]
                candidates.sort(key=lambda r:(r[1],r[0]))
            if not candidates:
                continue
            for eid,commence,home,away in candidates[:1] if args.sample_games else candidates:
                snapshot = iso(datetime.fromisoformat(commence.replace('Z','+00:00'))-timedelta(minutes=5))
                selected.add(eid)
                try:
                    payload = client.get(args.sport,'/'+eid+'/odds',{'regions':'us','markets':markets,'oddsFormat':'american','date':snapshot},10*len(markets.split(',')))
                except MissingEvent:
                    print('Skipping unavailable historical event',eid,flush=True)
                    continue
                actual_start=datetime.fromisoformat(payload['data']['commence_time'].replace('Z','+00:00'))
                cutoff=actual_start-timedelta(minutes=5)
                if datetime.fromisoformat(payload['timestamp'].replace('Z','+00:00'))>cutoff:
                    # Historical listings can carry a revised start estimate. Keep the
                    # original raw response, but buy the earlier closing proxy only within caps.
                    corrected=iso(cutoff)
                    try:
                        payload=client.get(args.sport,'/'+eid+'/odds',{'regions':'us','markets':markets,'oddsFormat':'american','date':corrected},10*len(markets.split(',')))
                    except MissingEvent:
                        continue
                    cutoff=datetime.fromisoformat(payload['data']['commence_time'].replace('Z','+00:00'))-timedelta(minutes=5)
                    if datetime.fromisoformat(payload['timestamp'].replace('Z','+00:00'))>cutoff:
                        print('Skipping unsafe snapshot after revised pregame cutoff',eid,flush=True)
                        continue
                parse(db,args.sport,payload)
                pulled += 1
                if args.limit_games and pulled >= args.limit_games:
                    return
    except StopBudget as exc:
        print('Stopped:',exc)
    finally:
        print(json.dumps(dict(run_id=client.run,spent=client.spent,remaining=client.remaining,games_processed=pulled)))
        db.close()
        lock.close()
