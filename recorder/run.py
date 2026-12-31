"""python3 -m recorder.run --once | --loop | --force-now"""
import argparse
import fcntl
import json
import logging
import time
import threading
from datetime import datetime, timedelta, timezone
import feeds
from .http import Client
from .schedule import LOCAL, due_slots, morning_slot, utc, background_deadline
from .sources import Sources, SPORTS
from .storage import connect, insert, path, ROOT
from sqlite_support import readonly
from ops_runtime import Pulse, error as ops_error
LOG=logging.getLogger('recorder')
_PULSE = None
_BACKGROUND = None
_BACKGROUND_LOCK = threading.Lock()

def isolated(c,source,lg,event,slot,fn,now):
    if _PULSE and threading.current_thread() is threading.main_thread():
        _PULSE.stage(f'{source}:{lg}:{event}:{slot}')
    before=c.total_changes;error=''
    try:result=fn();status='ok'
    except Exception as ex:
        result=None;status='error';error=f'{type(ex).__name__}: {ex}'[:600]
        ops_error('recorder', f'{source}:{lg}:{event}:{slot}', ex)
    added=c.total_changes-before
    insert(c,'snapshot_run',source=source,league=lg,event_id=event,slot=slot,started_at=now.isoformat(),finished_at=datetime.now(timezone.utc).isoformat(),status=status,error=error,rows_added=added)
    c.commit();LOG.info('%s %s %s %s rows=%s %s',source,lg,event,slot,added,error)
    return result

DISCOVERY_EVERY=timedelta(minutes=15)  # schedule discovery cadence; slot captures still checked every minute
_DISCOVERY={}

