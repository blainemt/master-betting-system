"""Once-daily, first-seen public lineup snapshots; no historical backfill."""
import fcntl
import gzip
import json
import re
import sqlite3
import time
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
from models.projection_v4.panels import ROOT

UA='master-betting-research/0.2 (personal analytics)'
DFO='https://www.dailyfaceoff.com'
RW='https://www.rotowire.com/basketball/projected-minutes.php'
SLUGS=('anaheim-ducks boston-bruins buffalo-sabres calgary-flames carolina-hurricanes chicago-blackhawks colorado-avalanche columbus-blue-jackets dallas-stars detroit-red-wings edmonton-oilers florida-panthers los-angeles-kings minnesota-wild montreal-canadiens nashville-predators new-jersey-devils new-york-islanders new-york-rangers ottawa-senators philadelphia-flyers pittsburgh-penguins san-jose-sharks seattle-kraken st-louis-blues tampa-bay-lightning toronto-maple-leafs utah-mammoth vancouver-canucks vegas-golden-knights washington-capitals winnipeg-jets').split()


class Node:
    def __init__(self,tag='',attrs=()):self.tag=tag;self.attrs=dict(attrs);self.children=[];self.content=[]
    def text(self):return ' '.join(v.text() if isinstance(v,Node) else v for v in self.content).strip()
    def find(self,cls=None,tag=None):
        out=[]
        for c in self.children:
            if (cls is None or cls in c.attrs.get('class','').split()) and (tag is None or c.tag==tag):out.append(c)
            out.extend(c.find(cls,tag))
        return out


class Tree(HTMLParser):
    def __init__(self,html):
        super().__init__(convert_charrefs=True);self.root=Node();self.stack=[self.root];self.feed(html)
    def handle_starttag(self,tag,attrs):
        n=Node(tag,attrs);self.stack[-1].children.append(n);self.stack[-1].content.append(n)
        if tag not in {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}:self.stack.append(n)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if self.stack[-1].tag==tag:self.stack.pop()
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:del self.stack[i:];break
    def handle_data(self,data):self.stack[-1].content.append(data)


def parse_dfo(html,captured_at):
    tree=Tree(html).root
    scripts=[n for n in tree.find(tag='script') if n.attrs.get('id')=='__NEXT_DATA__']
    if not scripts:raise ValueError('DFO public __NEXT_DATA__ missing')
    c=json.loads(scripts[0].text())['props']['pageProps']['combinations']
    rows=[]
    for comb in (c if isinstance(c,list) else [c]):
        meta={k:comb.get(k) for k in ('teamAbbreviation','sourceName','source','updatedAt')}
        for p in comb.get('players',[]):rows.append(dict(meta,**{k:p.get(k) for k in ('name','playerId','positionIdentifier','groupIdentifier','categoryIdentifier','injuryStatus','gameTimeDecision')},captured_at=captured_at))
    return rows


def parse_rw(html,captured_at,sport='nba'):
    """Read DOM rows only; never inspect embedded subscriber JSON/scripts."""
    root=Tree(html).root;rows=[]
    for team in root.find('lineup'):
        if 'proj-min' not in team.attrs.get('class','').split():continue
        labels=team.find('lineup__abbr');name=labels[0].text() if labels else ''
        side=team.find('lineup__team');home=bool(side and 'is-home' in side[0].attrs.get('class','').split())
        paywall=bool(team.find('lineups-viz-wall')) or 'Subscriber Exclusive' in team.text()
        if paywall:
            rows.append(dict(team=name,sport=sport,home=int(home),paywalled=True,name=None,player_url=None,minutes=None,captured_at=captured_at));continue
        for p in team.find('lineups-viz__player'):
            names=p.find('lineups-viz__player-name');proj=p.find('minutes-meter__proj')
            if not names or not proj:continue
            links=names[0].find(tag='a')
            try:minutes=float(proj[0].text())
            except ValueError:continue
            rows.append(dict(team=name,sport=sport,home=int(home),paywalled=False,name=names[0].text(),player_url=links[0].attrs.get('href') if links else None,minutes=minutes,captured_at=captured_at))
    return rows


class PublicClient:
    def __init__(self):self.last=0.;self.robots={}
    def request(self,url):
        time.sleep(max(0.,3-(time.monotonic()-self.last)));self.last=time.monotonic()
        # Reject redirects rather than silently following a disallowed path/host.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        opener=urllib.request.build_opener(NoRedirect)
        with opener.open(urllib.request.Request(url,headers={'User-Agent':UA}),timeout=25) as response:return response.read().decode('utf-8',errors='replace')
    def get(self,url):
        u=urlsplit(url)
        if u.scheme!='https' or u.hostname not in ('www.dailyfaceoff.com','www.rotowire.com') or re.search(r'/(api|cms)(/|$)',u.path):raise ValueError('Not a permitted public page')
        host=f'{u.scheme}://{u.netloc}'
        if host not in self.robots:
            rp=urllib.robotparser.RobotFileParser(host+'/robots.txt')
            rp.parse(self.request(host+'/robots.txt').splitlines());self.robots[host]=rp
        if not self.robots[host].can_fetch(UA,url):raise PermissionError('robots.txt disallows '+url)
        return self.request(url)


