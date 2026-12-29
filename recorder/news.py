"""Prospective news transitions and immutable lag observations. No network calls."""
import json
import os
import sqlite3
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from .schedule import utc
from .storage import insert


def in_window(start, now):
    return 180 <= (utc(start)-utc(now)).total_seconds() <= 5400


def status(value):
    s=str(value or 'unknown').strip().lower()
    return {'available':'active','in':'active','expected':'projected'}.get(s,s)


def transitions(c):
    """Replay by observation time; separate sources never create artificial flips."""
    events=[dict(r) for r in c.execute('SELECT * FROM event_snapshot ORDER BY fetched_at,id')]
    identities={}
    for e in events: identities[(e['league'],e['event_id'])]=e
    out=[]
    for table in ('injury_snapshot','lineup_snapshot','goalie_snapshot'):
        previous={}
        for row in c.execute(f'SELECT * FROM {table} ORDER BY fetched_at,id'):
            r=dict(row); goalie=table=='goalie_snapshot'
            player=r.get('player',r.get('goalie',''))
            key=(r['source'],r['league'],r.get('event_id',''),r['team'],'' if goalie else player)
            old=previous.get(key);previous[key]=r
            if not old:continue
            before=status(old.get('status'));after=status(r.get('status'));kind=None
            if table=='injury_snapshot' and before!=after and ((before in ('out','doubtful','questionable') and after=='active') or (before=='active' and after in ('out','doubtful','questionable'))):kind='injury_status'
            # 2026-11-15: escalations within the report (Questionable->Out/Doubtful, Doubtful->Out) were never emitted,
            # so late scratches like Nov 14 Mitchell/Allen (Q->Out ~45 min before tip) produced no news trigger.
            if table=='injury_snapshot' and (before,after) in (('questionable','out'),('questionable','doubtful'),('doubtful','out')):kind='injury_status'
            if table=='lineup_snapshot':
                if before=='projected' and after=='confirmed':kind='lineup_confirmed'
                if before=='confirmed' and old.get('starter') and (not r.get('starter') or after in ('out','scratched')):kind='starter_scratched'
            if goalie and r.get('goalie') and after=='confirmed':
                if old.get('goalie')!=player:kind='goalie_changed'
                elif before!='confirmed':kind='goalie_confirmed'
            if not kind:continue
            matches=[r.get('event_id')] if r.get('event_id') else [e['event_id'] for e in identities.values() if e['league']==r['league'] and r['team'] in (e['home'],e['away'],e['home_abbr'],e['away_abbr']) and 0<(utc(e['start_utc'])-utc(r['fetched_at'])).total_seconds()<86400]
            # Unknown/ambiguous event identity remains observable, but never tradeable.
            eid=matches[0] if len(matches)==1 else ''
            out.append(dict(sport=r['league'],event_id=eid,team=r['team'],player=player,kind=kind,old_status=(old['goalie']+':'+before) if goalie else before,new_status=(player+':'+after) if goalie else after,source=r['source'],first_seen_at=r['fetched_at'],prev_seen_at=old['fetched_at']))
    out.extend(report_membership(c,identities))
    batches=defaultdict(list)
    for row in c.execute("SELECT * FROM lineup_snapshot WHERE status='confirmed' AND starter=1 ORDER BY fetched_at,id"):
        r=dict(row);batches[(r['source'],r['league'],r['event_id'],r['team'],r['fetched_at'])].append(r)
    previous={}
    for (source,sport,eid,team,at),rows in batches.items():
        if len({r['player'] for r in rows})!=5:continue
        key=(source,sport,eid,team);old=previous.get(key);previous[key]=(at,{r['player'] for r in rows})
        if not old:continue
        for player in old[1]-previous[key][1]:
            if any(e['kind']=='starter_scratched' and e['player']==player and e['event_id']==eid and e['first_seen_at']==at for e in out):continue
            out.append(dict(sport=sport,event_id=eid,team=team,player=player,kind='starter_scratched',old_status='confirmed',new_status='scratched',source=source,first_seen_at=at,prev_seen_at=old[0]))
    return out


