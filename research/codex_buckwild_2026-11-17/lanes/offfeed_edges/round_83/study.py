#!/usr/bin/env python3
"""Round 83: fixed, completed-season NHL conditional rink diagnostic."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
src=P.parent/'round_4/nhl_2021_2025_slice.csv.gz'
x=pd.read_csv(src,dtype={'gid':str})
assert x.season.between(2021,2025).all() and not x.duplicated(['gid','team']).any()
x=x[(x.neutral_site_verified==0)&x.gid.notna()&x.team.notna()&x.arena.notna()&x.venue.notna()&x.game_date.notna()&x.sog.notna()&x.missed.notna()&(x.sog>=0)&(x.missed>=0)].copy()
x['attempts']=x.sog+x.missed
x=x[x.attempts>0].copy()
g=x.groupby('gid').agg(n=('side','size'), sides=('side',lambda a:tuple(sorted(a))), arenas=('arena','nunique'),venues=('venue','nunique'), seasons=('season','nunique'),dates=('game_date','nunique'),teams=('team','nunique'))
valid=g[(g.n==2)&(g.sides==('away','home'))&(g.arenas==1)&(g.venues==1)&(g.seasons==1)&(g.dates==1)&(g.teams==2)].index
x=x[x.gid.isin(valid)].copy()
rng=np.random.default_rng(83001); records=[]
for season in (2024,2025):
 tr=x[x.season<season].copy(); ev=x[x.season==season].copy(); away=tr[tr.side=='away']
 league=away.sog.sum()/away.attempts.sum()
 prior=away.groupby('team').agg(sog=('sog','sum'),attempts=('attempts','sum'),games=('gid','size'))
 prior['base']=(prior.sog+100*league)/(prior.attempts+100);prior=prior[prior.games>=10]
 mode=(tr.groupby(['arena','venue']).gid.nunique().reset_index(name='n').sort_values(['arena','n','venue'],ascending=[True,False,True]).drop_duplicates('arena')[['arena','venue']])
 tr=tr.merge(mode,on=['arena','venue'],how='inner',validate='many_to_one').join(prior[['base']],on='team',how='inner')
 paired=tr.groupby('gid').side.agg(lambda a:tuple(sorted(a))==('away','home'));tr=tr[tr.gid.isin(paired[paired].index)].copy()
 tr['residual']=tr.sog-tr.attempts*tr.base
 a=tr.groupby(['arena','side']).agg(res=('residual','sum'),attempts=('attempts','sum'),games=('gid','nunique')).reset_index();a['r']=a.res/(a.attempts+300)
 pivot=a.pivot(index='arena',columns='side',values='r');ng=a.groupby('arena').games.min();pivot['delta']=pivot['home']-pivot['away'];pivot=pivot[ng>=20][['delta']]
 before=ev.gid.nunique();ev=ev.merge(mode,on=['arena','venue'],how='inner',validate='many_to_one').join(prior[['base']],on='team',how='inner').join(pivot,on='arena',how='inner')
 paired=ev.groupby('gid').side.agg(lambda a:tuple(sorted(a))==('away','home'));ev=ev[ev.gid.isin(paired[paired].index)].sort_values(['gid','side']).copy()
 assert not ev.duplicated(['gid','side']).any()
 N=ev.attempts.to_numpy(float); Y=ev.sog.to_numpy(float); b=ev.base.to_numpy(float).clip(.005,.995);direction=np.where(ev.side=='home',1.,-1.)
 ids,gi=np.unique(ev.gid,return_inverse=True); games=len(ids); attempts=float(N.sum())
 for sign,label in ((1,'persistence'),(-1,'reversal')):
  rec={'season':season,'direction':label,'input_games':before,'games':games,'excluded_games':before-games,'attempts':int(attempts),'arenas':int(ev.arena.nunique()),'prior_games':int(tr.gid.nunique())}
  if games==0:rec['p_two_sided']=1.;records.append(rec);continue
  p=(b+sign*.5*direction*ev.delta.to_numpy(float)).clip(.005,.995)
  def ll(q):return -Y*np.log(q)-(N-Y)*np.log1p(-q)
  diff=ll(b)-ll(p); sums=np.bincount(gi,weights=diff); counts=np.bincount(gi,weights=N);boot=[]
  for _ in range(50):
   ix=rng.integers(0,games,size=(100,games));boot.extend(sums[ix].sum(axis=1)/counts[ix].sum(axis=1))
  boot=np.array(boot);pval=min(1.,2*min((int((boot<=0).sum())+1)/5001,(int((boot>=0).sum())+1)/5001))
  def bs(q):return float((Y*(1-q)**2+(N-Y)*q**2).sum()/attempts)
  rec.update(observed=float(Y.sum()/attempts),baseline_mean=float(np.dot(N,b)/attempts),adjusted_mean=float(np.dot(N,p)/attempts),baseline_ll=float(ll(b).sum()/attempts),adjusted_ll=float(ll(p).sum()/attempts),gain=float(diff.sum()/attempts),ci95=np.quantile(boot,[.025,.975]).tolist(),p_two_sided=pval,baseline_brier=bs(b),adjusted_brier=bs(p));records.append(rec)
m=4; h=sum(1/k for k in range(1,m+1)); order=sorted(range(m),key=lambda i:records[i]['p_two_sided']); q=1.
for rank in range(m,0,-1):
 j=order[rank-1]; q=min(q,records[j]['p_two_sided']*m*h/rank);records[j]['by_q']=float(q)
complete=all('gain' in r for r in records);passed=False
for label in ('persistence','reversal'):
 pair=[r for r in records if r['direction']==label]
 if all('gain' in r and r['gain']>0 for r in pair) and pair[1]['ci95'][0]>0 and pair[1]['by_q']<.1:passed=True
out={'prereg_commit':'2f35832317204db3833cacb4cae8579866087841','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'family_m':m,'bootstrap_draws':5000,'verdict':'DEVELOPMENTAL_LEAD' if passed else ('NOT_GO' if complete else 'NEEDS_FORWARD_DATA'),'results':records}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2,allow_nan=False))
