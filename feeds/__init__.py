"""Opt-in undocumented direct feeds. Import and page rendering never fetch."""
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from .parsers import parse, walk, stat
from models.harness import norm_name

HOSTS={'Bovada':'www.bovada.lv','DraftKings':'sportsbook-nash.draftkings.com',
       'FanDuel':'sbapi.nj.sportsbook.fanduel.com','Pinnacle':'guest.api.arcadia.pinnacle.com',
       'Dabble':'api.dabble.com','Underdog':'api.underdogfantasy.com'}

def migrate_quote_identity(c):
    """Legacy UNIQUE omitted player, silently discarding equal-price player contracts.

    Rebuild only that known constraint; preserve IDs, extra columns, indexes and
    triggers so decisions/receipts retain their original quote identities.
    """
    import re
    schema=c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='quotes'").fetchone()[0]
    pattern=r'UNIQUE\s*\(event_id,\s*book,\s*market,\s*selection,\s*line,\s*price,\s*receipt_id\s*\)'
    if not re.search(pattern,schema,re.I):return
    objects=[r[0] for r in c.execute("SELECT sql FROM sqlite_master WHERE tbl_name='quotes' AND type IN ('index','trigger') AND sql IS NOT NULL")]
    replacement=re.sub(pattern,'UNIQUE(event_id,book,market,selection,line,price,receipt_id,player)',schema,flags=re.I)
    replacement=re.sub(r'CREATE TABLE\s+[\"]?quotes[\"]?', 'CREATE TABLE quotes_feed_migration',replacement,count=1,flags=re.I)
    c.execute(replacement)
    columns=','.join('"'+r[1]+'"' for r in c.execute('PRAGMA table_info(quotes)'))
    c.execute('INSERT INTO quotes_feed_migration ('+columns+') SELECT '+columns+' FROM quotes')
    c.execute('DROP TABLE quotes')
    c.execute('ALTER TABLE quotes_feed_migration RENAME TO quotes')
    for sql in objects:c.execute(sql)


def init(c):
    c.executescript('''CREATE TABLE IF NOT EXISTS direct_feed_state(book TEXT PRIMARY KEY, enabled INTEGER DEFAULT 1, last_success TEXT, last_error TEXT, blocked_until REAL DEFAULT 0, failures INTEGER DEFAULT 0, retry_at REAL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS direct_feed_cache(url TEXT PRIMARY KEY, captured REAL, body BLOB);
    CREATE TABLE IF NOT EXISTS direct_feed_runs(book TEXT, league TEXT, captured REAL, PRIMARY KEY(book,league));''')
    c.executemany('INSERT OR IGNORE INTO direct_feed_state(book) VALUES(?)',[(b,) for b in HOSTS])
    c.execute('CREATE TABLE IF NOT EXISTS direct_feed_audit(book TEXT, league TEXT, tested_at TEXT, http_status TEXT, events INTEGER, quotes INTEGER, error TEXT, blocked INTEGER, elapsed REAL, PRIMARY KEY(book,league))')

def allowed(book):
    value=os.environ.get('DIRECT_FEEDS','off').strip().lower()
    return value=='on' or HOSTS[book] in [s.strip() for s in value.split(',')]

def public_url(url):
    p=urllib.parse.urlsplit(url)
    query=urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(p.query) if k.lower() not in ('apikey','api_key','_ak','key','token')])
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,query,''))

