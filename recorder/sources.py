"""Independent public-source adapters, with immutable raw receipts."""
import json
import hashlib
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import feeds
from feeds.parsers import parse, walk
from .storage import insert, raw
from .direct_lines import parse_games
SPORTS={'nba':'basketball/nba','nfl':'football/nfl','nhl':'hockey/nhl'}
class Sources:
    def __init__(self,c,client,now,slot):
        self.c=c;self.client=client;self.now=now;self.stamp=now.isoformat();self.slot=slot
    def get(self,source,lg,url,json_data=True):
        body=self.client.get(url);self.stamp=getattr(self.client,'fetched_at',{}).get(url,self.now.isoformat());raw(self.c,source,lg,feeds.public_url(url),body,self.stamp,self.slot)
        # Exact public receipt, available before any adapter parses or filters rows.
        self.last_receipt=dict(source=source,league=lg,url=feeds.public_url(url),sha256=hashlib.sha256(body).hexdigest(),fetched_at=self.stamp,slot=self.slot)
        return json.loads(body) if json_data else body
    def add(self,table,source,lg,**kw):
        return insert(self.c,table,source=source,league=lg,fetched_at=self.stamp,slot=self.slot,**kw)
    def scoreboard(self,lg,day):
        data=self.get('ESPN scoreboard',lg,f'https://site.api.espn.com/apis/site/v2/sports/{SPORTS[lg]}/scoreboard?dates={day:%Y%m%d}')
        events=[]
        for e in data.get('events',[]):
            comp=e['competitions'][0];teams={t['homeAway']:t['team'] for t in comp['competitors']}
            event=dict(event_id=str(e['id']),league=lg,start_utc=e['date'],home=teams['home']['displayName'],away=teams['away']['displayName'],home_abbr=teams['home'].get('abbreviation',''),away_abbr=teams['away'].get('abbreviation',''))
            self.add('event_snapshot','ESPN scoreboard',lg,**{k:v for k,v in event.items() if k!='league'})
            events.append(event)
            for o in comp.get('odds',[]) or []:self.espn_odds(lg,event['event_id'],o)
        return events
    def espn_odds(self,lg,eid,o):
        for market,sides,key in [('ML',('home','away'),'moneyline'),('SPREAD',('home','away'),'pointSpread'),('TOTAL',('over','under'),'total')]:
            for side in sides:
                node=(o.get(key) or {}).get(side) or {};q=node.get('current') or node.get('close') or {}
                line=q.get('line');price=q.get('odds')
                legacy=o.get(side+'TeamOdds') or {}
                if price is None and market=='ML':price=legacy.get('moneyLine')
                if price is None and market=='SPREAD':price=legacy.get('spreadOdds')
                if price is None and market=='TOTAL':price=o.get(side+'Odds')
                if market=='TOTAL' and line is None:line=o.get('overUnder')
                if market=='SPREAD' and line is None and o.get('spread') is not None:
                    favorite=o.get(side+'TeamOdds',{}).get('favorite')
                    if favorite is not None:line=(-1 if favorite else 1)*abs(float(o['spread']))
                if line is None and price is None:continue
                try:line=float(line) if line is not None else None;price=float(price) if price is not None else None
                except (ValueError,TypeError):continue
                self.add('line_snapshot','ESPN odds',lg,event_id=eid,market=market,player='',selection=side,line=line,price=price,source_updated_at=o.get('lastUpdated'))
    def injuries(self,lg):
        data=self.get('ESPN injuries',lg,f'https://site.api.espn.com/apis/site/v2/sports/{SPORTS[lg]}/injuries')
        for group in data.get('injuries',[]):
            team=group.get('displayName') or group.get('team',{}).get('displayName','')
            for i in group.get('injuries',[]):
                self.add('injury_snapshot','ESPN injuries',lg,team=team,player=i.get('athlete',{}).get('displayName',''),status=i.get('status','unknown'),detail=i.get('longComment') or i.get('shortComment',''),report_time=i.get('date'))
    def ncaab_injuries(self):
        url='https://www.actionnetwork.com/ncaab/injury-report'
        body=self.get('Action Network injuries','ncaab',url,False).decode('utf-8','replace')
        m=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)<\/script>',body,re.S)
        if not m:raise RuntimeError('Action Network __NEXT_DATA__ not found; raw saved')
        items=json.loads(m.group(1)).get('props',{}).get('pageProps',{}).get('injuries') or []
        smap={'out':'Out','out_for_season':'Out','out_indefinitely':'Out','doubtful':'Doubtful','questionable':'Questionable','probable':'Probable','day_to_day':'Day-To-Day','day-to-day':'Day-To-Day','suspended':'Suspended','active':'Active','available':'Available'}
        count=0
        for item in items:
            team=(item.get('team',{}).get('full_name') or item.get('team',{}).get('display_name') or '').strip()
            player=(item.get('player',{}).get('full_name') or '').strip()
            if not team or not player:continue
            raw_st=(item.get('status') or '').strip().lower().replace(' ','_')
            status=smap.get(raw_st,(item.get('status') or 'unknown').strip() or 'unknown')
            parts=[]
            if raw_st=='out_for_season':parts.append('Out for season')
            elif raw_st=='out_indefinitely':parts.append('Out indefinitely')
            comment=(item.get('comment') or '').strip();desc=(item.get('description') or '').strip()
            if comment:parts.append(comment)
            if desc and desc.lower() not in comment.lower():parts.append(desc)
            count+=self.add('injury_snapshot','Action Network injuries','ncaab',team=team,player=player,status=status,detail=' | '.join(parts),report_time=item.get('updated_at') or item.get('started_at') or '')
        if not count:raise RuntimeError('raw page saved; no NCAAB injury rows parsed')
        return count
    def mlb_injuries(self,lookback_days=7):
        day=self.now.astimezone(ZoneInfo('America/Los_Angeles')).date()
        start=(day-timedelta(days=lookback_days)).isoformat();end=day.isoformat()
        url=f'https://statsapi.mlb.com/api/v1/transactions?startDate={start}&endDate={end}&sportId=1'
        data=self.get('MLB StatsAPI transactions','mlb',url)
        il_re=re.compile(r'(injured list|paternity list|bereavement list|restricted list|concussion|suspended|reinstated from the)',re.I)
        placed_re=re.compile(r'\b(placed|transferred)\b.*\b(injured list|paternity list|bereavement list|restricted list)\b',re.I)
        act_re=re.compile(r'\b(activated|reinstated)\b.*\b(injured list|paternity list|bereavement list|restricted list)\b',re.I)
        count=0
        for t in data.get('transactions') or []:
            desc=(t.get('description') or '').strip()
            if not desc or not il_re.search(desc):continue
            if act_re.search(desc):status='Active'
            elif placed_re.search(desc):status='Injured Reserve' if re.search(r'injured list',desc,re.I) else 'Out'
            elif re.search(r'\bsuspended\b',desc,re.I):status='Suspended'
            else:continue
            player=(t.get('person',{}).get('fullName') or '').strip()
            team=((t.get('toTeam') or t.get('fromTeam') or {}).get('name') or '').strip()
            tx_date=(t.get('date') or '').strip()[:10]
            eff_date=(t.get('effectiveDate') or tx_date).strip()[:10]
            if not player or not team or not tx_date:continue
            # Strictly as-of: never apply a retroactive effectiveDate before announcement date.
            as_of=max(tx_date,eff_date) if eff_date else tx_date
            detail=f'{desc} [tx_date={tx_date}, effective_date={eff_date}]' if eff_date and eff_date!=tx_date else desc
            count+=self.add('injury_snapshot','MLB StatsAPI transactions','mlb',team=team,player=player,status=status,detail=detail,report_time=f'{as_of}T00:00:00+00:00')
        return count
    def nba_pdf(self):
        # Reports use Eastern timestamps and underscore-separated hour/minute filenames.
        et=self.now.astimezone(ZoneInfo('America/New_York'));errors=[]
        rounded=et.replace(minute=(et.minute//15)*15,second=0,microsecond=0)
        for t in (rounded,rounded-timedelta(minutes=15)):
            url='https://ak-static.cms.nba.com/referee/injury/Injury-Report_'+t.strftime('%Y-%m-%d_%I_%M%p')+'.pdf'
            try:body=self.get('NBA official injury PDF','nba',url,False);break
            except Exception as e:errors.append(str(e))
        else:raise RuntimeError('; '.join(errors))
        if not shutil.which('pdftotext'):raise RuntimeError('raw PDF saved; pdftotext unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            from pathlib import Path
            p=Path(tmp)/'report.pdf';p.write_bytes(body)
            text=subprocess.run(['pdftotext','-layout',str(p),'-'],capture_output=True,text=True,check=True,timeout=20).stdout
        raw(self.c,'NBA injury PDF text','nba',url,text.encode(),self.stamp,self.slot)
        team='';count=0
        for line in text.splitlines():
            fields=re.split(r'\s{2,}',line.strip())
            idx=next((i for i,f in enumerate(fields) if f in ('Out','Doubtful','Questionable','Probable','Available')),None)
            if idx is None or idx<1:continue
            player=fields[idx-1]
            if idx>=2:team=fields[idx-2]
            if ',' not in player:continue
            last,first=player.split(',',1);player=(first.strip()+' '+last.strip())
            count+=self.add('injury_snapshot','NBA official injury PDF','nba',team=team,player=player,status=fields[idx],detail=' '.join(fields[idx+1:]),report_time=t.isoformat())
        if not count:raise RuntimeError('raw PDF saved; no player rows parsed')
    def summary(self,e):
        lg=e['league'];data=self.get('ESPN pregame',lg,f'https://site.api.espn.com/apis/site/v2/sports/{SPORTS[lg]}/summary?event={e["event_id"]}')
        for o in data.get('pickcenter',[]) or []:self.espn_odds(lg,e['event_id'],o)
        if lg in ('nba','nfl','nhl'):
            from .schedule import utc
            # A roster or truthy string is not a confirmed starting five. Preserve
            # explicit flags, but confirm NBA only with five unique named starters
            # for a matched team, captured before tip (never a postgame backfill).
            pregame = (utc(self.stamp) < utc(e['start_utc']) and
                       self.now < utc(e['start_utc']))
            state = data.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('state')
            pregame = pregame and state in (None, 'pre')
            for team in data.get('boxscore',{}).get('players',[]):
                name = team.get('team',{}).get('displayName','')
                players = {}
                conflict = False
                for group in team.get('statistics',[]):
                    for athlete in group.get('athletes',[]):
                        player = athlete.get('athlete',{}).get('displayName','').strip()
                        flag = athlete.get('starter')
                        if not player or type(flag) is not bool:
                            conflict = True
                            continue
                        if player in players and players[player] != flag:conflict = True
                        players[player] = flag
                confirmed = (lg == 'nba' and pregame and not conflict and
                             name in (e.get('home'), e.get('away')) and
                             sum(players.values()) == 5)
                for player, starter in players.items():
                    self.add('lineup_snapshot','ESPN pregame',lg,
                             event_id=e['event_id'],team=name,player=player,
                             starter=int(starter),status='confirmed' if confirmed else 'unknown')
    def nhl(self,day,events):
        schedule=self.get('NHL schedule','nhl',f'https://api-web.nhle.com/v1/schedule/{day}')
        for date in schedule.get('gameWeek',[]):
            if date.get('date')!=str(day):continue
            for game in date.get('games',[]):
                # Match both team abbreviations; never join NHL ids directly to ESPN ids.
                match=next((e for e in events if e['home_abbr']==game.get('homeTeam',{}).get('abbrev') and e['away_abbr']==game.get('awayTeam',{}).get('abbrev')),None)
                if not match:continue
                data=self.get('NHL gamecenter','nhl',f'https://api-web.nhle.com/v1/gamecenter/{game["id"]}/boxscore')
                for side in ('homeTeam','awayTeam'):
                    team=data.get(side,{})
                    starters=team.get('probableStartingGoalie') or game.get(side,{}).get('probableStartingGoalie') or {}
                    # Pregame roster presence is not confirmation.
                    name=starters.get('name',{});name=name.get('default','') if isinstance(name,dict) else name
                    self.add('goalie_snapshot','NHL gamecenter','nhl',event_id=match['event_id'],team=team.get('abbrev',game.get(side,{}).get('abbrev','')),goalie=name or '',status='confirmed' if starters.get('confirmed') is True else 'probable' if name else 'unknown',backup=None)
    def nhl_lines(self,events):
        """Published skater lines; unknown NHL rosters are a separate receipt.

        NHL rosterSpots carries no confirmation signal. Do not promote it based
        on roster size, game state, or a player's presence in a roster.
        """
        from .schedule import utc
        count=0
        days=sorted({utc(e['start_utc']).astimezone(ZoneInfo('America/New_York')).date()
                     for e in events if e.get('league')=='nhl' and utc(e['start_utc'])>self.now})
        for day in days:
            schedule=self.get('NHL skater roster','nhl',f'https://api-web.nhle.com/v1/schedule/{day}')
            for date in schedule.get('gameWeek',[]):
                if date.get('date')!=str(day):continue
                for game in date.get('games',[]):
                    if not game.get('startTimeUTC'):continue
                    matches=[e for e in events if e.get('league')=='nhl'
                             and e.get('home_abbr')==game.get('homeTeam',{}).get('abbrev')
                             and e.get('away_abbr')==game.get('awayTeam',{}).get('abbrev')
                             and abs((utc(e['start_utc'])-utc(game['startTimeUTC'])).total_seconds())<1800
                             and utc(e['start_utc'])>self.now]
                    if len(matches)!=1:continue
                    event=matches[0]
                    data=self.get('NHL skater roster','nhl',f'https://api-web.nhle.com/v1/gamecenter/{game["id"]}/play-by-play')
                    if utc(self.stamp)>=utc(event['start_utc']):continue
                    for player in data.get('rosterSpots',[]):
                        if player.get('positionCode') not in ('C','L','R','LW','RW','D','F'):continue
                        sides=[side for side in ('home','away') if player.get('teamId') is not None
                               and player['teamId']==game.get(side+'Team',{}).get('id')]
                        if len(sides)!=1:continue
                        first=player.get('firstName',{}).get('default','')
                        last=player.get('lastName',{}).get('default','')
                        if not first or not last:continue
                        count+=self.add('lineup_snapshot','NHL skater roster','nhl',event_id=event['event_id'],
                                        team=event[sides[0]],player=first+' '+last,starter=1,status='unknown')
        return count

    def nhl_official_scratches(self,events):
        """Optional explicit OUT evidence; missing scratches never imply IN."""
        from .nhl_scratches import matched_event, explicit_scratches
        from .schedule import utc
        count=0
        days=sorted({utc(e['start_utc']).astimezone(ZoneInfo('America/New_York')).date()
                     for e in events if e.get('league')=='nhl' and utc(e['start_utc'])>self.now})
        for day in days:
            schedule=self.get('NHL official scratches','nhl',f'https://api-web.nhle.com/v1/schedule/{day}')
            for date in schedule.get('gameWeek',[]):
                if date.get('date')!=str(day):continue
                for game in date.get('games',[]):
                    event=matched_event(game,events,self.now)
                    if event is None:continue
                    base=f'https://api-web.nhle.com/v1/gamecenter/{game["id"]}'
                    landing=self.get('NHL official scratches','nhl',base+'/landing')
                    landing_stamp=self.stamp
                    roster=self.get('NHL official scratches','nhl',base+'/play-by-play')
                    roster_stamp=self.stamp
                    # Both receipt times must be pregame; retain the latest for storage.
                    self.stamp=max((landing_stamp,roster_stamp),key=utc)
                    rows=explicit_scratches(landing,roster,game,event,self.now,self.stamp)
                    count+=sum(self.add('lineup_snapshot','NHL official scratches','nhl',**row) for row in rows)
        return count

    def nhl_published_lines(self,events):
        from .nhl_lines import published_lines
        count=0
        errors=[]
        # Independent sources: failure of either must not suppress the other.
        try:count+=self.nhl_official_scratches(events)
        except Exception as exc:errors.append(f'NHL official scratches: {exc}')
        try:
            body=self.get('RotoWire NHL lines','nhl','https://www.rotowire.com/hockey/nhl-lineups.php',False).decode('utf-8','replace')
            rows=published_lines(body,events,self.now,self.stamp)
            if not rows:raise RuntimeError('no matched published pregame skaters; raw page saved')
            count+=sum(self.add('lineup_snapshot','RotoWire NHL lines','nhl',**row) for row in rows)
        except Exception as exc:
            errors.append(f'RotoWire NHL lines: {exc}')
            if not count:raise RuntimeError('; '.join(errors)) from exc
        return count

    def dailyfaceoff(self,events):
        from .schedule import utc
        count=0
        for day in sorted({utc(e['start_utc']).astimezone(ZoneInfo('America/New_York')).date() for e in events} or {self.now.astimezone(ZoneInfo('America/New_York')).date()}):
            body=self.get('DailyFaceoff','nhl','https://www.dailyfaceoff.com/starting-goalies/'+str(day),False).decode('utf-8','replace')
            match=re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>',body,re.S)
            if not match:raise RuntimeError('raw page saved; structured goalie data unavailable')
            data=json.loads(match[1])['props']['pageProps'].get('data',[])
            for game in data:
                if not game.get('dateGmt') or utc(game['dateGmt'])<=self.now:continue
                matches=[e for e in events if e['home_abbr']==game.get('homeTeamAbbreviation') and e['away_abbr']==game.get('awayTeamAbbreviation') and abs((utc(e['start_utc'])-utc(game['dateGmt'])).total_seconds())<1800]
                eid=matches[0]['event_id'] if len(matches)==1 else 'dfo:'+game['dateGmt']+':'+game['homeTeamAbbreviation']
                for side in ('home','away'):
                    name=game.get(side+'GoalieName') or ''
                    strength=(game.get(side+'NewsStrengthName') or '').lower()
                    status='confirmed' if strength=='confirmed' else 'probable' if strength in ('likely','probable','expected') else 'unknown'
                    team=game[side+'TeamAbbreviation']
                    history=self.c.execute("SELECT goalie,count(DISTINCT event_id) n FROM goalie_snapshot WHERE team=? AND status='confirmed' AND fetched_at<? GROUP BY goalie",(team,(self.now-timedelta(hours=12)).isoformat())).fetchall()
                    backup=None
                    if history and max(h['n'] for h in history)>=5 and name:backup=int(name!=max(history,key=lambda h:h['n'])['goalie'])
                    count+=self.add('goalie_snapshot','DailyFaceoff','nhl',event_id=eid,team=team,goalie=name,status=status,backup=backup)
        if not count:raise RuntimeError('no pregame goalie rows available')
    def nba_lineups(self,events):
        """Public RotoWire page; only five explicitly listed starters per team."""
        from html import unescape
        from .schedule import utc
        day=self.now.astimezone(ZoneInfo('America/New_York')).date()
        body=self.get('RotoWire lineups','nba','https://www.rotowire.com/basketball/nba-lineups.php',False).decode('utf-8','replace')
        page_day=re.search(r'data-gamedate="(\d{4}-\d{2}-\d{2})"',body)
        if not page_day or page_day[1]!=str(day):raise RuntimeError('lineup page date mismatch; raw page saved')
        count=0
        for game in re.split(r'<div class="lineup is-nba"[^>]*>',body)[1:]:
            abbr=re.findall(r'class="lineup__abbr">([^<]+)<',game)
            time_match=re.search(r'class="lineup__time">(\d+:\d+ [AP]M) ET<',game)
            if len(abbr)!=2 or not time_match:continue
            tip=datetime.combine(day,datetime.strptime(time_match[1],'%I:%M %p').time(),ZoneInfo('America/New_York'))
            matches=[e for e in events if e.get('away_abbr')==abbr[0] and e.get('home_abbr')==abbr[1] and abs((utc(e['start_utc'])-tip).total_seconds())<1800 and utc(e['start_utc'])>self.now]
            if len(matches)!=1:continue
            e=matches[0]
            for side,listing in re.findall(r'<ul class="lineup__list is-(visit|home)">(.*?)</ul>',game,re.S):
                state=re.search(r'lineup__status is-(confirmed|expected)',listing)
                if not state:continue
                # The same list also contains injured bench players after this marker.
                starters=re.split(r'<li(?: class="lineup__title|><button)',listing)[0]
                names=re.findall(r'<a\b[^>]*title="([^"]+)"[^>]*href="/basketball/player/[^>]+>',starters)
                if len(names)!=5 or len(set(names))!=5:continue
                status='confirmed' if state[1]=='confirmed' else 'projected'
                for name in names:
                    count+=self.add('lineup_snapshot','RotoWire lineups','nba',event_id=e['event_id'],team=e['home' if side=='home' else 'away'],player=unescape(name),starter=1,status=status)
        if not count:raise RuntimeError('no matched published pregame starters; raw page saved')
        return count
    def nfl_official(self):
        from html import unescape
        body=self.get('NFL official injuries','nfl','https://www.nfl.com/injuries/',False).decode('utf-8','replace')
        clean=lambda value: ' '.join(unescape(re.sub('<[^>]+>',' ',value)).split())
        count=0
        for match in re.finditer(r'<table\b[^>]*>(.*?)</table>',body,re.S):
            table=match[1]
            if not all(label in table for label in ('Practice Status','Game Status')):continue
            prefix=body[:match.start()]
            teams=re.findall(r'd3-o-section-sub-title[^>]*>(.*?)</div>',prefix,re.S)
            team=clean(teams[-1]) if teams else ''
            for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',table,re.S):
                cells=[clean(x) for x in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)]
                if len(cells)!=5:continue
                player,position,injury,practice,status=cells
                count+=self.add('injury_snapshot','NFL official injuries','nfl',team=team,player=player,status=status or 'not designated',detail='; '.join([position,injury,practice]),report_time=None)
        if not count:raise RuntimeError('raw official page saved; no injury table rows found')
    def direct(self,book,lg,events):
        if book=='DraftKings':raise ValueError('blocked source')
        urls=feeds.urls(book,lg);data=self.get(book,lg,urls[0]);related=None
        if book=='Pinnacle':related=self.get(book,lg,urls[1])
        payloads=[(data,related)]
        if book=='Dabble':
            payloads=[]
            for comp in walk(data):
                if str(comp.get('code',comp.get('name',''))).upper() in (lg.upper(),'US '+lg.upper()) and comp.get('id'):
                    payloads.append((self.get(book,lg,'https://api.dabble.com/frontend-api/competitions/'+str(comp['id'])+'/sport-fixtures'),None))
        if book=='DraftKings':
            for sub in data.get('subcategories',[]):
                if feeds.stat(sub.get('name',''))[0] and sub.get('categoryId'):
                    payloads.append((self.get(book,lg,urls[0]+'/categories/'+str(sub['categoryId'])+'/subcategories/'+str(sub['id'])),None))
        n=0
        for payload,rel in payloads:
            for row in parse(book,payload,lg,rel)+parse_games(book,payload,lg,rel):
                e=feeds.match_event([row],events)
                if not e:continue
                n+=self.add('line_snapshot',book,lg,event_id=e['event_id'],market=row['market'],player=row['player'],selection=row['selection'],line=row['line'],price=row['price'],source_updated_at=None)
        if not n:raise RuntimeError('no matched supported prop contracts; raw saved')
    def kalshi(self,lg,events):
        from .kalshi_alt import capture
        capture(self,lg,events)
        # Reuse existing pure public-market identity/price helpers, never app refresh paths.
        from app import team_match, kd, p2am
        for kind in ('GAME','SPREAD','TOTAL'):
            cursor=''
            while True:
                data=self.get('Kalshi',lg,f'https://api.elections.kalshi.com/trade-api/v2/events?series_ticker=KX{lg.upper()}{kind}&status=open&with_nested_markets=true&limit=200'+('&cursor='+quote(cursor,safe='') if cursor else ''))
                for ke in data.get('events',[]):
                    title=ke.get('title','').split(':')[0];parts=re.split(r' vs | at ',title)
                    if len(parts)!=2:continue
                    token=ke.get('event_ticker','').split('-')
                    matched=[]
                    for e in events:
                        from .schedule import utc
                        if len(token)<2 or utc(e['start_utc']).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper()!=token[1][:7]:continue
                        if not (all(any(team_match(p,e[s]) for s in ('home','away')) for p in parts)):continue
                        matched.append(e)
                    if not getattr(self,'today_only',False) and not matched and len(token)>1 and token[1][:7] in {(self.now.astimezone(ZoneInfo('America/Los_Angeles')).date()+timedelta(days=d)).strftime('%y%b%d').upper() for d in (0,1)}:
                        matched=[dict(event_id='kalshi:'+ke['event_ticker'],home=parts[1],away=parts[0])]
                    for e in matched:
                        for m in ke.get('markets',[]):
                            if m.get('status') not in ('active','open'):continue
                            sub=m.get('yes_sub_title','');market={'GAME':'ML','TOTAL':'TOTAL','SPREAD':'SPREAD'}[kind]
                            line=None;side=None
                            if kind=='GAME':side=next((s for s in ('home','away') if team_match(sub,e[s])),None)
                            elif kind=='TOTAL':
                                mm=re.search(r'Over ([\d.]+)',sub)
                                if mm:line=float(mm[1]);side='over'
                            else:
                                mm=re.match(r'(.+?) wins by over ([\d.]+)',sub)
                                if mm:line=-float(mm[2]);side=next((s for s in ('home','away') if team_match(mm[1],e[s])),None)
                            if side:
                                for choice,prefix in ((side,'yes_ask'),({'home':'away','away':'home','over':'under'}[side],'no_ask')):
                                    price=p2am(kd(m,prefix))
                                    if price is not None:self.add('line_snapshot','Kalshi',lg,event_id=e['event_id'],market=market,player='',selection=choice,line=-line if kind=='SPREAD' and choice!=side else line,price=price,source_updated_at=m.get('updated_time'))
                self.c.commit()
                cursor=data.get('cursor')
                if not cursor:break
