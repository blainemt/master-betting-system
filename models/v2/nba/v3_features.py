"""NBA v3 pregame state. Only inferred absence membership uses target participation."""
from collections import defaultdict
import numpy as np
import pandas as pd
from features import State,STATS,season
from v3_common import decay,eb,travel
HALVES=(3,7,14)
class V3State(State):
 def __init__(self):
  super().__init__();self.positions=defaultdict(lambda:defaultdict(float));self.visits=defaultdict(list)
 def make3(self,pid,team,opponent,home,date,missing=()):
  f,asof=self.make(pid,team,opponent,home,date);h=self.players[pid];pos=h[-1]['position'] if h else 'F';role=int(f['starter_rate']>=.5);tot=self.positions[(pos,role)]
  prior={s:(tot[s]+100*{'points':.46,'rebounds':.18,'assists':.11,'threes':.05}[s])/(tot['minutes']+100) for s in STATS.values()}
  v=self.visits[team];venue=team if home else opponent
  f['travel_km'],f['east_zones'],f['travel_missing']=travel(v[-1][1] if v else venue,venue)
  f['three_in_four']=float(sum((pd.Timestamp(date)-pd.Timestamp(x[0])).days<=3 for x in v[-3:])>=2)
  missing=[str(x) for x in missing if str(x)!=pid];rot=[]
  for mid in missing:
   mh=self.players[mid][-10:]
   if mh and mh[-1]['team']==team and np.mean([x['minutes'] for x in mh])>=20:rot.append(mid)
  f['missing_minutes']=sum(np.mean([x['minutes'] for x in self.players[mid][-10:]]) for mid in rot)
  f['missing_usage']=sum((sum(x['fga']+.44*x['fta']+x['turnovers'] for x in self.players[mid][-10:])+15)/(sum(x['team_usage'] for x in self.players[mid][-10:])+150) for mid in rot)
  f['starter_projection_change']=min(1-f['starter_rate'],sum(np.mean([x['starter'] for x in self.players[mid][-10:]]) for mid in rot)/5)
  for half in HALVES:
   minutes=np.clip(decay(h,'minutes',half,12),1,42);f[f'minutes_h{half}']=minutes
   for stat in STATS.values():
    rate=eb(h,stat,'minutes',prior[stat],150,half);f[f'{stat}_role_rate_h{half}']=rate
    f[f'{stat}_chain_h{half}']=minutes*rate
  # Shrink each historical teammate-out rate to the ordinary role rate; no same-game outcomes.
  for stat in STATS.values():
   eligible=[x for x in h[-100:] if set(rot)&set(x.get('missing_rotation',()))]
   rate=(sum(x[stat] for x in eligible)+150*f[f'{stat}_role_rate_h7'])/(sum(x['minutes'] for x in eligible)+150)
   f[f'{stat}_out_rate']=rate
   f[f'{stat}_available_chain']=f['minutes_h7']*rate
  return f,asof,rot
 def update(self,g):
  for r in g['rows']:
   h=self.players[r['pid']];role=int(np.mean([x['starter'] for x in h[-10:]])>=.5) if h else 0;pos=h[-1]['position'] if h else 'F'
   tot=self.positions[(pos,role)]
   for key in list(STATS.values())+['minutes']:tot[key]+=r[key]
  for team in {r['team'] for r in g['rows']}:
   r=next(r for r in g['rows'] if r['team']==team);self.visits[team].append((g['date'],team if r['home'] else r['opponent']))
  super().update(g)
def build3(games,until=None,history_only=False):
 state=V3State();records=[];groups=defaultdict(list)
 for g in games:
  if until is None or g['date']<until:groups[g['date']].append(g)
 for date,day in sorted(groups.items()):
  for game in day:
   present=defaultdict(set)
   for r in game['rows']:present[r['team']].add(r['pid'])
   candidates=defaultdict(set)
   for pid,h in state.players.items():
    if h and (pd.Timestamp(date)-pd.Timestamp(h[-1]['date'])).days<=180:candidates[h[-1]['team']].add(pid)
   for r in game['rows']:
    missing=candidates[r['team']]-present[r['team']];f,asof,rot=state.make3(r['pid'],r['team'],r['opponent'],r['home'],date,missing)
    r['missing_rotation']=rot
    # Rotation membership is retained in history for later availability rates;
    # daily prediction does not need a second copy of every training feature.
    if not history_only and len(state.players[r['pid']])>=3:records.append(dict(f,date=date,season=season(date),pid=r['pid'],gid=r['gid'],team=r['team'],asof=asof,target_minutes=r['minutes'],**{'target_'+s:r[s] for s in STATS.values()}))
  for g in day:state.update(g)
 return pd.DataFrame(records),state
SENSITIVE=['missing_minutes','missing_usage','starter_projection_change']+[s+'_out_rate' for s in STATS.values()]+[s+'_available_chain' for s in STATS.values()]
