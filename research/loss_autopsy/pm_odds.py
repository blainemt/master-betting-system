"""Closing sharp-book odds and Kalshi closing midpoints. Paid requests only with --fetch-odds."""
import os, glob, json, gzip, hashlib, collections, statistics, datetime as dt, urllib.request, urllib.parse, urllib.error
from pm_common import *

SHARP=['pinnacle','circasports','betonlineag','lowvig','betfair_ex_eu','matchbook']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','fanatics','betrivers','bovada']
SPORT_KEYS={'nba':'basketball_nba','nhl':'icehockey_nhl','nfl':'americanfootball_nfl',
            'ncaab':'basketball_ncaab','ncaaf':'americanfootball_ncaaf','mlb':'baseball_mlb'}
PROP={
 'PTS':'player_points','REB':'player_rebounds','AST':'player_assists','3PM':'player_threes',
 'PRA':'player_points_rebounds_assists','STL':'player_steals','BLK':'player_blocks',
 'STL+BLK':'player_blocks_steals','GOALS':'player_goals','SOG':'player_shots_on_goal','SAVES':'player_total_saves',
 'TD':'player_anytime_td','REC':'player_receptions','RECYDS':'player_reception_yds','RSHYDS':'player_rush_yds',
 'PASSYDS':'player_pass_yds','PASSTDS':'player_pass_tds','RRYDS':'player_rush_reception_yds',
 'DOUBLE_DOUBLE':'player_double_double','PASSCOMP':'player_pass_completions','PASSINT':'player_pass_interceptions'}
DPROP={'points_rebounds':'player_points_rebounds','points_assists':'player_points_assists',
       'rebounds_assists':'player_rebounds_assists'}
ARCHIVE=ROOT+'data/odds_api_historical/'
SHARPCACHE=LA+'cache/sharp_odds/'

def implied(price):
    p=num(price)
    if p is None or p==0:return None
    return 100/(p+100) if p>0 else -p/( -p+100)

def book_market(l):
    if l['platform']=='dabble':
        if l.get('period','full_game')!='full_game':return None
        if l['sport']=='nhl' and l.get('stat')=='points':return 'player_points'
        if l['sport']=='nhl' and l.get('stat')=='blocks':return 'player_blocked_shots'
        if l.get('stat')=='sacks':return 'player_sacks'
        if l.get('stat')=='triple_double':return 'player_triple_double'
        return DPROP.get(l.get('stat')) or PROP.get(l['market'])
    m=l['market']
    if l['sport']=='nhl' and m=='PTS':return 'player_points'
    if l['sport']=='nhl' and m=='BLK':return 'player_blocked_shots'
    return {'MONEYLINE':'h2h','SPREAD':'spreads','TOTAL':'totals','TEAMTOTAL':'team_totals'}.get(m,PROP.get(m))

def game_id(l):
    if l['platform']=='dabble':
        return (l['sport'],l.get('game_date'),'dabble:'+str(l.get('event_id') or l.get('game_text')))
    return (l['sport'],l.get('game_date'),parse(l['ticker'])['code'])

def gzread(p):
    try:
        with gzip.open(p,'rt') as f:return json.load(f)
    except (OSError,ValueError,EOFError):return None

def gzwrite(p,x):
    os.makedirs(os.path.dirname(p),exist_ok=True)
    tmp=p+f'.tmp.{os.getpid()}'
    with gzip.open(tmp,'wt') as f:json.dump(x,f,separators=(',',':'))
    os.replace(tmp,p)

COLS=['snapshot_ts','commence_time','home_team','away_team','bookmaker','market','outcome','player','point','price']

def compact(rows):
    out=[]
    for r in rows:
        if not r.get('market') or r.get('bookmaker') not in SHARP+SOFT:continue
        a,b=ts(r.get('snapshot_ts')),ts(r.get('commence_time'))
        if not a or not b or a>=b:continue
        # Reject quotes more than 60 minutes before the start.
        if (b-a).total_seconds()>3600:continue
        out.append([r.get(c) for c in COLS])
    return out

