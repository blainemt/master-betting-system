"""Free, immutable-cache ESPN acquisition and normalized CFB panels."""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
from pathlib import Path
import time
import threading
from collections import defaultdict
from zoneinfo import ZoneInfo
import requests

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / 'data/raw/cfb'
BASE = 'https://site.api.espn.com/apis/site/v2/sports/football/college-football/'
PT = ZoneInfo('America/Los_Angeles')

_LOCKS = defaultdict(threading.Lock)

def fetch(name, url):
    with _LOCKS[name]:
        return _fetch(name,url)

def _fetch(name, url):
    path = RAW / name
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=45)
            
            if not r.ok:
                (RAW/'errors').mkdir(parents=True,exist_ok=True)
                (RAW/'errors'/(name.replace('/','_')+'.txt')).write_text(r.text)
            r.raise_for_status()
            obj = r.json()
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps(obj, separators=(',', ':')))
            tmp.replace(path)
            (path.with_suffix('.receipt.json')).write_text(json.dumps({'url':url,'fetched':dt.datetime.now(dt.timezone.utc).isoformat(),'bytes':len(r.content)}))
            return obj
        except (requests.RequestException, ValueError):
            if attempt == 2: raise
            time.sleep(attempt + 1)

def board_needs_refresh(path, day, today):
    if day >= today:
        return True
    if not path.exists():
        return False
    board = json.loads(path.read_text())
    if any(not e.get('status', {}).get('type', {}).get('completed', False) for e in board.get('events', [])):
        return True
    receipt = path.with_suffix('.receipt.json')
    if receipt.exists():
        fetched = json.loads(receipt.read_text()).get('fetched')
        if fetched:
            return dt.datetime.fromisoformat(fetched.replace('Z', '+00:00')).astimezone(PT).date() <= day
    return False

def acquire():
    today = dt.datetime.now(PT).date()
    horizon = today + dt.timedelta(days=14)
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    jobs = [('scoreboard/season_2023.json', BASE+'scoreboard?dates=2023&groups=80&limit=1000')]
    for year in range(2024, horizon.year + 1):
        start = dt.date(year, 1, 1)
        stop = min(dt.date(year, 12, 31), horizon)
        while start <= stop:
            if start.month == 1 or start.month >= 8:
                dates = start.strftime('%Y%m%d')
                # Current/future boards change; each run gets an immutable receipt.
                canonical = RAW / 'scoreboard' / f'{dates}.json'
                stale = board_needs_refresh(canonical, start, today)
                suffix = f'_asof_{stamp}' if stale else ''
                jobs.append((f'scoreboard/{dates}{suffix}.json', BASE+f'scoreboard?dates={dates}&groups=80&limit=300'))
            start += dt.timedelta(days=1)
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        boards = list(pool.map(lambda x: fetch(*x), jobs))
    events = {e['id']: e for b in boards for e in b.get('events', [])}
    print('scoreboards', len(boards), 'events', len(events), flush=True)
    errors = []
    def summary(item):
        eid, event = item
        try:
            canonical = RAW / 'summary' / f'{eid}.json'
            completed = event.get('status', {}).get('type', {}).get('completed', False)
            if canonical.exists():
                old = json.loads(canonical.read_text())
                old_status = old.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {})
                if old_status.get('completed'): return
            # Non-final snapshots and final replacements are never overwritten.
            name = f'summary/{eid}.json' if completed and not canonical.exists() else f'summary_snapshots/{eid}/{stamp}.json'
            fetch(name, BASE+f'summary?event={eid}')
        except Exception as exc:
            return {'event': eid, 'error': str(exc)}
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for i, error in enumerate(pool.map(summary, events.items())):
            if error: errors.append(error)
            if i % 100 == 0: print('summaries', i, '/', len(events), flush=True)
    (RAW/'acquisition.json').write_text(json.dumps({'events': len(events), 'errors': errors, 'through': horizon.isoformat()}, indent=2))
    if errors: raise RuntimeError(f'{len(errors)} CFB summary requests failed; see {RAW / "acquisition.json"}')
    return build()

def number(x):
    try:return float(str(x).replace(',','').replace('%',''))
    except (TypeError,ValueError): return None

