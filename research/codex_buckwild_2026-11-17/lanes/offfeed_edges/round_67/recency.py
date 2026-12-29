from collections import defaultdict,deque,Counter
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
src=P.parent/'round_30'/'nhl_team_games.csv'
x=pd.read_csv(src,usecols=['gid','season','game_date','team','side','sog'],dtype={'gid':str})
assert x.season.between(2021,2025).all()
assert not x.duplicated(['gid','side']).any()
a=x[x.side.eq('away')].rename(columns={'team':'away','sog':'away_sog'})
h=x[x.side.eq('home')][['gid','team']].rename(columns={'team':'home'})
games=a.merge(h,on='gid',how='left',validate='one_to_one').sort_values(['game_date','gid'])
assert not games.gid.duplicated().any()
attack=defaultdict(lambda:[0,0.]);defense=defaultdict(lambda:[0,0.]);ar=defaultdict(lambda:deque(maxlen=20));dr=defaultdict(lambda:deque(maxlen=20)); league=deque(maxlen=300);scored=[];excluded=Counter()
for date,day in games.groupby('game_date',sort=True):
 for r in day.itertuples(index=False):
  if r.season not in (2024,2025):continue
  if pd.isna(r.home) or pd.isna(r.away) or pd.isna(r.away_sog): excluded[f'{r.season}:identity_or_result']+=1;continue
  na,sa=attack[r.away];nd,sd=defense[r.home]
  if min(na,nd)<10 or len(league)<100:excluded[f'{r.season}:insufficient_history']+=1;continue
  ref=float(np.mean(league)); ra=ar[r.away];rd=dr[r.home]
  base=(sa+280)/(na+10)*(sd+280)/(nd+10)/28
  alt=(sum(ra)+10*ref)/(len(ra)+10)*(sum(rd)+10*ref)/(len(rd)+10)/ref
  scored.append((r.season,r.gid,date,float(r.away_sog),base,alt))
 for r in day.itertuples(index=False):
  if pd.isna(r.home) or pd.isna(r.away) or pd.isna(r.away_sog):continue
  v=float(r.away_sog);attack[r.away][0]+=1;attack[r.away][1]+=v;defense[r.home][0]+=1;defense[r.home][1]+=v;ar[r.away].append(v);dr[r.home].append(v);league.append(v)
d=pd.DataFrame(scored,columns=['season','gid','date','sog','base','alt']); rng=np.random.default_rng(670068);results={}
for year in (2024,2025):
 t=d[d.season.eq(year)];n=len(t);dates=t.date.nunique();stats=[]
 for k in (25,30,35):
  z={'threshold':k,'n':n,'games':n,'dates':dates,'p_correction':1.}
  if n:
   y=(t.sog.to_numpy()>=k).astype(float);p=np.clip(poisson.sf(k-1,t.base.to_numpy()),.005,.995);q=np.clip(poisson.sf(k-1,t.alt.to_numpy()),.005,.995)
   ll=lambda a:-(y*np.log(a)+(1-y)*np.log1p(-a));delta=ll(p)-ll(q);m=float(delta.mean())
   z.update(hits=int(y.sum()),hit_rate=float(y.mean()),baseline_probability=float(p.mean()),challenger_probability=float(q.mean()),baseline_logloss=float(ll(p).mean()),challenger_logloss=float(ll(q).mean()),baseline_brier=float(np.mean((y-p)**2)),challenger_brier=float(np.mean((y-q)**2)),gain=m)
   if n>=150 and dates>=20:
    b=[]
    for start in range(0,10000,100):b.extend((rng.multinomial(n,np.full(n,1/n),size=100)@delta/n).tolist())
    b=np.array(b);z.update(ci95=[float(v) for v in np.quantile(b,[.025,.975])],p_correction=float((1+np.count_nonzero(np.abs(b-m)>=abs(m)))/10001))
  stats.append(z)
 ps=[s['p_correction'] for s in stats];order=np.argsort(ps)
 for label,mult in [('bh',1),('by',1+1/2+1/3)]:
  v=1
  for j in range(2,-1,-1):
   i=order[j];v=min(v,ps[i]*3*mult/(j+1));stats[i][label+'_q']=float(min(v,1))
 results[str(year)]=stats
out={'results':results,'exclusions':dict(excluded),'family_size_per_year':3,'tests_completed':sum('ci95' in r for rr in results.values() for r in rr),'note':'Both seasons exposed; no economic prices or promotion; game bootstrap does not cover date/team dependencies.'}
(P/'recency_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