class Client:
    """Serialized per-host start spacing, persistent response cache and host blocks."""
    def __init__(self, app, opener=None, clock=None, sleep=None):
        self.app=app;self.opener=opener or urllib.request.urlopen;self.clock=clock or time.time;self.sleep=sleep or time.sleep
        self.last={};self.lock=threading.Lock()
    def get(self,book,url,ttl=1800):
        if not allowed(book): return None
        if urllib.parse.urlsplit(url).hostname!=HOSTS[book]: raise ValueError('unexpected feed host')
        with self.lock:
            now=self.clock()
            with self.app.db() as c:
                st=c.execute('SELECT * FROM direct_feed_state WHERE book=?',(book,)).fetchone()
                if not st['enabled'] or st['blocked_until']>now or st['retry_at']>now: return None
                cache=c.execute('SELECT * FROM direct_feed_cache WHERE url=?',(public_url(url),)).fetchone()
                if cache and now-cache['captured']<ttl: return json.loads(cache['body'])
            host=HOSTS[book]; wait=max(0,1-(now-self.last.get(host,-1e12)))
            if wait:self.sleep(wait)
            now=self.clock();self.last[host]=now
            req=urllib.request.Request(url,headers={'User-Agent':'master-betting/0.1 (read-only analytics direct-feed adapter)','Accept':'application/json'})
            try:
                with self.opener(req,timeout=20) as response: raw=response.read()
                data=json.loads(raw)
            except Exception as ex:
                code=ex.code if isinstance(ex,urllib.error.HTTPError) else None
                with self.app.db() as c:
                    failures=st['failures']+1
                    # Store exception type/status only: exception URLs may contain credentials.
                    c.execute('UPDATE direct_feed_state SET last_error=?,failures=?,retry_at=?,blocked_until=? WHERE book=?',
                              (f'{type(ex).__name__}'+(f' HTTP {code}' if code else ''),failures,now+min(21600,60*2**min(failures-1,9)),now+21600 if code in (403,429) else st['blocked_until'],book))
                return None
            stamp=datetime.fromtimestamp(now,timezone.utc).isoformat()
            with self.app.db() as c:
                c.execute('INSERT OR REPLACE INTO direct_feed_cache VALUES(?,?,?)',(public_url(url),now,raw))
                c.execute('UPDATE direct_feed_state SET last_success=?,last_error=NULL,failures=0,retry_at=0 WHERE book=?',(stamp,book))
                c.execute('INSERT INTO receipts(source_url,fetched_at,sha256,bytes) VALUES(?,?,?,?)',(public_url(url),stamp,hashlib.sha256(raw).hexdigest(),len(raw)))
            return data

_CLIENT=None

def urls(book,league):
    host='https://'+HOSTS[book]
    if book=='Bovada':return [host+'/services/sports/event/coupon/events/A/description/'+{'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl'}[league]+'?marketFilterId=all']
    if book=='DraftKings':return [host+'/api/sportscontent/dkusnj/v1/leagues/'+{'nba':'42648','nhl':'42133','nfl':'88808'}[league]]
    if book=='FanDuel':return [host+'/api/content-managed-page?'+urllib.parse.urlencode(dict(page='CUSTOM',customPageId=league,pbHorizontal='false',timezone='America/New_York',_ak=os.environ.get('FD_PUBLIC_KEY','FhMFpcPWXMeyZxOx')))]
    if book=='Pinnacle':
        root=host+'/0.1/leagues/'+{'nba':'487','nhl':'1456','nfl':'889'}[league]
        return [root+'/matchups',root+'/markets/straight']
    if book=='Underdog':return [host+'/v1/over_under_lines']
    return [host+'/competitions/active']

def match_event(rows,events):
    """Conservative identity match: both teams and start within 30 minutes."""
    if not rows:return None
    r=rows[0]
    try:start=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    except (ValueError,TypeError,AttributeError):return None
    # Providers spell the Clippers' city both LA and Los Angeles.
    def team_name(value):
        value=norm_name(value)
        return value.replace('la clippers','los angeles clippers').replace('la lakers','los angeles lakers')
    title=norm_name(r['title'])
    title=team_name(title)
    matches=[]
    for e in events:
        if abs((datetime.fromisoformat(e['start_utc'])-start).total_seconds())>1800:continue
        teams=[(e['home'],e.get('home_abbr')),(e['away'],e.get('away_abbr'))]
        if all(any(team_name(t) in title for t in pair if t) for pair in teams):matches.append(e)
    return matches[0] if len(matches)==1 else None

def store(app,book,league,data,events,url,related=None):
    try: rows=parse(book,data,league,related)
    except (ValueError,TypeError,KeyError,AttributeError) as ex:
        with app.db() as c:c.execute('UPDATE direct_feed_state SET last_error=? WHERE book=?',('Parser '+type(ex).__name__,book))
        return 0
    groups={}
    for r in rows:groups.setdefault(r['source_event_id'],[]).append(r)
    count=0
    with app.db() as c:
        receipt=c.execute('SELECT id,fetched_at FROM receipts WHERE source_url=? ORDER BY id DESC LIMIT 1',(public_url(url),)).fetchone()
        if not receipt:return 0
        for group in groups.values():
            e=match_event(group,events)
            if not e:continue
            for r in group:
                app.add_quote(c,e['event_id'],league,book,r['market'],r['selection'],r['line'],r['price'],receipt['fetched_at'],e['start_utc'],receipt['id'],r['player']);count+=1
    return count

