#!/usr/bin/env python3
"""Read-only public capture supervisor; never imports app/trading/order code.

Run --loop, --once or --status. Own files live under data/raw/gap_capture.
Existing recorder/1Q processes are monitored and reused, never restarted.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import traceback
from urllib.error import HTTPError
import zlib
from html import unescape
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recorder.http import Client
from feeds.dabble_board import parse_fixtures, API
from scripts.capture_game_lines import parse_odds
from scripts.capture_gap_load import instant
OUT = ROOT/'data/raw/gap_capture'
PT = ZoneInfo('America/Los_Angeles')
SPORTS = {'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl','cfb':'football/college-football'}


def now(): return datetime.now(timezone.utc)
def atomic(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, indent=2, default=str)+'\n'); tmp.replace(path)
def ro(path):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=5)
    c.row_factory = sqlite3.Row
    return c


class Capture:
    def __init__(self):
        OUT.mkdir(parents=True, exist_ok=True)
        for d in ('raw','receipts','normalized'): (OUT/d).mkdir(exist_ok=True)
        self.health = json.loads((OUT/'HEALTH.json').read_text()) if (OUT/'HEALTH.json').exists() else {}
        self.state = json.loads((OUT/'state.json').read_text()) if (OUT/'state.json').exists() else {}
        self.client = Client(limit=1500)
        self.client.backoff = sqlite3.connect(OUT/'transport.sqlite3')
        self.client.backoff.execute('CREATE TABLE IF NOT EXISTS http_backoff(origin TEXT PRIMARY KEY, blocked_until REAL)')
        with ro(ROOT/'data/snapshots.db') as existing:
            self.events=[dict(r) for r in existing.execute('SELECT * FROM event_snapshot WHERE id IN (SELECT max(id) FROM event_snapshot GROUP BY league,event_id)')]
        self.football_events=self.state.get('football_events',[])

    def get(self, url, source, *, text=False):
        try:
            body = self.client.get(url)
        except HTTPError as exc:
            body=exc.read();at=now().isoformat();digest=hashlib.sha256(body).hexdigest()
            path=OUT/'raw'/digest
            if not path.exists():path.write_bytes(body)
            rec=dict(source=source,url=url,status=exc.code,fetched_at=at,fetched_at_pt=instant(at).astimezone(PT).isoformat(),sha256=digest,raw_path=str(path.relative_to(ROOT)))
            (OUT/'receipts'/(hashlib.sha256((url+at).encode()).hexdigest()+'.json')).write_text(json.dumps(rec)+'\n')
            raise
        at = self.client.fetched_at[url]
        digest = hashlib.sha256(body).hexdigest()
        path = OUT/'raw'/digest
        if not path.exists(): path.write_bytes(body)
        rec = dict(source=source,url=url,fetched_at=at,fetched_at_pt=instant(at).astimezone(PT).isoformat(),sha256=digest,raw_path=str(path.relative_to(ROOT)),status=200)
        name = hashlib.sha256((url+at).encode()).hexdigest()
        dest = OUT/'receipts'/(name+'.json')
        if not dest.exists(): dest.write_text(json.dumps(rec)+'\n')
        return (body.decode('utf-8','replace') if text else json.loads(body)), rec

    def emit(self, source, rows):
        # One immutable file per normalized snapshot; retries of same receipt idempotent.
        body = ''.join(json.dumps(dict(r, source=source), sort_keys=True, default=str)+'\n' for r in rows)
        if not body: return 0
        p = OUT/'normalized'/(hashlib.sha256(body.encode()).hexdigest()+'.jsonl')
        if not p.exists(): p.write_text(body)
        return len(rows)

    def run(self, source, fn, interval):
        h = self.health.setdefault(source, {})
        if time.time() < h.get('next_due_epoch', 0): return
        h['last_attempt'] = now().isoformat()
        try:
            result = fn() or {}
            h.update(status='ok',last_success=now().isoformat(),failures=0,**result)
            h.pop('error', None); delay = interval
        except Exception as exc:
            h['failures'] = h.get('failures',0)+1
            h.update(status='blocked' if any(s in str(exc).lower() for s in ('403','disallow','backoff','401','paywall')) else 'error',error=f'{type(exc).__name__}: {exc}')
            delay = max(interval,min(21600,60*2**min(h['failures'],8)))
            if h['status']=='blocked': delay=21600
            print(traceback.format_exc(),flush=True)
        h['next_due_epoch'] = time.time()+delay
        atomic(OUT/'HEALTH.json',self.health); atomic(OUT/'state.json',self.state)
        print(json.dumps(dict(source=source,**h)),flush=True)

    def recorder(self):
        n=0
        with ro(ROOT/'data/snapshots.db') as c:
            # Native IDs join events, never player-name-only matching.
            self.events=[dict(r) for r in c.execute('SELECT * FROM event_snapshot WHERE id IN (SELECT max(id) FROM event_snapshot GROUP BY league,event_id)')]
            events={(e['league'],e['event_id']):e for e in self.events}
            for table in ('line_snapshot','kalshi_ladder_snapshot','lineup_snapshot','goalie_snapshot','injury_snapshot','raw_blob','snapshot_run'):
                batches={}
                floor=self.state.get(table,0)
                if not floor:
                    # Initial import limited to 36h; historical data remains in original RO DB.
                    col='finished_at' if table=='snapshot_run' else 'fetched_at'
                    floor=c.execute(f'SELECT coalesce(min(id)-1,0) FROM {table} WHERE {col}>?',((now()-timedelta(hours=36)).isoformat(),)).fetchone()[0]
                for raw in c.execute(f'SELECT * FROM {table} WHERE id>? ORDER BY id LIMIT 20000',(floor,)):
                    r=dict(raw); self.state[table]=r['id']
                    if table=='snapshot_run':
                        key='recorder:'+r['source']+':'+r['league']
                        self.health[key]=dict(status=r['status'],last_attempt=r['finished_at'],last_success=r['finished_at'] if r['status']=='ok' else self.health.get(key,{}).get('last_success'),error=r['error'],rows=r['rows_added'])
                        continue
                    if table=='raw_blob':
                        body=zlib.decompress(r.pop('body')); p=OUT/'raw'/r['sha256']
                        if not p.exists():p.write_bytes(body)
                        r['raw_path']=str(p.relative_to(ROOT)); r['fetched_at_pt']=instant(r['fetched_at']).astimezone(PT).isoformat()
                        p=OUT/'receipts'/('recorder_'+str(r['id'])+'.json')
                        if not p.exists():p.write_text(json.dumps(r)+'\n')
                        continue
                    e=events.get((r.get('league'),r.get('event_id')), {})
                    row=dict(r,source_table=table,sport=r.get('league'),start_utc=r.get('start_utc') or e.get('start_utc'),market=r.get('market',table),variant=None,side=r.get('selection'),fetched_at_pt=instant(r['fetched_at']).astimezone(PT).isoformat())
                    if row['start_utc']:
                        row['pregame']=instant(row['fetched_at'])<instant(row['start_utc'])
                        row['near_start_15m']=0<(instant(row['start_utc'])-instant(row['fetched_at'])).total_seconds()<=900
                    batches.setdefault('recorder:'+r['source'],[]).append(row)
                for source,batch in batches.items():n+=self.emit(source,batch)
        p=ROOT/'data/nba_1q/lines'
        files=list(p.glob('????-??-??.jsonl')) if p.exists() else []
        self.health['existing:dabble_1q']=dict(status='ok' if files and time.time()-max(x.stat().st_mtime for x in files)<1800 else 'stale',last_file_mtime=max((x.stat().st_mtime for x in files),default=None),owner_pid=789338)
        return dict(rows=n,events=len(events),reused=True)

    def football(self):
        rows=[]; totals={};captured=0
        today=now().astimezone(PT).date()
        for sport in ('nfl','cfb'):
            for d in range(3):
                day=today+timedelta(days=d)
                base='https://site.api.espn.com/apis/site/v2/sports/'+SPORTS[sport]
                data,rec=self.get(base+f'/scoreboard?dates={day:%Y%m%d}&limit=1000'+('&groups=80' if sport=='cfb' else ''),'football')
                for e in data.get('events',[]):
                    start=e['date']; comp=e['competitions'][0]
                    if instant(start)<=instant(rec['fetched_at']) or comp.get('status',e.get('status',{})).get('type',{}).get('state')!='pre':continue
                    common=dict(sport=sport,event_id=e['id'],start_utc=start,fetched_at=rec['fetched_at'],fetched_at_pt=rec['fetched_at_pt'],pregame=True,receipt_sha256=rec['sha256'],slate_date_pt=instant(start).astimezone(PT).date().isoformat())
                    teams={t['homeAway']:t['team'] for t in comp['competitors']}
                    event=dict(event_id=e['id'],league=sport,start_utc=start,home=teams['home']['displayName'],away=teams['away']['displayName'],home_abbr=teams['home'].get('abbreviation'),away_abbr=teams['away'].get('abbreviation'),home_id=teams['home']['id'],away_id=teams['away']['id'])
                    self.football_events=[x for x in self.football_events if not (x['event_id']==event['event_id'] and x['league']==sport)]+[event]
                    self.state['football_events']=self.football_events
                    for q in parse_odds(comp.get('odds',[])):
                        if q['phase']=='close': rows.append(dict(common,player=None,**q))
                    # Missing official inactives remain unknown; raw summaries preserve exact fields.
                    summary,sr=self.get(base+'/summary?event='+e['id'],'football_summary')
                    fresh=dict(common,fetched_at=sr['fetched_at'],fetched_at_pt=sr['fetched_at_pt'],receipt_sha256=sr['sha256'])
                    header=summary.get('header',{}).get('competitions',[{}])[0]
                    if instant(sr['fetched_at'])>=instant(start) or header.get('status',{}).get('type',{}).get('state') not in (None,'pre'):continue
                    for q in parse_odds(summary.get('pickcenter',[])):
                        if q['phase']=='close':rows.append(dict(fresh,player=None,**q))
                    rows.append(dict(fresh,market='pregame_summary',player=None,inactives=summary.get('injuries'),news=summary.get('news'),rosters=summary.get('rosters'),confirmed_inactives=False,raw_summary_available=True))
                    totals[sport]=totals.get(sport,0)+1
                    captured+=self.emit('ESPN football',rows);rows=[]
        return dict(rows=captured,games=totals)

    def dabble(self):
        data,_=self.get(API+'/competitions/active','Dabble catalog')
        rows=[]; counts={}
        for c in data.get('data',{}).get('activeCompetitions',[]):
            code=str(c.get('code','')).upper(); name=str(c.get('name','')).upper()
            lg=code.lower() if code in ('NBA','NHL','NFL') else 'cfb' if code in ('CFB','NCAAF','NCAA FOOTBALL') or name in ('COLLEGE FOOTBALL','NCAA FOOTBALL','NCAAF') else None
            if not lg:continue
            # Reuse full raw fixtures captured by recorder when fresh (<5m).
            obj=rec=None
            url=API+f'/frontend-api/competitions/{c["id"]}/sport-fixtures'
            with ro(ROOT/'data/snapshots.db') as conn:
                old=conn.execute('SELECT * FROM raw_blob WHERE url=? ORDER BY id DESC LIMIT 1',(url,)).fetchone()
                if old and (now()-instant(old['fetched_at'])).total_seconds()<300:
                    obj=json.loads(zlib.decompress(old['body']));rec=dict(fetched_at=old['fetched_at'],sha256=old['sha256'])
            if obj is None:obj,rec=self.get(url,'Dabble '+lg)
            # Reuse tested base parser; preserve every original market/selection/price for variants.
            for e in obj.get('data',[]):
                start=e.get('advertisedStart')
                if not start or instant(start)<=instant(rec['fetched_at']) or e.get('actualStart') or str(e.get('status','open')).lower() not in ('open','scheduled','not_started','prematch'):continue
                prices={p['selectionId']:p for p in e.get('prices',[])}
                markets={m['id']:m for m in e.get('markets',[])}
                for s in e.get('selections',[]):
                    p=prices.get(s.get('id'),{});m=markets.get(p.get('marketId'),{})
                    raw=m.get('resultingType','')
                    if 'first-quarter-' in raw:continue # owned by existing 1Q poller
                    if not m or str(m.get('status','open')).lower()!='open' or not m.get('isDisplayed',True) or m.get('isDfsAllowed') is False or s.get('isScratched') or not s.get('isDisplayed',True):continue
                    match=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$',s.get('name',''),re.I)
                    if not match:continue
                    rows.append(dict(sport=lg,event_id=str(e['id']),start_utc=start,fetched_at=rec['fetched_at'],fetched_at_pt=instant(rec['fetched_at']).astimezone(PT).isoformat(),pregame=True,player=re.sub(r'\s+'+r'\s*\+\s*'.join(re.escape(x) for x in raw.split('_'))+r'$','',match[1],flags=re.I).strip(),market=raw,line=float(match[2]),side=match[3].lower(),variant=m.get('variant') or s.get('variant') or 'unclassified',multiplier=p.get('multiplier',s.get('multiplier',m.get('multiplier'))),price=p.get('price'),raw_market=m,raw_selection=s,raw_price=p,receipt_sha256=rec['sha256']))
                    counts[lg]=counts.get(lg,0)+1
        return dict(rows=self.emit('Dabble full game',rows),sports=counts,missing_sports=sorted(set(SPORTS)-set(counts)))

    def prizepicks(self):
        rows=[]; counts={}
        for lg,lid in [('nba',7),('nhl',8),('nfl',9),('cfb',15)]:
            obj,rec=self.get(f'https://api.prizepicks.com/projections?league_id={lid}&per_page=250&single_stat=true','PrizePicks '+lg)
            included={(r['type'],r['id']):r for r in obj.get('included',[])}
            for r in obj.get('data',[]):
                a=r.get('attributes',{});start=a.get('start_time')
                if not start or instant(start)<=instant(rec['fetched_at']) or a.get('status') not in ('pre_game','open',None):continue
                rel=r.get('relationships',{}).get('new_player',{}).get('data',{})
                player=included.get((rel.get('type'),rel.get('id')),{}).get('attributes',{})
                rows.append(dict(sport=lg,event_id=a.get('game_id'),start_utc=start,fetched_at=rec['fetched_at'],fetched_at_pt=rec['fetched_at_pt'],pregame=True,player=player.get('name') or a.get('description'),market=a.get('stat_type'),line=a.get('line_score'),variant=a.get('odds_type'),multiplier=a.get('payout_multiplier'),side=None,price=None,raw_projection=r,receipt_sha256=rec['sha256']))
                counts[lg]=counts.get(lg,0)+1
            if obj.get('links',{}).get('next'):raise RuntimeError('PrizePicks pagination required; raw saved, incomplete')
        return dict(rows=self.emit('PrizePicks',rows),sports=counts)

    def kalshi_football(self):
        from feeds.football_boards import kalshi
        owner=self
        class Adapter:
            def get(self,url):
                data,rec=owner.get(url,'Kalshi football')
                return dict(data=data,fetched_at=rec['fetched_at'])
        rows=kalshi(Adapter())
        # Raw markets are retained; close_time is NOT a scheduled event start.
        # Unmatched CFB contracts stay ineligible for as-of grading.
        from scripts.capture_gap_load import join_kalshi_events
        normalized=join_kalshi_events([dict(r,sport='nfl' if r['series'].startswith('KXNFL') else 'cfb',market=r.get('ticker'),event_id=r.get('event_ticker'),start_utc=None,pregame=None) for r in rows],self.football_events)
        return dict(rows=self.emit('Kalshi football raw',normalized),unmatched_start=sum(not r.get('start_utc') for r in normalized))

    def nhl_roles(self):
        # Reuse current recorder page; fetch only if it has not refreshed for 5m.
        url='https://www.rotowire.com/hockey/nhl-lineups.php'
        body=rec=None
        with ro(ROOT/'data/snapshots.db') as c:
            old=c.execute('SELECT * FROM raw_blob WHERE url=? ORDER BY id DESC LIMIT 1',(url,)).fetchone()
            if old and (now()-instant(old['fetched_at'])).total_seconds()<300:
                body=zlib.decompress(old['body']).decode('utf-8','replace')
                rec=dict(fetched_at=old['fetched_at'],sha256=old['sha256'])
        if body is None:body,rec=self.get(url,'NHL role page',text=True)
        # Use existing date/team/start matching parser as authority for identity.
        from recorder.nhl_lines import published_lines, team_abbr
        at=instant(rec['fetched_at']); players=published_lines(body,self.events,at,rec['fetched_at'])
        if not players:
            body,rec=self.get(url+'?date=tomorrow','NHL tomorrow role page',text=True)
            at=instant(rec['fetched_at'])
            parser_body=body
            if not re.search(r'data-gamedate=',body) and re.search(r'<a[^>]*is-selected[^>]*href="/hockey/nhl-lineups\.php\?date=tomorrow"[^>]*data-val="Tomorrow"',body):
                day=at.astimezone(ZoneInfo('America/New_York')).date()+timedelta(days=1)
                # Parsing context only; raw bytes remain immutable and unmodified.
                parser_body=f'<div data-gamedate="{day}"></div>'+body
            players=published_lines(parser_body,self.events,at,rec['fetched_at'])
        rows=[]
        for game in re.split(r'<div class="lineup is-nhl"[^>]*>',body)[1:]:
            abbr=re.findall(r'class="lineup__abbr">([^<]+)<',game)
            if len(abbr)!=2:continue
            for side,listing in re.findall(r'<ul class="lineup__list is-(visit|home)">(.*?)</ul>',game,re.S):
                team=abbr[1 if side=='home' else 0]; section=None; ordinal=0
                candidates=[r for r in players if any(e['event_id']==r['event_id'] and team_abbr(e.get('home_abbr' if side=='home' else 'away_abbr'))==team_abbr(team) for e in self.events)]
                ids={r['event_id'] for r in candidates}
                if len(ids)==1:
                    event=next(e for e in self.events if e['event_id']==next(iter(ids)) and e['league']=='nhl')
                    high=re.search(r'<li class="lineup__player-highlight">(.*?)</li>',listing,re.S)
                    if high:
                        goalie=re.search(r'<a[^>]*href="/hockey/player/[^>]+>([^<]+)</a>',high[1])
                        if goalie:
                            rows.append(dict(sport='nhl',event_id=event['event_id'],team=team,player=unescape(goalie[1]),market='starting_goalie',status='confirmed' if 'is-confirmed' in high[1] else 'projected',variant=None,side=None,start_utc=event['start_utc'],fetched_at=rec['fetched_at'],fetched_at_pt=at.astimezone(PT).isoformat(),pregame=True,receipt_sha256=rec['sha256']))
                for attrs,item in re.findall(r'<li\b([^>]*)>(.*?)</li>',listing,re.S):
                    if 'lineup__title' in attrs:
                        heading=unescape(re.sub('<[^>]+>','',item)).strip().upper()
                        section=heading if re.fullmatch(r'POWER PLAY #\d+|FORWARDS|FORWARD LINES|DEFENSE|DEFENCE|DEFENSIVE PAIRINGS|DEFENSE PAIRINGS|DEFENCE PAIRINGS',heading) else None
                        ordinal=0;continue
                    if not section:continue
                    names=re.findall(r'<a\b[^>]*title="([^"]+)"[^>]*href="/hockey/player/[^>]+>',item)
                    if len(names)!=1:continue
                    name=unescape(names[0]).strip()
                    matching=[r for r in players if r['player']==name and any(e['event_id']==r['event_id'] and team_abbr(e.get('home_abbr' if side=='home' else 'away_abbr'))==team_abbr(team) for e in self.events)]
                    if len(matching)!=1:continue
                    r=matching[0];event=next(e for e in self.events if e['event_id']==r['event_id'] and e['league']=='nhl')
                    ordinal+=1
                    rows.append(dict(r,sport='nhl',start_utc=event['start_utc'],fetched_at=rec['fetched_at'],fetched_at_pt=at.astimezone(PT).isoformat(),market='published_role',side=None,variant=section,role_section=section,display_order=ordinal,unit=int(section.split('#')[1]) if section.startswith('POWER PLAY #') else None,line_number=None,confirmation_scope='skater participation only; unit projected',receipt_sha256=rec['sha256'],pregame=True))
        if not rows:raise RuntimeError('No matched pregame NHL role rows; raw retained')
        return dict(rows=self.emit('RotoWire NHL roles',rows),pp_rows=sum(r.get('unit') is not None for r in rows),games=len({r['event_id'] for r in rows}))

    def nfl_status(self):
        from recorder.sources import Sources
        from recorder.storage import connect
        # Adapter writes exclusively this wave's NEW DB, never data/*.db.
        c=connect(OUT/'supplemental.sqlite3')
        class Adapter:
            def get(adapter,url):
                body,rec=self.get(url,'NFL status raw',text=True)
                adapter.fetched_at[url]=rec['fetched_at']
                return body.encode()
            fetched_at={}
        src=Sources(c,Adapter(),now(),'gap:'+now().isoformat())
        try:
            count=src.nfl_official()
            # Official injury status is not equivalent to an official inactive list.
            rows=[dict(r,sport='nfl',market='injury_status',start_utc=None,confirmed_inactive=False) for r in c.execute('SELECT * FROM injury_snapshot WHERE slot=?',(src.slot,))]
            return dict(rows=self.emit('NFL official injuries',rows),official_inactive_feed='unavailable; no assertion from injury report',n=count)
        finally:c.close()

    def nfl_qbs(self):
        rows=[];polled=0
        polling=self.state.setdefault('qb_poll_epoch',{})
        for e in self.football_events:
            if e['league']!='nfl' or instant(e['start_utc'])<=now():continue
            for side in ('home','away'):
                tid=e[side+'_id']
                if time.time()-polling.get(tid,0)<1800 or polled>=4:continue
                polled+=1
                obj,rec=self.get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/'+tid+'/depthcharts','NFL QB depthchart')
                polling[tid]=time.time()
                for chart in obj.get('depthchart',[]):
                    for key,slot in chart.get('positions',{}).items():
                        position=slot.get('position',{})
                        if key.lower()!='qb' and position.get('abbreviation')!='QB':continue
                        athletes=slot.get('athletes',[])
                        for index,a in enumerate(athletes):
                            rows.append(dict(sport='nfl',event_id=e['event_id'],start_utc=e['start_utc'],team=e[side],player=a.get('displayName'),player_id=a.get('id'),market='starting_qb',depth_rank=index+1,status='projected' if index==0 else 'backup',variant=chart.get('name'),fetched_at=rec['fetched_at'],fetched_at_pt=rec['fetched_at_pt'],pregame=instant(rec['fetched_at'])<instant(e['start_utc']),receipt_sha256=rec['sha256'],confirmed=False,injuries=a.get('injuries')))
        if not rows and not polling:raise RuntimeError('No future NFL QB depthchart rows available')
        return dict(rows=self.emit('ESPN NFL QB depthcharts',rows),games=len({r['event_id'] for r in rows}),teams_polled=polled,teams_cached=len(polling),note='At most four team requests per pass; each team refreshes after 30m')

    def game_lines_health(self):
        for p in (OUT/'game_lines_raw').glob('*.receipt.json'):
            dest=OUT/'receipts'/('game_lines_'+p.name)
            if dest.exists():continue
            rec=json.loads(p.read_text())
            rec.update(source='ESPN game lines',fetched_at_pt=instant(rec['fetched_at']).astimezone(PT).isoformat(),original_receipt=str(p.relative_to(ROOT)))
            dest.write_text(json.dumps(rec)+'\n')
        with ro(OUT/'game_lines.sqlite3') as c:
            row=c.execute('SELECT count(*),max(fetched_at),count(DISTINCT event_key) FROM game_lines').fetchone()
            by_sport=[dict(r) for r in c.execute("SELECT sport,count(*) n,count(DISTINCT event_key) games,max(fetched_at) last_success FROM game_lines WHERE closing_status='observed_pregame' GROUP BY sport")]
        pid=int((OUT/'K_game_lines.pid').read_text())
        proc=Path(f'/proc/{pid}/cmdline')
        running=proc.exists() and b'scripts/capture_game_lines.py' in proc.read_bytes()
        if not running:raise RuntimeError('isolated game-line process stopped; last receipt '+str(row[1]))
        if row[1] and (now()-instant(row[1])).total_seconds()>1800:raise RuntimeError('isolated game-line receipts stale >30m')
        return dict(pid=pid,rows=row[0],games=row[2],last_receipt=row[1],sports=by_sport)

    def depthchart_block(self):
        # Single free public check; stop at the visible subscription wall.
        url='https://www.rotowire.com/hockey/nhl-depth-charts/devils-depth-chart-njd'
        # Reuse the already retained probe; no repeated blocked source request.
        for p in (OUT/'receipts').glob('*.json'):
            rec=json.loads(p.read_text())
            if rec.get('url')==url:
                body=(ROOT/rec['raw_path']).read_text()
                if 'depth-charts__paywall-text' in body:
                    raise PermissionError('paywall: NHL forward lines/D pairs reserved for subscribers; raw public receipt retained; no bypass')
        raise RuntimeError('NHL depth chart probe receipt not available')

    def cycle(self):
        self.client.cache={};self.client.requests=0
        for origin in list(self.client.errors):
            blocked=self.client.backoff.execute('SELECT blocked_until FROM http_backoff WHERE origin=?',(origin,)).fetchone()
            if blocked is None or blocked[0]<=time.time():self.client.errors.pop(origin,None)
        self.run('recorder_mirror',self.recorder,60)
        self.run('game_lines_process',self.game_lines_health,60)
        self.run('NHL forward lines and D pairs',self.depthchart_block,21600)
        self.run('Dabble full game',self.dabble,300)
        self.run('ESPN football',self.football,300)
        self.run('NFL QBs',self.nfl_qbs,60)
        self.run('NHL roles',self.nhl_roles,300)
        self.run('NFL status',self.nfl_status,900)
        self.run('PrizePicks',self.prizepicks,600)
        self.run('Kalshi football',self.kalshi_football,600)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--loop',action='store_true');p.add_argument('--once',action='store_true');p.add_argument('--status',action='store_true')
    a=p.parse_args()
    if a.status:
        print((OUT/'HEALTH.json').read_text() if (OUT/'HEALTH.json').exists() else '{}');return
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'supervisor.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('gap supervisor already running')
        (OUT/'supervisor.pid').write_text(str(os.getpid()))
        capture=Capture()
        while True:
            capture.cycle()
            if not a.loop:return
            time.sleep(15)
if __name__=='__main__':main()
