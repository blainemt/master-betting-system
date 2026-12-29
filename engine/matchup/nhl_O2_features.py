"""O2 offline NHL opportunity/quality interactions. No production hook; default OFF.

Only prior PT-date records enter features. Final-box starter identities belong to
explicit oracle sensitivity, never projected starter/availability certification.
"""
import math
import os
from collections import defaultdict, Counter
from datetime import date, datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
NAMES=('goalie_sv','goalie_xg','goalie_workload','pk_efficiency','penalty_points','penalty_shots',
       'danger_quality','finishing_residual','quality_goalie','rink_shots','travel_points','travel_shots',
       'oracle_goalie_sv','oracle_goalie_xg')
FLAGS={k:'NHL_MATCHUP_O2_'+k.upper() for k in NAMES}

def ptday(game):
    return datetime.fromisoformat(game['startTimeUTC'].replace('Z','+00:00')).astimezone(PT).date().isoformat()

def clock(play):
    p=play.get('periodDescriptor',{}).get('number',1)
    t=play.get('timeInPeriod','0:00').split(':')
    return (p-1)*1200+int(t[0])*60+int(t[1])

def shots(game):
    """Located on-target shots; no shootout/empty-net shots in xG training."""
    roster={r['playerId']:(r['teamId'],'D' if r['positionCode']=='D' else 'F') for r in game.get('rosterSpots',[]) if r.get('positionCode')!='G'}
    previous=None
    for play in game.get('plays',[]):
        if play.get('periodDescriptor',{}).get('periodType')=='SO':continue
        typ=play.get('typeDescKey');d=(play.get('details') or {})
        if typ not in ('goal','shot-on-goal'):continue
        pid=d.get('shootingPlayerId',d.get('scoringPlayerId'))
        if pid not in roster:continue
        team,pos=roster[pid];code=str(play.get('situationCode',''));now=clock(play)
        reb=bool(previous and previous[0]==team and 0<=now-previous[1]<=3)
        previous=(team,now)
        if not d.get('goalieInNetId') or 'xCoord' not in d or 'yCoord' not in d:continue
        # zoneCode avoids reflecting defensive-zone long shots toward the near net.
        x=abs(float(d['xCoord']));dx=89-x if d.get('zoneCode','O')=='O' else 89+x
        y=abs(float(d['yCoord']));dist=math.hypot(dx,y);angle=math.degrees(math.atan2(y,max(dx,.01)))
        home=team==game['homeTeam']['id'];pp=False
        if len(code)==4 and code.isdigit():
            a,h=int(code[1]),int(code[2]);pp=h>a if home else a>h
        key=(sum(dist>=v for v in (15,30,50)),sum(angle>=v for v in (30,60)),int(pp),d.get('shotType','unknown'),int(reb))
        yield dict(pid=pid,pos=pos,team=team,goalie=d['goalieInNetId'],goal=int(typ=='goal'),pp=int(pp),key=key)

class XG:
    """Hierarchical beta-binomial on-target chance model, frozen earlier fit."""
    def __init__(self):self.cells=defaultdict(lambda:[0,0]);self.parents=defaultdict(lambda:[0,0]);self.total=[0,0];self.max_date='1900-01-01'
    def fit_game(self,game):
        day=ptday(game)
        if day>='2025-07-01':raise ValueError('xG fit cutoff violation')
        for s in shots(game):
            k=s['key'];self.total[0]+=s['goal'];self.total[1]+=1
            for a in (self.cells[k],self.parents[k[:3]]):a[0]+=s['goal'];a[1]+=1
        self.max_date=max(day,self.max_date)
    def predict(self,key):
        league=(self.total[0]+10)/(self.total[1]+100)
        g,n=self.parents[key[:3]];parent=(g+200*league)/(n+200)
        g,n=self.cells[key];return min(.6,max(.005,(g+100*parent)/(n+100)))
    def serial(self):return dict(max_date=self.max_date,total=self.total,cells=[(list(k),v) for k,v in sorted(self.cells.items())],parents=[(list(k),v) for k,v in sorted(self.parents.items())])