def capture(c,now=None,force=False,client=None,background_async=True):
    floors={t:c.execute(f'SELECT coalesce(max(id),0) FROM {t}').fetchone()[0] for t in ('event_snapshot','line_snapshot','injury_snapshot','goalie_snapshot','lineup_snapshot','raw_blob','snapshot_run')}
    now=utc(now or datetime.now(timezone.utc));client=client or Client(backoff=c);events=[]
    # Carry recent recorded host blocks forward across recorder upgrades/restarts.
    # 403 carries 6h; headerless historical 429 errors carry 5m.
    # Preserve stored 429 deadlines, which already honor Retry-After.
    for row in c.execute("SELECT source,finished_at,error FROM snapshot_run WHERE status='error' AND finished_at>?",((now-timedelta(hours=6)).isoformat(),)):
        err=row['error'] or ''
        if row['source'] in feeds.HOSTS and ('403' in err or '429' in err):
            window=21600 if '403' in err else 300
            until=utc(row['finished_at']).timestamp()+window
            if until<=now.timestamp():continue
            origin='https://'+feeds.HOSTS[row['source']]
            conflict='DO UPDATE SET blocked_until=max(blocked_until,excluded.blocked_until)' if '403' in err else 'DO NOTHING'
            c.execute(f'INSERT INTO http_backoff VALUES(?,?) ON CONFLICT(origin) {conflict}',(origin,until))
    today=now.astimezone(LOCAL).date();discovery=Sources(c,client,now,'discovery:'+str(today))
    # Drop obsolete day/connection metadata without touching captured evidence.
    for key in list(_DISCOVERY):
        if key[0] != id(c) or key[2] not in (today, today+timedelta(days=1)):
            _DISCOVERY.pop(key, None)
    for lg in SPORTS:
        for day in (today,today+timedelta(days=1)):
            key=(id(c),lg,day);last=_DISCOVERY.get(key)
            if not force and last and now-last[0]<DISCOVERY_EVERY:events.extend(last[1]);continue
            got=isolated(c,'ESPN scoreboard',lg,'',discovery.slot,lambda lg=lg,day=day:discovery.scoreboard(lg,day),now)
            if got is not None:_DISCOVERY[key]=(now,got)
            events.extend(got or [])
    # Read-only cached ESPN identities let independent sources survive discovery outages.
    import os
    master=__import__('pathlib').Path(os.environ.get('MB_DATA_DIR',ROOT/'data'))/'master.db'
    if master.exists():
        with readonly(master) as existing:
            known={(e['league'],e['event_id']) for e in events}
            events.extend(dict(r) for r in existing.execute('SELECT * FROM events')
                    if r['league'] in SPORTS and utc(r['start_utc']).astimezone(LOCAL).date() in (today,today+timedelta(days=1)) and (r['league'],r['event_id']) not in known)
    events=[e for e in events if utc(e['start_utc'])>now]
    for e in events:
        insert(c,'event_snapshot',source='ESPN event identity',league=e['league'],event_id=e['event_id'],start_utc=e['start_utc'],home=e['home'],away=e['away'],home_abbr=e.get('home_abbr') or '',away_abbr=e.get('away_abbr') or '',fetched_at=now.isoformat(),slot=discovery.slot)
    jobs={}
    for e in events:
        done=[r[0] for r in c.execute("SELECT slot FROM snapshot_run WHERE source='capture' AND league=? AND event_id=? AND status='ok'",(e['league'],e['event_id']))]
        for slot in ([f'force:{now.isoformat()}'] if force else due_slots(e['start_utc'],now,done)):
            jobs.setdefault((e['league'],slot),[]).append(e)
    if force:
        for lg in SPORTS:jobs.setdefault((lg,f'force:{now.isoformat()}'),[])
    # Critical Kalshi work precedes injuries/direct feeds and their independent HTTP delays.
    c.commit()
    capture_urgent(c, client, events, datetime.now(timezone.utc))
    kalshi_cycle(c,client,events,now,jobs)
    morning=morning_slot(now)
    for lg in SPORTS:
        if morning and not c.execute("SELECT 1 FROM snapshot_run WHERE source='injury sweep' AND league=? AND slot=? AND status='ok'",(lg,morning)).fetchone():
            src=Sources(c,client,now,morning)
            isolated(c,'injury sweep',lg,'',morning,lambda lg=lg,src=src:src.injuries(lg),now)
        if morning:
            src=Sources(c,client,now,morning)
            name,fn=('NBA official injury PDF',src.nba_pdf) if lg=='nba' else ('NFL official injuries',src.nfl_official) if lg=='nfl' else ('',None)
            if fn and not c.execute("SELECT 1 FROM snapshot_run WHERE source=? AND league=? AND slot=?",(name,lg,morning)).fetchone():
                isolated(c,name,lg,'',morning,fn,now)
    local_now=now.astimezone(LOCAL)
    extra_inj_slot=f'force:{now.isoformat()}' if force else f'injury:{local_now.date().isoformat()}:H{(local_now.hour//2)*2:02d}'
    for lg,name,fn_name in (('ncaab','Action Network injuries','ncaab_injuries'),('mlb','MLB StatsAPI transactions','mlb_injuries')):
        if force or not c.execute("SELECT 1 FROM snapshot_run WHERE source=? AND league=? AND slot=? AND status='ok'",(name,lg,extra_inj_slot)).fetchone():
            src=Sources(c,client,now,extra_inj_slot)
            isolated(c,name,lg,'',extra_inj_slot,getattr(src,fn_name),now)
    for (lg,slot),games in jobs.items():
        src=Sources(c,client,now,slot)
        def call(name,fn,event=''):return isolated(c,name,lg,event,slot,fn,now)
        call('ESPN injuries',lambda:src.injuries(lg))
        if lg=='nba':
            call('NBA official injury PDF',src.nba_pdf)
            call('RotoWire lineups',lambda:src.nba_lineups(games))
        if lg=='nfl':call('NFL official injuries',src.nfl_official)
        if lg=='nhl':
            # Capture time-sensitive skater confirmation before slower roster
            # and goalie requests can consume the remaining pregame window.
            call('RotoWire NHL lines',lambda:src.nhl_published_lines(games))
            for day in sorted({utc(e['start_utc']).astimezone(LOCAL).date() for e in games} or {today,today+timedelta(days=1)}):
                call('NHL gamecenter',lambda day=day:src.nhl(day,games))
            call('NHL skater roster',lambda:src.nhl_lines(games))
            # DailyFaceoff is Cloudflare-blocked; do not retry or evade it.
        call('Kalshi',lambda:src.kalshi(lg,games))
        for book in feeds.HOSTS:
            if feeds.allowed(book):call(book,lambda book=book:src.direct(book,lg,games))
        for e in games:
            call('ESPN pregame',lambda e=e:src.summary(e),e['event_id'])
            # Completion means attempted all sources; individual failures remain auditable.
            call('capture',lambda:None,e['event_id'])
    # News spacing has taken >2 hours. A guard before entering cannot bound that
    # work, so give it one independent worker/connection; never wait for it here.
    launch_background(c, events, now, asynchronous=background_async)
    return report(c,floors)


def capture_urgent(c, client, events, now):
    """Save the nearest T-3m event payload before slower multi-source work.

    This is an ESPN source snapshot, not a claim that every provider completed.
    Full capture jobs keep their separate per-source statuses and real times.
    """
    for e in sorted(events, key=lambda e: utc(e['start_utc'])):
        if not 0 < (utc(e['start_utc']) - now).total_seconds() <= 180:
            continue
        if c.execute("SELECT 1 FROM snapshot_run WHERE source='ESPN pregame' AND event_id=? AND slot='T-3m' AND status='ok'", (e['event_id'],)).fetchone():
            continue
        src = Sources(c, client, now, 'T-3m')
        isolated(c, 'ESPN pregame', e['league'], e['event_id'], 'T-3m',
                 lambda e=e, src=src: src.summary(e), now)


