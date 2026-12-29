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
x['attempts']=x.sog+x.missed;x=x[x.attempts>0].copy()
g=x.groupby('gid').agg(n=('side','size'),sides=('side',lambda a:tuple(sorted(a))),arenas=('arena','nunique'),venues=('venue','nunique'),seasons=('season','nunique'),dates=('game_date','nunique'),teams=('team','nunique'))
valid=g[(g.n==2)&(g.sides==('away','home'))&(g.arenas==1)&(g.venues==1)&(g.seasons==1)&(g.dates==1)&(g.teams==2)].index
x=x[x.gid.isin(valid)&(x.side=='away')].copy()
records=[]
for season in (2024,2025):
 tr=x[x.season==season-1].copy(); ev=x[x.season==season].copy(); before=len(ev)
 league=tr.sog.sum()/tr.attempts.sum()
 team=tr.groupby('team').agg(sog=('sog','sum'),attempts=('attempts','sum'),games=('gid','size'))
 team['base']=(team.sog+100*league)/(team.attempts+100)
 arena_team=tr.groupby(['arena','team']).agg(sog_a=('sog','sum'),attempts_a=('attempts','sum'),games_a=('gid','size'))
 fit=tr.join(team[['sog','attempts','games']].rename(columns={'sog':'team_sog','attempts':'team_attempts','games':'team_games'}),on='team').join(arena_team,on=['arena','team'])
 fit=fit[fit.team_games-fit.games_a>=10].copy()
 fit['outside_rate']=(fit.team_sog-fit.sog_a+100*league)/(fit.team_attempts-fit.attempts_a+100)
 fit['residual']=fit.sog-fit.attempts*fit.outside_rate
 arena=fit.groupby('arena').agg(residual=('residual','sum'),attempts=('attempts','sum'),games=('gid','size'))
 arena['shift']=arena.residual/(arena.attempts+500);arena=arena[arena.games>=20]
 mode=tr.groupby(['arena','venue']).size().reset_index(name='n').sort_values(['arena','n','venue'],ascending=[True,False,True]).drop_duplicates('arena').set_index('arena')['venue']
 ev=ev.join(team[team.games>=10][['base']],on='team',how='inner'); after_team=len(ev)
 ev=ev.join(arena[['shift']],on='arena',how='inner'); after_arena=len(ev)
 ev=ev.join(mode.rename('prior_venue'),on='arena',how='inner');ev=ev[ev.venue==ev.prior_venue].copy()
 assert not ev.gid.duplicated().any()
 Y=ev.sog.to_numpy(float);N=ev.attempts.to_numpy(float);base=np.clip(ev.base.to_numpy(float),.005,.995);games=len(ev)
 if not games: continue
 rng=np.random.default_rng(85000+season);ix=rng.integers(0,games,size=(5000,games))
 def ll(q):return -Y*np.log(q)-(N-Y)*np.log1p(-q)
 def brier(q):return float(np.sum(Y*(1-q)**2+(N-Y)*q*q)/N.sum())
 for sign,label in ((1,'persistence'),(-1,'reversal')):
  p=np.clip(base+sign*ev['shift'].to_numpy(float),.005,.995);diff=ll(base)-ll(p);boot=diff[ix].sum(axis=1)/N[ix].sum(axis=1)
  pv=min(1.,2*min((int((boot<=0).sum())+1)/5001,(int((boot>=0).sum())+1)/5001))
  records.append(dict(season=season,direction=label,games=games,eligible_before_team=before,excluded_team=before-after_team,excluded_arena=after_team-after_arena,excluded_venue=after_arena-games,attempts=int(N.sum()),prior_games=len(tr),fit_games=len(fit),prior_league=float(league),observed=float(Y.sum()/N.sum()),baseline_mean=float(np.dot(N,base)/N.sum()),adjusted_mean=float(np.dot(N,p)/N.sum()),baseline_ll=float(ll(base).sum()/N.sum()),adjusted_ll=float(ll(p).sum()/N.sum()),gain=float(diff.sum()/N.sum()),baseline_brier=brier(base),adjusted_brier=brier(p),ci95=np.quantile(boot,[.025,.975]).tolist(),p_two_sided=pv))
m=4;h=sum(1/i for i in range(1,m+1)); padded=records+[{'p_two_sided':1.} for _ in range(m-len(records))];order=sorted(range(m),key=lambda i:padded[i]['p_two_sided'])
for method,factor in [('bh',1),('by',h)]:
 q=1.
 for rank in range(m,0,-1):
  j=order[rank-1];q=min(q,padded[j]['p_two_sided']*m*factor/rank);padded[j][method+'_q']=float(q)
passed=len(records)==4 and any(all(z['gain']>0 for z in records if z['direction']==d) and next(z for z in records if z['direction']==d and z['season']==2025)['ci95'][0]>0 and next(z for z in records if z['direction']==d and z['season']==2025)['by_q']<.1 for d in ('persistence','reversal'))
out={'prereg_commit':'800f793719bf97edf37382d322b7619967a1aa0a','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'family_tests':m,'scored_tests':len(records),'bootstrap_draws':5000,'verdict':('NEEDS_FORWARD_DATA' if len(records)<4 else ('DEVELOPMENTAL_LEAD' if passed else 'NOT_GO')),'results':records}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