def extract(game,xg):
    ab={game[s]['id']:game[s]['abbrev'] for s in ('homeTeam','awayTeam')}
    roster={r['playerId']:r['teamId'] for r in game.get('rosterSpots',[])}
    counts=defaultdict(Counter);players=defaultdict(Counter);goalies=defaultdict(Counter)
    for s in shots(game):
        tm=ab[s['team']];opp=next(v for k,v in ab.items() if k!=s['team']);p=xg.predict(s['key'])
        for c in (players[(s['pid'],s['pos'])],counts[tm]):
            c['shots']+=1;c['goals']+=s['goal'];c['xg']+=p;c['ppshots']+=s['pp']
        goalies[s['goalie']]['shots']+=1;goalies[s['goalie']]['goals']+=s['goal'];goalies[s['goalie']]['xg']+=p
        if s['pp']:counts[opp]['pkshots']+=1;counts[opp]['pkgoals']+=s['goal']
    for play in game.get('plays',[]):
        if play.get('periodDescriptor',{}).get('periodType')=='SO':continue
        typ=play.get('typeDescKey');d=(play.get('details') or {});owner=d.get('eventOwnerTeamId')
        if owner not in ab:continue
        tm=ab[owner];opp=next(v for k,v in ab.items() if k!=owner)
        if typ=='penalty' and d.get('typeCode') in ('MIN','BEN'):
            # Counts minor calls (not guaranteed power plays: coincidentals exist).
            units=min(2,max(0,float(d.get('duration',2))/2));counts[tm]['taken']+=units;counts[opp]['drawn']+=units
        if typ=='hit':counts[ab.get(roster.get(d.get('hittingPlayerId')),tm)]['hits']+=1
        if typ=='blocked-shot' and roster.get(d.get('blockingPlayerId')) in ab:counts[ab[roster[d['blockingPlayerId']]]]['blocks']+=1
    return dict(gid=game['id'],date=ptday(game),venue=game['homeTeam']['abbrev'],
                teams={k:dict(v) for k,v in counts.items()},
                players=[dict(pid=k[0],pos=k[1],**v) for k,v in players.items()],
                goalies={str(k):dict(v) for k,v in goalies.items()})

def weight(day,cut,half=60):return 2**(-(date.fromisoformat(cut)-date.fromisoformat(day)).days/half)
def sumrows(rows,cut,half=60):
    out=Counter()
    for r in rows:
        if r['date']>=cut:continue
        w=weight(r['date'],cut,half)
        for k,v in r.items():
            if isinstance(v,(int,float)) and k not in ('pid','gid'):out[k]+=w*v
        out['games']+=w
    return out

