#!/usr/bin/env python3
"""Round 82 P8 preregistered developmental replay; no network or protected pools."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
P=Path(__file__).resolve().parent;R=Path('research/codex_buckwild_2026-11-17')
alias={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAN','UTAH':'UTA','WSH':'WAS'}
paths=[R/f'lanes/nba_sims/round_50/game_logs_{s}.parquet' for s in ['2023-24','2024-25','2025-26']]+[Path('data/nba_factors/team_games.pkl'),Path('data/nba_factors/officials.pkl')]
c=Counter();tg=pd.read_pickle(paths[3]);tg=tg[tg.season.isin([2023,2024,2025])].copy();tg['gid']=tg.gid.astype(str);tg['date']=pd.to_datetime(tg.date,errors='coerce').dt.normalize();tg['team']=tg.team.replace(alias);tg['opp']=tg.opp.replace(alias)
o=pd.read_pickle(paths[4]);o['gid']=o.gid.astype(str);o=o[~o.gid.duplicated(keep=False)].set_index('gid');events=[]
for gid,g in tg.groupby('gid',sort=False):
 c['factor_games']+=1
 if len(g)!=2 or g.team.nunique()!=2 or g.date.nunique()!=1 or g.season.nunique()!=1 or g.date.isna().any() or g.home.nunique()!=2 or g.neutral.ne(0).any() or gid not in o.index:c['bad_factor_game']+=1;continue
 h=g.loc[g.home==1];a=g.loc[g.home==0]
 if len(h)!=1 or len(a)!=1:c['bad_factor_game']+=1;continue
 h=h.iloc[0];a=a.iloc[0];officials=o.at[gid,'officials'];fta=g.fta.to_numpy(dtype=float)
 if h.opp!=a.team or a.opp!=h.team or not isinstance(officials,list) or len(officials)!=3 or len(set(officials))!=3 or not all(isinstance(x,str) and x.strip() for x in officials) or not np.isfinite(fta).all() or (fta<0).any():c['bad_factor_game']+=1;continue
 events.append({'gid':gid,'date':h.date,'season':int(h.season),'home':h.team,'away':a.team,'officials':officials,'fta':float(fta.sum())})
byday=defaultdict(list)
for g in events:byday[g['date']].append(g)
rhist=defaultdict(list);league=[];crews={}
for day,batch in sorted(byday.items()):
 for g in batch:
  if league and all(len(rhist[n])>=5 for n in g['officials']):
   l=np.mean(league);v=np.mean([(sum(rhist[n])+30*l)/(len(rhist[n])+30)-l for n in g['officials']])/5
   key=(g['season'],day,g['home'],g['away']);crews.setdefault(key,[]).append((g['gid'],float(v)))
  else:c['crew_warmup']+=1
 for g in batch:
  league.append(g['fta'])
  for n in g['officials']:rhist[n].append(g['fta'])
rows=[]
for season,path in zip(['2023-24','2024-25','2025-26'],paths[:3]):
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','minutes','pts','fga','fta'])
 d.game_date=pd.to_datetime(d.game_date).dt.normalize();d.game_id=d.game_id.astype(str);d.player_id=d.player_id.astype(str)
 assert d.season.eq(season).all() and d.game_id.str.match(r'^002\d{7}$').all()
 bad=(d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['game_date','player_id'],keep=False)|d[['team','opponent','home','minutes','pts','fga','fta']].isna().any(axis=1)|(d.minutes<=0)|(d.minutes>63)|(d.pts<0)|(d.fga<0)|(d.fta<0))
 badgames=set(d.loc[bad,'game_id']);games=[]
 for gid,g in d.groupby('game_id',sort=False):
  valid=gid not in badgames and g.team.nunique()==2 and g.game_date.nunique()==1;sides=[]
  for team,q in g.groupby('team'):
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 220<=q.minutes.sum()<=320 or not 30<=q.pts.sum()<=200:valid=False
   sides.append({'team':team,'opp':q.opponent.iloc[0],'home':bool(q.home.iloc[0]),'points':int(q.pts.sum()),'players':{x.player_id:(float(x.minutes),int(x.pts),int(x.fga),int(x.fta)) for x in q.itertuples()}})
  if len(sides)!=2 or (len(sides)==2 and (sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['points']==sides[1]['points'])):valid=False
  games.append({'gid':gid,'date':g.game_date.iloc[0],'sides':sides,'valid':valid})
 bd=defaultdict(list)
 for g in games:bd[g['date']].append(g)
 hist=defaultdict(list)
 for day,batch in sorted(bd.items()):
  teamcounts=Counter(s['team'] for g in batch for s in g['sides'])
  for g in batch:
   if any(teamcounts[s['team']]!=1 for s in g['sides']):g['valid']=False
   if not g['valid']:c['bad_nba_game']+=1;continue
   home=next(s['team'] for s in g['sides'] if s['home']);away=next(s['team'] for s in g['sides'] if not s['home']);key=(int(season[:4]),day,home,away);matches=crews.get(key,[])
   if len(matches)!=1:c['no_unique_ready_crew']+=1;continue
   for side in g['sides']:
    prior=hist[side['team']][-10:]
    if len(prior)<10:c['team_warmup']+=1;continue
    for pid,(mins,pts,fga,fta) in side['players'].items():
     own=[x['players'][pid] for x in prior if pid in x['players']]
     if len(own)<8:c['player_warmup']+=1;continue
     vals=np.array(own);draw=(vals[:,3].sum()/(vals[:,2].sum()+1)-.25)/.25;crew=matches[0][1]
     rows.append({'season':season,'date':str(day.date()),'game':g['gid'],'factor_gid':matches[0][0],'team':side['team'],'pid':pid,'fta':fta,'minutes':float(vals[:,0].mean()/30),'draw':float(draw),'crew':crew,'rate2':float(((vals[:,3]>=2).sum()+1)/(len(own)+2)),'rate5':float(((vals[:,3]>=5).sum()+1)/(len(own)+2))})
  for g in batch:
   if g['valid']:
    for s in g['sides']:hist[s['team']].append(s)
d=pd.DataFrame(rows);c['eligible_appearances']=len(d);assert not d.duplicated(['game','pid']).any()
def fit(X,y):
 def fn(b):
  z=X@b;v=np.mean(np.logaddexp(0,z)-y*z)+.01*np.sum(b[1:]**2);grad=X.T@(expit(z)-y)/len(y);grad[1:]+=.02*b[1:];return v,grad
 x=minimize(fn,np.zeros(X.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000});assert np.max(np.abs(fn(x.x)[1]))<1e-6;return x.x
def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def stats(v,groups,seed):
 _,idx=np.unique(groups,return_inverse=True);s=np.bincount(idx,weights=v);n=np.bincount(idx);rng=np.random.default_rng(seed);boot=[];cnt=0
 for i in range(40):
  ix=rng.integers(0,len(s),(250,len(s)));boot.extend((s[ix].sum(axis=1)/n[ix].sum(axis=1)).tolist())
 for i in range(80):cnt+=int((np.abs(rng.choice([-1,1],(250,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return np.quantile(boot,[.025,.975]).tolist(),(cnt+1)/20001
out={'prereg_commit':'c635eca006258c73b3d23c160bf3e33eb05ac06e','source_sha256':{str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths},'counts':dict(c),'predictive':{},'economic':'NEEDS_FORWARD_DATA','family_m':6}
pvals=[]
for floor in (2,5):
 y=(d.fta.to_numpy()>=floor).astype(float);rate=d[f'rate{floor}'].to_numpy();A=np.column_stack([np.ones(len(d)),np.log(rate/(1-rate)),d.minutes,d.draw,d.crew]);B=np.column_stack([A,d.draw*d.crew]);train=d.season.eq('2023-24').to_numpy();b0=fit(A[train],y[train]);b1=fit(B[train],y[train]);p0=np.clip(expit(A@b0),.001,.999);p1=np.clip(expit(B@b1),.001,.999);delta=ll(y,p0)-ll(y,p1);splits={}
 for name,mask in [('2024-25',d.season.eq('2024-25').to_numpy()),('2025-26',d.season.eq('2025-26').to_numpy()),('pooled',d.season.isin(['2024-25','2025-26']).to_numpy())]:
  z=d.loc[mask];ci,p=stats(delta[mask],z.date.to_numpy(),82000+floor)
  splits[name]={'n':len(z),'games':int(z.game.nunique()),'dates':int(z.date.nunique()),'hit':float(y[mask].mean()),'baseline_mean':float(p0[mask].mean()),'challenger_mean':float(p1[mask].mean()),'baseline_ll':float(ll(y[mask],p0[mask]).mean()),'challenger_ll':float(ll(y[mask],p1[mask]).mean()),'baseline_brier':float(np.mean((y[mask]-p0[mask])**2)),'challenger_brier':float(np.mean((y[mask]-p1[mask])**2)),'gain':float(delta[mask].mean()),'ci':ci,'p':p}
 out['predictive'][str(floor)]={'baseline_coeff':b0.tolist(),'challenger_coeff':b1.tolist(),'splits':splits};pvals.append(splits['pooled']['p'])
pvals.extend([1.]*4);m=len(pvals);order=np.argsort(pvals);qs=np.ones(m);v=1.
for rank in range(m,0,-1):
 i=order[rank-1];v=min(v,pvals[i]*m*sum(1/k for k in range(1,m+1))/rank);qs[i]=v
for i,floor in enumerate((2,5)):
 obj=out['predictive'][str(floor)];s=obj['splits'];obj['by_q']=float(qs[i]);obj['lead']=bool(all(s[x]['n']>=100 and s[x]['dates']>=30 and s[x]['gain']>0 for x in ('2024-25','2025-26')) and s['pooled']['ci'][0]>0 and qs[i]<.10)
out['audit_sample']=d[d.season.isin(['2024-25','2025-26'])].sort_values(['date','game','pid']).iloc[[0,100,1000,-1]].to_dict('records')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2,allow_nan=False))