def tick(app,client=None,now=None):
    global _CLIENT
    if not any(allowed(b) for b in HOSTS):return 0
    if client is None:
        if _CLIENT is None or _CLIENT.app is not app:_CLIENT=Client(app)
        client=_CLIENT
    now=now or datetime.now(timezone.utc);count=0
    with app.db() as c:
        events=[dict(r) for r in c.execute('SELECT * FROM events WHERE completed=0') if now<datetime.fromisoformat(r['start_utc'])<=now+timedelta(hours=30)]
    for league in ('nba','nhl','nfl'):
        games=[e for e in events if e['league']==league]
        if not games:continue
        cadence=1800 if any(datetime.fromisoformat(e['start_utc'])-now<=timedelta(hours=3) for e in games) else 10800
        for book in HOSTS:
            if not allowed(book):continue
            with app.db() as c:
                state=c.execute('SELECT * FROM direct_feed_state WHERE book=?',(book,)).fetchone()
                if not state['enabled'] or state['blocked_until']>now.timestamp() or state['retry_at']>now.timestamp():continue
                last=c.execute('SELECT captured FROM direct_feed_runs WHERE book=? AND league=?',(book,league)).fetchone()
            if last and now.timestamp()-last[0]<cadence:continue
            endpoints=urls(book,league);data=client.get(book,endpoints[0],ttl=cadence)
            if data is None:continue
            related=None
            if book=='Pinnacle':
                related=client.get(book,endpoints[1],ttl=cadence)
                if related is None:continue
            if book=='DraftKings':
                # Discover player-stat subcategories from the league's relational index.
                for sub in data.get('subcategories',[]):
                    if not stat(sub.get('name',''))[0] or not sub.get('categoryId'):continue
                    url=endpoints[0]+'/categories/'+str(sub['categoryId'])+'/subcategories/'+str(sub['id'])
                    props=client.get(book,url,ttl=cadence)
                    if props is not None:count+=store(app,book,league,props,games,url)
                if league=='nfl':
                    url=endpoints[0]+'/categories/1000/subcategories/9524'
                    props=client.get(book,url,ttl=cadence)
                    if props is not None:count+=store(app,book,league,props,games,url)
            if book=='Dabble':
                for comp in walk(data):
                    if str(comp.get('code',comp.get('name',''))).upper() not in (league.upper(),'US '+league.upper()):continue
                    if not comp.get('id'):continue
                    url='https://api.dabble.com/frontend-api/competitions/'+str(comp['id'])+'/sport-fixtures'
                    fixtures=client.get(book,url,ttl=cadence)
                    if fixtures is not None:count+=store(app,book,league,fixtures,games,url)
            else:count+=store(app,book,league,data,games,endpoints[1] if book=='Pinnacle' else endpoints[0],related)
            with app.db() as c:c.execute('INSERT OR REPLACE INTO direct_feed_runs VALUES(?,?,?)',(book,league,now.timestamp()))
    return count

def card(app):
    with app.db() as c:
        states=[dict(r) for r in c.execute('SELECT * FROM direct_feed_state ORDER BY book')]
        audits=[dict(r) for r in c.execute('SELECT * FROM direct_feed_audit ORDER BY book,league')]
    rows=[]
    for st in states:
        book=st['book'];active=allowed(book) and st['enabled']
        status='off' if not active else 'enabled'
        if active and st['blocked_until']>time.time():status+=' / blocked-until '+datetime.fromtimestamp(st['blocked_until'],timezone.utc).isoformat()
        status+=' / last success: '+str(st['last_success'] or 'never')+' / last error: '+str(st['last_error'] or 'none')
        for audit in (r for r in audits if r['book']==book):
            status+=f" / test {audit['league'].upper()} {audit['tested_at']}: HTTP {audit['http_status']}, {audit['events']} events / {audit['quotes']} quotes, {audit['elapsed']:.1f}s, error {audit['error'] or 'none'}, blocked {bool(audit['blocked'])}"
        rows.append('<form method=post action=/feeds/toggle><input type=hidden name=book value="'+app.E(book)+'"><input type=hidden name=enabled value="'+('0' if st['enabled'] else '1')+'"><b>'+app.E(book)+'</b> '+app.E(status)+' <button>'+('Turn off' if st['enabled'] else 'Turn on')+'</button></form>')
    return '<div class=card><h3>Direct prop feeds</h3><p>DIRECT_FEEDS must enable the host before its switch can fetch. Undocumented endpoints; terms risk. Off by default.</p>'+''.join(rows)+'</div>'


def scheduler_loop(app):
    """Independent minute wakeup so the 20-minute core cadence cannot round 30 to 40."""
    from ops_runtime import loop
    loop('direct-feeds', lambda: tick(app), interval=60)