def parse_summary(obj):
    head=obj.get('header',{}); comps=head.get('competitions',[])
    if not comps:return [],[]
    c=comps[0]; teams=c.get('competitors',[])
    if len(teams)!=2:return [],[]
    date=dt.datetime.fromisoformat(c['date'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
    byid={t['id']:t for t in teams}; venue=obj.get('gameInfo',{}).get('venue',{})
    game={'event':str(head['id']),'date':date,'kickoff':c['date'],'season':head.get('season',{}).get('year',int(date[:4])), 'completed':c.get('status',{}).get('type',{}).get('completed',False),'state':c.get('status',{}).get('type',{}).get('state'),'neutral':bool(c.get('neutralSite',False)), 'indoor':venue.get('indoor'),'venue':venue,'weather':obj.get('gameInfo',{}).get('weather'), 'odds':obj.get('pickcenter',[]),'teams':[]}
    for t in teams:
        opp=next(z for z in teams if z['id']!=t['id'])
        game['teams'].append({'id':t['id'],'abbr':t.get('team',{}).get('abbreviation',t['id']),'home':t.get('homeAway')=='home','score':number(t.get('score')),'opponent':opp['id'],'stats':{},'fbs':t.get('team',{}).get('groups',{}).get('id')})
    out=[]
    for t in obj.get('boxscore',{}).get('teams',[]):
        match=next((z for z in game['teams'] if z['id']==t.get('team',{}).get('id')),None)
        if match:match['stats']={s['name']:s.get('displayValue') for s in t.get('statistics',[])}
    for team in obj.get('boxscore',{}).get('players',[]):
        tid=team.get('team',{}).get('id')
        if tid not in byid:continue
        rows={}
        for group in team.get('statistics',[]):
            category=group.get('name'); labels=group.get('labels',[])
            for a in group.get('athletes',[]):
                ath=a.get('athlete',{}); pid=str(ath.get('id',''))
                if not pid:continue
                row=rows.setdefault(pid,{'event':game['event'],'date':date,'season':game['season'],'team':tid,'player_id':pid,'display':ath.get('displayName',pid),'position':ath.get('position',{}).get('abbreviation','UNK')})
                vals=dict(zip(labels,a.get('stats',[])))
                if category=='passing':
                    row['player_pass_yds']=number(vals.get('YDS'));row['player_pass_tds']=number(vals.get('TD'))
                    ca=str(vals.get('C/ATT','')).split('/')
                    if len(ca)==2:row['player_pass_completions']=number(ca[0]);row['attempts']=number(ca[1])
                elif category=='rushing':row['player_rush_yds']=number(vals.get('YDS'));row['carries']=number(vals.get('CAR'))
                elif category=='receiving':
                    row['player_reception_yds']=number(vals.get('YDS'));row['player_receptions']=number(vals.get('REC'));row['targets']=number(vals.get('TGTS',vals.get('TGT')))
                if category=='passing':row['position']='QB'
                elif category=='receiving' and row['position']=='UNK':row['position']='REC_PROXY'
                elif category=='rushing' and row['position']=='UNK':row['position']='RUSH_PROXY'
        out.extend(rows.values())
    return [game],out

def iter_board_finals(board):
    """Normalize Guardian compact finals or an ESPN scoreboard into patch rows."""
    if isinstance(board, dict) and 'games' in board:
        for g in board.get('games') or []:
            completed = bool(g.get('completed') or str(g.get('status') or '').lower() in ('final', 'status_final'))
            yield {
                'id': str(g['id']),
                'completed': completed,
                'state': 'post' if completed else (g.get('state') or 'pre'),
                'home_abbr': (g.get('home') or {}).get('abbr'),
                'away_abbr': (g.get('away') or {}).get('abbr'),
                'home_score': number((g.get('home') or {}).get('score')),
                'away_score': number((g.get('away') or {}).get('score')),
            }
        return
    events = board.get('events', []) if isinstance(board, dict) else board
    for e in events or []:
        comps = e.get('competitions') or []
        if not comps:
            continue
        c = comps[0]
        teams = {t.get('homeAway'): t for t in c.get('competitors') or []}
        h, a = teams.get('home') or {}, teams.get('away') or {}
        st = (c.get('status') or {}).get('type') or {}
        completed = bool(st.get('completed') or str(st.get('name') or st.get('description') or '').lower().startswith('final'))
        yield {
            'id': str(e.get('id') or c.get('id')),
            'completed': completed,
            'state': 'post' if completed else (st.get('state') or 'pre'),
            'home_abbr': (h.get('team') or {}).get('abbreviation') or h.get('abbreviation'),
            'away_abbr': (a.get('team') or {}).get('abbreviation') or a.get('abbreviation'),
            'home_score': number(h.get('score')),
            'away_score': number(a.get('score')),
        }


def apply_finals_to_games(games, finals, append_missing=False):
    """Patch scores/completed/state from a final board. Dedupe by event id.

    Existing venue/odds/stats fields are left in place. Incomplete mid-game
    box stats are not rewritten (summaries refresh those). Row count never
    shrinks; new ids are appended only when append_missing is true.
    """
    by = {str(g.get('event')): g for g in games}
    updated = 0
    appended = 0
    for fin in finals:
        eid = str(fin.get('id') or '')
        if not eid or not fin.get('completed'):
            continue
        if fin.get('home_score') is None or fin.get('away_score') is None:
            continue
        g = by.get(eid)
        if g is None:
            if not append_missing:
                continue
            g = {
                'event': eid,
                'date': None,
                'kickoff': None,
                'season': None,
                'completed': True,
                'state': 'post',
                'neutral': False,
                'indoor': None,
                'venue': {},
                'weather': None,
                'odds': [],
                'teams': [
                    {'id': None, 'abbr': fin.get('home_abbr'), 'home': True, 'score': fin['home_score'], 'opponent': None, 'stats': {}},
                    {'id': None, 'abbr': fin.get('away_abbr'), 'home': False, 'score': fin['away_score'], 'opponent': None, 'stats': {}},
                ],
            }
            games.append(g)
            by[eid] = g
            appended += 1
            updated += 1
            continue
        changed = False
        if not g.get('completed'):
            g['completed'] = True
            changed = True
        if g.get('state') != 'post':
            g['state'] = 'post'
            changed = True
        for team in g.get('teams') or []:
            want = fin['home_score'] if team.get('home') else fin['away_score']
            if team.get('score') != want:
                team['score'] = want
                changed = True
        if changed:
            updated += 1
    return {'updated': updated, 'appended': appended, 'games': len(games), 'ids': len(by)}


def board_finals_from_scoreboards(raw=RAW):
    finals = []
    root = Path(raw) / 'scoreboard'
    if not root.exists():
        return finals
    for bp in sorted(root.glob('*.json')):
        if '.receipt.' in bp.name or bp.name.endswith('.summary.json'):
            continue
        try:
            board = json.loads(bp.read_text())
        except (OSError, ValueError):
            continue
        finals.extend(iter_board_finals(board))
    return finals


def acquire_window(lookback_days=3, ahead_days=14):
    """Fetch only the recent scoreboard window and missing final summaries, then rebuild.

    Historical immutable caches are left untouched. Safe to run as a daily job
    alongside the :8787 app; writes only under data/raw/cfb.
    """
    today = dt.datetime.now(PT).date()
    start = today - dt.timedelta(days=int(lookback_days))
    horizon = today + dt.timedelta(days=int(ahead_days))
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    jobs = []
    day = start
    while day <= horizon:
        dates = day.strftime('%Y%m%d')
        canonical = RAW / 'scoreboard' / f'{dates}.json'
        stale = board_needs_refresh(canonical, day, today) or not canonical.exists()
        suffix = f'_asof_{stamp}' if stale else ''
        jobs.append((f'scoreboard/{dates}{suffix}.json', BASE+f'scoreboard?dates={dates}&groups=80&limit=300'))
        day += dt.timedelta(days=1)
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        boards = list(pool.map(lambda x: fetch(*x), jobs))
    events = {e['id']: e for b in boards for e in b.get('events', [])}
    print('cfb window scoreboards', len(boards), 'events', len(events), 'through', horizon.isoformat(), flush=True)
    errors = []
    def summary(item):
        eid, event = item
        try:
            canonical = RAW / 'summary' / f'{eid}.json'
            completed = event.get('status', {}).get('type', {}).get('completed', False)
            if canonical.exists():
                old = json.loads(canonical.read_text())
                old_status = old.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {})
                if old_status.get('completed'):
                    return
            name = f'summary/{eid}.json' if completed and not canonical.exists() else f'summary_snapshots/{eid}/{stamp}.json'
            fetch(name, BASE+f'summary?event={eid}')
        except Exception as exc:
            return {'event': eid, 'error': str(exc)}
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for error in pool.map(summary, events.items()):
            if error:
                errors.append(error)
    (RAW/'acquisition_daily.json').write_text(json.dumps({'events': len(events), 'errors': errors, 'from': start.isoformat(), 'through': horizon.isoformat()}, indent=2))
    if errors:
        print('cfb window summary errors', len(errors), flush=True)
    return build()


def build():
    games=[];players=[]
    board_events={}
    for bp in sorted((RAW/'scoreboard').glob('*.json')):
        if '.receipt.' not in bp.name:
            for e in json.loads(bp.read_text()).get('events',[]):board_events[e['id']]=e
    summaries = {}
    paths = sorted((RAW/'summary').glob('*.json')) + sorted((RAW/'summary_snapshots').glob('*/*.json'))
    for p in paths:
        if '.receipt.' in p.name: continue
        g, r = parse_summary(json.loads(p.read_text()))
        if not g: continue
        eid = g[0]['event']
        # A final is authoritative even if a later pregame snapshot exists.
        if eid not in summaries or g[0]['completed'] or not summaries[eid][0][0]['completed']:
            summaries[eid] = (g, r)
    for g, r in summaries.values():
        for game in g:
            board=board_events.get(game['event'],{}).get('competitions',[{}])[0]
            if not game['odds']:game['odds']=board.get('odds',[])
            op=RAW/'core_odds'/f"{game['event']}.json"
            odds_snapshots=sorted(p for p in (RAW/'odds_snapshots'/game['event']).glob('*.json') if '.receipt.' not in p.name)
            if odds_snapshots: op=odds_snapshots[-1]
            if op.exists():game['odds']=json.loads(op.read_text()).get('items',[]) or game['odds']
            vp=RAW/'venues'/f"{game['venue'].get('id','unknown')}.json"
            if vp.exists():game['venue'].update(json.loads(vp.read_text()))
            cp=RAW/'venue_coordinates'/f"{game['venue'].get('id','unknown')}.json"
            if cp.exists():game['venue']['location']=json.loads(cp.read_text())
            game['indoor']=game['venue'].get('indoor')
            # Only explicit source classification is used; unknown is not FBS.
            for t in game['teams']:
                bt=next((x for x in board.get('competitors',[]) if x['id']==t['id']),{})
                t['conference_id']=bt.get('team',{}).get('conferenceId')
                rp=RAW/'rosters'/f"{game['season']}_{t['id']}.json"
                snapshots=sorted((RAW/'roster_snapshots'/f"{game['season']}_{t['id']}").glob('*.json'))
                snapshots=[p for p in snapshots if '.receipt.' not in p.name]
                if snapshots: rp=snapshots[-1]
                if not game['completed'] and rp.exists():
                    rb=json.loads(rp.read_text())
                    if rb.get('season',{}).get('year')==game['season']:
                        t['roster']=[a for group in rb.get('athletes',[]) for a in group.get('items',[]) if a.get('position',{}).get('abbreviation') in ['QB','RB','WR','TE','FB','ATH']]
                gp=RAW/'groups'/f"{game['season']}_{t['conference_id']}.json"
                t['fbs']=None
                if gp.exists():
                    parent=json.loads(gp.read_text()).get('parent',{}).get('$ref','').split('?')[0].rstrip('/').split('/')[-1]
                    if parent in ['80','81']:t['fbs']=parent=='80'
        games.extend(g);players.extend(r)
    applied = apply_finals_to_games(games, board_finals_from_scoreboards(RAW), append_missing=False)
    for name,rows in [('games',games),('players',players)]:
        tmp=RAW/f'{name}.jsonl.tmp'
        tmp.write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in rows))
        tmp.replace(RAW/f'{name}.jsonl')
    print('panel games',len(games),'player rows',len(players),'board_finals_updated',applied['updated'],flush=True)
    return games,players

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--build-only',action='store_true')
    parser.add_argument('--window',action='store_true',help='recent scoreboard window only (daily collect)')
    parser.add_argument('--lookback-days',type=int,default=3)
    parser.add_argument('--ahead-days',type=int,default=14)
    args=parser.parse_args()
    if args.build_only:
        build()
    elif args.window:
        acquire_window(lookback_days=args.lookback_days, ahead_days=args.ahead_days)
    else:
        acquire()
