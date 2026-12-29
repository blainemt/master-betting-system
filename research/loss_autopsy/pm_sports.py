"""Free ESPN/NHL box scores with a compact local cache. Final games are cached permanently."""
import os, json, gzip, hashlib, time, re, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pm_common import *

ESPN='https://site.api.espn.com/apis/site/v2/sports/'
SPORTS={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl','ncaab':'basketball/mens-college-basketball',
        'ncaaf':'football/college-football','cfb':'football/college-football','ncaawb':'basketball/womens-college-basketball',
        'mlb':'baseball/mlb'}

def minutes(s):
    if s is None:return None
    s=str(s)
    if ':' in s:
        try:
            a,b=s.split(':')[:2];return int(a)+int(b)/60
        except ValueError:return None
    return num(s)

def made(s):
    if s is None:return None
    return num(str(s).split('-')[0])

def attempted(s):
    if s is None or '-' not in str(s):return None
    return num(str(s).split('-')[1])

def team_info(t):
    t=t or {}
    return dict(abbrev=t.get('abbreviation'),name=t.get('displayName'),short=t.get('shortDisplayName'),
                location=t.get('location'),nickname=t.get('name'))

def compact_scoreboard(d):
    out=[]
    for e in (d or {}).get('events') or []:
        cs=(e.get('competitions') or [{}])[0].get('competitors') or []
        g=dict(id=str(e.get('id')),start=e.get('date'),
               final=bool(((e.get('status') or {}).get('type') or {}).get('completed')),
               status=((e.get('status') or {}).get('type') or {}).get('name'))
        for c in cs:
            if c.get('homeAway') in ('home','away'):
                g[c['homeAway']]=dict(team_info(c.get('team')),score=num(c.get('score')))
        if 'home' in g and 'away' in g:out.append(g)
    return out

def compact_box(d,sport):
    if not isinstance(d,dict) or not isinstance(d.get('boxscore'),dict):return None
    h=d.get('header') or {}
    comp=(h.get('competitions') or [{}])[0]
    status=(comp.get('status') or {})
    typ=status.get('type') or {}
    g=dict(id=str(h.get('id') or comp.get('id') or ''),sport=sport,start=comp.get('date'),
           final=bool(typ.get('completed')),period=status.get('period'),players=[])
    for c in comp.get('competitors') or []:
        if c.get('homeAway') in ('home','away'):
            g[c['homeAway']]=dict(team_info(c.get('team')),score=num(c.get('score')),
                lines=[num(x.get('value',x.get('displayValue'))) for x in c.get('linescores') or []])
    for t in d['boxscore'].get('players') or []:
        tm=(t.get('team') or {}).get('abbreviation')
        players={}
        for c in t.get('statistics') or []:
            labels=c.get('labels') or c.get('keys') or []
            cat=c.get('name') or ''
            for a in c.get('athletes') or []:
                ath=a.get('athlete') or {}
                pid=str(ath.get('id') or norm(ath.get('displayName')))
                p=players.setdefault(pid,dict(id=pid,name=ath.get('displayName') or ath.get('fullName'),
                    team=tm,jersey=str(ath.get('jersey') or ''),dnp=bool(a.get('didNotPlay')),
                    reason=a.get('reason'),starter=a.get('starter'),cats={}))
                vals=a.get('stats') or []
                if vals:p['cats'][cat]=dict(zip(labels,vals))
        for p in players.values():
            p['stats']=derive(p,sport)
            cats=p.pop('cats')
            flat={}
            for c in cats.values():flat.update(c)
            if sport in ('nba','ncaab','ncaawb'):
                p['minutes']=minutes(flat.get('MIN'))
                p['fouls']=num(flat.get('PF'))
                p['threes_attempted']=attempted(flat.get('3PT'))
                p['fga']=attempted(flat.get('FG'))
                p['fta']=attempted(flat.get('FT'))
                if not cats and not p['dnp']:p['dnp']=True
            elif sport=='nhl':
                p['minutes']=minutes(flat.get('TOI'))
                if 'goalies' in cats:
                    p['goalie']=True
                    p['save_pct']=num(flat.get('SV%'))
                    p['goals_against']=num(flat.get('GA'))
            g['players'].append(p)
    # Preserve first-quarter scoring only when full play-by-play is available.
    plays=d.get('plays') or []
    if sport=='nba' and plays and g['final']:
        q={}
        for pl in plays:
            if (pl.get('period') or {}).get('number')!=1:continue
            parts=pl.get('participants') or []
            if not parts:continue
            pid=str((parts[0].get('athlete') or {}).get('id'))
            z=q.setdefault(pid,dict(points=0,rebounds=0))
            if pl.get('scoringPlay'):z['points']+=num(pl.get('scoreValue')) or 0
            if (pl.get('type') or {}).get('text') in ('Offensive Rebound','Defensive Rebound'):
                z['rebounds']+=1
        g['q1']=q
    g['officials']=[o.get('displayName') or o.get('fullName') for o in ((d.get('gameInfo') or {}).get('officials') or []) if isinstance(o,dict)]
    return g

