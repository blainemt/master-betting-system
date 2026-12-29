"""P2 research-only situation shares. Date-batched observations; no serving hook."""
from collections import defaultdict
from datetime import datetime
import os
import numpy as np
import pandas as pd
from nfl_factors.venues import venue, miles, kickoff_utc, offset_hours

SPECS = {
 'rz': ('rz_target','team_rz',10.,.15),
 'ez': ('ez_target','team_ez',5.,.15),
 'gl': ('gl_carry','team_gl',5.,.20),
 'carry': ('carry','team_carry',40.,.20),
 'third': ('third_target','team_third',20.,.15),
 'two': ('two_target','team_two',20.,.15),
}
GROUPS = {
 'red_zone':['rz_share','rz_exposure','rz_rate_exposure'],
 'end_zone':['ez_share','ez_exposure','ez_rate_exposure'],
 'goal_line':['gl_share','gl_exposure','gl_rate_exposure'],
 'committee':['carry_share','carry_transition','lead_transition','carry_rate_exposure'],
 'third_down':['third_share','third_exposure','third_rate_exposure'],
 'two_minute':['two_share','two_exposure','two_rate_exposure'],
 'qb_run_type':['qb_designed_volume','qb_scramble_volume','qb_designed_eff','qb_scramble_eff','qb_run_interaction'],
 'yac_matchup':['player_yac','def_yac','yac_interaction','rec_exposure'],
 'schedule_surface':['short_week','bye','international','travel_log','tz_shift','surface_artificial','dome_class','short_travel','tz_early'],
}
FLAGS = tuple(GROUPS)+('combined','weather','officials','ol_injury','coordinator')

def enabled(name):
 if name not in FLAGS:raise ValueError(name)
 return os.getenv('MATCHUP_P2_'+name.upper(),'0').lower() in ('1','on','true')

def valid_receipt(receipt,decision,kickoff,game_id,kind):
 """Final reports/reanalysis and future captures never become pregame evidence."""
 try:
  issued=pd.Timestamp(receipt['issued_at']);captured=pd.Timestamp(receipt['captured_at'])
  decision=pd.Timestamp(decision);kickoff=pd.Timestamp(kickoff)
  if any(x.tzinfo is None for x in (issued,captured,decision,kickoff)):return False
  return bool(receipt['game_id']==game_id and receipt['kind']==kind and receipt.get('source') and receipt.get('pregame') is True and issued<=captured<=decision<kickoff and not receipt.get('reanalysis',False))
 except (KeyError,TypeError,ValueError):return False

def weather_values(receipt,decision,kickoff,game_id):
 if not valid_receipt(receipt,decision,kickoff,game_id,'forecast'):return None
 try:
  if receipt['roof'] in ('dome','closed'):return {'wind_mph':0.,'precip_mm':0.,'temp_f':70.,'indoor':1.}
  out={k:float(receipt[k]) for k in ('wind_mph','precip_mm','temp_f')}
  if not all(np.isfinite(v) for v in out.values()) or out['wind_mph']<0 or out['precip_mm']<0:return None
  return dict(out,indoor=0.)
 except (KeyError,TypeError,ValueError):return None

class History:
 """Exponentially decayed sufficient statistics, never query backward in time."""
 def __init__(self,half=56.):self.half=half;self.data={}
 def get(self,key,day):
  if key not in self.data:return {}
  old,values=self.data[key];assert old<day
  decay=2**(-(day-old).days/self.half)
  return {k:v*decay for k,v in values.items()}
 def add(self,key,day,values):
  if key in self.data:
   old,prior=self.data[key];assert old<=day
   decay=2**(-(day-old).days/self.half)
   values={k:values.get(k,0.)+prior.get(k,0.)*decay for k in set(prior)|set(values)}
  self.data[key]=(day,dict(values))

PBP_COLS=['game_id','play_id','posteam','defteam','receiver_player_id','rusher_player_id','passer_player_id','yardline_100','air_yards','yards_after_catch','complete_pass','rush_attempt','qb_scramble','qb_kneel','down','qtr','half_seconds_remaining','rushing_yards','pass_attempt','sack','play_type','penalty','penalty_yards','penalty_type','penalty_team']
NUM_COLS=['rz_target','ez_target','gl_carry','carry','third_target','two_target','designed','scramble','designed_yards','scramble_yards','yac','catches']

