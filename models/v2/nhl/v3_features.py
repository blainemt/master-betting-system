"""Split-TOI and goalie-prior features, with date-batched history updates."""
from collections import defaultdict
import math
import numpy as np
import pandas as pd
import core
from v3_common import decay,eb,travel
from models import nhl_split_toi as split_policy
HALVES=(3,7,14)
LIVE_FROM = split_policy.LIVE_FROM

def split_toi_live(slate_date):
 return split_policy.enabled(slate_date)

def complete_split(t):
 """A missing or partial report is unknown exposure, never observed zero."""
 try:
  values=tuple(float(t[k])/60 for k in ('evTimeOnIce','ppTimeOnIce','shTimeOnIce'))
 except (KeyError,TypeError,ValueError):return None
 return values if all(math.isfinite(v) and v>=0 for v in values) and sum(values)>0 else None

class State:
 def __init__(self,split_toi=False,incumbent_shadow=False):
  self.split_toi=split_toi;self.split_observed=defaultdict(list)
  self.incumbent_shadow=incumbent_shadow
  self.incumbent=State(incumbent_shadow=True) if split_toi else None
  self.ph=defaultdict(list);self.th=defaultdict(list);self.goalies=defaultdict(list);self.pos=defaultdict(lambda:defaultdict(float));self.visits=defaultdict(list);self.peer_cache={}
 def split_fallback(self,pid,pos,day,toi):
  own=[r['split_observed'] for r in self.ph[pid] if r['date']<day and r.get('split_observed') is not None]
  position='D' if pos=='D' else 'F'
  pooled=[v for date,v in self.split_observed[position] if date<day]
  league=[v for hh in self.split_observed.values() for date,v in hh if date<day]
  records,source=(own,'player_prior') if own else (pooled,'position_prior') if pooled else (league,'league_prior') if league else ([(12.,1.,1.)],'cold_start_prior')
  totals=[sum(r[i] for r in records) for i in range(3)];den=sum(totals)
  return tuple(toi*v/den for v in totals),source
 def make(self,p,team,opp,day,season,home,goalie=None):
  f,asof=core.feature(p,team,opp,day,season,home,self.ph,self.th);h=[x for x in self.ph[p['playerId']] if x['date']<day];pos=p.get('position','C');prior=self.pos[pos]
  # Peer PP TOI shares based entirely on earlier games and latest team membership.
  if (day,team) not in self.peer_cache:
   self.peer_cache[(day,team)]=[(pid,np.mean([r['pp'] for r in hh[-5:]])) for pid,hh in self.ph.items() if hh and hh[-1]['team']==team and (pd.Timestamp(day)-pd.Timestamp(hh[-1]['date'])).days<180]
  peers=self.peer_cache[(day,team)]
  pp=decay(h,'pp',3,1);rank=1+sum(v>pp for pid,v in peers if pid!=p['playerId']);f['pp1']=float(rank<=5 and pp>.3);f['pp2']=float(6<=rank<=10 and pp>.3);f['pp_rank']=min(rank,25)
  f['pp_team_share']=pp/max(sum(v for _,v in peers),1)
  for half in HALVES:
   for mode,default in [('es',12),('pp',1),('sh',1)]:f[f'{mode}_toi_h{half}']=decay(h,mode,half,default)
   total=sum(f[f'{mode}_toi_h{half}'] for mode in ('es','pp','sh'));f[f'toi_chain_h{half}']=total
   for stat,default in [('sog',.12),('points',.035)]:
    rate=eb(h,stat,'toi',(prior[stat]+100*default)/(prior['toi']+100),100,half);f[f'{stat}_rate_h{half}']=rate;f[f'{stat}_chain_h{half}']=total*rate
  gh=self.goalies.get(goalie,[]);f['goalie_prior_sv']=(sum(x[1] for x in gh[-30:])+180)/(sum(x[2] for x in gh[-30:])+200);f['goalie_known']=float(goalie is not None)
  from p0 import nhl_features
  f.update(nhl_features(h,season,prior['sog']/prior['toi'] if prior['toi'] else .12))
  allowed=self.th.get(opp,[]);allteams=[x for hh in self.th.values() for x in hh];league=np.mean([x['sa'] for x in allteams]) if allteams else 30.
  f['sog_p0_opp_log']=float(np.log((sum(x['sa'] for x in allowed)+10*league)/(len(allowed)+10)/league))
  if self.split_toi:
   f['split_toi_fallback_used']=any(r.get('split_toi_fallback',False) for r in h)
   f['split_toi_fallback_games']=sum(r.get('split_toi_fallback',False) for r in h)
  venue=team if home else opp;v=self.visits[team];f['travel_km'],f['east_zones'],f['travel_missing']=travel(v[-1][1] if v else venue,venue)
  return f,asof
 def update(self,d,stats,summary):
  if self.incumbent is not None:self.incumbent.update(d,stats,summary)
  day=d['gameDate'];season=str(d['id'])[:4]
  for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
   team=d[side]['abbrev'];opp=d[other]['abbrev'];self.visits[team].append((day,team if side=='homeTeam' else opp))
   for group in ('forwards','defense'):
    for p in d['playerByGameStats'][side].get(group,[]):
     toi=core.v1.toi_min(p.get('toi','0:00'))
     if toi<=0:continue
     t=stats.get((d['id'],p['playerId']),{});s=summary.get((d['id'],p['playerId']),{});pos=p.get('position','D' if group=='defense' else 'C')
     observed=complete_split(t) if self.split_toi else None
     if self.split_toi:split=observed or (0.,0.,0.)
     elif self.incumbent_shadow:
      # Malformed numeric fields could not produce a legacy forecast. Retain
      # its missing-as-zero behavior for the rollback distribution without
      # letting a null/NaN in the shadow break the repaired daily build.
      split=[]
      for key in ('evTimeOnIce','ppTimeOnIce','shTimeOnIce'):
       try:value=float(t.get(key,0))
       except (TypeError,ValueError):value=0.
       split.append(value/60 if math.isfinite(value) and value>=0 else 0.)
     else:split=(t.get('evTimeOnIce',0)/60,t.get('ppTimeOnIce',0)/60,t.get('shTimeOnIce',0)/60)
     r=dict(date=day,season=season,team=team,sog=p.get('sog',0),points=p.get('goals',0)+p.get('assists',0),toi=toi,pp=split[1],es=split[0],sh=split[2],pppoints=s.get('ppPoints',0))
     if self.split_toi:
      r['split_observed']=observed;r['split_toi_fallback']=observed is None
      if observed is None:
       allocation,source=self.split_fallback(p['playerId'],pos,day,toi)
       r.update(es=allocation[0],pp=allocation[1],sh=allocation[2],split_toi_fallback_source=source)
      else:self.split_observed['D' if pos=='D' else 'F'].append((day,observed))
     self.ph[p['playerId']].append(r)
     for k in ('sog','points','toi'):self.pos[pos][k]+=r[k]
   saves=shots=0
   for g in d['playerByGameStats'][side].get('goalies',[]):
    sv,sh=goalie_numbers(g);saves+=sv;shots+=sh;self.goalies[g['playerId']].append((day,sv,sh))
   self.th[team].append(dict(date=day,sf=d[side]['sog'],sa=d[other]['sog'],gf=d[side]['score'],ga=d[other]['score'],saves=saves,shots=shots))
