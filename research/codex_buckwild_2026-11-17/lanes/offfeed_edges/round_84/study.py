#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
src=P.parent/'round_4/nhl_2021_2025_slice.csv.gz'
x=pd.read_csv(src,dtype={'gid':str})
assert x.season.between(2021,2025).all() and not x.duplicated(['gid','team']).any()
x=x[(x.neutral_site_verified==0)&x.gid.notna()&x.team.notna()&x.arena.notna()&x.venue.notna()&x.game_date.notna()&x.sog.notna()&x.missed.notna()&(x.sog>=0)&(x.missed>=0)].copy()
x['attempts']=x.sog+x.missed
x=x[x.attempts>0].copy()
g=x.groupby('gid').agg(n=('side','size'),sides=('side',lambda a:tuple(sorted(a))),arenas=('arena','nunique'),venues=('venue','nunique'),seasons=('season','nunique'),dates=('game_date','nunique'),teams=('team','nunique'))
valid=g[(g.n==2)&(g.sides==('away','home'))&(g.arenas==1)&(g.venues==1)&(g.seasons==1)&(g.dates==1)&(g.teams==2)].index
x=x[x.gid.isin(valid)&(x.side=='away')].copy()
records=[]
for season in (2024,2025):
 tr=x[x.season<season];ev=x[x.season==season];recent=tr[tr.season==season-1]
 league=tr.sog.sum()/tr.attempts.sum(); recent_rate=recent.sog.sum()/recent.attempts.sum();delta=recent_rate-league
 team=tr.groupby('team').agg(sog=('sog','sum'),attempts=('attempts','sum'),games=('gid','size'))
 team['base']=(team.sog+100*league)/(team.attempts+100);team=team[team.games>=10]
 before=len(ev);ev=ev.join(team[['base']],on='team',how='inner');assert not ev.gid.duplicated().any()
 Y=ev.sog.to_numpy(float);N=ev.attempts.to_numpy(float);base=ev.base.to_numpy(float);games=len(ev); assert games>0
 rng=np.random.default_rng(84000+season);ix=rng.integers(0,games,size=(5000,games));
 for sign,label in ((1,'persistence'),(-1,'reversal')):
  p=np.clip(base+sign*delta,.005,.995)
  def ll(q):return -Y*np.log(q)-(N-Y)*np.log1p(-q)
  def brier(q):return float(np.sum(Y*(1-q)**2+(N-Y)*q**2)/N.sum())
  diff=ll(base)-ll(p);boot=diff[ix].sum(axis=1)/N[ix].sum(axis=1)
  pv=min(1.,2*min((int((boot<=0).sum())+1)/5001,(int((boot>=0).sum())+1)/5001))
  records.append(dict(season=season,direction=label,games=games,eligible_before_team=before,excluded_team=before-games,attempts=int(N.sum()),prior_games=len(tr),recent_games=len(recent),prior_league=float(league),recent_league=float(recent_rate),delta=float(delta),observed=float(Y.sum()/N.sum()),baseline_mean=float(np.dot(N,base)/N.sum()),adjusted_mean=float(np.dot(N,p)/N.sum()),baseline_ll=float(ll(base).sum()/N.sum()),adjusted_ll=float(ll(p).sum()/N.sum()),gain=float(diff.sum()/N.sum()),baseline_brier=brier(base),adjusted_brier=brier(p),ci95=np.quantile(boot,[.025,.975]).tolist(),p_two_sided=pv))
m=len(records);h=sum(1/i for i in range(1,m+1));order=sorted(range(m),key=lambda i:records[i]['p_two_sided'])
for method,factor in [('bh',1),('by',h)]:
 q=1.
 for rank in range(m,0,-1):
  j=order[rank-1];q=min(q,records[j]['p_two_sided']*m*factor/rank);records[j][method+'_q']=float(q)
passed=any(all(z['gain']>0 for z in [r for r in records if r['direction']==d]) and next(r for r in records if r['direction']==d and r['season']==2025)['ci95'][0]>0 and next(r for r in records if r['direction']==d and r['season']==2025)['by_q']<.1 for d in ('persistence','reversal'))
out={'prereg_commit':'a76d11b0653bce4d17ebb0e2e3089f15df8d2de4','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'family_tests':m,'bootstrap_draws':5000,'verdict':'DEVELOPMENTAL_LEAD' if passed else 'NOT_GO','results':records}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