def report_membership(c,identities):
    """Injury-report membership changes: a player newly listed (out/doubtful/questionable) on a team's
    report that was already captured is an implicit active->status transition; a listed player who
    disappears from the team's next captured report is an implicit status->active transition."""
    out=[];batches=defaultdict(dict)
    for row in c.execute('SELECT * FROM injury_snapshot ORDER BY fetched_at,id'):
        r=dict(row);batches[(r['source'],r['league'],r['team'])].setdefault(r['fetched_at'],{})[r['player']]=r
    flagged=('out','doubtful','questionable')
    for (source,lg,team),snaps in batches.items():
        times=sorted(snaps)
        for prev_at,at in zip(times,times[1:]):
            old,new=snaps[prev_at],snaps[at]
            changes=[(p,'active',status(r.get('status'))) for p,r in new.items() if p not in old and status(r.get('status')) in flagged]
            changes+=[(p,status(r.get('status')),'active') for p,r in old.items() if p not in new and status(r.get('status')) in flagged]
            for player,before,after in changes:
                matches=[e['event_id'] for e in identities.values() if e['league']==lg and team in (e['home'],e['away'],e['home_abbr'],e['away_abbr']) and 0<(utc(e['start_utc'])-utc(at)).total_seconds()<86400]
                out.append(dict(sport=lg,event_id=matches[0] if len(matches)==1 else '',team=team,player=player,kind='injury_status',old_status=before,new_status=after,source=source+' (report membership)',first_seen_at=at,prev_seen_at=prev_at))
    return out


def quotes(c, event):
    """Coherent same-capture pairs only, never DFS payout guesses."""
    from models.pick_tracking import probability
    groups=defaultdict(dict)
    records=[dict(r) for r in c.execute('SELECT * FROM line_snapshot WHERE league=? AND event_id=? ORDER BY fetched_at,id',(event['sport'],event['event_id']))]
    master=Path(os.environ.get('MB_DATA_DIR',Path(__file__).resolve().parents[1]/'data'))/'master.db'
    if master.exists():
        with sqlite3.connect(f'file:{master}?mode=ro',uri=True) as db:
            db.row_factory=sqlite3.Row
            for row in db.execute('SELECT * FROM quotes WHERE league=? AND event_id=? AND pregame=1',(event['sport'],event['event_id'])):
                r=dict(row);r['source']=r['book'];records.append(r)
    for r in records:
        if r['selection'] not in ('over','under') or not r['player']:continue
        key=(r['source'],r['player'],r['market'],r['line'],r['fetched_at'])
        groups[key][r['selection']]=r
    out=[]
    for (book,player,market,line,at),sides in groups.items():
        for side,r in sides.items():
            r.update(book=book,nv=None)
            if book not in ('Dabble','Underdog','Kalshi') and all(sides.get(s,{}).get('price') for s in ('over','under')):
                p=probability(r['price']);other=probability(sides['under' if side=='over' else 'over']['price'])
                r['nv']=p/(p+other)
            out.append(r)
    strikes=defaultdict(set)
    for q in out:strikes[(q['book'],q['player'],q['market'],q['selection'],q['fetched_at'])].add(q['line'])
    out=[q for q in out if len(strikes[(q['book'],q['player'],q['market'],q['selection'],q['fetched_at'])])==1]
    return sorted(out,key=lambda r:(utc(r['fetched_at']),r['id']))


def measurements(event, rows, now, start=None, teammates=()):
    groups=defaultdict(list);cut=utc(event['first_seen_at']);end=min(utc(now),utc(start)) if start else utc(now)
    for q in rows:
        if q['player'] not in {event['player'],*teammates}:continue
        if utc(q['fetched_at'])>=end:continue
        groups[(q['book'],q['player'],q['market'],q['selection'])].append(q)
    out=[]
    for (book,player,market,side),qs in groups.items():
        pre=[q for q in qs if utc(q['fetched_at'])<cut]
        post=[q for q in qs if cut<=utc(q['fetched_at'])<=end]
        if not pre or not post:continue
        before=max(pre,key=lambda q:utc(q['fetched_at']));post.sort(key=lambda q:utc(q['fetched_at']))
        moved=next((q for q in post if (q['line'],q['price'])!=(before['line'],before['price'])),None)
        last=post[-1];after=moved or last
        out.append(dict(book=book,player=player,market=market,selection=side,pre=before,latest=last,after=after,moved=bool(moved),seconds=(utc(after['fetched_at'])-cut).total_seconds() if moved else None,line_move=after['line']-before['line'] if after['line'] is not None and before['line'] is not None else None,prob_move=after['nv']-before['nv'] if after.get('nv') is not None and before.get('nv') is not None else None,as_of=now,commenced=bool(start and utc(now)>=utc(start))))
    return out


