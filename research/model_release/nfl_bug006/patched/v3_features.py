"""Opportunity chains from strictly prior snaps, targets and play-by-play context."""
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import core
from v3_common import decay

def enrich(frame,d,games):
 pbpath=Path('/workspace/master-betting/research/model_release/nfl_bug006/work/pbp_teams_full.csv');pb=pd.read_csv(pbpath) if pbpath.exists() else pd.DataFrame();pbmap={(r.game_id,r.posteam):r for r in pb.itertuples()}
 player=defaultdict(list);team=defaultdict(list);defense=defaultdict(list);rankdef=defaultdict(list);extras={}
 # Include future records from frame; no current outcomes need to be present.
 queries=defaultdict(list)
 for r in frame.drop_duplicates(['game_id','player_id']).to_dict('records'):queries[r['date']].append(r)
 actual=defaultdict(list)
 for r in d.to_dict('records'):actual[r['date']].append(r)
 for day in sorted(set(queries)|set(actual)):
  for r in queries[day]:
   pid=r['player_id'];h=[]
   for x in reversed(player[pid]):
    if x['team']!=r['team']:break
    if (pd.Timestamp(day)-pd.Timestamp(x['date'])).days<=365:h.append(x)
   h=h[::-1];t=team[r['team']][-8:];g=games.loc[r['game_id']];opp=g.away_team if r['team']==g.home_team else g.home_team;dh=defense[opp][-8:]
   passrate=r['team_pass_rate'];drop=(sum(x['dropbacks'] for x in t)+4*34)/(len(t)+4)
   # Implied points is an input to the learned correction, not a manually assigned bump.
   snap=np.clip(r['snap_ewma'],0,1);routes=drop*snap
   targets=sum(x['targets'] for x in h[-8:]);snappass=sum(x.get('snap',0)*x.get('team_dropbacks',34) for x in h[-8:]);tprr=(targets+20*.2)/(snappass+20)
   tg=routes*tprr;adot=(sum(x['receiving_air_yards'] for x in h[-8:])+20*8)/(targets+20)
   catchprior=float(np.clip(.8-.015*adot,.4,.85));catch=(sum(x['receptions'] for x in h[-8:])+20*catchprior)/(targets+20)
   rec=tg*catch;yprec=(sum(x['receiving_yards'] for x in h[-8:])+10*12)/(sum(x['receptions'] for x in h[-8:])+10)
   ya=(sum(x['passing_yards'] for x in h[-8:])+100*7)/(sum(x['attempts'] for x in h[-8:])+100)
   carries=decay(h,'carries',3,8);ypc=(sum(x['rushing_yards'] for x in h[-8:])+30*4.2)/(sum(x['carries'] for x in h[-8:])+30)
   rank='WR1' if r['position']=='WR' and r['targets8']>=max([np.mean([x['targets'] for x in hh[-8:]]) for pp,hh in player.items() if pp!=pid and hh and hh[-1]['team']==r['team'] and hh[-1]['position']=='WR'] or [0]) else ('WR2' if r['position']=='WR' else r['position'])
   rd=rankdef[(opp,rank)][-8:];totalt=sum(x['targets'] for x in rd);totaly=sum(x['yards'] for x in rd)
   offepa=sum(x['epa'] for x in t)/max(sum(x['plays'] for x in t),1);oppadj=np.mean([x['opp_def_prior'] for x in t]) if t else 0
   f={'dropbacks_projection':drop,'route_proxy':routes,'snaps_pass_situations':snappass,'tprr_shrunk':tprr,'adot_prior':adot,'catch_rate_shrunk':catch,'yprec_shrunk':yprec,'ya_shrunk':ya,'opp_role_yards_per_target':(totaly+100*7.5)/(totalt+100),'opp_role_targets':(totalt+4*8)/(len(rd)+4),'opponent_pass_epa':sum(x['pass_epa'] for x in dh)/max(sum(x['pass_plays'] for x in dh),1),'team_state_epa':offepa-oppadj,'pbp_available':float(bool(pbmap)),'targets_chain_h7':max(.05,tg),'receptions_chain_h7':max(.05,rec),'receiving_yards_chain_h7':max(.05,rec*yprec),'passing_yards_chain_h7':max(.05,drop*ya),'rushing_yards_chain_h7':max(.05,carries*ypc)}
   extras[(r['game_id'],pid)]=f
  batch=actual[day]
  # Compute all opponent adjustment priors before updating any team on this date.
  updates=[];player_updates=[]
  for (gid,tname),b in pd.DataFrame(batch).groupby(['game_id','team']) if batch else []:
   game=games.loc[gid];opp=game.away_team if tname==game.home_team else game.home_team;pr=pbmap.get((gid,tname));dh=defense[opp][-8:];opp_prior=sum(x['epa'] for x in dh)/max(sum(x['plays'] for x in dh),1)
   z={'dropbacks':float(pr.qb_dropback) if pr is not None else float(b.attempts.sum()),'epa':float(pr.epa) if pr is not None else 0.,'plays':float(pr.plays) if pr is not None else 1.,'pass_epa':float(pr.pass_epa) if pr is not None else 0.,'pass_plays':float(pr.pass_plays) if pr is not None else 1.,'opp_def_prior':opp_prior,'date':day}
   updates.append((tname,opp,z))
   wr=b[b.position=='WR'].sort_values('targets',ascending=False)
   # Role identity must be prior based, never ordered by target-game targets.
   for rr in b.to_dict('records'):
    peers=[(pid,np.mean([x['targets'] for x in hh[-8:]])) for pid,hh in player.items() if hh and hh[-1]['team']==tname and hh[-1]['position']=='WR'];own=next((v for pid,v in peers if pid==rr['player_id']),0)
    role=('WR1' if own>=max([v for pid,v in peers if pid!=rr['player_id']] or [0]) else 'WR2') if rr['position']=='WR' else rr['position']
    rankdef[(opp,role)].append({'date':day,'targets':rr['targets'],'yards':rr['receiving_yards']});rr['team_dropbacks']=z['dropbacks'];player_updates.append(rr)
  for tname,opp,z in updates:team[tname].append(z);defense[opp].append(z)
  for rr in player_updates:player[rr['player_id']].append(rr)
 extra=pd.DataFrame([extras[(r.game_id,r.player_id)] for r in frame.itertuples()],index=frame.index)
 return pd.concat([frame,extra],axis=1)
