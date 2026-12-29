import hashlib,json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

D=Path('research/model_continuous/round_281')
S=Path('research/model_continuous/round_199/rows.jsonl')
P=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','defteam','down','play_type','penalty','play_deleted','yardline_100','ydstogo','first_down','score_differential']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
a=pd.concat([pd.read_parquet(p,columns=cols) for p in P],ignore_index=True)
a=a[(a.season_type=='REG') & a.down.isin([3,4]) & a.ydstogo.between(1,3) & a.play_type.isin(['field_goal','punt','run','pass']) & (a.penalty==0) & (a.play_deleted==0)].dropna(subset=['game_id','play_id','game_date','home_team','away_team','posteam','defteam']).drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index)
a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]]
g=a.groupby('game_id')[['game_date','home_team','away_team']].nunique(dropna=False);bad=set(g[(g!=1).any(axis=1)].index)
a=a[~a.game_id.isin(bad)&(a.home_team!=a.away_team)&(((a.posteam==a.home_team)&(a.defteam==a.away_team))|((a.posteam==a.away_team)&(a.defteam==a.home_team)))].sort_values(['game_date','game_id','play_id'])
o=a[(a.down==4)&a.yardline_100.between(30,40)&a.score_differential.notna()].copy()
o['score_group']=np.select([o.score_differential < -7,o.score_differential > 7],[-1,1],default=0)
d=a[a.play_type.isin(['run','pass']) & a.first_down.isin([0,1])]
source=[json.loads(x) for x in S.open()];rows=[];ex=Counter()
for src in source:
 r=dict(src);parts=r['event'].split('_')
 if r['game_date']=='2026-11-29':ex['nov29']+=1;continue
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]:ex['invalid_team_event']+=1;continue
 opp=parts[3] if r['team']==parts[2] else parts[2]
 h=o[(o.game_date<r['game_date'])&(o.posteam==r['team'])];v=d[(d.game_date<r['game_date'])&(d.defteam==opp)]
 if len(h)<3:ex['offense_history_lt_3']+=1;continue
 if len(v)<10:ex['defense_history_lt_10']+=1;continue
 sign={'yes':1,'no':-1}.get(r['side'].lower())
 if sign is None:ex['bad_side']+=1;continue
 k=int((h.play_type=='field_goal').sum());c=int(v.first_down.sum())
 earlier=o[(o.game_date<r['game_date'])&(o.posteam!=r['team'])]
 exp=0.; strata=[]; missing=False
 for (distance,score_group), subset in h.groupby(['ydstogo','score_group']):
  peers=earlier[(earlier.ydstogo==distance)&(earlier.score_group==score_group)]
  if len(peers)<1:missing=True;break
  peer_fg=int((peers.play_type=='field_goal').sum()); expected=(peer_fg+1)/(len(peers)+2)
  exp+=len(subset)*expected;strata.append({'distance':int(distance),'score_group':int(score_group),'team_n':len(subset),'peer_n':len(peers),'peer_fg':peer_fg})
 if missing:ex['no_other_team_stratum']+=1;continue
 off=(k-exp)/(len(h)+4);de=(c+2)/(len(v)+4)-.5
 r.update(opponent=opp,off_n=len(h),off_fg=k,off_expected=exp,strata=strata,def_n=len(v),def_first=c,off=off,defense=de,interaction=off*de,sign=sign)
 rows.append(r)
failed=[]
if rows:
 games=np.array([r['event'] for r in rows]);unique=sorted(set(games));y=np.array([r['hit'] for r in rows],dtype=int);p=np.clip([r['p'] for r in rows],.001,.999);off=np.array([r['off']*r['sign'] for r in rows]);de=np.array([r['defense']*r['sign'] for r in rows]);inter=np.array([r['interaction']*r['sign'] for r in rows]);X=np.column_stack([np.log(p/(1-p)),off,de]);XX=np.column_stack([X,inter]);pred=np.full((len(rows),2),np.nan)
 for game in unique:
  train=games!=game;test=~train
  if len(set(games[train]))<5 or train.sum()<20 or len(set(y[train]))<2 or np.ptp(inter[train])<1e-12:failed.append(game);continue
  for j,mat in enumerate((X,XX)):
   model=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(mat[train],y[train]);pred[test,j]=model.predict_proba(mat[test])[:,1]
 for i,r in enumerate(rows):
  if np.isfinite(pred[i]).all():r['additive'],r['candidate']=map(float,pred[i])
 kept=[r for r in rows if 'candidate' in r]
else:kept=[]
res={'prereg_commit':'e42181890','hashes':{str(p):sha(p) for p in [S,*P,D/'SCOUT_PREREG.md']},'input_sides':len(source),'eligible_sides':len(rows),'exclusions':dict(ex),'excluded_conflicting_play_keys':len(conflicts),'invalid_identity_games':len(bad),'off_history_all_dates':len(o),'def_history_all_dates':len(d),'failed_folds':failed,'scored_sides':len(kept),'games':len(set(r['event'] for r in kept)),'dates':len(set(r['game_date'] for r in kept)),'hits':sum(r['hit'] for r in kept)}
if kept:
 res['features']={k:[min(r[k] for r in kept),max(r[k] for r in kept)] for k in ['off_n','def_n','off','defense','interaction']};res['nonzero_interaction']=sum(r['interaction']!=0 for r in kept)
 y=np.array([r['hit'] for r in kept]);games=np.array([r['event'] for r in kept]);unique=sorted(set(games));loss={};scores={}
 for name,key in [('model','p'),('ask','ask'),('additive','additive'),('candidate','candidate')]:
  p=np.array([r[key] for r in kept]);q=np.clip(p,.001,.999);loss[name]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));scores[name]={'mean_p':float(np.mean(p)),'brier':float(loss[name][:,0].mean()),'log_loss':float(loss[name][:,1].mean())}
 rng=np.random.default_rng(281);idx={g:np.flatnonzero(games==g) for g in unique};draws=[]
 if len(unique)>=10:
  for _ in range(5000):draws.append(np.concatenate([idx[g] for g in rng.choice(unique,size=len(unique),replace=True)]))
 comp={}
 for x,z in [('candidate','additive'),('candidate','ask'),('model','ask')]:
  delta=loss[x]-loss[z];ci=np.quantile([delta[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
  comp[x+'_minus_'+z]={'brier':float(delta[:,0].mean()),'log_loss':float(delta[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'log_loss_ci':ci[:,1].tolist() if ci is not None else None}
 res.update(scores=scores,comparisons=comp,max_candidate_change=max(abs(r['candidate']-r['additive']) for r in kept))
(D/'scout_rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in kept));(D/'scout_results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2,sort_keys=True))