def persist(db,table,rows):
    # Schema columns preserve upstream identifiers; IDs are source-specific.
    if table=='dfo_lines':
        db.execute('CREATE TABLE IF NOT EXISTS dfo_lines (snapshot_day TEXT, captured_at TEXT, teamAbbreviation TEXT, sourceName TEXT, source TEXT, updatedAt TEXT, name TEXT, playerId TEXT, positionIdentifier TEXT, groupIdentifier TEXT, categoryIdentifier TEXT, injuryStatus TEXT, gameTimeDecision INTEGER)')
    else:
        db.execute('CREATE TABLE IF NOT EXISTS rw_proj_minutes (snapshot_day TEXT, captured_at TEXT, sport TEXT, team TEXT, home INTEGER, paywalled INTEGER, name TEXT, player_url TEXT, minutes REAL)')
    for r in rows:
        cols=list(r);db.execute(f'INSERT INTO {table} ({",".join(cols)}) VALUES ({",".join("?" for _ in cols)})',[json.dumps(v) if isinstance(v,(dict,list)) else v for v in r.values()])


MAX_ATTEMPTS=3;RETRY_AFTER_S=3600


def retry_allowed(marker):
    """A finished attempt that captured zero rows (e.g. DNS outage) may be retried,
    at most MAX_ATTEMPTS per LA day and RETRY_AFTER_S apart. Any attempt with rows,
    or one still unfinished (possibly running/interrupted), is final for the day."""
    try:s=json.loads(marker.read_text())
    except (OSError,ValueError):return False
    if s.get('rows',0) or 'finished_at' not in s or int(s.get('attempts',1))>=MAX_ATTEMPTS:return False
    return (datetime.now(timezone.utc)-datetime.fromisoformat(s['finished_at'])).total_seconds()>=RETRY_AFTER_S


RUN_AFTER_HOUR=14  # PT; lines/minutes are most informative in the afternoon before puck drop/tip.


def run(app=None,force=False):
    now=datetime.now(ZoneInfo('America/Los_Angeles'))
    if not force and now.hour<RUN_AFTER_HOUR:return {'skipped':True,'reason':'before window'}
    day=now.date().isoformat();base=ROOT/'data/raw/lineups';marker=base/'runs'/f'{day}.json'
    if marker.exists() and not retry_allowed(marker):return {'skipped':True,'day':day}
    (ROOT/'data').mkdir(exist_ok=True)
    with (ROOT/'data/lineups.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {'skipped':True,'day':day}
        attempts=0
        if marker.exists():
            if not retry_allowed(marker):return {'skipped':True,'day':day}
            attempts=int(json.loads(marker.read_text()).get('attempts',1))
        marker.parent.mkdir(parents=True,exist_ok=True)
        status={'day':day,'started_at':datetime.now(timezone.utc).isoformat(),'errors':[],'rows':0,'attempts':attempts+1}
        marker.write_text(json.dumps(status))  # Maximum one attempt per LA day, even after interruption.
        client=PublicClient()
        def fetch(source,url,filename,parser=None):
            html=client.get(url);captured=datetime.now(timezone.utc).isoformat();dest=base/source/day/filename;dest.parent.mkdir(parents=True,exist_ok=True)
            with gzip.open(dest,'wt') as f:f.write(html)
            if parser:
                rows=[dict(r,snapshot_day=day) for r in parser(html,captured)]
                with sqlite3.connect(ROOT/'data/lineups.db') as db:persist(db,'dfo_lines' if source=='dailyfaceoff' else 'rw_proj_minutes',rows)
                status['rows']+=len(rows)
            return html
        slugs=SLUGS
        try:
            html=fetch('dailyfaceoff',DFO+'/teams','teams.html.gz')
            discovered=set(re.findall(r'href=["\'](?:https://www.dailyfaceoff.com)?/teams/([a-z-]+)(?:/line-combinations)?/?["\']',html))
            if len(discovered)==32:slugs=sorted(discovered)
        except Exception as ex:status['errors'].append('DFO teams: '+str(ex))
        for slug in slugs:
            try:fetch('dailyfaceoff',f'{DFO}/teams/{slug}/line-combinations',slug+'.html.gz',parse_dfo)
            except Exception as ex:status['errors'].append(slug+': '+str(ex))
        try:
            html=fetch('rotowire',RW,'nba.html.gz',parse_rw)
            links=Tree(html).root.find(tag='a')
            urls={urljoin(RW,n.attrs.get('href','')) for n in links if re.search(r'/(?:hockey|nhl)/[^?]*projected[^?]*(?:minutes|ice-time)',n.attrs.get('href',''))}
            for i,url in enumerate(sorted(urls)):
                try:fetch('rotowire',url,f'nhl-{i}.html.gz',lambda h,t:parse_rw(h,t,'nhl'))
                except Exception as ex:status['errors'].append('RW NHL: '+str(ex))
        except Exception as ex:status['errors'].append('RW NBA: '+str(ex))
        status['finished_at']=datetime.now(timezone.utc).isoformat();marker.write_text(json.dumps(status,indent=2))
        return status

if __name__=='__main__':print(json.dumps(run(force=True),indent=2))