def launch_background(c, events, now, asynchronous=True):
    global _BACKGROUND
    filename = c.execute('PRAGMA database_list').fetchone()[2]
    # Memory fixtures have no independent durable database to open.
    if not filename or background_deadline(events, datetime.now(timezone.utc)):
        return False
    if not asynchronous:
        run_background(filename, list(events), now)
        return True
    with _BACKGROUND_LOCK:
        if _BACKGROUND is not None and _BACKGROUND.is_alive():
            return False
        _BACKGROUND = threading.Thread(target=run_background, args=(filename, list(events), now),
                                       daemon=True, name='recorder-news')
        _BACKGROUND.start()
    return True


def run_background(filename, events, now):
    pulse = Pulse('recorder-news')
    def work():
        c = connect(filename)
        try:
            from .news_polling import refresh
            from .news import capture as capture_news
            client = Client(backoff=c)
            jobs = [('news polling', lambda: refresh(c, client, events, now)),
                    ('news detector', lambda: capture_news(c, now.isoformat(), __import__('app'))),
                    ('news opportunity', lambda: __import__('engine.news_opp', fromlist=['scan']).scan(now=now))]
            for source, fn in jobs:
                if background_deadline(events, datetime.now(timezone.utc)):
                    LOG.info('background deferred before next capture deadline')
                    break
                pulse.stage(source)
                isolated(c, source, '', '', 'news:'+now.isoformat(), fn, now)
        finally:
            c.close()
    pulse.run(work)

def kalshi_cycle(c,client,events,now,jobs):
    from .kalshi_alt import capture as ladders
    from .kalshi_alt_paper import freeze
    # Sort by nearest T-60/T-15 deadline; per-series five-minute throttle remains global.
    leagues=sorted(SPORTS,key=lambda lg:min((min(abs((utc(e['start_utc'])-now).total_seconds()-3600),abs((utc(e['start_utc'])-now).total_seconds()-900)) for e in events if e['league']==lg),default=float('inf')))
    for lg in leagues:
        games=[]
        for e in events:
            if e['league']!=lg:continue
            delta=(utc(e['start_utc'])-now).total_seconds()
            if any(e in group for (sport,_),group in jobs.items() if sport==lg) or 0<delta<=5400 and 60<=delta%300<120:
                games.append(e)
        if games:
            src=Sources(c,client,now,'kalshi-priority:'+str(int(now.timestamp())//60))
            isolated(c,'Kalshi ladders',lg,'',src.slot,lambda src=src,lg=lg,games=games:ladders(src,lg,games),now)
    # Always run even during HTTP backoff; it consumes existing, pre-decision snapshots only.
    isolated(c,'Kalshi paper','','','T-60m:'+now.isoformat(),lambda:freeze(c,__import__('app'),now),now)
    from .kalshi_alt_review import capture_settlements
    isolated(c,'Kalshi settlements','','','settlement:'+now.isoformat(),lambda:capture_settlements(c,client,__import__('app'),now),now)

def report(c,floors=None):
    floors=floors or {}
    return dict(rows={t:[dict(r) for r in c.execute(f'SELECT source,count(*) AS n FROM {t} WHERE id>? GROUP BY source',(floors.get(t,0),))] for t in ('event_snapshot','line_snapshot','injury_snapshot','goalie_snapshot','lineup_snapshot','raw_blob')},errors=[dict(r) for r in c.execute("SELECT source,league,event_id,error FROM snapshot_run WHERE status='error' AND id>?",(floors.get('snapshot_run',0),))])

def load_config():
    """Same config.env defaults the app loads (e.g. DIRECT_FEEDS), so external launches match app-started ones."""
    import os
    f=ROOT/'config.env'
    if not f.exists():return
    for raw in f.read_text(encoding='utf-8').splitlines():
        line=raw.strip()
        if line and not line.startswith('#') and '=' in line:
            k,v=line.split('=',1);k=k.strip()
            if k.isidentifier() and k!='ODDS_API_KEY':os.environ.setdefault(k,v.strip())

def main():
    global _PULSE
    load_config()
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group();g.add_argument('--loop',action='store_true');g.add_argument('--once',action='store_true');g.add_argument('--force-now',action='store_true');args=p.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
    db=path();db.parent.mkdir(parents=True,exist_ok=True)
    with open(str(db)+'.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:LOG.info('recorder already running');return
        c=connect(db)
        _PULSE = Pulse('recorder')
        try:
            while True:
                cycle_started=time.monotonic()
                ok, result = _PULSE.run(lambda: capture(c,force=args.force_now,background_async=args.loop))
                if not args.loop:
                    if not ok: raise SystemExit(1)
                    print(json.dumps(result,indent=2));return
                time.sleep(max(1,60-(time.monotonic()-cycle_started)))
        finally:c.close()
if __name__=='__main__':main()