def aggregate_plays(pbp):
 """PBP target means identified receiver on a valid pass play; no-play excluded."""
 p=pbp.copy();p=p[p.play_type.isin(['pass','run'])].copy()
 num=lambda c:pd.to_numeric(p[c],errors='coerce').fillna(0)
 target=p.receiver_player_id.notna()&num('pass_attempt').eq(1)&num('sack').eq(0)
 carry=num('rush_attempt').eq(1)&num('qb_kneel').eq(0)&p.rusher_player_id.notna()
 rz=target&num('yardline_100').le(20);ez=target&num('air_yards').ge(num('yardline_100'))
 gl=carry&num('yardline_100').le(5);third=target&num('down').eq(3)
 two=target&num('qtr').isin([2,4])&num('half_seconds_remaining').le(120)
 team=pd.DataFrame({'game_id':p.game_id,'team':p.posteam,'team_rz':rz.astype(int),'team_ez':ez.astype(int),'team_gl':gl.astype(int),'team_carry':carry.astype(int),'team_third':third.astype(int),'team_two':two.astype(int),'gp':0.}).groupby(['game_id','team']).sum()
 rec=pd.DataFrame({'game_id':p.game_id,'team':p.posteam,'opp':p.defteam,'player_id':p.receiver_player_id,'rz_target':rz.astype(int),'ez_target':ez.astype(int),'third_target':third.astype(int),'two_target':two.astype(int),'yac':num('yards_after_catch')*num('complete_pass'),'catches':num('complete_pass')})[target]
 scr=carry&num('qb_scramble').eq(1);des=carry&~scr
 run=pd.DataFrame({'game_id':p.game_id,'team':p.posteam,'opp':p.defteam,'player_id':p.rusher_player_id,'carry':carry.astype(int),'gl_carry':gl.astype(int),'designed':des.astype(int),'scramble':scr.astype(int),'designed_yards':num('rushing_yards')*des,'scramble_yards':num('rushing_yards')*scr})[carry]
 obs=pd.concat([rec,run],ignore_index=True).fillna({c:0. for c in NUM_COLS})
 if len(obs):obs=obs.groupby(['game_id','team','opp','player_id'])[NUM_COLS].sum().reset_index()
 return obs,team.reset_index()

