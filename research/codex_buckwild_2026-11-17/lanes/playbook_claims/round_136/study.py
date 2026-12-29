#!/usr/bin/env python3
"""Frozen chronological replay; never reads current-season or held-out outcomes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from collections import defaultdict,Counter
from pathlib import Path
import hashlib,json,subprocess
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.special import expit,logit
P=Path(__file__).resolve().parent; root=Path('/workspace/master-betting'); R=root/'research/codex_buckwild_2026-11-17'
rel=str((P/'PREREG.md').relative_to(root)); commit='fb7629ca1'
assert subprocess.check_output(['git','show',f'{commit}:{rel}'])==(P/'PREREG.md').read_bytes()
seasons=['2022-23','2023-24','2024-25','2025-26'];paths=[R/'lanes/nba_sims/round_50'/f'game_logs_{s}.parquet' for s in seasons];counts=Counter();coverage={};rows=[]
for season,path in zip(seasons,paths):
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','minutes','pts','ast','fg3m','fg3a']); d['game_id']=d.game_id.astype(str);d['player_id']=d.player_id.astype(str);d['date']=pd.to_datetime(d.game_date).dt.normalize()
 assert d.season.eq(season).all() and d.date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30').all()
 coverage[season]={'rows':len(d),'first':str(d.date.min().date()),'last':str(d.date.max().date())}
 bad=(d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['date','player_id'],keep=False)|d[['team','opponent','home','minutes','pts','fg3m','fg3a','date']].isna().any(axis=1)|(d.minutes<=0)|(d.minutes>63)|(d.pts<0)|(d.fg3m<0)|(d.fg3a<d.fg3m));badids=set(d.loc[bad,'game_id']);counts['bad_rows']+=int(bad.sum());games=[]
 for gid,g in d.groupby('game_id',sort=False):
  counts['source_games']+=1;ok=gid not in badids and g.date.nunique()==1 and bool(g.game_id.str.match(r'^002\d{7}$').all()) and g.team.nunique()==2;sides=[]
  for team,q in g.groupby('team'):
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 220<=q.minutes.sum()<=320:ok=False
   sides.append({'team':team,'opp':q.opponent.iloc[0],'home':bool(q.home.iloc[0]),'pts':int(q.pts.sum()),'players':{str(x.player_id):(float(x.minutes),int(x.ast),int(x.fg3m),int(x.fg3a)) for x in q.itertuples()}})
  if len(sides)!=2:ok=False
  elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:ok=False
  if not ok:counts['bad_games']+=1;continue
  games.append({'id':gid,'date':g.date.iloc[0],'sides':sides})
 days=defaultdict(list)
 for g in games:days[g['date']].append(g)
 hist=defaultdict(list)
 for day in sorted(days):
  batch=days[day];tc=Counter(s['team'] for g in batch for s in g['sides']);valid=[g for g in batch if all(tc[s['team']]==1 for s in g['sides'])];counts['same_day_repeat_games']+=len(batch)-len(valid)
  for g in valid:
   for s in g['sides']:
    h=hist[s['team']][-10:]
    if len(h)<10:counts['short_team_history']+=1;continue
    for pid,(minutes,ast,three,attempts) in s['players'].items():
     old=[x['players'][pid] for x in h if pid in x['players']]
     if len(old)<8:counts['short_player_history']+=1;continue
     vol=Counter()
     for prev in h:
      for other,v in prev['players'].items():vol[other]+=v[3]
     own=vol[pid];total=sum(vol.values());other=total-own
     if total<=0 or other<=0:counts['zero_attempt_history']+=1;continue
     concentration=sum(sorted((v for k,v in vol.items() if k!=pid),reverse=True)[:2])/other
     ownshare=own/total
     prior=Counter();appear=Counter()
     for previous in h[:-1]:
      for otherid,v in previous['players'].items():
       prior[otherid]+=v[3];appear[otherid]+=1
     denominator=sum(prior.values())
     if denominator<=0:counts['zero_prior_nine_attempts']+=1;continue
     missing=sum(v for otherid,v in prior.items() if otherid!=pid and appear[otherid]>=4 and otherid not in h[-1]['players'])/denominator
     rows.append({'missing_share':missing,'ownshare':ownshare,'other_conc':concentration,'interaction':ownshare*concentration,'season':season,'date':str(day.date()),'game':g['id'],'player':pid,'team':s['team'],'scoreless':int(old[-1][2]==0),'r1':(sum(v[2]>=1 for v in old)+1)/(len(old)+2),'r2':(sum(v[2]>=2 for v in old)+1)/(len(old)+2),'minutes':np.mean([v[0] for v in old])/30,'mean_attempts':np.mean([v[3] for v in old])/5,'mean_makes':np.mean([v[2] for v in old])/3,'last_minutes':old[-1][0]/30,'last_attempts':old[-1][3]/5,'three':three,'history_n':len(old)})
  for g in valid:
   for s in g['sides']:hist[s['team']].append(s)
d=pd.DataFrame(rows);assert not d.duplicated(['game','player']).any() and d.scoreless.isin([0,1]).all();tr=d.season.isin(seasons[:2]).to_numpy();counts['eligible']=len(d)
def fit(A,y):
 def fun(b):
  z=A@b;grad=A.T@(expit(z)-y)/len(y);grad[1:]+=.02*b[1:];return np.mean(np.logaddexp(0,z)-y*z)+.01*(b[1:]@b[1:]),grad
 r=minimize(fun,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000});assert np.max(np.abs(fun(r.x)[1]))<1e-6,r.message;return r.x
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def infer(delta,date,seed):
 _,i=np.unique(date,return_inverse=True);s=np.bincount(i,weights=delta);n=np.bincount(i);rng=np.random.default_rng(seed);boot=[];ext=0
 for _ in range(40):
  ix=rng.integers(0,len(s),(250,len(s)));boot.extend((s[ix].sum(axis=1)/n[ix].sum(axis=1)).tolist())
 for _ in range(80):ext+=int((np.abs(rng.choice([-1,1],(250,len(s)))@s)>=abs(s.sum())-1e-15).sum())
 return np.quantile(boot,[.025,.975]).tolist(),(ext+1)/20001
out={'prereg_commit':commit,'sources':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'coverage':coverage,'counts':dict(counts),'train_n':int(tr.sum()),'predictive':{},'economic':'NEEDS_FORWARD_DATA','economic_tests':0,'family_m':4};ps=[]
for floor in (1,2):
 y=(d.three.to_numpy()>=floor).astype(int);A=np.column_stack([np.ones(len(d)),logit(d[f'r{floor}'].to_numpy()),d.minutes.to_numpy(),d.mean_attempts.to_numpy(),d.mean_makes.to_numpy(),d.last_minutes.to_numpy(),d.last_attempts.to_numpy(),d.ownshare.to_numpy(),d.other_conc.to_numpy()]);A=np.column_stack([A,d.interaction.to_numpy()]);B=np.column_stack([A,d.missing_share.to_numpy()]);a=fit(A[tr],y[tr]);b=fit(B[tr],y[tr]);p=np.clip(expit(A@a),.001,.999);q=np.clip(expit(B@b),.001,.999);delta=loss(y,p)-loss(y,q);splits={}
 for label,mask in [(s,d.season.eq(s).to_numpy()) for s in seasons[2:]]+[('pooled',d.season.isin(seasons[2:]).to_numpy())]:
  z=d.loc[mask];yy=y[mask];ci,pv=infer(delta[mask],z.date,13600+floor)
  splits[label]={'n':len(z),'games':int(z.game.nunique()),'dates':int(z.date.nunique()),'missing_share_mean':float(z.missing_share.mean()),'missing_share_positive':int((z.missing_share>0).sum()),'hit':float(yy.mean()),'baseline_mean':float(p[mask].mean()),'challenger_mean':float(q[mask].mean()),'baseline_ll':float(loss(yy,p[mask]).mean()),'challenger_ll':float(loss(yy,q[mask]).mean()),'baseline_brier':float(np.mean((yy-p[mask])**2)),'challenger_brier':float(np.mean((yy-q[mask])**2)),'gain':float(delta[mask].mean()),'ci95_date':ci,'ci95_game':infer(delta[mask],z.game,13700+floor)[0],'p_two_sided':pv}
 out['predictive'][str(floor)]={'baseline_coefficients':a.tolist(),'challenger_coefficients':b.tolist(),'splits':splits};ps.append(splits['pooled']['p_two_sided'])
ps.extend([1.,1.]);order=np.argsort(ps);qv=np.empty(4);qv[order]=np.minimum(1,np.minimum.accumulate((np.array(ps)[order]*4*sum(1/i for i in range(1,5))/np.arange(1,5))[::-1])[::-1]);bh=np.empty(4);bh[order]=np.minimum(1,np.minimum.accumulate((np.array(ps)[order]*4/np.arange(1,5))[::-1])[::-1]);out['multiplicity']={'p':ps,'BY':qv.tolist(),'BH':bh.tolist()}
for i,floor in enumerate((1,2)):
 s=out['predictive'][str(floor)]['splits'];out['predictive'][str(floor)]['lead']=bool(all(s[k]['games']>=100 and s[k]['dates']>=30 and s[k]['gain']>0 for k in seasons[2:]) and s['pooled']['ci95_date'][0]>0 and s['pooled']['ci95_game'][0]>0 and qv[i]<.10)
out['audit_sample']=d[d.season.isin(seasons[2:])].sort_values(['date','game','player']).iloc[[0,1000,10000,-1]].to_dict('records')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2,allow_nan=False))