class State:
    def __init__(self):
        self.players=defaultdict(list);self.teams=defaultdict(list);self.goalies=defaultdict(list)
        self.boxteams=defaultdict(list);self.boxplayers=defaultdict(list);self.boxgoalies=defaultdict(list);self.rinks=defaultdict(list)
        self.pbp_dates=[];self.cache={}
    def add_pbp(self,r):
        self.pbp_dates.append(r['date']);self.cache.clear()
        for p in r['players']:self.players[p['pid']].append(dict(p,date=r['date']))
        for t,p in r['teams'].items():self.teams[t].append(dict(p,date=r['date']))
        for g,p in r['goalies'].items():self.goalies[int(g)].append(dict(p,date=r['date']))
        self.rinks[r['venue']].append(r)
    def add_box(self,game):
        day=ptday(game);venue=game['homeTeam']['abbrev'];self.cache.clear()
        for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
            tm=game[side]['abbrev'];opp=game[other]['abbrev']
            gs=game['playerByGameStats'][side].get('goalies',[])
            starter=next((g['playerId'] for g in gs if g.get('starter') is True),None)
            self.boxteams[tm].append(dict(date=day,venue=venue,starter=starter,shots=game[side].get('sog',0),allowed=game[other].get('sog',0)))
            for g in gs:
                try:
                    sv,sa=map(int,g.get('saveShotsAgainst','0/0').split('/'))
                    sv=g.get('saves',sv);sa=g.get('shotsAgainst',sa)
                except (TypeError,ValueError):continue
                if sa>0:self.boxgoalies[g['playerId']].append(dict(date=day,shots=sa,goals=sa-sv))
            for group in ('forwards','defense'):
                for p in game['playerByGameStats'][side].get(group,[]):
                    t=p.get('toi','0:00').split(':');toi=int(t[0])+int(t[1])/60
                    if toi>0:self.boxplayers[p['playerId']].append(dict(date=day,toi=toi,goals=p.get('goals',0),points=p.get('goals',0)+p.get('assists',0)))
    def _pooled(self,cut):
        if cut not in self.cache:
            league=Counter();pos=defaultdict(Counter)
            for hh in self.teams.values():league.update(sumrows(hh,cut))
            for hh in self.players.values():
                if hh:
                    prior=[r for r in hh if r['date']<cut]
                    if prior:pos[prior[-1]['pos']].update(sumrows(prior,cut))
            for hh in self.boxgoalies.values():
                g=sumrows(hh,cut,90);league['boxgoals']+=g['goals'];league['boxshots']+=g['shots']
            self.cache[cut]=(league,pos)
        return self.cache[cut]
    def features(self,pid,pos,team,opp,home,cut,oracle=None,travel=None):
        league,positions=self._pooled(cut);own=sumrows(self.players[pid],cut);op=sumrows(self.teams[opp],cut);tm=sumrows(self.teams[team],cut)
        ph=sumrows(self.boxplayers[pid],cut);goalshare=(ph['goals']+2)/(ph['points']+5)
        league_con=(league['goals']+10)/(league['shots']+100)
        box_con=(league['boxgoals']+10)/(league['boxshots']+100)
        league_pk=(league['pkgoals']+30)/(league['pkshots']+200)
        pp=(own['ppshots']+10)/(own['shots']+50)
        # Only prior starts in the opponent team; no target box roster membership.
        hist=sorted((r for r in self.boxteams[opp] if r['date']<cut),key=lambda r:r['date'])[-20:]
        mix=Counter()
        for h in hist:
            if h['starter'] is not None:mix[h['starter']]+=weight(h['date'],cut,30)
        total=sum(mix.values());mix={g:w/total for g,w in mix.items()} if total else {}
        def goalie(g):
            a=sumrows(self.goalies[g],cut,90)
            b=sumrows(self.boxgoalies[g],cut,90)
            sv=(b['goals']+400*box_con)/(b['shots']+400)/box_con
            gx=1+(a['goals']-a['xg'])/(400*league_con+a['xg'])
            return sv,max(.05,gx)
        sv=sum(w*goalie(g)[0] for g,w in mix.items()) if mix else 1.
        gx=sum(w*goalie(g)[1] for g,w in mix.items()) if mix else 1.
        b2b=sum(w for g,w in mix.items() if any(h['starter']==g and (date.fromisoformat(cut)-date.fromisoformat(h['date'])).days==1 for h in hist))
        backup=1-max(mix.values()) if mix else 0
        pk=(op['pkgoals']+200*league_pk)/(op['pkshots']+200)/league_pk
        lr=(league['drawn']+60)/(league['games']+20)
        draw=(tm['drawn']+20*lr)/(tm['games']+20)/lr
        take=(op['taken']+20*lr)/(op['games']+20)/lr
        opportunity=math.sqrt(draw*take)
        base=positions[pos];quality_prior=(base['xg']+10)/(base['shots']+100)
        quality=(own['xg']+100*quality_prior)/(own['shots']+100)/quality_prior
        finishing=1+(own['goals']-own['xg'])/(500*league_con+own['xg'])
        venue=team if home else opp;num=den=0
        for r in self.rinks[venue]:
            if r['date']>=cut:continue
            w=weight(r['date'],cut)
            for t,c in r['teams'].items():
                before=[v for v in self.boxteams[t] if v['date']<r['date']][-20:]
                other=next((club for club in r['teams'] if club!=t),None)
                opponents=[v for v in self.boxteams[other] if v['date']<r['date']][-20:] if other else []
                sf=(sum(x['shots'] for x in before)+600)/(len(before)+20)
                sa=(sum(x['allowed'] for x in opponents)+600)/(len(opponents)+20)
                expected=(sf+sa)/2
                # official all on-target count is supplied below when present;
                # fallback located counts would confound coordinate missingness.
                actual=c.get('official_shots')
                if actual is not None:num+=w*actual;den+=w*expected
        rink=(num+40*30)/(den+40*30)
        logtravel=0.;travel_receipt={}
        ownhist=sorted((r for r in self.boxteams[team] if r['date']<cut),key=lambda r:r['date'])
        if ownhist and travel:
            previous=ownhist[-1];dist,zones,missing=travel(previous['venue'],venue)
            btb=(date.fromisoformat(cut)-date.fromisoformat(previous['date'])).days==1
            # travel() returns eastward zones only; coordinates wrapper provides abs.
            alt=1609 if venue=='COL' else 1288 if venue=='UTA' else 0
            toi=(ph['toi']+5*16)/(ph['games']+5)
            logtravel=-.015*btb*min(dist/1500,2)*(1+abs(zones)/3)*(1+alt/1600)*min(1.5,max(.5,toi/16)) if not missing else 0.
            travel_receipt=dict(previous_date=previous['date'],previous_venue=previous['venue'],distance=dist,zones=zones,altitude=alt,b2b=btb)
        asof=max([r['date'] for hh in (self.boxteams[team],self.boxteams[opp],self.players[pid]) for r in hh if r['date']<cut]+['1900-01-01'])
        osv,ogx=goalie(oracle) if oracle is not None else (1.,1.)
        return dict(goalie_sv=sv**goalshare,goalie_xg=gx**goalshare,
                    goalie_workload=(1+.02*b2b*(1+backup))**goalshare,
                    pk_efficiency=pk**pp,penalty_points=opportunity**pp,penalty_shots=opportunity**pp,
                    danger_quality=quality**goalshare,finishing_residual=max(.05,finishing)**goalshare,
                    quality_goalie=(quality*gx)**goalshare,rink_shots=rink,
                    travel_points=math.exp(logtravel),travel_shots=math.exp(logtravel),
                    oracle_goalie_sv=osv**goalshare,oracle_goalie_xg=ogx**goalshare,
                    asof=asof,pbp_asof=max((d for d in self.pbp_dates if d<cut),default='1900-01-01'),
                    projected_goalies=mix,backup_share=backup,goalie_b2b_share=b2b,goalshare=goalshare,ppshare=pp,
                    travel=travel_receipt,known_starter=False)

