"""Date-batched state: features are constructed before any result on that date is added."""
from collections import defaultdict
import json
import math
import pickle
import numpy as np
import pandas as pd
from data import ROOT, RAW
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"market"))
STATS = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
DEFAULT = dict(points=.46, rebounds=.18, assists=.11, threes=.05)

def season(date):
    year = int(date[:4]) - (int(date[5:7]) < 8)
    return f'{year}-{str(year+1)[2:]}'

def number(v):
    try:
        if ':' in str(v):
            a,b = str(v).split(':'); return float(a) + float(b)/60
        return float(v)
    except (ValueError, TypeError): return 0.

def attempts(v):
    return number(str(v).split('-')[-1])

def schedules():
    events = {}
    for p in list((RAW / 'scoreboard').glob('*.json'))+list((RAW / 'scoreboard_updates').glob('*.json')):
        for e in json.loads(p.read_text()).get('events', []):
            if e.get('season', {}).get('type') == 2:
                c=e['competitions'][0]
                if c.get('type',{}).get('abbreviation')=='CC': continue
                if any(not 1<=int(x['team']['id'])<=30 for x in c['competitors']): continue
                events[e['id']] = e
    return events

def load_games():
    events = schedules(); games = {}
    paths = list((ROOT/'data/raw/nba_box').glob('*.json')) + list((RAW/'box').glob('*.json'))
    for p in paths:
        d = json.loads(p.read_text()); gid = str(d['id']); event = events.get(gid)
        if not event: continue  # regular season independently verified from schedule
        competition = event['competitions'][0]
        if not competition['status']['type'].get('completed'): continue
        competitors = competition['competitors']
        home = {c['team']['abbreviation']: int(c['homeAway']=='home') for c in competitors}
        teams = list(home)
        if len(teams)!=2: continue
        rows = []
        for t in d.get('players', []):
            team = t['team']['abbreviation']
            if team not in teams: continue
            for s in t.get('statistics', [])[:1]:
                keys = s.get('keys', [])
                for a in s.get('athletes', []):
                    if a.get('didNotPlay') or len(a.get('stats', []))!=len(keys): continue
                    v = dict(zip(keys,a['stats'])); mins = number(v.get('minutes'))
                    if mins<=0: continue
                    athlete = a['athlete']; pos = athlete.get('position',{}).get('abbreviation','F')
                    pos = 'C' if 'C' in pos else ('G' if 'G' in pos else 'F')
                    rows.append(dict(pid=str(athlete['id']), name=athlete['displayName'], team=team,
                        opponent=next(x for x in teams if x!=team), home=home[team], date=d['date'][:10], gid=gid,
                        minutes=mins, starter=int(a.get('starter', athlete.get('starter',False))), position=pos,
                        points=number(v.get('points')), rebounds=number(v.get('rebounds')), assists=number(v.get('assists')),
                        threes=number(str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0')).split('-')[0]),
                        three_attempts=attempts(v['threePointFieldGoalsMade-threePointFieldGoalsAttempted'])
                            if v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted') is not None else None,
                        fga=attempts(v.get('fieldGoalsMade-fieldGoalsAttempted','0-0')),
                        fta=attempts(v.get('freeThrowsMade-freeThrowsAttempted','0-0')),
                        turnovers=number(v.get('turnovers')), orb=number(v.get('offensiveRebounds'))))
        if rows: games[gid] = dict(date=d['date'][:10], gid=gid, rows=rows, teams=d.get('teams',[]))
    return sorted(games.values(), key=lambda g:(g['date'],g['gid']))

class State:
    def __init__(self):
        self.players=defaultdict(list); self.teams=defaultdict(list); self.defense=defaultdict(list)
        self.totals=defaultdict(float); self.last_date=None
    def make(self, pid, team, opponent, home, date):
        h = self.players[pid]; h10=h[-10:]; h25=h[-25:]
        league = {k:self.totals[k]/self.totals['minutes'] if self.totals['minutes'] else v for k,v in DEFAULT.items()}
        mins=sum(r['minutes'] for r in h25); n=len(h)
        pos = h[-1]['position'] if h else 'F'
        rest = min(60,(pd.Timestamp(date)-pd.Timestamp(h[-1]['date'])).days) if h else 60
        teamh=self.teams[team][-10:]; opph=self.teams[opponent][-10:]
        mean=lambda arr,key,default: float(np.mean([r[key] for r in arr])) if arr else default
        f=dict(history_n=min(n,100), home=float(home), rest_days=rest, back_to_back=float(rest==1),
               season_games=sum(season(r['date'])==season(date) for r in h),
               starter_rate=mean(h10,'starter',.3), starter_rate25=mean(h25,'starter',.3),
               team_pace=mean(teamh,'pace',100), opponent_pace=mean(opph,'pace',100),
               position_G=float(pos=='G'),position_C=float(pos=='C'),
               team_games_since_seen=sum(r['date']>h[-1]['date'] for r in self.teams[team]) if h else 30)
        for size in (3,5,10,25):
            hh=h[-size:]; mm=[r['minutes'] for r in hh]
            f[f'min_mean{size}']=float(np.mean(mm)) if mm else 12.
            ew=mm[0] if mm else 12.
            for value in mm[1:]: ew=2/(size+1)*value+(1-2/(size+1))*ew
            f[f'min_ewma{size}']=ew
        f['min_std10']=float(np.std([r['minutes'] for r in h10])) if h10 else 8.
        usage=sum(r['fga']+.44*r['fta']+r['turnovers'] for r in h25)
        team_usage=sum(r['team_usage'] for r in h25)
        f['usage_share25']=(usage+15)/(team_usage+150)
        for k in STATS.values():
            f[k+'_prior10']=mean(h10,k,12*league[k]); f[k+'_rate36']=(sum(r[k] for r in h25)+150*league[k])/(mins+150)*36
            f[k+'_rate36_5']=(sum(r[k] for r in h[-5:])+100*league[k])/(sum(r['minutes'] for r in h[-5:])+100)*36
            defense=self.defense[(opponent,pos)][-25:]
            # Position-group total allowed per possession; 500-possession league-centered shrinkage.
            f[k+'_opp_position']=(sum(r[k] for r in defense)+500*league[k]*.8)/(sum(r['poss'] for r in defense)+500)
            f[k+'_baseline']=f['min_mean10']*f[k+'_rate36']/36
        from p0 import nba_features
        for stat in ('points','rebounds','assists','threes','pra'): f.update(nba_features(h,stat))
        source=max([r['date'] for r in h]+[r['date'] for r in teamh+opph]+[self.last_date or '1900-01-01'])
        assert source < date, (source,date)
        return f, source
    def update(self, game):
        rows=game['rows']; teams=sorted({r['team'] for r in rows}); totals={}
        for t in teams:
            rr=[r for r in rows if r['team']==t]
            totals[t]={k:sum(r[k] for r in rr) for k in ('minutes','fga','fta','turnovers','orb')}
        if len(teams)!=2: return
        pace={}
        for t in teams:
            q=totals[t]; other=totals[next(x for x in teams if x!=t)]
            poss=.5*((q['fga']+.44*q['fta']-q['orb']+q['turnovers'])+(other['fga']+.44*other['fta']-other['orb']+other['turnovers']))
            # Use published historical team totals where available, otherwise summed player totals.
            published=next((x for x in game['teams'] if x.get('team',{}).get('abbreviation')==t),None)
            if published:
                vv={x['name']:x.get('displayValue') for x in published.get('statistics',[])}
                keys=('fieldGoalsMade-fieldGoalsAttempted','freeThrowsMade-freeThrowsAttempted','offensiveRebounds','turnovers')
                if all(k in vv for k in keys):
                    own=attempts(vv[keys[0]])+.44*attempts(vv[keys[1]])-number(vv[keys[2]])+number(vv[keys[3]])
                    poss=.5*(own+(other['fga']+.44*other['fta']-other['orb']+other['turnovers']))
            poss=max(poss,50); pace[t]=poss
            self.teams[t].append(dict(date=game['date'],pace=poss*240/max(q['minutes'],200)))
        for r in rows:
            r['team_usage']=totals[r['team']]['fga']+.44*totals[r['team']]['fta']+totals[r['team']]['turnovers']
            self.players[r['pid']].append(r)
            for k in list(STATS.values())+['minutes']: self.totals[k]+=r[k]
        for defense in teams:
            for pos in ('G','F','C'):
                rr=[r for r in rows if r['opponent']==defense and r['position']==pos]
                self.defense[(defense,pos)].append(dict(date=game['date'],poss=pace[defense],**{k:sum(r[k] for r in rr) for k in STATS.values()}))
        self.last_date=game['date']

def build(games, until=None, history_only=False):
    state=State(); records=[]; grouped=defaultdict(list)
    for g in games:
        if until is None or g['date']<until: grouped[g['date']].append(g)
    for date, daygames in sorted(grouped.items()):
        if history_only:
            for game in daygames: state.update(game)
            continue
        for game in daygames:
            for r in game['rows']:
                f,asof=state.make(r['pid'],r['team'],r['opponent'],r['home'],date)
                if len(state.players[r['pid']])>=3:
                    records.append(dict(**f, date=date, season=season(date), pid=r['pid'], gid=r['gid'], name=r['name'], team=r['team'],
                                        asof=asof, target_minutes=r['minutes'],**{'target_'+k:r[k] for k in STATS.values()}))
        for game in daygames: state.update(game)
    return pd.DataFrame(records),state

META={'date','season','pid','gid','name','team','asof','target_minutes'} | {'target_'+k for k in STATS.values()}
def columns(df): return [c for c in df.columns if c not in META and not c.endswith('_baseline')]
