import collections, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_203')
S=Path('research/model_continuous/round_199/rows.jsonl')
PS=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{year}.parquet') for year in (2025,2026)]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
 return h.hexdigest()
cols=['game_id','play_id','game_date','season_type','posteam','play_type','penalty','play_deleted','field_goal_result','kick_distance']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in PS],ignore_index=True)
a=a[(a.season_type=='REG') & (a.penalty==0) & (a.play_deleted==0) & a.posteam.notna() & a.game_id.notna() & a.play_id.notna() & a.game_date.notna() & (a.play_type=='field_goal') & a.field_goal_result.isin(['made','missed']) & a.kick_distance.between(35,60)].drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index)
a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]].sort_values(['game_date','game_id','play_id'])
rows=[json.loads(s) for s in S.open()]; keep=[]; excluded=collections.Counter()
for r in rows:
 h=a[(a.posteam==r['team']) & (a.game_date<r['game_date'])]
 k=h[h.kick_distance.between(45,60)]
 if k.empty:
  excluded['no_prior_45_60_kick']+=1; continue
 r=dict(r); r.update(kicks=len(h),long_kicks=len(k),made_long=int((k.field_goal_result=='made').sum()),far_kicks=int(h.kick_distance.between(50,60).sum()))
 r['success']=(r['made_long']+2)/(r['long_kicks']+3); r['concentration']=(r['far_kicks']+1)/(r['kicks']+2)
 r['kick_keys']=[f'{x.game_id}:{int(x.play_id)}' for x in h.itertuples()]; keep.append(r)
def features(r):
 p=np.clip(r['p'],.001,.999)
 return [np.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short'],r['success']-2/3,r['concentration']-.5]
X0=np.array([features(r) for r in keep]); X1=np.column_stack([X0,X0[:,-2]*X0[:,-1]]); y=np.array([r['hit'] for r in keep]); games=np.array([r['event'] for r in keep]); failed=[]; betas=[]
for game in sorted(set(games)):
 train=games!=game; test=~train
 if len(set(games[train]))<5 or sum(train)<20 or len(set(y[train]))<2 or len(set(X1[train,-1]))<2:
  failed.append(game); continue
 for name,data in [('additive_203',X0),('candidate_203',X1)]:
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(data[train],y[train])
  for i,p in zip(np.where(test)[0],m.predict_proba(data[test])[:,1]): keep[i][name]=float(p)
  if name=='candidate_203': betas.append(float(m.coef_[0,-1]))
scored=[r for r in keep if 'candidate_203' in r]; g=np.array([r['event'] for r in scored]); sy=np.array([r['hit'] for r in scored]); losses={}; metrics={}
for name,key in [('model','p'),('ask','ask'),('additive','additive_203'),('candidate','candidate_203')]:
 p=np.array([r[key] for r in scored]); c=np.clip(p,.001,.999); b=(p-sy)**2; l=-(sy*np.log(c)+(1-sy)*np.log1p(-c)); losses[name]=(b,l); metrics[name]={'mean_p':float(p.mean()),'brier':float(b.mean()),'log_loss':float(l.mean())}
intervals={}; rng=np.random.default_rng(203); ug=sorted(set(g)); inds={u:np.where(g==u)[0] for u in ug}
if len(ug)>=10:
 for baseline in ['additive','ask']:
  delta=[losses['candidate'][i]-losses[baseline][i] for i in range(2)]; samples=[]
  for _ in range(5000):
   ii=np.concatenate([inds[x] for x in rng.choice(ug,size=len(ug),replace=True)]); samples.append([float(d[ii].mean()) for d in delta])
  intervals[baseline]={'brier':np.quantile(np.array(samples)[:,0],[.025,.975]).tolist(),'log_loss':np.quantile(np.array(samples)[:,1],[.025,.975]).tolist()}
res={'input_sha256':{str(p):sha(p) for p in [S,*PS,D/'PREREG.md']},'prereg_commit':'6ee820c75','input_sides':len(rows),'history_kicks':len(a),'conflicting_keys_excluded':len(conflicts),'eligible_sides':len(keep),'excluded':dict(excluded),'failed_fold_games':failed,'scored_sides':len(scored),'games':len(ug),'dates':len({r['game_date'] for r in scored}),'hits':int(sum(sy)),'kicks_range':[min(r['kicks'] for r in keep),max(r['kicks'] for r in keep)],'long_kicks_range':[min(r['long_kicks'] for r in keep),max(r['long_kicks'] for r in keep)],'success_range':[min(r['success'] for r in keep),max(r['success'] for r in keep)],'concentration_range':[min(r['concentration'] for r in keep),max(r['concentration'] for r in keep)],'coefficient_range':[min(betas),max(betas)] if betas else None,'max_probability_change':max(abs(r['candidate_203']-r['additive_203']) for r in scored),'metrics':metrics,'intervals':intervals}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in keep)); (D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2))
