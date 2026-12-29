#!/usr/bin/env python3
import os
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
rel=str((P/'PREREG.md').relative_to(Path.cwd()))
commit=subprocess.check_output(['git','log','-1','--format=%H','--',rel],text=True).strip()
assert commit and subprocess.check_output(['git','show',commit+':'+rel])==(P/'PREREG.md').read_bytes()
cols=['game_id','game_date','season','player_id','team','opponent','home','minutes','ast','fgm','fga','fg3m','fta','oreb','tov']
stat=['ast','fgm','fga','fg3m','fta','oreb','tov']
rows=[]; counts=Counter(); hashes={}
for season in ['2022-23','2023-24','2024-25','2025-26']:
 path=Path('research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50')/f'game_logs_{season}.parquet'
 hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
 d=pd.read_parquet(path,columns=cols);d.game_date=pd.to_datetime(d.game_date).dt.normalize();d.game_id=d.game_id.astype(str);d.player_id=d.player_id.astype(str)
 assert d.season.eq(season).all() and d.game_id.str.match(r'^002\d{7}$').all()
 bad=d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['game_date','player_id'],keep=False)|d[cols].isna().any(axis=1)|(d.minutes<=0)|(d.minutes>63)|(d[stat]<0).any(axis=1)|(d.fgm>d.fga)|(d.fg3m>d.fgm)
 invalid=set(d.loc[bad,'game_id']);byday=defaultdict(list)
 for gid,g in d.groupby('game_id',sort=False):
  sides=[];valid=gid not in invalid and g.team.nunique()==2 and g.game_date.nunique()==1
  for team,q in g.groupby('team'):
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1:valid=False
   sides.append({'team':str(team),'opp':str(q.opponent.iloc[0]),'home':bool(q.home.iloc[0]),'players':{r.player_id:(float(r.minutes),int(r.ast)) for r in q.itertuples()}})
  if len(sides)!=2 or (len(sides)==2 and (sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'])):valid=False
  byday[g.game_date.iloc[0]].append({'gid':gid,'sides':sides,'valid':valid})
 hist=defaultdict(list)
 for day,batch in sorted(byday.items()):
  teamcount=Counter(s['team'] for g in batch for s in g['sides'])
  for g in batch:
   if any(teamcount[s['team']]!=1 for s in g['sides']):g['valid']=False
   if not g['valid']:counts['invalid_games']+=1;continue
   away=next(s for s in g['sides'] if not s['home']);home=next(s for s in g['sides'] if s['home'])
   ah=hist[away['team']][-10:];hh=hist[home['team']][-10:]
   if len(ah)<10 or len(hh)<10:counts['short_team_history']+=1;continue
   universe=sorted(set().union(*(set(x['players']) for x in ah)))
   for pid in universe:
    present=np.array([pid in x['players'] for x in ah],dtype=bool)
    if present.sum()<5:counts['short_player_history']+=1;continue
    previous=[x['players'][pid] for x in ah if pid in x['players']];a=np.array([x[1] for x in previous]);m=np.array([x[0] for x in previous])
    absent=~present; streak=0
    for val in absent[::-1]:
     if not val:break
     streak+=1
    runs=int(absent[0])+int(np.sum(absent[1:] & ~absent[:-1]));latest=max(x['day'] for x in ah if pid in x['players'])
    if pid not in away['players']: continue
    y=int(away['players'][pid][1]>=3)
    zero_streak=0
    for value in a[::-1]:
     if value != 0: break
     zero_streak+=1
    rows.append({'season':season,'game':g['gid'],'date':str(day.date()),'pid':pid,'y':y,'appeared':1,'nprev':int(present.sum()),'mins':float(m.mean()),'astmean':float(a.mean()),'rate':float(((a>=3).sum()+1)/(len(a)+2)),'absence_streak':streak,'d1':int(a[-1]==0),'d2':zero_streak,'d3':float(a.std()),'d4':float(a.max()-a.mean()),'d5':float(a[-1]-a.mean())})
  for g in batch:
   if g['valid']:
    for side in g['sides']:hist[side['team']].append({**side,'day':day})
d=pd.DataFrame(rows);assert not d.duplicated(['game','pid']).any();assert (d.y<=d.appeared).all();counts['candidates']=len(d)
train=d.season.isin(['2022-23','2023-24']).to_numpy()
def fit(x,y):
 def f(b):
  z=x@b;grad=x.T@(expit(z)-y)/len(y);grad[1:]+=.02*b[1:]
  return np.mean(np.logaddexp(0,z)-y*z)+.01*np.sum(b[1:]**2),grad
 r=minimize(f,np.zeros(x.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000});assert np.max(abs(f(r.x)[1]))<1e-6
 return r.x
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def stats(delta,dates):
 _,ind=np.unique(dates,return_inverse=True);sums=np.bincount(ind,weights=delta);ns=np.bincount(ind);rng=np.random.default_rng(13101);boot=[]
 for _ in range(40):
  ix=rng.integers(0,len(ns),size=(250,len(ns)));boot.extend(sums[ix].sum(axis=1)/ns[ix].sum(axis=1))
 rng=np.random.default_rng(13102);ge=0
 for _ in range(80):ge+=int((np.abs(rng.choice([-1,1],size=(250,len(ns)))@sums)>=abs(sums.sum())-1e-14).sum())
 return np.quantile(boot,[.025,.975]).tolist(),(ge+1)/20001
out={'prereg_commit':commit,'source_sha256':hashes,'counts':dict(counts),'comparisons':{},'economic_status':'NEEDS_FORWARD_DATA'};ps=[]
y=d.y.to_numpy(dtype=float)
for i in range(1,6):
 raw=np.column_stack([d.nprev,d.mins,d.astmean,d.rate,d.absence_streak,d['d'+str(i)]])
 mu=raw[train].mean(0);sd=raw[train].std(0);assert (sd>0).all();z=(raw-mu)/sd
 base=np.column_stack([np.ones(len(d)),z[:,:5]]);x=np.column_stack([base,z[:,5]])
 b0=fit(base[train],y[train]);b1=fit(x[train],y[train]);p0=np.clip(expit(base@b0),.001,.999);p1=np.clip(expit(x@b1),.001,.999)
 delta=loss(y,p0)-loss(y,p1);splits={}
 for label,mask in [('2024-25',d.season.eq('2024-25').to_numpy()),('2025-26',d.season.eq('2025-26').to_numpy()),('pooled',d.season.isin(['2024-25','2025-26']).to_numpy())]:
  frame=d.loc[mask];ci,p=stats(delta[mask],frame.date.to_numpy());splits[label]={'n':len(frame),'players':int(frame.pid.nunique()),'games':int(frame.game.nunique()),'dates':int(frame.date.nunique()),'appearance_rate':float(frame.appeared.mean()),'hit':float(y[mask].mean()),'baseline_mean':float(p0[mask].mean()),'challenger_mean':float(p1[mask].mean()),'baseline_ll':float(loss(y[mask],p0[mask]).mean()),'challenger_ll':float(loss(y[mask],p1[mask]).mean()),'baseline_brier':float(((y[mask]-p0[mask])**2).mean()),'challenger_brier':float(((y[mask]-p1[mask])**2).mean()),'gain':float(delta[mask].mean()),'ci95':ci,'p':p}
 out['comparisons'][f'Q131_{i}']={'splits':splits,'baseline_coef':b0.tolist(),'challenger_coef':b1.tolist(),'train_n':int(train.sum()),'train_means':mu.tolist(),'train_sd':sd.tolist()};ps.append(splits['pooled']['p'])
bh=false_discovery_control(ps+[1.]*5,method='bh');by=false_discovery_control(ps+[1.]*5,method='by')
for j,v in enumerate(out['comparisons'].values()):
 s=v['splits'];v['q_bh']=float(bh[j]);v['q_by']=float(by[j]);v['lead']=bool(all(s[k]['players']>=100 and s[k]['dates']>=30 and s[k]['gain']>0 for k in ['2024-25','2025-26']) and s['pooled']['ci95'][0]>0 and by[j]<.1)
out['multiplicity']={'predictive_tests':5,'unavailable_economic_slots':5,'prior_minimum_distinct':288,'new_minimum_distinct':293,'prior_including_126_versions':293,'new_including_126_versions':298,'project_wide':'unknown'}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'counts':out['counts'],'tests':{k:{'gain24':v['splits']['2024-25']['gain'],'gain25':v['splits']['2025-26']['gain'],'pooled':v['splits']['pooled']['gain'],'ci':v['splits']['pooled']['ci95'],'q_bh':v['q_bh'],'q_by':v['q_by'],'lead':v['lead']} for k,v in out['comparisons'].items()}},indent=2))
