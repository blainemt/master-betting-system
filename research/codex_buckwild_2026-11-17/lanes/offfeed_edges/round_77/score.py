"""Fixed historical developmental replay. No current-season or live database reads."""
from pathlib import Path
from collections import Counter, defaultdict
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson

P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz', dtype={'gid':str})
p=pd.concat([pd.read_csv(P.parent/'round_73/players.csv.gz',dtype={'game_id':str,'player_id':str}),pd.read_csv(P.parent/'round_74/extra_players.csv.gz',dtype={'game_id':str,'player_id':str})],ignore_index=True)
assert x.season.between(2021,2025).all() and p.season.between(2021,2025).all()
assert not p.duplicated(['game_id','player_id']).any()
def active(s):
 try:
  a,b=str(s).split(':');return int(a)*60+int(b)>0
 except (ValueError,TypeError):return False
p=p[p.role.isin(['forwards','defense']) & p.toi.map(active)].sort_values(['date','game_id','player_id'])
team_by_day=defaultdict(list); opponents={}; bad_games=0
for game,g in x.groupby('gid',sort=False):
 h=g[g.side=='home'];a=g[g.side=='away']
 if len(g)!=2 or len(h)!=1 or len(a)!=1 or h.iloc[0].game_date!=a.iloc[0].game_date or h.iloc[0].team==a.iloc[0].team:
  bad_games+=1;continue
 h=h.iloc[0];a=a.iloc[0]
 if not (pd.notna(h.sog) and pd.notna(a.sog) and h.arena==h.team and a.arena==h.team):bad_games+=1;continue
 opponents[game]=str(h.team)
 team_by_day[h.game_date].extend([(str(h.team),float(a.sog)),(str(a.team),float(h.sog))])
player_by_day={d:g for d,g in p.groupby('date',sort=False)}
prev=defaultdict(lambda:[0,0]);allowed=defaultdict(lambda:[0,0.]);rows=[];ex={2024:Counter(),2025:Counter()}
for day in sorted(set(team_by_day)|set(player_by_day)):
 g=player_by_day.get(day)
 if g is not None:
  for r in g.itertuples(index=False):
   if r.season not in (2024,2025) or r.home!=0:continue
   opp=opponents.get(r.game_id)
   if opp is None:ex[r.season]['unmatched_game']+=1;continue
   n,s=prev[r.player_id]
   if n<3:ex[r.season]['fewer_than_3_prior']+=1;continue
   ng,shots=allowed[opp]
   f=float(np.clip(((shots+600)/(ng+20))/30,.8,1.2))
   rows.append((r.season,day,r.game_id,r.player_id,int(r.sog),(s+3.6)/(n+2),f,ng,opp))
  for r in g.itertuples(index=False):
   v=prev[r.player_id];v[0]+=1;v[1]+=int(r.sog)
 for team,shots in team_by_day.get(day,[]):
  v=allowed[team];v[0]+=1;v[1]+=shots

df=pd.DataFrame(rows,columns=['year','date','game','player','sog','mu','factor','opponent_prior_games','opponent'])
assert not df.duplicated(['game','player']).any()
assert df.factor.between(.8,1.2).all()
rngg=np.random.default_rng(770077);rngd=np.random.default_rng(770078)
def prob(mu,k):
 q=np.clip(poisson.sf(k-1,mu),.005,.995)
 return np.clip(1/(1+np.exp(-(np.log(q/(1-q))-.25))),.005,.995)
def boot(delta,cluster,rng):
 a=pd.DataFrame({'c':cluster,'d':delta}).groupby('c').d.agg(['sum','count']).to_numpy();n=len(a)
 v=rng.multinomial(n,[1/n]*n,size=5000)@a
 return v[:,0]/v[:,1]
result=[]
for year in (2024,2025):
 a=df[df.year==year]
 for k in (2,3):
  y=(a.sog.to_numpy()>=k).astype(float);base=prob(a.mu.to_numpy(),k)
  def ll(q):return -(y*np.log(q)+(1-y)*np.log1p(-q))
  for name,mu in [('persistence',a.mu*a.factor),('reversal',a.mu/a.factor)]:
   c=prob(mu.to_numpy(),k);delta=ll(base)-ll(c);point=float(delta.mean());gs=boot(delta,a.game,rngg);ds=boot(delta,a.date,rngd)
   result.append(dict(year=year,threshold=k,direction=name,n=len(a),games=int(a.game.nunique()),dates=int(a.date.nunique()),hit_rate=float(y.mean()),baseline_mean=float(base.mean()),challenger_mean=float(c.mean()),baseline_ll=float(ll(base).mean()),challenger_ll=float(ll(c).mean()),baseline_brier=float(np.mean((base-y)**2)),challenger_brier=float(np.mean((c-y)**2)),gain=point,game_ci95=np.quantile(gs,[.025,.975]).tolist(),date_ci95=np.quantile(ds,[.025,.975]).tolist(),p=float((1+np.count_nonzero(np.abs(gs-point)>=abs(point)))/5001)))
val=[r for r in result if r['year']==2025];ps=np.array([r['p'] for r in val]);order=np.argsort(ps)
for label,mult in [('bh',1),('by',sum(1/i for i in range(1,5)))]:
 adj=np.minimum(1,np.minimum.accumulate((ps[order]*4*mult/np.arange(1,5))[::-1])[::-1])
 for i,q in zip(order,adj):val[i][label]=float(q)
out={'results':result,'excluded':{str(k):dict(v) for k,v in ex.items()},'bad_team_games':bad_games,'valid_team_games':len(opponents),'comparison_count':8,'validation_family':4,'bootstrap_draws':5000,'factors':{str(y):{'mean':float(df[df.year==y].factor.mean()),'min':float(df[df.year==y].factor.min()),'max':float(df[df.year==y].factor.max()),'prior_opponent_games_min':int(df[df.year==y].opponent_prior_games.min())} for y in (2024,2025)}}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