def build_features(raw,games,observations,teams):
 """Rows conditional on existing P player-game cohort; missing zero-stat DNP unknown."""
 keys=['game_id','player_id'];base=raw[keys+['team','position','date']].drop_duplicates(keys).copy()
 base=base.merge(observations.drop(columns='opp'),on=keys+['team'],how='left',validate='one_to_one')
 base=base.merge(teams,on=['game_id','team'],how='left',validate='many_to_one')
 base['pbp_observed']=base.team_carry.notna()
 allstats=NUM_COLS+[x[1] for x in SPECS.values()]+['gp']
 base[allstats]=base[allstats].fillna(0);base['gp']=base.pbp_observed.astype(float)
 player=History();short=History(14.);teamhist=History();league=History();defense=History();lastteam={};out=[];homebase={}
 # Home venue is inferred only from earlier scheduled home games, never full-season mode.
 for date,batch in base.sort_values(['date','game_id','player_id']).groupby('date'):
  day=pd.Timestamp(date);pending=[];teampending={};defpending=defaultdict(lambda:{'yac':0.,'catches':0.})
  for r in batch.to_dict('records'):
   g=games.loc[r['game_id']];opp=g.away_team if r['team']==g.home_team else g.home_team
   pk=(r['player_id'],r['team']);pv=player.get(pk,day) if lastteam.get(r['player_id'],r['team'])==r['team'] else {};sv=short.get(pk,day) if pv else {}
   lv=league.get(r['position'],day);tv=teamhist.get(r['team'],day);dv=defense.get((opp,r['position']),day)
   f=dict(game_id=r['game_id'],player_id=r['player_id'],P2_feature_date=max((str(x[0].date()) for x in [player.data.get(pk),teamhist.data.get(r['team']),defense.data.get((opp,r['position'])),league.data.get(r['position'])] if x),default='1900-01-01'),P2_history_games=pv.get('gp',0.),P2_pbp_available=bool(pv))
   for name,(n,d,prior,fallback) in SPECS.items():
    # Pooled prior per recorded participating player at the position, not team total.
    priorrate=(lv.get(n,0.)+prior*fallback)/(lv.get(d,0.)+prior)
    share=(pv.get(n,0.)+prior*priorrate)/(pv.get(d,0.)+prior)
    expo=(tv.get(d,0.)+4.*(8. if name=='carry' else 3.))/(tv.get('gp',0.)+4.)
    f[name+'_share']=share;f[name+'_exposure']=expo;f[name+'_rate_exposure']=share*expo
   priorrate=(lv.get('carry',0.)+40*.2)/(lv.get('team_carry',0.)+40)
   recent=(sv.get('carry',0.)+40*priorrate)/(sv.get('team_carry',0.)+40)
   f['carry_transition']=recent-f['carry_share'];f['lead_transition']=float(recent>=.55)-float(f['carry_share']>=.55)
   for typ in ('designed','scramble'):
    f['qb_'+typ+'_volume']=(pv.get(typ,0.)+4.*(2. if typ=='designed' else 3.))/(pv.get('gp',0.)+4.) if r['position']=='QB' else 0.
    f['qb_'+typ+'_eff']=(pv.get(typ+'_yards',0.)+20.*(4. if typ=='designed' else 6.))/(pv.get(typ,0.)+20.) if r['position']=='QB' else 0.
   f['qb_run_interaction']=f['qb_designed_volume']*f['qb_designed_eff']+f['qb_scramble_volume']*f['qb_scramble_eff']
   ly=(lv.get('yac',0.)+100*4.5)/(lv.get('catches',0.)+100)
   f['player_yac']=(pv.get('yac',0.)+20*ly)/(pv.get('catches',0.)+20)
   f['def_yac']=(dv.get('yac',0.)+100*ly)/(dv.get('catches',0.)+100)-ly
   f['rec_exposure']=(pv.get('catches',0.)+4*3.)/(pv.get('gp',0.)+4.)
   f['yac_interaction']=f['player_yac']*f['def_yac']*f['rec_exposure']
   rest=g.home_rest if r['team']==g.home_team else g.away_rest
   f.update(short_week=float(rest<=5),bye=float(rest>=12),international=0.,surface_artificial=float('turf' in str(g.surface).lower() or 'a_' in str(g.surface).lower()),dome_class=float(str(g.roof)=='dome'))
   v=venue(g.stadium_id);b=homebase.get(r['team']);ko=kickoff_utc(date,g.gametime)
   domestic={'America/New_York','America/Chicago','America/Denver','America/Los_Angeles','America/Detroit','America/Indiana/Indianapolis','America/Phoenix'}
   f['international']=float(bool(v and v[2] not in domestic))
   f['travel_log']=np.log1p(miles(v,b)) if v and b else 0.;f['tz_shift']=offset_hours(v[2],ko)-offset_hours(b[2],ko) if v and b else 0.
   f['short_travel']=f['short_week']*f['travel_log'];f['tz_early']=f['tz_shift']*float(str(g.gametime)<='13:00')
   out.append(f)
   if r['pbp_observed']:
    vals={k:float(r[k]) for k in allstats};pending.append((r,pk,vals));teampending[(r['game_id'],r['team'])]={k:float(r[k]) for k in [x[1] for x in SPECS.values()]}|{'gp':1.}
    for k in ('yac','catches'):defpending[(opp,r['position'])][k]+=float(r[k])
  # Team changes count even when this game's PBP is missing.
  for r in batch.to_dict('records'):
   pk=(r['player_id'],r['team'])
   if r['player_id'] in lastteam and lastteam[r['player_id']]!=r['team']:
    player.data.pop(pk,None);short.data.pop(pk,None)
   lastteam[r['player_id']]=r['team']
  for r,pk,vals in pending:
   player.add(pk,day,vals);short.add(pk,day,vals);league.add(r['position'],day,vals)
  for (_,t),vals in teampending.items():teamhist.add(t,day,vals)
  for key,vals in defpending.items():defense.add(key,day,vals)
  for gid in batch.game_id.unique():
   g=games.loc[gid]
   if g.location=='Home' and venue(g.stadium_id):homebase[g.home_team]=venue(g.stadium_id)
 return pd.DataFrame(out)

def applicable(market,name):
 if name in ('schedule_surface','combined'):return True
 if name in ('goal_line','committee'):return market=='player_rush_yds'
 if name=='qb_run_type':return market=='player_rush_yds'
 return market in ('player_reception_yds','player_receptions')