def multiplier(f,name,force=False):
    if not force and os.getenv(FLAGS[name],'0').lower() not in ('1','true','yes'):return 1.
    return min(1.15,max(.85,math.exp(.25*math.log(max(f[name],1e-9)))))

def confirmed_starter(receipts,event_id,team,issued_at,start_utc):
    """Select a captured confirmed goalie without inferring native player ID.

    Caller must separately resolve ESPN/native event and exact goalie ID; this
    receipt helper never upgrades projected to confirmed or fills missing times.
    """
    def instant(v):
        d=datetime.fromisoformat(str(v).replace('Z','+00:00'))
        if d.tzinfo is None:raise ValueError('timezone required')
        return d
    try:issued=instant(issued_at);start=instant(start_utc)
    except (TypeError,ValueError):return None
    if issued>=start:return None
    valid=[]
    for r in receipts:
        if str(r.get('event_id'))!=str(event_id) or r.get('team')!=team or r.get('market')!='starting_goalie':continue
        if r.get('status')!='confirmed' or r.get('pregame') is not True or not r.get('receipt_sha256'):continue
        try:fetched=instant(r.get('fetched_at'));source_start=instant(r.get('start_utc'))
        except (TypeError,ValueError):continue
        if fetched<=issued and fetched<start and source_start==start:valid.append(r)
    if not valid:return None
    latest=max(instant(r['fetched_at']) for r in valid);rows=[r for r in valid if instant(r['fetched_at'])==latest]
    if len({r.get('player') for r in rows})!=1:return None
    return dict(rows[0],native_player_id=None,identity_join_required=True)

def rink_count_multiplier(ratio,stat,force=False):
    if not force and os.getenv('NHL_MATCHUP_O2_RINK_COUNT_'+stat.upper(),'0').lower() not in ('1','true','yes'):return 1.
    return min(1.15,max(.85,max(ratio,1e-9)**.25))