def derive(p,sport):
    cats=p['cats'];out={}
    def put(k,v):
        if v is not None:out[k]=v
    if sport in ('nba','ncaab','ncaawb'):
        f={}
        for c in cats.values():f.update(c)
        for k,l in [('points','PTS'),('rebounds','REB'),('assists','AST'),('steals','STL'),('blocks','BLK')]:
            put(k,num(f.get(l)))
        put('threes',made(f.get('3PT')))
        combos={'points_rebounds_assists':('points','rebounds','assists'),'points_rebounds':('points','rebounds'),
                'points_assists':('points','assists'),'rebounds_assists':('rebounds','assists'),'blocks_steals':('blocks','steals')}
        for k,vs in combos.items():
            if all(v in out for v in vs):out[k]=sum(out[v] for v in vs)
        five=('points','rebounds','assists','steals','blocks')
        if all(v in out for v in five):
            n=sum(out[v]>=10 for v in five)
            out['double_double']=int(n>=2);out['triple_double']=int(n>=3)
    elif sport=='nhl':
        f={}
        for c in cats.values():f.update(c)
        put('goals',num(f.get('G')));put('assists',num(f.get('A')))
        if 'goals' in out and 'assists' in out:out['points']=out['goals']+out['assists']
        put('shots_on_goal',first(num(f.get('S')),num(f.get('SOG'))))
        put('blocks',num(f.get('BS')))
        if 'goalies' in cats:put('saves',num(cats['goalies'].get('SV')))
    elif sport in ('nfl','ncaaf','cfb'):
        def get(c,l):return num((cats.get(c) or {}).get(l))
        for k,c,l in [('receptions','receiving','REC'),('reception_yds','receiving','YDS'),('rush_yds','rushing','YDS'),
                      ('pass_yds','passing','YDS'),('pass_tds','passing','TD'),('rush_tds','rushing','TD'),
                      ('rec_tds','receiving','TD'),('sacks','defensive','SACKS'),('pass_int','passing','INT')]:
            put(k,get(c,l))
        ca=(cats.get('passing') or {}).get('C/ATT')
        if ca and '/' in str(ca):put('pass_comp',num(str(ca).split('/')[0]))
        # A participating football player omitted from a category recorded zero in that category.
        if cats and not p['dnp']:
            for k,c in [('receptions','receiving'),('reception_yds','receiving'),('rush_yds','rushing'),
                        ('rush_tds','rushing'),('rec_tds','receiving'),('sacks','defensive')]:
                if k not in out and c not in cats:out[k]=0.0
            out['anytime_td']=sum(get(c,'TD') or 0 for c in ('rushing','receiving','kickReturns','puntReturns','defensive','interceptions'))
            out['rush_rec_yds']=out.get('rush_yds',0)+out.get('reception_yds',0)
            if 'pass_yds' in out:out['pass_rush_yds']=out['pass_yds']+out.get('rush_yds',0)
    return out

