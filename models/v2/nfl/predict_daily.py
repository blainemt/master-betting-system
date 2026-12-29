"""Forecast scheduled NFL games using cached, current nflverse snapshots."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'market'))
from core import *
from p0 import Core,NFLCore,nfl_opportunity
from models.lab.projection import apply as signal_mean
from models.lab.vacated import prepare_daily, adjust_daily
import argparse
from datetime import datetime,timezone
from v4_data import load_current,CACHE,cached_get,write_forecast
from v4_context import game_context,player_inputs
from serving_receipts import receipt,history_cutoff

def main():
 p=argparse.ArgumentParser();p.add_argument('--date');args=p.parse_args()
 d,g=load_current();today=datetime.now(timezone.utc).date().isoformat()
 date=args.date or min(g.loc[g.gameday>=today,'gameday'])
 games=g[g.gameday==date]
 if games.empty:raise SystemExit('No scheduled NFL games for '+date)
 issued_at=datetime.now(timezone.utc).isoformat()
 cutoff=history_cutoff(date,issued_at)
 d=d[d.date<cutoff]
 contexts=game_context(date,games)
 # Only matched public schedule events may receive a current forecast.
 verified=[gid for gid,c in contexts.items() if c.get('verified_schedule') and c.get('pregame')]
 games=games[games.game_id.isin(verified)].copy()
 if games.empty:raise SystemExit('No verified pregame public NFL events for '+date)
 for gid in verified:
  c=contexts[gid]
  if c.get('total') is not None:g.loc[gid,'total_line']=c['total']
  if c.get('home_spread') is not None:g.loc[gid,'spread_line']=-c['home_spread']
 roster_path=CACHE/'roster_weekly_2026.csv'
 if not roster_path.exists():roster_path=cached_get('roster_weekly_2026.csv','https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.csv')
 if not roster_path:raise SystemExit('Current NFL roster unavailable')
 roster=pd.read_csv(roster_path)
 future=[];excluded=[]
 for game in games.itertuples():
  for team in [game.home_team,game.away_team]:
   r=roster[(roster.team==team)&(roster.week<=game.week)&(roster.season==game.season)]
   if r.empty:raise SystemExit('Missing current weekly roster for '+team)
   r=r[r.week==r.week.max()]
   r=r[(r.status=='ACT')&r.position.isin(['WR','TE','QB','RB'])&r.gsis_id.notna()]
   for row in r.itertuples():future.append(dict(player_id=row.gsis_id,player_display_name=row.full_name,position=row.position,team=team,season=game.season,week=game.week,game_id=game.game_id,date=date,future=True))
 frame=build(d,g,future=future,future_only=True);frame=frame[frame.date==date]
 if frame.empty:raise SystemExit('No players with usable prior history for '+date)
 selections=json.load(open(HERE/'results.json'))['markets']
 use_v3=any(e['chosen'].startswith(('v3_','p0_')) for e in selections.values())
 if use_v3:
  from v3_features import enrich
  frame=enrich(frame,d,g)
  frame=nfl_opportunity(frame,d)
 players={};models={};artifact_paths={}
 for market in MARKETS:
  chosen=selections[market]['chosen'];path=HERE/'artifacts'/('p0' if selections[market].get('p0_notes') else 'v4' if chosen.startswith('v4_') else 'v3' if chosen.startswith('v3_') else '')/(market+'.pkl')
  artifact_paths[market]=path
  with open(path,'rb') as fp:models[market]=pickle.load(fp)
  if getattr(models[market],'train_max_date','1900-01-01')>=date:raise SystemExit('Artifact cutoff must precede prediction date')
  if models[market].family!=chosen:raise SystemExit('results.json selection does not match saved artifact for '+market)
 vacated=prepare_daily('nfl',[dict(pid=r['player_id'],name=r['player_display_name'],team=r['team']) for r in future],date)
 for row in frame.itertuples():
  one=frame.loc[[row.Index]];m=models[row.market]
  key=norm_name(row.player_display_name)
  entry=players.setdefault(key,{'display':row.player_display_name,'team':row.team,'athlete_id':row.player_id,'event_id':row.game_id,'markets':{}})
  mu,meta=adjust_daily(m,signal_mean(m,one,'nfl',row.market,date),'nfl',row.market,date,vacated,[row.player_id])
  inputs=player_inputs(row,d,g,contexts[row.game_id],m.cols,meta[0])
  entry.setdefault('inputs',inputs)
  entry['injury_status']=(inputs.get('current_injuries',{}).get('own') or {}).get('status')
  entry['markets'][row.market]={'serving_receipt':receipt(one.iloc[0],m.cols,artifact_paths[row.market],ROOT/'models/lab/artifacts'/f'nfl_{row.market}.json'),'family':m.family,'inputs':inputs,**meta[0],**m.dist.export(float(mu[0])),'features_asof':row.features_asof,'training_cutoff':getattr(m,'train_max_date',None),'unconfirmed':bool(selections[row.market].get('unconfirmed'))}
 present={r.player_id for r in frame.itertuples()}
 for r in future:
  if r['player_id'] not in present:excluded.append({'display':r['player_display_name'],'team':r['team'],'reason':'Insufficient three-game same-team history or QB prior attempts below 10'})
 result={'generated':datetime.now(timezone.utc).isoformat(),'forecast_started':issued_at,'history_cutoff':cutoff,'league':'nfl','date':date,'model_version':'nfl-p0-cv-selected','players':players,'abstentions':excluded,'limitations':['Conditional on participation. ACT roster status does not establish game-day availability.','Roster snapshot is latest cached week at or before requested week. No future-game statistics used.','Public current game lines/weather cached under data/raw/nfl_v4. Additional context is explanatory unless listed in selected_model_columns; no v4 predictive promotion.','Production models trained through '+str(max(getattr(m,'train_max_date','unknown') for m in models.values()))], 'games':games.game_id.tolist(),'forecast_status':'research-paper; NFL market-level weekend gate has not passed','v4_promoted':False,'context_sources':contexts}
 # Reject using an artifact trained on or after the requested game date.
 training=json.load(open(HERE/'results.json'))['data_coverage']['snapshot_max_date']
 if training>=date:raise SystemExit('Artifacts include games on/after requested date; retrain at earlier cutoff')
 path=write_forecast(result)
 print(f'{date}: {len(games)} games, {len(players)} players, {sum(len(p["markets"]) for p in players.values())} forecasts, {len(excluded)} abstentions -> {path.relative_to(ROOT)}')
if __name__=='__main__':main()
