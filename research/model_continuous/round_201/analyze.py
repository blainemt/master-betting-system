import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

D=Path('research/model_continuous/round_201')
S=Path('research/model_continuous/round_199/rows.jsonl')
PS=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
cols=['game_id','play_id','game_date','season_type','posteam','down','yardline_100','play_type','penalty','play_deleted']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in PS],ignore_index=True)
a=a[(a.season_type=='REG') & (a.down==4) & (a.yardline_100.isin([34,35])) & a.play_type.isin(['run','pass','field_goal','punt']) & (a.penalty==0) & (a.play_deleted==0)].copy()
a=a.dropna(subset=['game_id','play_id','game_date','posteam'])
# Identical source duplicates count once; conflicting keys contribute nothing.
a=a.drop_duplicates(); sizes=a.groupby(['game_id','play_id'],dropna=False).size(); conflicts=set(sizes[sizes>1].index.tolist()); a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]]
a['aggressive']=a.play_type.isin(['run','pass']).astype(int)
a=a.sort_values(['game_date','game_id','play_id'])
rows=[json.loads(s) for s in S.open()]; keep=[]; excluded=collections.Counter()
for r in rows:
 h=a[(a.posteam==r['team']) & (a.game_date<r['game_date'])]
 if not len(h): excluded['no_prior_decision']+=1; continue
 r=dict(r); r['prior_decisions']=len(h); r['prior_aggressive']=int(h.aggressive.sum()); r['tendency']=(r['prior_aggressive']+1)/(len(h)+2)
 r['decision_keys']=[f'{x.game_id}:{int(x.play_id)}' for x in h.itertuples()]
 keep.append(r)
def logit(p): p=np.clip(p,.001,.999); return math.log(p/(1-p))
def x(r): return [logit(r['p']),r['share']-.2,r['prior_short'],r['current_short']]
X=np.array([x(r) for r in keep],dtype=float); X1=np.column_stack([X,np.array([r['tendency']-.5 for r in keep])]); y=np.array([r['hit'] for r in keep]); games=np.array([r['event'] for r in keep]); betas=[]; failed=[]
for game in sorted(set(games)):
 train=games!=game; test=~train
 if len(set(games[train]))<5 or sum(train)<20 or len(set(y[train]))<2 or len(set(X1[train,-1]))<2:
  failed.append(game); continue
 for name, data in [('additive',X),('candidate',X1)]:
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(data[train],y[train])
  for i,p in zip(np.where(test)[0],m.predict_proba(data[test])[:,1]): keep[i][name+'_201']=float(p)
  if name=='candidate': betas.append(float(m.coef_[0,-1]))
scored=[r for r in keep if 'candidate_201' in r];
def loss(p,y):
 p=np.array(p,dtype=float); y=np.array(y); c=np.clip(p,.001,.999)
 return np.square(p-y), -(y*np.log(c)+(1-y)*np.log1p(-c))
metrics={}; g=np.array([r['event'] for r in scored]); sy=np.array([r['hit'] for r in scored]); losses={}
for name,key in [('model','p'),('ask','ask'),('additive','additive_201'),('candidate','candidate_201')]:
 ps=[r[key] for r in scored]; b,l=loss(ps,sy); losses[name]=(b,l); metrics[name]={'mean_p':float(np.mean(ps)), 'brier':float(np.mean(b)),'log_loss':float(np.mean(l))}
intervals={}
if len(set(g))>=10:
 rng=np.random.default_rng(201); ug=sorted(set(g)); inds={u:np.where(g==u)[0] for u in ug}
 for baseline in ['additive','ask']:
  deltas=[losses['candidate'][i]-losses[baseline][i] for i in range(2)]; arr=[]
  for _ in range(5000):
   ii=np.concatenate([inds[x] for x in rng.choice(ug,size=len(ug),replace=True)]); arr.append([float(np.mean(d[ii])) for d in deltas])
  intervals[baseline]={'brier':np.quantile(np.array(arr)[:,0],[.025,.975]).tolist(),'log_loss':np.quantile(np.array(arr)[:,1],[.025,.975]).tolist()}
res={'input_sha256':{str(p):sha(p) for p in [S,*PS,D/'PREREG.md']},'prereg_commit':'118e20be7','input_sides':len(rows),'history_eligible_plays':len(a),'history_conflicting_keys_excluded':len(conflicts),'eligible_sides':len(keep),'excluded':dict(excluded),'failed_fold_games':failed,'scored_sides':len(scored),'games':len(set(g)),'dates':len({r['game_date'] for r in scored}),'hits':int(sum(sy)),'prior_decision_count_range':[min(r['prior_decisions'] for r in keep),max(r['prior_decisions'] for r in keep)],'prior_tendency_range':[min(r['tendency'] for r in keep),max(r['tendency'] for r in keep)],'coefficient_range':[min(betas),max(betas)] if betas else None,'metrics':metrics,'intervals':intervals}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in keep)); (D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2))