class Sports:
    def __init__(self,online=True):
        self.online=online
        self.mem={}
        self.network_calls=0
        self.failures=[]
        self.dir=CACHE+'sports/'
        os.makedirs(self.dir,exist_ok=True)

    def _read(self,p):
        try:
            with gzip.open(p,'rt') as f:return json.load(f)
        except (OSError,ValueError,EOFError):return None

    def _save(self,p,x):
        tmp=p+f'.tmp.{os.getpid()}.{threading_id()}'
        with gzip.open(tmp,'wt') as f:json.dump(x,f,separators=(',',':'))
        os.replace(tmp,p)

    def _http(self,url):
        if not self.online:return None
        for i in range(2):
            try:
                self.network_calls+=1
                req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (loss-autopsy research; read-only)'})
                with urllib.request.urlopen(req,timeout=15) as r:return json.loads(r.read().decode())
            except Exception as e:
                err=type(e).__name__
                if isinstance(e,urllib.error.HTTPError) and e.code in (400,401,403,404):break
                time.sleep(.3)
        self.failures.append(dict(url=url,error=err))
        return None

    def _legacy(self,url):
        p=LA+'cache/'+hashlib.sha1(url.encode()).hexdigest()[:20]+'.json'
        if os.path.exists(p):return read_json(p)
        return None

    def scoreboard(self,sport,date):
        sport={'cfb':'ncaaf','cbb':'ncaab'}.get(sport,sport)
        if sport not in SPORTS or not date:return []
        key=('sb',sport,date)
        if key in self.mem:return self.mem[key]
        p=self.dir+f'sb_{sport}_{date}.json.gz'
        cached=self._read(p)
        if cached is not None:
            gs=cached['games']
            final=all(g['final'] or g.get('status') in ('STATUS_POSTPONED','STATUS_CANCELED') for g in gs)
            past=date<today()
            fresh=time.time()-cached.get('fetched',0)<1800
            if (final and (gs or past)) or fresh or not self.online:
                self.mem[key]=gs;return gs
        ymd=date.replace('-','')
        extra='&groups=50&limit=400' if sport=='ncaab' else '&groups=80&limit=400' if sport=='ncaaf' else ''
        url=f'{ESPN}{SPORTS[sport]}/scoreboard?dates={ymd}{extra}'
        gs=None;src=None
        for local in (ROOT+f'research/dabble_tracking/boxes/sb_{sport}_{ymd}.json',):
            if os.path.exists(local):
                z=compact_scoreboard(read_json(local,{}))
                if z and all(g['final'] for g in z):gs=z;src=rel(local)
        if gs is None:
            legacy=self._legacy(url)
            if legacy:
                z=compact_scoreboard(legacy)
                if z and all(g['final'] for g in z):gs=z;src='legacy_cache'
        if gs is None:
            d=self._http(url)
            if d is not None:gs=compact_scoreboard(d);src=url
        if gs is None:
            gs=cached['games'] if cached else []
        else:
            self._save(p,dict(games=gs,fetched=time.time(),source=src))
        self.mem[key]=gs
        return gs

    def box(self,sport,eid,need_q1=False):
        sport={'cfb':'ncaaf','cbb':'ncaab'}.get(sport,sport)
        if sport not in SPORTS or not eid:return None
        eid=str(eid)
        key=('box',sport,eid)
        if key in self.mem and (not need_q1 or (self.mem[key] or {}).get('q1') is not None):
            return self.mem[key]
        p=self.dir+f'box_v2_{sport}_{eid}.json.gz'
        cached=self._read(p)
        if cached and cached.get('final') and (not need_q1 or cached.get('q1') is not None or cached.get('q1_checked')):
            self.mem[key]=cached;return cached
        if cached and not cached.get('final') and (not self.online or time.time()-cached.get('_fetched',0)<1800):
            self.mem[key]=cached;return cached
        url=f'{ESPN}{SPORTS[sport]}/summary?event={eid}'
        best=cached
        if not need_q1:
            for local in (ROOT+f'research/dabble_tracking/evidence/{sport}_{eid}.json',
                          ROOT+f'research/dabble_tracking/boxes/{sport}_{eid}.json'):
                if os.path.exists(local):
                    z=compact_box(read_json(local),sport)
                    if z and z['final'] and z['players']:
                        best=z;best['source']=rel(local);break
            if best is None or not best.get('final'):
                z=compact_box(self._legacy(url),sport)
                if z and z['final'] and z['players']:best=z;best['source']='legacy_cache'
        else:
            local=ROOT+f'research/dabble_tracking/boxes/{sport}_{eid}.json'
            if os.path.exists(local):
                z=compact_box(read_json(local),sport)
                if z and z.get('q1') is not None:best=z;best['source']=rel(local)
        if best is None or not best.get('final') or (need_q1 and best.get('q1') is None):
            d=self._http(url)
            z=compact_box(d,sport) if d else None
            if z:
                best=z;best['source']=url
                if need_q1:best['q1_checked']=True
        if best:
            best['_fetched']=time.time()
            self._save(p,best)
        self.mem[key]=best
        return best

    def prefetch_scoreboards(self,pairs):
        pairs=sorted(set((s,d) for s,d in pairs if s in SPORTS and d))
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(lambda x:self.scoreboard(*x),pairs))

    def prefetch_boxes(self,pairs):
        pairs=sorted(set((s,str(e)) for s,e in pairs if s in SPORTS and e))
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(lambda x:self.box(*x),pairs))

    def find_code(self,sport,date,code):
        for g in self.scoreboard(sport,date):
            a,h=g['away'].get('abbrev'),g['home'].get('abbrev')
            if code in {x+y for x in team_variants(a) for y in team_variants(h)}:return g
        return None

