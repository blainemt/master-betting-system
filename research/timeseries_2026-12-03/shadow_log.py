#!/usr/bin/env python3
"""Append pre-tip forecasts from tracker snapshots. SHADOW only; never places bets.
Run system Python prepare_data.py first; then run with chronosenv Python.
"""
import json,sys,os
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from collections import defaultdict
import pandas as pd
from ts_forecaster import classical,chronos_batch,cdf_probability,residual_probability
R=Path('/workspace/master-betting'); O=Path(__file__).resolve().parent; TMP=Path('/tmp/timeseries_2026_12_03'); LOG=O/'shadow_predictions.jsonl'

def dt(s): return datetime.fromisoformat(str(s).replace('Z','+00:00'))
def recent_logs(sport):
 rows=[]
 folders=['data/raw/nba_v2/box'] if sport=='nba' else ['data/raw/nhl_box','data/raw/nhl_v2/box']
 seen=set()
 for folder in folders:
  for p in (R/folder).glob('*.json'):
   try:
    d=json.loads(p.read_text());gid=str(d['id'])
    if gid in seen:continue
    if sport=='nba':
     comp=d['header']['competitions'][0]
     if not comp.get('status',{}).get('type',{}).get('completed'):continue
     date=dt(d['date']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
     for t in d['players']:
      for stat in t['statistics']:
       keys=stat['names']
       for player in stat['athletes']:
        if player.get('didNotPlay') or not player.get('stats'):continue
        x=dict(zip(keys,player['stats'])); mins=float(str(x['MIN']).split(':')[0] or 0)
        if mins<=0:continue
        rows.append(dict(gid=gid,pid=str(player['athlete']['id']),date=date,opportunity=mins,points=float(x['PTS']),rebounds=float(x['REB']),assists=float(x['AST']),threes=float(x['3PT'].split('-')[0])))
    else:
     if d.get('gameState') not in ('FINAL','OFF'):continue
     date=d['gameDate']
     for side in d['playerByGameStats'].values():
      for typ in ('forwards','defense'):
       for x in side.get(typ,[]):
        mins=float(str(x.get('toi','0')).split(':')[0] or 0)
        if mins<=0:continue
        rows.append(dict(gid=gid,pid=str(x['playerId']),date=date,opportunity=mins,points=x['points'],sog=x['sog'],goals=x['goals'],assists=x['assists']))
    seen.add(gid)
   except (KeyError,ValueError,TypeError,json.JSONDecodeError):continue
 return pd.DataFrame(rows)

def main():
 now=datetime.now(timezone.utc); prior=set()
 if LOG.exists():
  for l in LOG.open():
   try:
    x=json.loads(l);prior.add((x['ticker'],x['side'],x['snapshot_logged_at']))
   except (ValueError,KeyError):continue
 latest={}
 for line in (R/'research/forward_tracker/log.jsonl').open():
  try:
   x=json.loads(line); tip=dt(x['tip']); logged=dt(x['logged_at']); gen=dt(x['model_generated'])
   if x['sport'] not in ('nba','nhl') or not x.get('player') or not x.get('game_id') or not x.get('threshold') or not x.get('ticker') or x.get('side') not in ('yes','no'):continue
   if not (logged<=now<tip and gen<=logged and logged<tip):continue
   key=(x['ticker'],x['side'])
   if key not in latest or dt(latest[key]['logged_at'])<logged:latest[key]=x
  except (ValueError,KeyError,TypeError):continue
 hist={}
 for s in ('nba','nhl'):
  p=TMP/f'{s}_raw.csv'
  if not p.exists():raise SystemExit('Run system python prepare_data.py first')
  h=pd.read_csv(p,dtype={'gid':str,'pid':str});h=pd.concat([h,recent_logs(s)],ignore_index=True);h=h.drop_duplicates(['gid','pid'],keep='last');hist[s]=h
 lookup={}; tasks={}; markets={'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_shots_on_goal':'sog','player_goals':'goals'}
 for x in latest.values():
  if (x['ticker'],x['side'],x['logged_at']) in prior:continue
  stat=markets.get(x.get('market'));sport=x['sport'];date=dt(x['tip']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  if not stat or stat not in hist[sport]:continue
  path=R/f'data/predictions/{sport}_{date}.json'
  try:
   if path not in lookup:lookup[path]=json.loads(path.read_text())
   pred=lookup[path]; player=pred['players'][x['player'].lower()]
   if str(player.get('event_id'))!=str(x['game_id']) or str(player.get('team','')).upper()!=str(x.get('team','')).upper():continue
   if dt(pred['generated'])>now:continue
   pid=str(player['athlete_id']);df=hist[sport]; subset=df[(df.pid.astype(str)==pid)&(df.date.astype(str)<date)&(df.opportunity>0)].sort_values(['date','gid']);subset=subset[subset[stat].notna()]
   v=subset[stat].to_numpy(dtype=float)
   if len(v)<10:continue
   key=(sport,pid,stat,date); tasks.setdefault(key,{'history':v,'last_game':str(subset.date.iloc[-1]),'legs':[]})['legs'].append(x)
  except (KeyError,ValueError,TypeError,FileNotFoundError):continue
 contexts=[t['history'] for t in tasks.values()];print('eligible contexts',len(contexts),'legs',sum(len(t['legs']) for t in tasks.values()),flush=True)
 if not contexts:return
 outputs={}
 for model in ['amazon/chronos-bolt-small','amazon/chronos-bolt-base','amazon/chronos-2']:
  outputs[model.split('/')[-1]]=chronos_batch(contexts,model)
 rows=[]
 for i,(key,t) in enumerate(tasks.items()):
  for x in t['legs']:
   now=datetime.now(timezone.utc)
   if now>=dt(x['tip']):continue
   k=int(x['threshold']);v=t['history'];_,p=classical(v,k)
   for model,vals in outputs.items():
    q,mean=vals[i];p[model+'_quantile']=cdf_probability(q,k);p[model+'_residual']=residual_probability(v,mean,k)
   if x['side']=='no':p={name:1-prob for name,prob in p.items()}
   rows.append(dict(state='SHADOW',created_at=now.isoformat(),snapshot_logged_at=x['logged_at'],ticker=x['ticker'],side=x['side'],sport=x['sport'],game_id=x['game_id'],tip=x['tip'],player=x['player'],stat=key[2],threshold=k,history_n=len(v),last_history_date=t['last_game'],model_p=x.get('model_p'),cal_p=x.get('cal_p'),ask=x.get('ask'),probabilities=p))
 with LOG.open('a') as f:
  written=0
  for row in rows:
   now=datetime.now(timezone.utc)
   if now>=dt(row['tip']):continue
   row['created_at']=now.isoformat()
   f.write(json.dumps(row,allow_nan=False)+'\n');written+=1
 print('appended',written,'pre-tip shadow legs',flush=True)
if __name__=='__main__': main()
