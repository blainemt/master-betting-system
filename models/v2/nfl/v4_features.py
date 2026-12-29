"""Wave N strictly earlier-date explanatory/candidate inputs. No serving promotion."""
from collections import defaultdict
import numpy as np
import pandas as pd

FORM_STATS=('targets','receptions','receiving_yards','attempts','passing_yards','carries','rushing_yards')
GROUPS={
 'form':[f'n4_{s}_{n}' for s in FORM_STATS for n in (3,5)],
 'role':['n4_snap_trend','n4_route_proxy_trend'],
 'shares':[f'n4_{s}_{n}' for s in ('target_share','air_yards_share') for n in (3,5)],
 'defense':['n4_defense'],
 'pace':['n4_plays','n4_pass_rate'],
 'rest_home':['n4_rest','n4_short','n4_bye','n4_home'],
}
GROUPS['full']=list(dict.fromkeys(c for cols in GROUPS.values() for c in cols))

def player_form(history,season):
 """No team reset: a mover's history is retained in explanatory inputs only."""
 h=[r for r in history if r['season']==season];out={}
 for s in FORM_STATS+('target_share','air_yards_share'):
  a=np.array([r.get(s,0.) for r in h],float);scale=float(a.std()+1) if s in FORM_STATS and len(a) else 1.
  for n in (3,5):
   v=a[-n:];out[f'n4_{s}_{n}']=float((v.mean()-a.mean())*len(v)/(len(v)+5)/scale) if len(a)>=3 else 0.
 return out

def enrich_v4(frame,raw,games):
 histories=defaultdict(list);teams=defaultdict(list);defense=defaultdict(lambda:np.zeros(2));league=defaultdict(lambda:np.zeros(2));out={}
 queries={d:x for d,x in frame.drop_duplicates(['game_id','player_id']).groupby('date')};actual={d:x for d,x in raw.groupby('date')}
 for day in sorted(set(queries)|set(actual)):
  for r in queries.get(day,pd.DataFrame()).to_dict('records'):
   h=[x for x in histories[r['player_id']] if (pd.Timestamp(day)-pd.Timestamp(x['date'])).days<=365]
   g=games.loc[r['game_id']];home=r['team']==g.home_team;opp=g.away_team if home else g.home_team
   f=player_form(h,r['season']);a=h[-8:];t=teams[r['team']][-8:]
   snap=lambda n:float(np.mean([x.get('snap',0.) for x in a[-n:]])) if a else 0.
   attempts=float(np.mean([x[1] for x in t])) if t else 34.
   f.update(n4_snap_trend=snap(3)-snap(8),n4_route_proxy_trend=(snap(3)-snap(8))*attempts,
            n4_plays=float(np.mean([x[1]+x[2] for x in t])) if t else 60.,
            n4_pass_rate=float(np.mean([x[1]/max(x[1]+x[2],1) for x in t])) if t else .57,
            n4_rest=float(r['rest']),n4_short=float(r['rest']<=5),n4_bye=float(r['rest']>=12),n4_home=float(home))
   # Store each market's position/stat rate, shrunk with 50 prior opportunities.
   for market,(stat,den) in {'targets6':('targets','attempts'),'player_receptions':('receptions','targets'),'player_reception_yds':('receiving_yards','targets'),'player_pass_yds':('passing_yards','attempts'),'player_rush_yds':('rushing_yards','carries')}.items():
    n,d=defense[(opp,r['position'],stat)];ln,ld=league[(r['position'],stat)];prior=ln/ld if ld else 0.
    z=dict(f,n4_defense=float((n+50*prior)/(d+50)-prior));out[(r['game_id'],r['player_id'],market)]=z
  batch=actual.get(day,pd.DataFrame())
  for r in batch.to_dict('records'):
   g=games.loc[r['game_id']];opp=g.away_team if r['team']==g.home_team else g.home_team
   for stat,den in [('targets','attempts'),('receptions','targets'),('receiving_yards','targets'),('passing_yards','attempts'),('rushing_yards','carries')]:
    v=np.array([r.get(stat,0.),r.get(den,0.)]);defense[(opp,r['position'],stat)]+=v;league[(r['position'],stat)]+=v
   histories[r['player_id']].append(r)
  if len(batch):
   for (gid,team),b in batch.groupby(['game_id','team']):teams[team].append((day,float(b.attempts.sum()),float(b.carries.sum())))
 extra=pd.DataFrame([out[(r.game_id,r.player_id,r.market)] for r in frame.itertuples()],index=frame.index)
 return pd.concat([frame,extra],axis=1)