def threading_id():
    import threading
    return threading.get_ident()

def find_player(g,name=None,team_code=None,segment=None):
    if not g:return None
    ps=g.get('players') or []
    if name:
        n=norm(name)
        exact=[p for p in ps if norm(p['name'])==n]
        if len(exact)==1:return exact[0]
        if len(exact)>1 and team_code:
            z=[p for p in exact if team(p['team'])==team(team_code)]
            if len(z)==1:return z[0]
    if segment:
        # Kalshi player segment: TEAM + first initial + last name + jersey.
        teams=sorted({p['team'] for p in ps if p.get('team')},key=len,reverse=True)
        cands=[]
        for p in ps:
            for tv in team_variants(p.get('team')):
                if not segment.startswith(tv):continue
                rest=segment[len(tv):]
                parts=str(p['name'] or '').split()
                if not parts:continue
                initial=norm(parts[0])[:1].upper()
                last=norm(' '.join(parts[1:])).upper()
                full=norm(p['name']).upper()
                r=re.sub(r'\d+$','',rest).upper()
                if r and (r==initial+last or r==full or (len(parts)>1 and r==initial+norm(parts[-1]).upper())):
                    cands.append(p);break
        if len(cands)==1:return cands[0]
    return None

K2D={
 'PTS':'points','REB':'rebounds','AST':'assists','3PM':'threes','PRA':'points_rebounds_assists',
 'STL':'steals','BLK':'blocks','STL+BLK':'blocks_steals','GOALS':'goals','SOG':'shots_on_goal','SAVES':'saves',
 'TD':'anytime_td','REC':'receptions','RECYDS':'reception_yds','RSHYDS':'rush_yds','PASSYDS':'pass_yds',
 'PASSTDS':'pass_tds','RRYDS':'rush_rec_yds','DOUBLE_DOUBLE':'double_double','PASSCOMP':'pass_comp','PASSINT':'pass_int'}

def kalshi_box(g,l):
    """Extract actual value and context for a Kalshi leg from a final game."""
    if not g or not g.get('final'):return {}
    p=parse(l['ticker']);m=p['market']
    out={}
    a,h=g.get('away') or {},g.get('home') or {}
    if a.get('score') is not None and h.get('score') is not None:
        out['final']=f"{a.get('abbrev')} {a['score']:g} {h.get('abbrev')} {h['score']:g}"
        out['game_margin_abs']=abs(a['score']-h['score'])
    out['tip']=g.get('start')
    actual=None
    if is_game_market(m):
        if m.startswith('1H') or m.startswith('1Q'):
            n=2 if m.startswith('1H') else 1
            # College basketball halves are two periods; other sports use quarters.
            if l['sport'] in ('ncaab','ncaawb') and m.startswith('1H'):n=1
            al,hl=a.get('lines') or [],h.get('lines') or []
            if len(al)<n or len(hl)<n or any(x is None for x in al[:n]+hl[:n]):return out
            av,hv=sum(al[:n]),sum(hl[:n])
        else:av,hv=a.get('score'),h.get('score')
        if av is None or hv is None:return out
        if m.endswith('TOTAL') and m!='TEAMTOTAL':actual=av+hv
        else:
            sel=p['selection']
            if sel in team_variants(a.get('abbrev')):own,opp=av,hv
            elif sel in team_variants(h.get('abbrev')):own,opp=hv,av
            else:return out
            actual=own if m=='TEAMTOTAL' else own-opp
    else:
        pl=find_player(g,l.get('player'),l.get('team'),p['selection'])
        if pl:
            out.update(player=pl['name'],minutes=pl.get('minutes'),dnp=pl.get('dnp',False),
                       dnp_reason=pl.get('reason') if pl.get('dnp') else None,fouls=pl.get('fouls'),
                       threes_attempted=pl.get('threes_attempted'))
            if not pl.get('dnp'):actual=pl['stats'].get(K2D.get(m,''))
    if actual is not None:out['actual']=actual
    if l['sport']=='nhl':
        goalies=[dict(name=x['name'],team=x['team'],save_pct=x.get('save_pct'),goals_against=x.get('goals_against'))
                 for x in g.get('players',[]) if x.get('goalie') and (x.get('minutes') or 0)>0]
        if goalies:out['goalies']=goalies
    if l['sport']=='nba':
        fga=sum(x.get('fga') or 0 for x in g.get('players',[]))
        fta=sum(x.get('fta') or 0 for x in g.get('players',[]))
        if fga:out['game_fga']=fga;out['game_fta']=fta
    return out