def trigger(event, target, refs, now, start, direction):
    if direction not in (-1,1) or (utc(start)-utc(now)).total_seconds()<180 or utc(now)<utc(event['first_seen_at']):return None
    if target['moved'] or target['selection']!=('over' if direction==1 else 'under'):return None
    if (utc(now)-utc(target['latest']['fetched_at'])).total_seconds()>180:return None
    if target['latest']['price'] is None or target['book'] in ('Dabble','Underdog','Kalshi','DraftKings'):return None
    valid=[r for r in refs if r['book']!=target['book'] and r['player']==target['player'] and r['market']==target['market'] and r['selection']==target['selection']]
    def moved(r):
        a,b=r['pre'],r['latest']
        line=b['line']-a['line'] if b['line'] is not None and a['line'] is not None else None
        prob=b['nv']-a['nv'] if b.get('nv') is not None and a.get('nv') is not None else None
        return r['moved'] and ((line is not None and direction*line>=.5) or (prob is not None and prob>=.03))
    pin=[r for r in valid if r['book']=='Pinnacle' and moved(r)]
    others=[r for r in valid if r['book'] not in ('Dabble','Underdog','Kalshi','DraftKings')]
    # Require two independently moving books rather than a single outlier consensus.
    consensus=len({r['book'] for r in others if moved(r)})>=2
    return dict(reference='Pinnacle' if pin else 'consensus',reference_moves=[dict(book=r['book'],line=r['line_move'],prob=r['prob_move']) for r in valid if moved(r)]) if pin or consensus else None


def direction(event, player, market, context=None):
    if player==event['player'] and event['kind']=='injury_status':return 1 if event['new_status']=='active' else -1
    if not context:return 0
    from models.lab.vacated import runtime_delta
    features=context.get('features',{}).get(player)
    if not features:return 0
    before=runtime_delta(event['sport'],market,features['before'],context['before_status'])
    after=runtime_delta(event['sport'],market,features['after'],context['after_status'])
    return 1 if after>before else -1 if after<before else 0


def analyze(c, now=None):
    now=now or datetime.now(timezone.utc).isoformat();out=[]
    for event in transitions(c):
        if utc(event['first_seen_at']).date()!=utc(now).date() or utc(event['first_seen_at'])>utc(now):continue
        e=c.execute('SELECT * FROM event_snapshot WHERE league=? AND event_id=? ORDER BY fetched_at DESC,id DESC LIMIT 1',(event['sport'],event['event_id'])).fetchone()
        peers=[r[0] for r in c.execute('SELECT DISTINCT player FROM lineup_snapshot WHERE league=? AND event_id=? AND team=? AND fetched_at<=?',(event['sport'],event['event_id'],event['team'],event['first_seen_at']))]
        ms=measurements(event,quotes(c,event),now,e['start_utc'] if e else None,peers)
        out.append((event,ms,dict(e) if e else None))
    return out


def lag_bucket(now):
    t=utc(now);return t.replace(minute=t.minute-t.minute%15,second=0,microsecond=0).isoformat()


def capture(c, now=None, app=None):
    now=now or datetime.now(timezone.utc).isoformat();results=analyze(c,now)
    for event,ms,e in results:
        insert(c,'news_event',**event)
        news_id=c.execute('SELECT id FROM news_event WHERE sport=? AND event_id=? AND source=? AND player=? AND kind=? AND first_seen_at=?',(event['sport'],event['event_id'],event['source'],event['player'],event['kind'],event['first_seen_at'])).fetchone()[0]
        for m in ms:
            # Bounded log: a moved measurement is stored once; an unmoved one at most once per 15-minute bucket.
            stable={k:v for k,v in m.items() if k not in ('as_of','latest')}
            as_of=m['after']['fetched_at'] if m['moved'] else lag_bucket(now)
            insert(c,'news_lag',news_event_id=news_id,book=m['book'],player=m['player'],market=m['market'],selection=m['selection'],as_of=as_of,pre_quote_at=m['pre']['fetched_at'],first_move_at=m['after']['fetched_at'] if m['moved'] else None,seconds=m['seconds'],line_move=m['line_move'],prob_move=m['prob_move'],payload=json.dumps(stable,sort_keys=True,default=str))
        if app and e:freeze(app,event,ms,e,now)
    c.commit();return results


