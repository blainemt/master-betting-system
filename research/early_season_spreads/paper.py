"""Append-only game-spread paper ledger, isolated from player-prop settlement."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3

from .run import CACHE, ET, OUT, ROOT, game, get, quote, regular_event, schedules, utc

TAG = 'paper:early_season_spread'
VERSION = 'v1'


def connect(path):
    path = Path(path);path.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(path);c.row_factory=sqlite3.Row
    c.executescript('''
    CREATE TABLE IF NOT EXISTS observations(
      id INTEGER PRIMARY KEY, angle TEXT, version TEXT, event_id TEXT,
      captured_at TEXT, start_utc TEXT, timing TEXT, home TEXT, away TEXT,
      handicap REAL, opening REAL, book TEXT, closing_status TEXT,
      early INTEGER, selection TEXT, source_url TEXT,
      UNIQUE(angle,event_id,captured_at));
    CREATE TABLE IF NOT EXISTS grades(
      observation_id INTEGER PRIMARY KEY, graded_at TEXT, margin REAL,
      home_cover TEXT, selection_result TEXT,
      FOREIGN KEY(observation_id) REFERENCES observations(id));
    CREATE TABLE IF NOT EXISTS refresh(date TEXT PRIMARY KEY, captured_at TEXT);
    ''')
    return c


def freeze(c, e, q, captured_at, source_url, early=None, force_retro=False):
    g=game(e)
    # Strict boundary; scheduled-but-stale source cannot override the start clock.
    pregame=not force_retro and utc(captured_at)<utc(g['start']) and g['state']=='pre' and not g['final']
    timing='pregame' if pregame else 'retro/post_start'
    selection=('away' if q['handicap']<0 else 'home') if q['handicap'] and early is True else None
    c.execute('INSERT OR IGNORE INTO observations(angle,version,event_id,captured_at,start_utc,timing,home,away,handicap,opening,book,closing_status,early,selection,source_url) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
      (TAG,VERSION,g['id'],captured_at,g['start'],timing,g['home'],g['away'],q['handicap'],q['opening'],q['book'],q['closing_status'],early,selection,source_url))
    grade(c,e,captured_at)


def grade(c,e,now):
    g=game(e)
    if not g['final']:return
    for row in c.execute('SELECT * FROM observations WHERE event_id=?',(g['id'],)).fetchall():
        if row['closing_status']=='live_not_close':continue
        residual=g['margin']+row['handicap']
        home='push' if residual==0 else 'win' if residual>0 else 'loss'
        selected=home if row['selection']=='home' else ('push' if home=='push' else 'win' if home=='loss' else 'loss') if row['selection']=='away' else None
        c.execute('INSERT OR IGNORE INTO grades VALUES(?,?,?,?,?)',(row['id'],now,g['margin'],home,selected))


def export(c,path=OUT/'tonight.json',date=None):
    rows=[dict(r) for r in c.execute('SELECT o.*,g.margin,g.home_cover,g.selection_result FROM observations o LEFT JOIN grades g ON o.id=g.observation_id ORDER BY o.id')]
    if date: rows=[r for r in rows if utc(r['start_utc']).astimezone(ET).date().isoformat()==date]
    # Forward score uses first pregame entry per game only; snapshots are not bets.
    first={}
    for r in rows:
        if r['timing']=='pregame' and r['selection']:
            first.setdefault(r['event_id'],r)
    counts={k:sum(r['selection_result']==k for r in first.values()) for k in ('win','loss','push')}
    latest={}
    for r in rows:
        latest[r['event_id']]=r
    result=dict(angle=TAG,observations=rows,latest=list(latest.values()),forward_first_entries=len(first),forward_grades=counts)
    Path(path).write_text(json.dumps(result,indent=2))
    if Path(path)==OUT/'tonight.json':
        lines=['# NBA paper spread observations', '',
               'Spread is the signed home handicap; margin is final home minus away. ESPN closing labels/proxies are not independently verified closes. Cached scheduled quotes are marked separately; live spreads are not graded as closes. All Oct 21 observations are retro/post_start. Only first pregame entries enter forward results.', '',
               '| Game | Home spread | Final home margin | Home ATS | Quote basis | Timing |',
               '|---|---:|---:|---|---|---|']
        for r in latest.values():
            lines.append(f"| {r['away']} @ {r['home']} | {r['handicap']} | {r['margin']} | {r['home_cover']} | {r['closing_status']} | {r['timing']} |")
        (OUT/'TONIGHT.md').write_text('\n'.join(lines)+'\n')
    return result


def run(date=None, db=None, force_retro=False, days=1, throttle=False):
    now=datetime.now(timezone.utc)
    date=date or now.astimezone(ET).date().isoformat()
    db=db or Path(os.environ.get('MB_DATA_DIR',ROOT/'data'))/'early_season_spreads.sqlite'
    c=connect(db)
    try:
        old=c.execute('SELECT captured_at FROM refresh WHERE date=?',(date,)).fetchone()
        if throttle and old and now-utc(old[0])<timedelta(minutes=30):return {'throttled':True}
        c.execute('INSERT OR REPLACE INTO refresh VALUES(?,?)',(date,now.isoformat()));c.commit()
        openings={}
        for e in schedules().values():
            g=game(e);openings[g['season']]=min(openings.get(g['season'],g['date']),g['date'])
        # Also refresh unresolved prior game dates so forward entries get graded.
        dates={datetime.fromisoformat(date).date()+timedelta(days=k) for k in range(days)}
        dates.update(utc(r[0]).astimezone(ET).date() for r in c.execute("SELECT DISTINCT start_utc FROM observations o LEFT JOIN grades g ON o.id=g.observation_id WHERE g.observation_id IS NULL AND o.closing_status!='live_not_close'"))
        for day in sorted(dates):
            url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+day.strftime('%Y%m%d')+'&limit=1000'
            payload=get(url,CACHE/('paper_'+day.isoformat()+'.json'),refresh=True)
            captured=datetime.now(timezone.utc).isoformat()
            for e in payload.get('events',[]):
                if not regular_event(e):continue
                g=game(e);grade(c,e,captured)
                q=quote(e['competitions'][0].get('odds',[]))
                source=url
                if q is None:
                    source=f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{e['id']}/competitions/{e['id']}/odds"
                    data=get(source,CACHE/('paper_odds_'+e['id']+'.json'),refresh=True)
                    q=quote(data.get('items',[]));captured=datetime.now(timezone.utc).isoformat()
                if q is None:continue
                if g['state']=='pre':q['closing_status']='scheduled_quote_not_close'
                if g['state']=='in' and q['closing_status']!='espn_labeled_close':
                    # Core current spreads can be live (e.g. -44.5). Prefer an
                    # existing scheduled scoreboard quote; never call it close.
                    cached=ROOT/'data/raw/games_v2'/('espn_nba_'+day.isoformat()+'.json')
                    prior=json.loads(cached.read_text()).get('events',[]) if cached.exists() else []
                    prior=next((x for x in prior if x['id']==e['id'] and game(x)['state']=='pre'),None)
                    oldq=quote(prior['competitions'][0].get('odds',[])) if prior else None
                    if oldq:
                        q=oldq
                        q['closing_status']='cached_pregame_proxy_not_verified_close'
                        source=str(cached.relative_to(ROOT))
                    else:
                        q['closing_status']='live_not_close'
                start=openings.get(g['season'])
                early=0<=(datetime.fromisoformat(g['date'])-datetime.fromisoformat(start)).days<21 if start else None
                freeze(c,e,q,captured,source,early,force_retro or day.isoformat()=='2026-10-21')
            c.commit()
        export(c,path=OUT/'paper_ledger.json')
        return export(c,date=date)
    finally:c.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--date');p.add_argument('--days',type=int,default=2);a=p.parse_args()
    print(json.dumps(run(date=a.date,days=a.days),indent=2))
