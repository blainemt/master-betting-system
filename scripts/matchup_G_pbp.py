"""In-game measures are OUTCOMES ONLY; never imported by pregame builders."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,gzip
from pathlib import Path
from collections import Counter
import pandas as pd
import numpy as np
import pyarrow.parquet as pq
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_G_eval import mean_effect
from scripts.matchup_G_data import number
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def score_path(rows):
 # tuples elapsed,home,away; ties do not themselves count as a lead change.
 sign=0;changes=0;late=[]
 for t,h,a in rows:
  s=int(np.sign(h-a))
  if s and sign and s!=sign:changes+=1
  if s:sign=s
  if t>=.9:late.append(abs(h-a))
 return dict(lead_changes=float(changes),late_close=float(any(x<=5 for x in late)) if late else None)

def nba(games):
 from models.v2.nba_1q.data import inflate
 paths={p.stem:p for p in (ROOT/'data/nba_factors/summary_slim').glob('*.json')};paths.update({p.stem:p for p in (ROOT/'data/raw/nba_v2/summary').glob('*.json')})
 result=[]
 for g in games:
  if g['game'] not in paths:continue
  try:
   o=inflate(json.loads(paths[g['game']].read_text()));stats=Counter();coverage=Counter()
   for team in o.get('boxscore',{}).get('players',[]):
    for group in team.get('statistics',[])[:1]:
     for a in group.get('athletes',[]):
      z=dict(zip(group.get('labels',[]),a.get('stats',[])))
      for field in ['PF','TO','OREB']:
       v=number(z.get(field))
       if v is not None:stats[field]+=v;coverage[field]+=1
      for field in ['FG','FT']:
       try:stats[field]+=float(z[field].split('-')[1]);coverage[field]+=1
       except (KeyError,ValueError,IndexError):pass
   tech=eject=fouls=0;h=a=0.;seq=[]
   for p in o.get('plays',[]):
    typ=p.get('type',{}).get('text','').lower();txt=p.get('text','').lower();q=p.get('period',{}).get('number',0)
    tech+=int('technical' in typ and 'free throw' not in typ);eject+=int('eject' in typ);fouls+=int('foul' in typ)
    if p.get('scoringPlay'):
     v=number(p.get('scoreValue')) or 0;team=str(p.get('team',{}).get('id'))
     if team==g.get('home_id'):h+=v
     elif team==g.get('away_id'):a+=v
    try:mm,ss=p.get('clock',{}).get('displayValue','0:00').split(':');t=(((q-1)*12+12-float(mm)-float(ss)/60) if q<=4 else (48+(q-5)*5+5-float(mm)-float(ss)/60))/48
    except (ValueError,TypeError):t=0
    seq.append((t,h,a))
   verified=h==g['home_score'] and a==g['away_score']
   r=dict(game=g['game'],date=g['date'],high=g['high'],technicals=float(tech),ejections=float(eject),foul_events=float(fouls),box_fouls=float(stats['PF']) if coverage['PF'] else None,pace_proxy=.5*(stats['FG']+.44*stats['FT']-stats['OREB']+stats['TO']) if all(coverage[k] for k in ['FG','FT','OREB','TO']) else None,score_path_verified=verified)
   if verified:r.update(score_path(seq))
   result.append(r)
  except (KeyError,ValueError,TypeError):continue
 return result

def nhl(games):
 result=[]
 for g in games:
  p=ROOT/f"data/raw/nhl_pbp/{g['game']}.json.gz"
  if not p.exists():continue
  try:
   with gzip.open(p,'rt') as f:o=json.load(f)
   pn=fight=mis=0;h=a=0.;seq=[]
   for pl in o.get('plays',[]):
    if pl.get('periodDescriptor',{}).get('periodType')=='SO':continue
    typ=pl.get('typeDescKey');d=pl.get('details') or {};desc=str(d.get('descKey','')).lower()
    if typ=='penalty':pn+=1;fight+=int('fight' in desc);mis+=int('misconduct' in desc or d.get('duration',0)==10)
    if typ=='goal':
     if str(d.get('eventOwnerTeamId'))==g['home_id']:h+=1
     elif str(d.get('eventOwnerTeamId'))==g['away_id']:a+=1
    mm,ss=pl.get('timeInPeriod','0:00').split(':');q=pl.get('periodDescriptor',{}).get('number',1);t=((q-1)*20+float(mm)+float(ss)/60)/60;seq.append((t,h,a))
   r=dict(game=g['game'],date=g['date'],high=g['high'],penalty_events=float(pn),fighting_penalties=float(fight),misconduct_penalties=float(mis),pim=g.get('pim'),pace_proxy=g.get('pace_proxy'))
   # NHL shootout adds one scoreboard goal; reconcile allowing exactly that.
   verified=(h==g['home_score'] and a==g['away_score']) or (abs((h-a))==0 and abs(g['home_score']-g['away_score'])==1)
   r['score_path_verified']=verified
   if verified:
    z=score_path(seq);z['late_close']=float(any(t>=.9 and abs(hh-aa)<=1 for t,hh,aa in seq));r.update(z)
   result.append(r)
  except (KeyError,ValueError,TypeError):continue
 return result

def football(games,sport):
 game_map={g['game']:g for g in games};result=[]
 for season in [2025,2026]:
  p=ROOT/f'data/raw/matchup_E/nfl_pbp_{season}.parquet' if sport=='nfl' else ROOT/f'data/raw/matchup_q/play_by_play_{season}.parquet'
  if not p.exists():continue
  pf=pq.ParquetFile(p);names=pf.schema_arrow.names
  desired=['game_id','play_id','game_play_number','penalty','penalty_type','penalty_flag','penalty_count','scrimmage_play','play_type','rush_attempt','pass_attempt','rush','pass','qtr','period','time','clock.displayValue','total_home_score','total_away_score','homeScore','awayScore','play_deleted']
  d=pq.read_table(p,columns=[x for x in desired if x in names]).to_pandas()
  for game,z in d.groupby('game_id'):
   game=str(game) if sport=='nfl' else str(int(float(game)));g=game_map.get(game)
   if not g:continue
   z=z.sort_values('play_id' if sport=='nfl' else 'game_play_number');seq=[]
   for r in z.to_dict('records'):
    q=number(r.get('qtr' if sport=='nfl' else 'period'));h=number(r.get('total_home_score' if sport=='nfl' else 'homeScore'));a=number(r.get('total_away_score' if sport=='nfl' else 'awayScore'))
    if q is None or h is None or a is None:continue
    clock=str(r.get('time' if sport=='nfl' else 'clock.displayValue') or '0:00')
    try:mm,ss=clock.split(':');t=((q-1)*15+15-float(mm)-float(ss)/60)/60
    except (ValueError,TypeError):continue
    seq.append((t,h,a))
   if sport=='nfl':
    penalties=float(z.penalty.fillna(0).sum()) if 'penalty' in z else None;pace=float((z.play_type.isin(['run','pass'])).sum()) if 'play_type' in z else None
    unsport=float(z.penalty_type.fillna('').str.lower().str.contains('unsportsmanlike|unnecessary roughness|taunting').sum()) if 'penalty_type' in z else None
   else:
    penalties=float(z.penalty_flag.fillna(False).astype(bool).sum()) if 'penalty_flag' in z else None;pace=float(z.scrimmage_play.fillna(False).astype(bool).sum()) if 'scrimmage_play' in z else None;unsport=None
   r=dict(game=game,date=g['date'],high=g['high'],penalty_events=penalties,pace_proxy=pace,unsportsmanlike_events=unsport)
   verified=bool(seq and seq[-1][1]==g['home_score'] and seq[-1][2]==g['away_score']);r['score_path_verified']=verified
   if verified:
    z=score_path(seq);z['late_close']=float(any(t>=.9 and abs(h-a)<=8 for t,h,a in seq));r.update(z)
   result.append(r)
 return result

def main(sport):
 first='2026-01-01' if sport in ['nba','nhl'] else '2025-07-01'
 games=[g for g in json.loads((OUT/f'G_{sport.upper()}_GAMES.json').read_text()) if g['completed'] and g['date']>=first]
 rows=nba(games) if sport=='nba' else nhl(games) if sport=='nhl' else football(games,sport)
 frame=pd.DataFrame(rows);result={}
 for c in frame:
  if c not in ['game','date','high','score_path_verified']:result[c]=mean_effect(frame,c)
 out=dict(outcome_only=True,pregame_feature_use=False,n_games=len(frame),n_dates=int(frame.date.nunique()),verified_score_paths=int(frame.score_path_verified.sum()),effects=result,limitations='Event-text/box proxies; no causal effort claim. NBA pace is box possession estimate; NHL pace is SOG count, NFL/CFB pace is scrimmage count, not possessions per minute. Missing ejection/unsportsmanlike parsers do not imply zero risk.')
 (OUT/f'G_{sport.upper()}_PBP_OUTCOMES.json').write_text(json.dumps(rows,indent=1,allow_nan=False));(OUT/f'G_{sport.upper()}_PBP_EFFECTS.json').write_text(json.dumps(out,indent=1,allow_nan=False));print(sport,len(frame),'analysis-only games',flush=True)
if __name__=='__main__':main(sys.argv[1])