def freeze(a,event,ms,e,now):
    from edge_log import log_legs
    from models.pick_tracking import paper_review
    with a.db() as db:
        old=[dict(r) for r in db.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:news_lag%'")]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='pick_settlement'").fetchone():
            settled={r[0]:json.loads(r[1]) for r in db.execute('SELECT pick_id,payload FROM pick_settlement')}
            for r in old:r.update(settled.get(r['id'],{}))
    if paper_review(old).get('pause_new_entries'):return 0
    count=0
    for m in ms:
        d=direction(event,m['player'],m['market']);ref=trigger(event,m,ms,now,e['start_utc'],d)
        if not ref:continue
        identity=(event['event_id'],m['player'],m['market'],m['book'])
        if any((r['event_id'],r['player'],r['market'],r['venue'])==identity for r in old):continue
        q=m['latest'];p=q.get('nv')
        if p is None:continue
        leg=dict(league=event['sport'],event_id=e['event_id'],player=q['player'],market=q['market'],selection=q['selection'],line=q['line'],venue=q['book'],venue_price=q['price'],p=p,p_market=p,start_utc=e['start_utc'],book_prices=[dict(book=q['book'],price=q['price'],line=q['line'],selection=q['selection'],captured_at=q['fetched_at'])],flags=['paper:news_lag',json.dumps(dict(news=event,reference=ref,stale_since=m['pre']['fetched_at']),sort_keys=True)],ranking_source='paper:news_lag')
        count+=log_legs(a,[leg]);old.append(dict(event_id=e['event_id'],player=q['player'],market=q['market'],venue=q['book']))
    return count


def daily_report(output_dir=None, now=None):
    from .storage import path
    now=now or datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(f'file:{path()}?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row;results=analyze(c,now)
    groups=defaultdict(list)
    for _,ms,_ in results:
        for m in ms:groups[(m['book'],m['market'])].append(m)
    report=dict(as_of=now,events=dict(Counter(e['sport']+':'+e['kind'] for e,_,_ in results)),lags=[])
    for (book,market),ms in groups.items():
        times=[m['seconds'] for m in ms if m['seconds'] is not None];closed=[m for m in ms if m['commenced']]
        report['lags'].append(dict(book=book,market=market,n=len(ms),median_seconds=statistics.median(times) if times else None,not_moved_by_commence=sum(not m['moved'] for m in closed)/len(closed) if closed else None,line_magnitudes=[m['line_move'] for m in ms],prob_magnitudes=[m['prob_move'] for m in ms]))
    master=Path(os.environ.get('MB_DATA_DIR',Path(__file__).resolve().parents[1]/'data'))/'master.db'
    with sqlite3.connect(f'file:{master}?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        report['picks']=[dict(r) for r in db.execute("SELECT id,event_id,player,market,venue,result,close_at FROM pick_log WHERE flags LIKE '%paper:news_lag%'")]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='pick_settlement'").fetchone():
            details={r[0]:json.loads(r[1]) for r in db.execute('SELECT pick_id,payload FROM pick_settlement')}
            for pick in report['picks']:pick['settlement']=details.get(pick['id'])
    dest=Path(output_dir or master.parent/'iteration');dest.mkdir(parents=True,exist_ok=True)
    (dest/'news_lag.json').write_text(json.dumps(report,indent=2))
    (dest/'news_lag.md').write_text('# News lag\n\nCaptured observations only; missing markets are unavailable.\n\n```json\n'+json.dumps(report,indent=2)+'\n```\n')
    return report


def main():
    """Optional independent worker for an already-running recorder; no process restart."""
    import argparse
    import time
    from .storage import connect, path
    from .http import Client, UA
    from .run import load_config
    import urllib.robotparser
    parser=argparse.ArgumentParser();parser.add_argument('--loop',action='store_true');parser.add_argument('--read-only',action='store_true');args=parser.parse_args()
    if args.read_only:
        while True:
            try:
                report=daily_report()
                print(json.dumps(dict(as_of=report['as_of'],events=report['events'],lags=len(report['lags']),mode='read-only')),flush=True)
            except Exception as ex:print('news read-only worker:',type(ex).__name__,flush=True)
            if not args.loop:return
            time.sleep(60)
    import fcntl
    lock=open(str(path())+'.news.lock','a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return
    load_config()
    while True:
        try:
            c=connect(path());break
        except sqlite3.OperationalError as ex:
            if 'locked' not in str(ex).lower():raise
            print('news worker: waiting for recorder migration write lock',flush=True)
            if not args.loop:raise
            time.sleep(5)
    client=Client(backoff=c)
    # Reuse the one-time robots audit; 403/unknown hosts remain unavailable for acceleration.
    from .news_polling import POLICY, refresh
    for host,entry in json.loads(POLICY.read_text()).items():
        if entry['status'] not in (200,404):continue
        rp=urllib.robotparser.RobotFileParser();rp.parse(entry['body'].splitlines());client.robots['https://'+host]=rp
    while True:
        try:
            now=datetime.now(timezone.utc)
            client.requests=0;client.errors={}
            events={}
            for r in c.execute('SELECT * FROM event_snapshot ORDER BY fetched_at,id'):
                if utc(r['start_utc'])>now:events[(r['league'],r['event_id'])]=dict(r)
            refresh(c,client,list(events.values()),now)
            app=None
            # Import app without starting its scheduler or recorder supervisor.
            os.environ['SCHEDULER']='0';os.environ['RECORDER']='0'
            import app as app_module
            app=app_module
            capture(c,now.isoformat(),app)
            c.commit()
        except Exception as ex:
            print('news worker:',type(ex).__name__,flush=True)
        if not args.loop:return
        # Response caches expire; robots policy and host pacing survive cycles.
        client.cache={k:v for k,v in client.cache.items() if (now-utc(client.fetched_at[k])).total_seconds()<120}
        time.sleep(60)


if __name__=='__main__':main()