class Odds:
    def __init__(self,sports,fetch=False,max_games=20,max_credits=5000):
        self.sp=sports;self.fetch=fetch;self.max_games=max_games;self.max_credits=max_credits
        self.events={};self.targets={};self.data={}
        self.stats=dict(fetch_requested=fetch,requests=0,credits_used=0,games_fetched=0,errors=[],skipped_budget=0)
        self.game_files={}
        try:
            import pyarrow.parquet as pq
            self.pq=pq
        except ImportError:
            self.pq=None
            WARNINGS.append('pyarrow unavailable: archived parquet odds skipped')
        os.makedirs(SHARPCACHE,exist_ok=True)

    def _events(self,sport):
        if sport in self.events:return self.events[sport]
        by=collections.defaultdict(list)
        p=ARCHIVE+f'events/sport={sport}/events.parquet'
        if self.pq and os.path.exists(p):
            try:
                for e in self.pq.read_table(p).to_pylist():
                    by[ptdate(e['commence_time'])].append(e)
            except Exception as e:WARNINGS.append(f'odds events {sport}: {type(e).__name__}')
        self.events[sport]=by
        return by

    def _api(self,endpoint,params,worst):
        key=os.environ.get('ODDS_API_KEY')
        if not key:
            self.stats['errors'].append('ODDS_API_KEY is not set')
            return None
        if self.stats['credits_used']+worst>self.max_credits:
            self.stats['skipped_budget']+=1
            return None
        q=dict(params);q['apiKey']=key
        url='https://api.the-odds-api.com'+endpoint+'?'+urllib.parse.urlencode(q)
        try:
            self.stats['requests']+=1
            req=urllib.request.Request(url,headers={'User-Agent':'loss-autopsy-research'})
            with urllib.request.urlopen(req,timeout=30) as r:
                d=json.loads(r.read().decode())
                cost=num(r.headers.get('x-requests-last'))
                self.stats['credits_used']+=int(cost if cost is not None else worst)
                return d
        except urllib.error.HTTPError as e:
            self.stats['errors'].append(f'{endpoint}: HTTP {e.code}')
            if e.code in (404,422):return {'data':None,'_status':e.code}
        except Exception as e:
            # Never include exception text: it may contain the authenticated URL.
            self.stats['errors'].append(f'{endpoint}: {type(e).__name__}')
        return None

    def find_event(self,l,allow_fetch=False):
        sport=l['sport'];date=l.get('game_date')
        if sport not in SPORT_KEYS or not date:return None
        evs=list(self._events(sport).get(date,[]))
        espn=None
        if l['platform']=='dabble':
            board=self.sp.scoreboard(sport,date)
            espn=next((g for g in board if g['id']==str(l.get('event_id'))),None)
            code=None
        else:
            code=parse(l['ticker'])['code']
        def match(evs):
            nonlocal espn
            for e in evs:
                if code and sport in TEAMS and pro_match(sport,code,e['away_team'],e['home_team']):return e
            if espn is None and code:
                espn=self.sp.find_code(sport,date,code)
            if espn:
                for e in evs:
                    if norm(e['away_team'])==norm(espn['away'].get('name')) and norm(e['home_team'])==norm(espn['home'].get('name')):
                        return e
            return None
        e=match(evs)
        if not e:
            # Reuse previously cached event discovery even when fetching is disabled.
            cached_events=read_json(SHARPCACHE+f'events_{sport}_{date}.json')
            if cached_events:
                e=match(cached_events)
        if e or not allow_fetch or date>today():return e
        # Discover historical events once per sport/day.
        cp=SHARPCACHE+f'events_{sport}_{date}.json'
        d=read_json(cp)
        if d is None:
            day=dt.datetime.fromisoformat(date).replace(tzinfo=PT)
            start=day.astimezone(UTC);end=(day+dt.timedelta(days=1)).astimezone(UTC)
            fmt=lambda x:x.strftime('%Y-%m-%dT%H:%M:%SZ')
            resp=self._api(f'/v4/historical/sports/{SPORT_KEYS[sport]}/events',
                dict(date=fmt(start),commenceTimeFrom=fmt(start),commenceTimeTo=fmt(end),dateFormat='iso'),1)
            if resp is None:return None
            d=[dict(sport=sport,event_id=x['id'],commence_time=x['commence_time'],home_team=x['home_team'],away_team=x['away_team'])
               for x in resp.get('data') or []]
            write_json(cp,d)
        self._events(sport)[date].extend(d)
        return match(d)

    def _parquet(self,p):
        if not self.pq or not os.path.exists(p):return []
        try:
            st=os.stat(p)
            sig=f'{st.st_size}:{st.st_mtime_ns}'
            cp=CACHE+'odds/'+hashlib.sha1(p.encode()).hexdigest()[:24]+'.json.gz'
            c=gzread(cp)
            if c and c.get('sig')==sig:return c['rows']
            names=set(self.pq.read_schema(p).names)
            cols=[c for c in COLS if c in names]
            if 'player' not in names and 'description' in names:cols.append('description')
            rows=self.pq.read_table(p,columns=cols).to_pylist()
            if 'player' not in names:
                for r in rows:r['player']=r.get('description')
            out=compact(rows)
            gzwrite(cp,dict(sig=sig,rows=out))
            return out
        except Exception as e:
            WARNINGS.append(f'{rel(p)}: {type(e).__name__}')
            return []

    def archived(self,sport,e):
        eid=e['event_id']
        rows=[]
        for kind in ('close','close_alts'):
            p=ARCHIVE+f'event_odds/sport={sport}/kind={kind}/{eid}.parquet'
            rows.extend([r+['archive:'+kind] for r in self._parquet(p)])
        if sport not in self.targets:
            mp={}
            p=ARCHIVE+f'targets/sport={sport}/game_snapshot_targets.parquet'
            if self.pq and os.path.exists(p):
                try:
                    for t in self.pq.read_table(p).to_pylist():
                        if t.get('role')=='close' and t.get('snapshot_ts'):mp[t['event_id']]=t['snapshot_ts']
                except Exception as ex:WARNINGS.append(f'odds targets {sport}: {type(ex).__name__}')
            self.targets[sport]=mp
        snap=self.targets[sport].get(eid)
        if snap:
            p=ARCHIVE+f"game_snapshots/sport={sport}/snap_{snap.replace(':','').replace('-','')}.parquet"
            if p not in self.game_files:
                # Keep only the event index for shared snapshots; avoid retaining every event in memory.
                self.game_files[p]=self._parquet(p)
            for r in self.game_files[p]:
                if r[2]==e['home_team'] and r[3]==e['away_team']:
                    rows.append(r+['archive:game_close'])
        return rows

    def load_game(self,l,legs):
        sport=l['sport']
        e=self.find_event(l,allow_fetch=self.fetch)
        if not e:return None,[]
        eid=e['event_id'];key=(sport,eid)
        if key in self.data:return e,self.data[key]
        rows=self.archived(sport,e)
        cp=SHARPCACHE+f'{sport}_{eid}.json'
        cached=read_json(cp)
        has_sharp=any(r[4] in SHARP for r in rows)
        wanted={book_market(x) for x in legs}-{None}
        # Fetch if the archive lacks sharp prices for any requested market type.
        archived_sharp={str(r[5]).removesuffix('_alternate') for r in rows if r[4] in SHARP}
        missing=wanted-archived_sharp
        if cached is None and self.fetch and missing:
            start=ts(e['commence_time'])
            if start and start<=dt.datetime.now(UTC):
                if self.stats['games_fetched']>=self.max_games:
                    self.stats['skipped_budget']+=1
                else:
                    markets=[]
                    for m in sorted(wanted):
                        markets.append(m)
                        if m.startswith('player_') and m not in ('player_anytime_td','player_double_double','player_triple_double'):
                            markets.append(m+'_alternate')
                        elif m in ('spreads','totals'):markets.append('alternate_'+m)
                    markets=list(dict.fromkeys(markets))
                    # Historical event odds cost 10 credits per market per region; <=10 bookmakers = 1 region.
                    params=dict(bookmakers=','.join(SHARP+['draftkings','fanduel']),markets=','.join(markets),
                        oddsFormat='american',dateFormat='iso',
                        date=(start-dt.timedelta(seconds=60)).astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'))
                    resp=self._api(f'/v4/historical/sports/{SPORT_KEYS[sport]}/events/{eid}/odds',params,10*len(markets))
                    if resp is not None:
                        flat=[]
                        data=resp.get('data') or {}
                        for b in data.get('bookmakers') or []:
                            for m in b.get('markets') or []:
                                for o in m.get('outcomes') or []:
                                    flat.append(dict(snapshot_ts=resp.get('timestamp'),commence_time=data.get('commence_time') or e['commence_time'],
                                        home_team=e['home_team'],away_team=e['away_team'],bookmaker=b.get('key'),market=m.get('key'),
                                        outcome=o.get('name'),player=o.get('description'),point=o.get('point'),price=o.get('price')))
                        cached=dict(sport=sport,event_id=eid,requested_date=params['date'],markets=markets,rows=compact(flat))
                        write_json(cp,cached)
                        self.stats['games_fetched']+=1
        if cached:
            rows.extend([r+['odds_api:historical'] for r in cached.get('rows') or []])
        idx=collections.defaultdict(list)
        for r in rows:
            m=str(r[5])
            base=m
            if m.startswith('alternate_'):base=m[len('alternate_'):]
            elif m.endswith('_alternate'):base=m[:-len('_alternate')]
            idx[base].append(r)
        self.data[key]=idx
        return e,idx

def select_team(l,e,sports):
    p=parse(l['ticker']);sel=p['selection'];sport=l['sport']
    for full in (e['home_team'],e['away_team']):
        for ab,name in TEAMS.get(sport,{}).items():
            if norm(name)==norm(full) and sel in team_variants(ab):return full
    g=sports.find_code(sport,l['game_date'],p['code'])
    if g:
        for side in ('home','away'):
            if sel in team_variants(g[side].get('abbrev')):
                return e[side+'_team']
    return None

def match_leg(l,e,idx,sports):
    m=book_market(l)
    if not m or not idx:return None
    rows=idx.get(m,[])
    if not rows:return None
    line=num(l.get('line'))
    side=l['side']
    if side not in ('yes','no'):return None
    if l['platform']=='dabble':
        target=line
    elif m=='h2h':target=None
    elif m=='spreads':target=-(line-.5) if line is not None else None
    elif line is not None:target=line-.5
    else:return None

    selected=None
    if m in ('h2h','spreads','team_totals'):
        selected=select_team(l,e,sports)
        if not selected:return None

    groups=collections.defaultdict(list)
    for r in rows:
        book=r[4];rawm=r[5];out=str(r[6] or '');player=r[7];point=num(r[8])
        if m.startswith('player_'):
            if not l.get('player') or norm(player)!=norm(l['player']):continue
            if m in ('player_anytime_td','player_double_double','player_triple_double'):
                # Binary yes/no contract corresponds to Dabble 0.5 or Kalshi 1+.
                if l['platform']=='dabble':
                    if line!=.5:continue
                elif line!=1:continue
            elif point is None or target is None or abs(point-target)>1e-6:continue
            groups[(book,rawm)].append(r)
        elif m=='h2h':
            groups[(book,rawm)].append(r)
        elif m=='totals':
            if point is not None and target is not None and abs(point-target)<1e-6:groups[(book,rawm)].append(r)
        elif m=='team_totals':
            if norm(player)==norm(selected) and point is not None and target is not None and abs(point-target)<1e-6:
                groups[(book,rawm)].append(r)
        elif m=='spreads':
            if point is None or target is None:continue
            if (norm(out)==norm(selected) and abs(point-target)<1e-6) or (norm(out)!=norm(selected) and abs(point+target)<1e-6):
                groups[(book,rawm)].append(r)

    quotes={}
    for (book,rawm),rs in groups.items():
        yes=no=None
        if m=='h2h' and len({str(r[6]) for r in rs})!=2:continue
        for r in rs:
            out=str(r[6] or '')
            if m in ('h2h','spreads'):
                isyes=norm(out)==norm(selected)
            else:
                if out.lower() not in ('over','under','yes','no'):continue
                isyes=out.lower() in ('over','yes')
            p=implied(r[9])
            if p is None:continue
            if isyes:yes=(p,r)
            else:no=(p,r)
        if yes and no:
            py=yes[0]/(yes[0]+no[0])
            q=dict(book=book,p=py if side=='yes' else 1-py,snapshot_ts=yes[1][0],market=rawm,source=yes[1][10])
            old=quotes.get(book)
            # Prefer the main market over alternate ladders for the same book.
            if old is None or (old['market']!=m and rawm==m):quotes[book]=q
    sharp=[quotes[b] for b in SHARP if b in quotes]
    soft=[quotes[b] for b in SOFT if b in quotes]
    result={}
    if 'pinnacle' in quotes:
        q=quotes['pinnacle']
        result.update(sharp_close_p=q['p'],sharp_book='pinnacle',sharp_snapshot_ts=q['snapshot_ts'],sharp_source=q['source'])
    elif sharp:
        latest=max(q['snapshot_ts'] for q in sharp)
        result.update(sharp_close_p=statistics.median(q['p'] for q in sharp),
                      sharp_book='median:'+','.join(q['book'] for q in sharp),sharp_snapshot_ts=latest,
                      sharp_source=','.join(sorted(set(q['source'] for q in sharp))))
    if soft:
        result.update(consensus_close_p=statistics.median(q['p'] for q in soft),consensus_books=len(soft),
                      consensus_snapshot_ts=max(q['snapshot_ts'] for q in soft))
    return result or None

def summarize(rows,field,denom=None):
    vals=[r[field] for r in rows if r.get(field) is not None]
    n=len(vals)
    return dict(n=n,coverage=cov(n,len(rows) if denom is None else denom),mean=mean(vals),
                median=statistics.median(vals) if vals else None,
                positive=sum(v>0 for v in vals),positive_pct=round(100*sum(v>0 for v in vals)/n,2) if n else None)

def clv(legs,sports,fetch=False,max_games=20,max_credits=5000):
    odds=Odds(sports,fetch,max_games,max_credits)
    groups=collections.defaultdict(list)
    for l in legs:groups[game_id(l)].append(l)
    matched={}
    for gid in sorted(groups,key=str):
        ls=groups[gid]
        e,idx=odds.load_game(ls[0],ls)
        for l in ls:
            matched[id(l)]=match_leg(l,e,idx,sports) if e else None

    archive={}
    priority={'closed':3,'closed_stale':2,'no_close':1}
    for r in read_csv('research/line_movement/clv/clv_ledger.csv'):
        if r.get('platform')!='kalshi':continue
        t=r.get('event_key') or r.get('leg_desc')
        k=(t,r.get('side'))
        close=prob(r.get('close_prob'))
        if close is None:continue
        ct,tip=ts(r.get('close_ts')),ts(r.get('tip_utc'))
        if ct and tip and ct>=tip:continue
        status=r.get('status')
        if status not in ('closed','closed_stale'):continue
        old=archive.get(k)
        if old is None or (priority.get(status,0),r.get('close_ts') or '')>(priority.get(old['status'],0),old.get('close_ts') or ''):
            archive[k]=r

    # Future snapshots can include a closing Kalshi mid; also use forward-tracker pre-tip quotes.
    forward=forward_closes({l['ticker'] for l in legs if l['platform']=='kalshi'})
    out=[]
    for l in legs:
        o=matched.get(id(l)) or {}
        entry=l.get('ask')
        entry_basis='side_ask' if l['platform']=='kalshi' else 'dabble_decimal_implied'
        if l['platform']=='dabble' and entry is None and l.get('market_p') is not None:
            entry=l['market_p'];entry_basis='dabble_entry_market_novig'
        r=dict(platform=l['platform'],ticket=l['ticket'],tag=l['tag'],date=l['date'],sport=l['sport'],
               market=l['market'],side=l['side'],ticker=l.get('ticker'),key=l.get('key'),label=l['label'],
               wave=l.get('wave'),in_game=bool(l.get('in_game')),entry_ask=entry,entry_basis=entry_basis,
               sharp_close_p=o.get('sharp_close_p'),sharp_book=o.get('sharp_book'),
               sharp_snapshot_ts=o.get('sharp_snapshot_ts'),sharp_source=o.get('sharp_source'),
               consensus_close_p=o.get('consensus_close_p'),consensus_books=o.get('consensus_books'),
               kalshi_close_mid=None,kalshi_close_ts=None,kalshi_close_source=None,kalshi_close_status=None,
               sharp_clv=None,kalshi_clv=None,consensus_clv=None)
        if l['platform']=='kalshi':
            k=(l['ticker'],l['side'])
            a=archive.get(k);f=forward.get(k)
            if a and a.get('status')=='closed':
                r.update(kalshi_close_mid=prob(a['close_prob']),kalshi_close_ts=a.get('close_ts'),
                         kalshi_close_source='research/line_movement/clv/clv_ledger.csv:'+a.get('close_src',''),
                         kalshi_close_status='closed')
            if f and (r['kalshi_close_mid'] is None or (ts(f['ts']) and ts(r['kalshi_close_ts']) and ts(f['ts'])>ts(r['kalshi_close_ts']))):
                r.update(kalshi_close_mid=f['mid'],kalshi_close_ts=f['ts'],kalshi_close_source=f['source'],kalshi_close_status='closed')
            if r['kalshi_close_mid'] is None and a:
                r.update(kalshi_close_status='stale',kalshi_stale_mid=prob(a['close_prob']),kalshi_close_ts=a.get('close_ts'),
                         kalshi_close_source='research/line_movement/clv/clv_ledger.csv:'+a.get('close_src',''))
        # Pregame closing CLV is undefined for entries made after tip.
        if entry is not None and not l.get('in_game'):
            placed=ts(l.get('placed'))
            for src,dst,tim in [('sharp_close_p','sharp_clv','sharp_snapshot_ts'),
                                ('kalshi_close_mid','kalshi_clv','kalshi_close_ts'),
                                ('consensus_close_p','consensus_clv',None)]:
                if r[src] is None:continue
                if tim and placed and ts(r.get(tim)) and placed>ts(r[tim]):
                    # The archived quote predates our entry; it is not a subsequent closing observation.
                    r[dst+'_excluded']='closing snapshot precedes entry'
                    continue
                r[dst]=r[src]-entry
        if r['sharp_clv'] is None:
            r['sharp_missing_reason']=('in-game entry' if l.get('in_game') else 'entry price missing' if entry is None else
                r.get('sharp_clv_excluded') or ('no exact two-sided sharp closing line' if r['sharp_close_p'] is None else 'unknown'))
        out.append(r)
    return out,odds.stats

_FORWARD=None
def forward_index():
    """Incrementally index the large forward-tracker log into a compact cache."""
    global _FORWARD
    if _FORWARD is not None:return _FORWARD
    p=ROOT+'research/forward_tracker/log.jsonl'
    cp=CACHE+'forward_index.json.gz'
    c=gzread(cp) or {}
    if not os.path.exists(p):
        _FORWARD={};return _FORWARD
    st=os.stat(p)
    data={}
    offset=0
    if c.get('inode')==st.st_ino and c.get('offset',0)<=st.st_size:
        data={tuple(json.loads(k)):v for k,v in c.get('data',{}).items()}
        offset=c.get('offset',0)
    with open(p,'rb') as f:
        f.seek(offset)
        while True:
            line=f.readline()
            if not line:break
            if not line.endswith(b'\n'):break
            offset=f.tell()
            try:r=json.loads(line)
            except ValueError:continue
            t=r.get('ticker');s=str(r.get('side') or '').lower()
            logged,tip=ts(r.get('logged_at')),ts(r.get('tip'))
            if not t or s not in ('yes','no') or not logged or not tip or logged>=tip:continue
            k=(t,s)
            old=data.get(k)
            # Store first and last pre-tip snapshots. First is the decision-time board observation.
            rec={x:r.get(x) for x in ('ticker','side','sport','player','team','model_p','cal_p','ask','bid','tip','logged_at','injury','src','floor','model_floor','edge')}
            if old is None:data[k]=[rec,rec]
            else:
                if logged<ts(old[0]['logged_at']):old[0]=rec
                if logged>=ts(old[1]['logged_at']):old[1]=rec
    if not c or c.get('offset')!=offset:
        gzwrite(cp,dict(inode=st.st_ino,offset=offset,data={json.dumps(k):v for k,v in data.items()}))
    _FORWARD=data
    return data

def forward_closes(tickers):
    out={}
    for k,(a,b) in forward_index().items():
        if k[0] not in tickers:continue
        ask,bid=prob(b.get('ask')),prob(b.get('bid'))
        logged,tip=ts(b.get('logged_at')),ts(b.get('tip'))
        if ask is None or bid is None or not logged or not tip:continue
        if 0<= (tip-logged).total_seconds()<=3600 and 0<bid<=ask<=1:
            out[k]=dict(mid=(ask+bid)/2,ts=b['logged_at'],source='research/forward_tracker/log.jsonl')
    for f in sorted(glob.glob(LA+'board_snapshots/*.jsonl')):
        for r in read_jsonl(f):
            k=(r.get('ticker'),str(r.get('side') or '').lower())
            if k[0] not in tickers:continue
            mid=prob(r.get('closing_kalshi_mid'))
            ct=ts(r.get('closing_kalshi_ts'));tip=ts(r.get('tip'))
            if mid is not None and ct and tip and 0<(tip-ct).total_seconds()<=3600:
                out[k]=dict(mid=mid,ts=r['closing_kalshi_ts'],source=rel(f))
    return out

def aggregate(rows):
    result={}
    for platform in ('kalshi','dabble'):
        rs=[r for r in rows if r['platform']==platform]
        unique={}
        for r in rs:
            k=(r.get('ticker') or r.get('key'),r['side'])
            if k not in unique or (unique[k].get('entry_ask') is None and r.get('entry_ask') is not None):
                unique[k]=r
        u=list(unique.values())
        def block(xs):
            return dict(legs=len(xs),with_entry_price=sum(x['entry_ask'] is not None for x in xs),
                sharp=summarize(xs,'sharp_clv'),kalshi_mid=summarize(xs,'kalshi_clv'),
                soft_book_consensus=summarize(xs,'consensus_clv'))
        b=block(u)
        b['ticket_leg_occurrences']=block(rs)
        b['missing_sharp_reasons']=dict(collections.Counter(r.get('sharp_missing_reason') for r in u if r.get('sharp_clv') is None))
        b['stale_kalshi_quotes_excluded']=sum(r.get('kalshi_close_status')=='stale' for r in u)
        b['by']={}
        for dim in ('sport','market','side','wave'):
            gs=collections.defaultdict(list)
            for r in u:gs[str(r.get(dim))].append(r)
            b['by'][dim]={k:block(v) for k,v in sorted(gs.items())}
        result[platform]=b
    return result