def goalie_numbers(g):
 if 'shotsAgainst' in g:return g.get('saves',0),g['shotsAgainst']
 try:return tuple(map(int,g.get('saveShotsAgainst','0/0').split('/')))
 except Exception:return 0,0
def starter(d,side):
 gs=d['playerByGameStats'][side].get('goalies',[])
 # Only explicit starter marker; never choose by same-game saves or minutes.
 return next((g['playerId'] for g in gs if g.get('starter') is True),None)
def build3(until=None,split_toi=None,history_only=False):
 games,stats,summary=core.load();state=State(split_toi=split_toi_live(until) if split_toi is None else split_toi);rows=[];groups=defaultdict(list)
 for d in games:
  if until is None or d['gameDate']<until:groups[d['gameDate']].append(d)
 for day,batch in sorted(groups.items()):
  if history_only:
   # Daily serving needs the prior state, not historical training features.
   # Keep exactly the same date-batched updates without materializing that panel.
   for d in batch:state.update(d,stats,summary)
   continue
  for d in batch:
   for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
    for group in ('forwards','defense'):
     for p in d['playerByGameStats'][side].get(group,[]):
      toi=core.v1.toi_min(p.get('toi','0:00'))
      if toi<=0:continue
      f,asof=state.make(p,d[side]['abbrev'],d[other]['abbrev'],day,str(d['id'])[:4],side=='homeTeam',starter(d,other))
      rows.append(dict(f,date=day,season=str(d['id'])[:4],pid=p['playerId'],gid=d['id'],asof=asof,sog=p.get('sog',0),points=p.get('goals',0)+p.get('assists',0)))
  for d in batch:state.update(d,stats,summary)
 return pd.DataFrame(rows),state
