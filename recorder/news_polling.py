"""Conservative acceleration, only for hosts with verified permissive robots."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from .news import in_window
from .sources import Sources
from .storage import insert
import feeds

POLICY=Path(__file__).with_name('news_robots.json')


def permitted(url):
    import urllib.robotparser
    policy=json.loads(POLICY.read_text());p=urlsplit(url);entry=policy.get(p.hostname,{})
    if entry.get('status')==404:return True
    if entry.get('status')!=200:return False
    rp=urllib.robotparser.RobotFileParser();rp.parse(entry['body'].splitlines())
    return rp.can_fetch('MasterBettingSnapshotRecorder/1.0',url)


def _refresh(c,client,events,now):
    from .run import isolated
    for lg in ('nba','nhl','nfl'):
        games=[e for e in events if e['league']==lg and in_window(e['start_utc'],now)]
        # NBA baseline capture addresses absence before the first fixed T-6h slot.
        nba=[e for e in events if e['league']=='nba']
        if lg=='nba' and nba:
            url='https://www.rotowire.com/basketball/nba-lineups.php'
            last=c.execute("SELECT started_at FROM snapshot_run WHERE source='news RotoWire' ORDER BY id DESC LIMIT 1").fetchone()
            from .schedule import utc
            cadence=300 if games else 1800
            if permitted(url) and (not last or (now-utc(last[0])).total_seconds()>=cadence):
                src=Sources(c,client,now,'news:'+now.isoformat())
                isolated(c,'news RotoWire',lg,'',src.slot,lambda:src.nba_lineups(nba),now)
        if not games:continue
        if lg in ('nba','nfl'):
            name='news official '+lg
            last=c.execute('SELECT started_at FROM snapshot_run WHERE source=? ORDER BY id DESC LIMIT 1',(name,)).fetchone()
            from .schedule import utc
            host='https://ak-static.cms.nba.com/referee/injury/' if lg=='nba' else 'https://www.nfl.com/injuries/'
            if permitted(host) and (not last or (now-utc(last[0])).total_seconds()>=900):
                src=Sources(c,client,now,'news:'+now.isoformat())
                isolated(c,name,lg,'',src.slot,src.nba_pdf if lg=='nba' else src.nfl_official,now)
        for book in ('Bovada','Pinnacle','FanDuel','Underdog','Dabble'):
            if not feeds.allowed(book) or not all(permitted(u) for u in feeds.urls(book,lg)):continue
            last=c.execute('SELECT started_at FROM snapshot_run WHERE source=? AND league=? ORDER BY id DESC LIMIT 1',('news '+book,lg)).fetchone()
            from .schedule import utc
            if last and (now-utc(last[0])).total_seconds()<300:continue
            src=Sources(c,client,now,'news:'+now.isoformat())
            # Persistent host spacing is enforced by recorder.http for acceleration.
            client.news_spacing=True
            try:isolated(c,'news '+book,lg,'',src.slot,lambda book=book:src.direct(book,lg,games),now)
            finally:client.news_spacing=False


def refresh(c,client,events,now):
    previous=getattr(client,'news_spacing',False)
    client.news_spacing=True
    try:return _refresh(c,client,events,now)
    finally:client.news_spacing=previous
