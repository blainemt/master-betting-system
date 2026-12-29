"""Per-game NHL PBP/shift sufficient statistics (seconds, not minutes).

Situation codes are forward-held between events within a period. Unknown spans
are excluded, never silently called EV. Event ownership uses the shooter's
roster team (blocked-shot eventOwnerTeamId can identify the blocking team).
"""
import gzip
import hashlib
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import pandas as pd
from models.projection_v4.panels import ROOT

CACHE = ROOT / 'data/projection_cache/nhl_r2'
ATTEMPTS = {'shot-on-goal', 'missed-shot', 'blocked-shot', 'goal'}


def seconds(value):
    a = str(value or '0:00').split(':')
    return int(a[0])*60+int(a[1]) if len(a)==2 else int(float(a[0]))


def strength(code, home):
    s = str(code or '')
    if len(s)!=4 or not s.isdigit(): return 'unknown'
    ag, a, h, hg = map(int, s)
    if not ag or not hg: return 'empty'
    own, opp = (h,a) if home else (a,h)
    return 'ev' if own==opp else ('pp' if own>opp else 'sh')


def five(code):
    return str(code)=='1551'


def parse_game(game, shifts):
    gid=str(game['id']); home=str(game['homeTeam']['id']); away=str(game['awayTeam']['id'])
    teams={home:game['homeTeam']['abbrev'], away:game['awayTeam']['abbrev']}
    roster={str(p['playerId']):p for p in game.get('rosterSpots',[])}
    pos={p:('D' if r.get('positionCode')=='D' else 'F') for p,r in roster.items() if r.get('positionCode')!='G'}
    player={p:defaultdict(float, gid=gid,pid=p,team=teams.get(str(r['teamId']),''),position=pos[p]) for p,r in roster.items() if p in pos}
    team={t:defaultdict(float,gid=gid,team=abbr) for t,abbr in teams.items()}
    intervals=defaultdict(list)
    for s in shifts:
        p=str(s['playerId'])
        if s.get('typeCode')!=517 or p not in player or int(s['period'])>4: continue
        a,b=seconds(s['startTime']),seconds(s['endTime'])
        if b>a: intervals[int(s['period'])].append((a,b,p))
    events=defaultdict(list)
    for e in game.get('plays',[]):
        per=e.get('periodDescriptor') or {}; n=per.get('number',0)
        if n and n<=4 and per.get('periodType')!='SO': events[n].append(e)
    shared=defaultdict(float)
    for per in sorted(set(events)|set(intervals)):
        ev=sorted(events[per],key=lambda e:(seconds(e['timeInPeriod']),e.get('sortOrder') or 0))
        duration=max([1200 if per<=3 else 0]+[b for a,b,p in intervals[per]]+[seconds(e['timeInPeriod']) for e in ev])
        timeline={}
        for e in ev:
            if len(str(e.get('situationCode') or ''))==4: timeline[seconds(e['timeInPeriod'])]=str(e['situationCode'])
        bounds=sorted({0,duration,*timeline,*[x for a,b,p in intervals[per] for x in (a,b)]})
        changes=defaultdict(lambda:defaultdict(int))
        for lo,hi,p in intervals[per]:
            changes[lo][p]+=1;changes[hi][p]-=1
        counts=defaultdict(int);active=set();code=None
        for a,b in zip(bounds,bounds[1:]):
            code=timeline.get(a,code)
            for p,delta in changes[a].items():
                counts[p]+=delta
                if counts[p]>0:active.add(p)
                else:active.discard(p)
            for t in teams:
                st=strength(code,t==home)
                if five(code): team[t]['ev_seconds']+=b-a
                if st=='sh': team[t]['pk_seconds']+=b-a
                if code and st=='pp' and sorted(map(int,(code[1],code[2]))) in ([3,5],[4,5]):team[t]['pp_unit_seconds']+=b-a
            for p in active:
                t=str(roster[p]['teamId']);st=strength(code,t==home)
                player[p][st+'_seconds']+=b-a
                if five(code): player[p]['five_seconds']+=b-a
                if st=='pp' and sorted(map(int,(code[1],code[2]))) in ([3,5],[4,5]):player[p]['pp_unit_seconds']+=b-a
            if five(code):
                for p,q in combinations(sorted(active),2):
                    if roster[p]['teamId']==roster[q]['teamId']:shared[p,q]+=b-a
        for e in ev:
            typ=e.get('typeDescKey');d=e.get('details') or {};at=seconds(e['timeInPeriod']);code=e.get('situationCode')
            p=str(d.get('scoringPlayerId') if typ=='goal' else d.get('shootingPlayerId'))
            owner=str(roster.get(p,{}).get('teamId',d.get('eventOwnerTeamId')))
            if owner not in teams:continue
            st=strength(code,owner==home)
            if typ in ATTEMPTS and p in player:
                for suffix in ('','_'+st):
                    player[p]['icf'+suffix]+=1
                    if typ!='blocked-shot':player[p]['iff'+suffix]+=1
                    if typ in ('goal','shot-on-goal'):player[p]['sog'+suffix]+=1
                if typ=='goal':player[p]['goals']+=1
                against=away if owner==home else home
                phase='ev' if five(code) else ('pk' if st=='pp' else None)
                if phase:
                    team[against][f'{phase}_ca_{pos[p]}']+=1
                    if typ in ('goal','shot-on-goal'):team[against][f'{phase}_soga_{pos[p]}']+=1
            if typ=='goal':
                for key,stat in [('assist1PlayerId','primary_assists'),('assist2PlayerId','secondary_assists')]:
                    q=str(d.get(key))
                    if q in player:player[q][stat]+=1
            if five(code) and typ in ATTEMPTS:
                # At a shift boundary, credit the shift ending at the event.
                active={q for lo,hi,q in intervals[per] if lo<at<=hi or (at==0 and lo==0)}
                for q in active:
                    same=str(roster[q]['teamId'])==owner
                    player[q]['on_cf' if same else 'on_ca']+=1
                    if same and typ=='goal':player[q]['on_gf']+=1
    required=['ev_seconds','pp_seconds','sh_seconds','five_seconds','pp_unit_seconds','icf','iff','sog','goals','primary_assists','secondary_assists','on_cf','on_ca','on_gf']+[f'{s}_{st}' for s in ('icf','iff','sog') for st in ('ev','pp','sh')]
    for p,r in player.items():
        for k in required:r.setdefault(k,0.)
        den=team[str(roster[p]['teamId'])]['pp_unit_seconds'];r['pp_share']=r['pp_unit_seconds']/den if den else 0.
    for r in team.values():
        for k in ['ev_seconds','pk_seconds','pp_unit_seconds']+[f'{st}_{s}_{p}' for st in ('ev','pk') for s in ('ca','soga') for p in ('F','D')]:r.setdefault(k,0.)
    partners=[dict(gid=gid,pid=p,partner=q,seconds=s,position=pos[q]) for (a,b),s in shared.items() for p,q in ((a,b),(b,a))]
    return {'players':pd.DataFrame(list(player.values())), 'teams':pd.DataFrame(list(team.values())), 'partners':pd.DataFrame(partners), 'has_pbp':True, 'has_shifts':any(intervals.values())}


def load_game(gid, raw_root=None):
    root=raw_root or ROOT/'data/raw';paths=[root/f'nhl_pbp/{gid}.json.gz',root/f'nhl_shifts/{gid}.json.gz']
    if not paths[0].exists():return {'players':pd.DataFrame(),'teams':pd.DataFrame(),'partners':pd.DataFrame(),'has_pbp':False,'has_shifts':False}
    sig=hashlib.sha256((Path(__file__).read_text()+repr([(p.stat().st_size,p.stat().st_mtime_ns) if p.exists() else None for p in paths])).encode()).hexdigest()
    CACHE.mkdir(parents=True,exist_ok=True);dest=CACHE/f'{gid}.pkl'
    if dest.exists():
        stored=pd.read_pickle(dest)
        if stored.get('signature')==sig:return stored
    with gzip.open(paths[0],'rt') as f:game=json.load(f)
    shifts=[]
    if paths[1].exists():
        with gzip.open(paths[1],'rt') as f:shifts=json.load(f)
    result=parse_game(game,shifts);result['signature']=sig
    temp=dest.with_suffix('.tmp');pd.to_pickle(result,temp);temp.replace(dest)
    return result
