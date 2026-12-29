import hashlib,json
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_218')
S=Path('research/model_continuous/round_199/rows.jsonl')
P=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','down','play_type','penalty','play_deleted','yardline_100']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in P],ignore_index=True)
a=a[(a.season_type=='REG') & (a.down==4) & a.yardline_100.between(34,36) & a.play_type.isin(['field_goal','punt','run','pass']) & (a.penalty==0) & (a.play_deleted==0)].dropna(subset=['game_id','play_id','game_date','home_team','away_team','posteam']).drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index)
a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]]
identities=a.groupby('game_id')[['game_date','home_team','away_team']].nunique(dropna=False)
invalid=set(identities[(identities!=1).any(axis=1)].index)
a=a[~a.game_id.isin(invalid) & (a.home_team!=a.away_team) & ((a.posteam==a.home_team)|(a.posteam==a.away_team))].sort_values(['game_date','game_id','play_id'])
hist=[{'game':r.game_id,'date':str(r.game_date),'play_id':int(r.play_id),'team':r.posteam,'yardline':int(r.yardline_100),'type':r.play_type} for r in a.itertuples(index=False)]
rows=[json.loads(s) for s in S.open()]; kept=[]; excluded=Counter()
for r0 in rows:
 r=dict(r0); parts=r['event'].split('_')
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]: excluded['invalid_event_team']+=1;continue
 team=r['team'];opp=parts[3] if team==parts[2] else parts[2]
 h1=[h for h in hist if h['date']<r['game_date'] and h['team']==team];h2=[h for h in hist if h['date']<r['game_date'] and h['team']==opp]
 if min(len(h1),len(h2))<5: excluded['insufficient_prior_decisions']+=1;continue
 sign={'yes':1,'no':-1}.get(r['side'].lower())
 if sign is None: excluded['invalid_side']+=1;continue
 k1=sum(h['type']=='field_goal' for h in h1);k2=sum(h['type']=='field_goal' for h in h2)
 r.update(opponent=opp,team_n=len(h1),opponent_n=len(h2),team_fg=k1,opponent_fg=k2,feature=(k1+2)/(len(h1)+4)-(k2+2)/(len(h2)+4))
 r['plus']=float(np.clip(r['p']+sign*.05*r['feature'],.001,.999));r['minus']=float(np.clip(r['p']-sign*.05*r['feature'],.001,.999));kept.append(r)
if not kept: raise RuntimeError('No eligible paired sides; do not fabricate scores')
y=np.array([r['hit'] for r in kept]);games=np.array([r['event'] for r in kept]);unique=sorted(set(games));scores={};ls={}
for name,key in [('model','p'),('ask','ask'),('plus','plus'),('minus','minus')]:
 p=np.array([r[key] for r in kept],dtype=float);q=np.clip(p,.001,.999);ll=-(y*np.log(q)+(1-y)*np.log1p(-q)); ls[name]=np.column_stack(((p-y)**2,ll)); scores[name]={'mean_p':float(p.mean()),'brier':float(ls[name][:,0].mean()),'log_loss':float(ll.mean())}
rng=np.random.default_rng(218);idx={g:np.flatnonzero(games==g) for g in unique};draws=[]
if len(unique)>=10:
 for _ in range(5000):draws.append(np.concatenate([idx[g] for g in rng.choice(unique,size=len(unique),replace=True)]))
comparisons={}
for x,z in [('model','ask'),('plus','model'),('minus','model'),('plus','ask'),('minus','ask')]:
 delta=ls[x]-ls[z];pt=delta.mean(axis=0);ci=np.quantile([delta[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 comparisons[x+'_minus_'+z]={'brier':float(pt[0]),'log_loss':float(pt[1]),'brier_ci':ci[:,0].tolist() if ci is not None else None,'log_loss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'57d555475','hashes':{str(p):sha(p) for p in [S,*P,D/'PREREG.md']},'input_sides':len(rows),'exclusions':dict(excluded),'conflicting_play_keys':len(conflicts),'invalid_identity_games':len(invalid),'historical_decisions_all_dates':len(hist),'scored_sides':len(kept),'games':len(unique),'dates':len({r['game_date'] for r in kept}),'hits':int(y.sum()),'nonzero_feature':sum(r['feature']!=0 for r in kept),'feature_range':[min(r['feature'] for r in kept),max(r['feature'] for r in kept)],'prior_team_decisions_range':[min(r['team_n'] for r in kept),max(r['team_n'] for r in kept)],'prior_opponent_decisions_range':[min(r['opponent_n'] for r in kept),max(r['opponent_n'] for r in kept)],'scores':scores,'comparisons':comparisons}
(D/'history.json').write_text(json.dumps(hist,indent=2)+'\n');(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in kept));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
