"""Read-only R2 reconstruction. No network or production-model imports."""
import csv
import json
import math
from collections import defaultdict
from datetime import date
import numpy as np
from odds_hist.eval import outcomes, norm, STATS, utc
from .context import season


def minutes(v):
    a=str(v).split(':')
    return float(a[0])+float(a[1])/60 if len(a)==2 else float(v)


def position(p,lg):
    if lg=='nba':return next((v for v in ('C','G','F') if v in p),None)
    if lg=='nhl':return 'W' if p in ('LW','RW','L','R','W') else p if p in ('C','D') else None
    return p if p in ('WR','TE','RB','QB') else None


def load(root,lg):
    """Complete boxes supply team denominators; missing fields stay missing."""
    actual={(r['gid'],r['pid']):dict(r) for r in outcomes(root,lg)}
    games={};meta={};schedule_games={};all_carries=defaultdict(float)
    if lg=='nba':
        for p in sorted((root/'raw/nba_v2/scoreboard').glob('*.json')):
            for e in json.loads(p.read_text()).get('events',[]):
                c=e.get('competitions',[{}])[0];cs=c.get('competitors',[])
                if len(cs)!=2 or not c.get('status',e.get('status',{})).get('type',{}).get('completed'):continue
                try:
                    schedule_games[str(e['id'])]=dict(day=e['date'][:10],teams=[x['team']['abbreviation'] for x in cs],home=next(x['team']['abbreviation'] for x in cs if x.get('homeAway')=='home'),scores={x['team']['abbreviation']:float(x['score']) for x in cs},complete=False)
                except (KeyError,StopIteration,ValueError):continue
    elif lg=='nhl':
        for p in sorted((root/'raw/nhl_v2/schedule').glob('*.json')):
            for week in json.loads(p.read_text()).get('gameWeek',[]):
                for g in week.get('games',[]):
                    if g.get('gameState') not in ('OFF','FINAL'):continue
                    try:schedule_games[str(g['id'])]=dict(day=g['startTimeUTC'][:10],teams=[g[s]['abbrev'] for s in ('homeTeam','awayTeam')],home=g['homeTeam']['abbrev'],scores={g[s]['abbrev']:float(g[s]['score']) for s in ('homeTeam','awayTeam')},complete=False)
                    except (KeyError,ValueError):continue
    if lg=='nfl':
        schedule={r['game_id']:r for r in csv.DictReader((root/'raw/nfl_games.csv').open())}
        snaps=defaultdict(list)
        for p in sorted((root/'raw/nfl_v2').glob('snap_counts_*.csv')):
            for r in csv.DictReader(p.open()):
                try:snaps[r['game_id'],r['team'],norm(r['player'])].append(float(r['offense_pct']))
                except (ValueError,KeyError):pass
        for p in sorted((root/'raw').glob('nfl_week_*.csv')):
            for r in csv.DictReader(p.open()):
                k=(r['game_id'],r['player_id'])
                if k not in actual:continue
                try:all_carries[k[0],r['team']]+=float(r.get('carries') or 0)
                except ValueError:pass
                if position(r['position'],lg) is None:continue
                g=schedule.get(k[0]);team=r['team'];opp=r['opponent_team']
                if not g:continue
                ss=snaps.get((k[0],team,norm(r['player_display_name'])),[])
                def val(k):
                    try:return float(r[k])
                    except (ValueError,KeyError):return None
                meta[k]=dict(team=team,opp=opp,pos=position(r['position'],lg),exposure=ss[0] if ss and len(set(ss))==1 else None,target=val('target_share'),carries=val('carries'))
                games[k[0]]=dict(day=g['gameday'],teams=[g['home_team'],g['away_team']],home=g['home_team'],scores={g['home_team']:float(g['home_score'] or 'nan'),g['away_team']:float(g['away_score'] or 'nan')},complete=True)
    else:
        pp={}
        if lg=='nhl':
            for p in sorted((root/'raw/nhl_v2/complete_stats').glob('*timeonice*.json')):
                for r in json.loads(p.read_text()).get('data',[]):
                    if 'ppTimeOnIce' in r:pp[str(r['gameId']),str(r['playerId'])]=float(r['ppTimeOnIce'])/60
        seen=set()
        for folder in (lg+'_v2/box',lg+'_box'):
            for p in sorted((root/'raw'/folder).glob('*.json')):
                d=json.loads(p.read_text());gid=str(d['id'])
                if gid in seen:continue
                seen.add(gid)
                gm=dict(day=d.get('gameDate',d.get('date',''))[:10],teams=[],scores={},complete=True)
                if lg=='nba':
                    cs=d.get('header',{}).get('competitions',[{}])[0].get('competitors',[])
                    gm['home']=next((x['team']['abbreviation'] for x in cs if x.get('homeAway')=='home'),None)
                    gm['scores']={x['team']['abbreviation']:float(x['score']) for x in cs if str(x.get('score','')).isdigit()}
                    for t in d.get('players',[]):
                        team=t['team']['abbreviation'];gm['teams'].append(team)
                        for s in t.get('statistics',[])[:1]:
                            for a in s.get('athletes',[]):
                                k=gid,str(a.get('athlete',{}).get('id',''));v=dict(zip(s.get('keys',[]),a.get('stats',[])))
                                if k not in actual:continue
                                try:
                                    usage=float(v['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])+.44*float(v['freeThrowsMade-freeThrowsAttempted'].split('-')[1])+float(v['turnovers'])
                                    meta[k]=dict(team=team,pos=position(a['athlete'].get('position',{}).get('abbreviation',''),lg),exposure=minutes(v['minutes']),usage=usage,starter=float(bool(a.get('starter'))),orb=float(v['offensiveRebounds']))
                                except (KeyError,ValueError):gm['complete']=False
                else:
                    gm['arena']=d.get('venue',{}).get('default')
                    period=d.get('gameOutcome',{}).get('lastPeriodType')
                    remaining=d.get('clock',{}).get('secondsRemaining')
                    gm['duration']=60 if period=='REG' else 65 if period=='SO' else 65-remaining/60 if period=='OT' and remaining is not None else None
                    gm['teams']=[d[s]['abbrev'] for s in ('homeTeam','awayTeam')];gm['home']=gm['teams'][0]
                    gm['scores']={d[s]['abbrev']:d[s].get('score',float('nan')) for s in ('homeTeam','awayTeam')}
                    for s in ('homeTeam','awayTeam'):
                        for group in ('forwards','defense'):
                            for a in d.get('playerByGameStats',{}).get(s,{}).get(group,[]):
                                k=gid,str(a['playerId'])
                                if k in actual:meta[k]=dict(team=d[s]['abbrev'],pos=position(a.get('position',''),lg),exposure=minutes(a['toi']),pp=pp.get(k))
                if len(gm['teams'])==2:
                    if gm.get('home') is None:gm['home']=schedule_games.get(gid,{}).get('home')
                    if len(gm['scores'])<2:gm['scores']=schedule_games.get(gid,{}).get('scores',gm['scores'])
                    games[gid]=gm
    for gid,g in schedule_games.items():games.setdefault(gid,g)
    records=[];bygame=defaultdict(list)
    for k,r in actual.items():
        if k not in meta or k[0] not in games:continue
        r.update(meta[k]);g=games[k[0]];r['date']=r['start'][:10];r['season']=season(r['date'],lg)
        r['opp']=next((t for t in g['teams'] if t!=r['team']),None)
        records.append(r);bygame[k[0]].append(r)
    teamgames=defaultdict(list)
    for gid,g in games.items():
        rr=bygame[gid]
        if not rr:
            for team in g['teams']:
                opp=next(t for t in g['teams'] if t!=team)
                teamgames[team].append(dict(gid=gid,date=g['day'],season=season(g['day'],lg),team=team,opp=opp,pace=None,complete=False,home=g.get('home'),arena=g.get('arena'),duration=None,margin=g['scores'].get(team,float('nan'))-g['scores'].get(opp,float('nan'))))
            continue
        complete=g['complete'] and all(r.get('pos') for r in rr)
        pace=None
        if lg=='nba' and complete:
            den=[sum(r['exposure'] for r in rr if r['team']==t)/5 for t in g['teams']]
            if all(x>0 for x in den):pace=float(np.mean([sum(r['usage']-r['orb'] for r in rr if r['team']==t)*48/d for t,d in zip(g['teams'],den)]))
        for team in g['teams']:
            own=[r for r in rr if r['team']==team];opp=next(t for t in g['teams'] if t!=team)
            tg=dict(gid=gid,date=min(r['date'] for r in rr),season=season(g['day'],lg),team=team,opp=opp,pace=pace,complete=complete,home=g.get('home'),margin=g['scores'].get(team,float('nan'))-g['scores'].get(opp,float('nan')))
            tg['arena']=g.get('arena');tg['duration']=g.get('duration')
            tg['totals']={stat:sum(r[stat] for r in own) for stat in STATS[lg].values()}
            tg['allowed']={(pos,stat):sum(r[stat] for r in rr if r['team']==opp and r['pos']==pos) for pos in ('G','F','C','W','D','WR','TE','RB','QB') for stat in STATS[lg].values()}
            tg['usage']=sum(r.get('usage',0) for r in own);tg['carries']=all_carries[gid,team] if lg=='nfl' else sum(r.get('carries') or 0 for r in own)
            tg['pp']=sum(r.get('pp') or 0 for r in own) if all(r.get('pp') is not None for r in own) else None
            teamgames[team].append(tg)
            for r in own:
                r['team_usage']=tg['usage'] if complete else None;r['team_carries']=tg['carries'];r['team_pp']=tg['pp']
    for a in teamgames.values():a.sort(key=lambda r:(r['date'],r['gid']))
    history=defaultdict(list)
    for r in sorted(records,key=lambda r:(r['date'],r['gid'])):history[r['pid']].append(r)
    return records,history,teamgames,games


def prior(rows,cutoff):return [r for r in rows if r['date']<cutoff]
def mean(h,k,n):
    v=[r.get(k) for r in h[-n:]]
    return float(np.mean(v)) if len(v)>=n and all(x is not None and math.isfinite(x) for x in v) else None
