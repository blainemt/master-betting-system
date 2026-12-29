"""Cached schedule/venue joins; no network. No outcome-derived feature inputs."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from models.angles.harness import ROOT

def enrich(df,lg):
 d=df.copy()
 if lg=='nfl':
  g=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id');ids=d.game_id
  d['primetime']=ids.map(g.gametime).fillna('').str[:2].isin(['20','21','22']).astype(float).values
  d['divisional']=ids.map(g.div_game).values
  d['venue']=ids.map(g.home_team).values
  hs=ids.map(g.home_score).values;aws=ids.map(g.away_score).values
  d['own_win']=np.where(hs==aws,np.nan,((hs>aws)==(d.home.values==1)).astype(float));total=ids.map(g.total_line).values;d['total_over']=np.where((hs+aws==total)|~np.isfinite(total),np.nan,(hs+aws>total).astype(float))
 else:
  teams={};venues={};starts={};scores={}
  if lg=='nba':
   for path in (ROOT/'data/raw/nba_v2/scoreboard').glob('*.json'):
    for e in json.loads(path.read_text()).get('events',[]):
     comp=e.get('competitions',[{}])[0];cs=comp.get('competitors',[]);home=next((c.get('team',{}).get('abbreviation') for c in cs if c.get('homeAway')=='home'),None)
     venues[str(e['id'])]=home;starts[str(e['id'])]=e.get('date')
     try:scores[str(e['id'])]=float(next(c['score'] for c in cs if c.get('homeAway')=='home'))>float(next(c['score'] for c in cs if c.get('homeAway')=='away'))
     except (ValueError,StopIteration,KeyError,TypeError):pass
  else:
   for folder in ['nhl_box','nhl_v2/box']:
    for path in (ROOT/'data/raw'/folder).glob('*.json'):
     obj=json.loads(path.read_text())
     if not obj.get('playerByGameStats'):continue
     gid=str(obj['id']);venues[gid]=obj.get('homeTeam',{}).get('abbrev');starts[gid]=obj.get('startTimeUTC');scores[gid]=obj.get('homeTeam',{}).get('score',0)>obj.get('awayTeam',{}).get('score',0)
     for side in ['homeTeam','awayTeam']:
      for group in ['forwards','defense']:
       for p in obj['playerByGameStats'][side].get(group,[]):teams[(gid,str(p['playerId']))]=obj[side]['abbrev']
   d['team']=[teams.get((str(g),str(p))) for g,p in zip(d.gid,d.pid)]
  d['venue']=d.gid.astype(str).map(venues)
  win=d.gid.astype(str).map(scores);d['own_win']=np.where(win.notna(),(win==(d.home==1)).astype(float),np.nan)
 d['altitude']=d.venue.isin(['DEN','UTA','UTAH','COL']).astype(float)
 if lg=='nba':
  for stat in ['points','rebounds','assists','threes']:
   # shift by one whole date: player occurs at most once per date in cached games.
   s=d.sort_values(['pid','date']);group=s.groupby(['pid','season'])['target_'+stat]
   prior=group.transform(lambda a:a.shift().expanding().mean());recent=group.transform(lambda a:a.shift().rolling(3,min_periods=1).mean());d.loc[s.index,stat+'_hot_cold']=recent-prior
 if lg=='nfl':
  # Last-three already available; true season mean uses past rows only.
  s=d.sort_values(['player_id','market','season','date']);prior=s.groupby(['player_id','market','season']).y.transform(lambda a:a.shift().expanding().mean());recent=s.groupby(['player_id','market','season']).y.transform(lambda a:a.shift().rolling(3,min_periods=1).mean());d.loc[s.index,'hot_cold']=recent-prior
 return d
