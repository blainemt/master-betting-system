from collections import defaultdict, deque, Counter
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_30'/'nhl_team_games.csv',usecols=['gid','season','game_date','team','side','sog','arena','neutral_site_verified'],dtype={'gid':str})
assert x.season.between(2021,2025).all() and not x.duplicated(['gid','side']).any()
a=x[x.side.eq('away')].rename(columns={'team':'away','sog':'away_sog','season':'aseason','game_date':'adate'})
h=x[x.side.eq('home')][['gid','team','season','game_date','arena','neutral_site_verified']].rename(columns={'team':'home','season':'hseason','game_date':'hdate'})
g=a.merge(h,on='gid',how='outer',validate='one_to_one',suffixes=('_away',''))
ex=Counter();valid=[]
for r in g.itertuples(index=False):
 if pd.isna(r.away) or pd.isna(r.home) or pd.isna(r.away_sog) or r.aseason!=r.hseason or r.adate!=r.hdate:ex['bad_pair']+=1;continue
 if r.neutral_site_verified!=0:ex['neutral_or_unverified']+=1;continue
 if pd.isna(r.arena) or r.arena!=r.home:ex['arena_not_home_id']+=1;continue
 valid.append((r.gid,int(r.aseason),r.adate,r.away,r.home,float(r.away_sog),r.arena))
g=pd.DataFrame(valid,columns=['gid','season','date','away','home','shots','arena']).sort_values(['date','gid'])
A=defaultdict(lambda:deque(maxlen=20));D=defaultdict(lambda:deque(maxlen=20));L=deque(maxlen=300);residuals=defaultdict(lambda:[0.,0.,0]);pred=[]
for date,day in g.groupby('date',sort=True):
 for r in day.itertuples(index=False):
  if min(len(A[r.away]),len(D[r.home]))<10 or len(L)<100:
   ex[f'{r.season}_insufficient_history']+=1;continue
  ref=np.mean(L);b=(sum(A[r.away])+10*ref)/(len(A[r.away])+10)*(sum(D[r.home])+10*ref)/(len(D[r.home])+10)/ref
  years=[2023] if r.season==2024 else [2023,2024] if r.season==2025 else []
  os=sum(residuals[(y,r.arena)][0] for y in years);ps=sum(residuals[(y,r.arena)][1] for y in years);ct=sum(residuals[(y,r.arena)][2] for y in years)
  pred.append((r.season,r.date,r.gid,r.arena,r.shots,b,b*(os+100)/(ps+100),ct))
 for r in day.itertuples(index=False):
  # Save residuals from forecasts made before any results of this date.
  pass
 for v in pred[-len(day):]:
  if v[1]==date and v[0] in (2023,2024):
   q=residuals[(v[0],v[3])];q[0]+=v[4];q[1]+=v[5];q[2]+=1
 for r in day.itertuples(index=False):A[r.away].append(r.shots);D[r.home].append(r.shots);L.append(r.shots)
t=pd.DataFrame(pred,columns=['season','date','gid','arena','shots','base','adjusted','index_games']);rng=np.random.default_rng(680068);results=[]
for year in (2024,2025):
 d=t[t.season.eq(year)];n=len(d);nd=d.date.nunique()
 for k in (25,30,35):
  y=(d.shots.to_numpy()>=k).astype(float);p=np.clip(poisson.sf(k-1,d.base.to_numpy()),.005,.995);q=np.clip(poisson.sf(k-1,d.adjusted.to_numpy()),.005,.995)
  ll=lambda x:-(y*np.log(x)+(1-y)*np.log1p(-x));delta=ll(p)-ll(q);m=float(delta.mean()) if n else None
  z={'season':year,'threshold':k,'n':n,'dates':nd,'hits':int(y.sum()),'base_p':float(p.mean()),'adjusted_p':float(q.mean()),'hit_rate':float(y.mean()),'base_ll':float(ll(p).mean()),'adjusted_ll':float(ll(q).mean()),'base_brier':float(np.mean((y-p)**2)),'adjusted_brier':float(np.mean((y-q)**2)),'gain':m,'p':1.,'index_games_min':int(d.index_games.min()),'index_games_max':int(d.index_games.max())}
  if n>=150 and nd>=20:
   boot=np.concatenate([rng.multinomial(n,np.full(n,1/n),size=100)@delta/n for _ in range(100)])
   z['ci95']=np.quantile(boot,[.025,.975]).tolist();z['p']=float((1+np.count_nonzero(np.abs(boot-m)>=abs(m)))/10001)
   if k==30:
    bydate=pd.DataFrame({'date':d.date.to_numpy(),'delta':delta}).groupby('date').agg(s=('delta','sum'),n=('delta','size')).to_numpy(); ns=len(bydate)
    weights=rng.multinomial(ns,np.full(ns,1/ns),size=10000); b=weights@bydate;z['date_cluster_ci95']=np.quantile(b[:,0]/b[:,1],[.025,.975]).tolist()
  results.append(z)
for label,mult in [('bh_q',1),('by_q',sum(1/i for i in range(1,7)))]:
 order=np.argsort([r['p'] for r in results]); v=1.
 for j in range(5,-1,-1):
  i=order[j]; v=min(v,results[i]['p']*6*mult/(j+1)); results[i][label]=float(min(v,1.))
out={'results':results,'exclusions':dict(ex),'eligible_games':len(g),'family_size':6,'tests_run':sum('ci95' in x for x in results),'historical_validation_exposed':True,'no_market_test':True}
(P/'rink_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
