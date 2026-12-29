import collections, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_202')
S=Path('research/model_continuous/round_199/rows.jsonl')
PS=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(1048576),b''): h.update(c)
 return h.hexdigest()
cols=['game_id','play_id','game_date','season_type','posteam','down','yardline_100','play_type','penalty','play_deleted','field_goal_result']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in PS],ignore_index=True)
a=a[(a.season_type=='REG') & (a.penalty==0) & (a.play_deleted==0) & a.posteam.notna() & a.game_id.notna() & a.play_id.notna() & a.game_date.notna()].copy()
a=a[((a.down==4)&a.yardline_100.isin([34,35])&a.play_type.isin(['run','pass','field_goal','punt'])) | ((a.play_type=='field_goal') & a.yardline_100.between(35,50) & a.field_goal_result.isin(['made','missed']))].drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index); a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]]
a=a.sort_values(['game_date','game_id','play_id'])
rows=[json.loads(s) for s in S.open()]; keep=[]; excluded=collections.Counter()
for r in rows:
 h=a[(a.posteam==r['team']) & (a.game_date<r['game_date'])]
 q=h[(h.down==4)&h.yardline_100.isin([34,35])&h.play_type.isin(['run','pass','field_goal','punt'])]
 k=h[(h.play_type=='field_goal')&h.yardline_100.between(35,50)&h.field_goal_result.isin(['made','missed'])]
 if q.empty or k.empty:
  excluded['missing_both' if q.empty and k.empty else 'missing_decisions' if q.empty else 'missing_kicks']+=1; continue
 r=dict(r); r.update(decisions=len(q),aggressive=int(q.play_type.isin(['run','pass']).sum()),kicks=len(k),made=int((k.field_goal_result=='made').sum()))
 r['tendency']=(r['aggressive']+1)/(r['decisions']+2); r['success']=(r['made']+2)/(r['kicks']+3)
 r['decision_keys']=[f'{x.game_id}:{int(x.play_id)}' for x in q.itertuples()]; r['kick_keys']=[f'{x.game_id}:{int(x.play_id)}' for x in k.itertuples()]
 keep.append(r)
def X(r):
 p=np.clip(r['p'],.001,.999)
 return [np.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short'],r['tendency']-.5,r['success']-2/3]
X0=np.array([X(r) for r in keep]); X1=np.column_stack([X0,X0[:,-2]*X0[:,-1]]); y=np.array([r['hit'] for r in keep]); games=np.array([r['event'] for r in keep]); failed=[]; betas=[]
for game in sorted(set(games)):
 train=games!=game; test=~train
 if len(set(games[train]))<5 or sum(train)<20 or len(set(y[train]))<2 or len(set(X1[train,-1]))<2:
  failed.append(game); continue
 for name,data in [('additive_202',X0),('candidate_202',X1)]:
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(data[train],y[train])
  for i,p in zip(np.where(test)[0],m.predict_proba(data[test])[:,1]): keep[i][name]=float(p)
  if name=='candidate_202': betas.append(float(m.coef_[0,-1]))
scored=[r for r in keep if 'candidate_202' in r]; g=np.array([r['event'] for r in scored]); sy=np.array([r['hit'] for r in scored]); losses={}; metrics={}
for name,key in [('model','p'),('ask','ask'),('additive','additive_202'),('candidate','candidate_202')]:
 p=np.array([r[key] for r in scored]); c=np.clip(p,.001,.999); b=(p-sy)**2; l=-(sy*np.log(c)+(1-sy)*np.log1p(-c)); losses[name]=(b,l); metrics[name]={'mean_p':float(p.mean()),'brier':float(b.mean()),'log_loss':float(l.mean())}
intervals={}; rng=np.random.default_rng(202); ug=sorted(set(g)); inds={u:np.where(g==u)[0] for u in ug}
if len(ug)>=10:
 for baseline in ['additive','ask']:
  delta=[losses['candidate'][i]-losses[baseline][i] for i in range(2)]; samples=[]
  for _ in range(5000):
   ii=np.concatenate([inds[x] for x in rng.choice(ug,size=len(ug),replace=True)]); samples.append([float(d[ii].mean()) for d in delta])
  intervals[baseline]={'brier':np.quantile(np.array(samples)[:,0],[.025,.975]).tolist(),'log_loss':np.quantile(np.array(samples)[:,1],[.025,.975]).tolist()}
res={'input_sha256':{str(p):sha(p) for p in [S,*PS,D/'PREREG.md']},'prereg_commit':'d8c8b4f29','input_sides':len(rows),'conflicting_keys_excluded':len(conflicts),'eligible_sides':len(keep),'excluded':dict(excluded),'failed_fold_games':failed,'scored_sides':len(scored),'games':len(ug),'dates':len({r['game_date'] for r in scored}),'hits':int(sum(sy)),'decisions_range':[min(r['decisions'] for r in keep),max(r['decisions'] for r in keep)],'kicks_range':[min(r['kicks'] for r in keep),max(r['kicks'] for r in keep)],'tendency_range':[min(r['tendency'] for r in keep),max(r['tendency'] for r in keep)],'success_range':[min(r['success'] for r in keep),max(r['success'] for r in keep)],'coefficient_range':[min(betas),max(betas)] if betas else None,'metrics':metrics,'intervals':intervals}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in keep)); (D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2))
