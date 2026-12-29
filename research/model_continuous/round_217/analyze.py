import hashlib, json, math
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd

D=Path('research/model_continuous/round_217')
S=Path('research/model_continuous/round_199/rows.jsonl')
P=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
 return h.hexdigest()
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','down','play_type','penalty','play_deleted']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in P],ignore_index=True)
a=a[(a.season_type=='REG') & (a.down==4) & a.play_type.isin(['run','pass']) & (a.penalty==0) & (a.play_deleted==0)].dropna(subset=['game_id','play_id','game_date','home_team','away_team','posteam']).drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index)
a=a[[tuple(v) not in conflicts for v in a[['game_id','play_id']].itertuples(index=False,name=None)]]
game_hist=[]; invalid=[]
for gid,g in a.groupby('game_id',sort=True):
 ids=g[['game_date','home_team','away_team']].drop_duplicates()
 if len(ids)!=1:
  invalid.append(gid); continue
 d,home,away=ids.iloc[0]; g=g.sort_values('play_id'); first=g.iloc[0]
 if home==away or not set(g.posteam).issubset({home,away}):
  invalid.append(gid); continue
 game_hist.append({'game':gid,'date':str(d),'home':home,'away':away,'first':first.posteam,'play_id':int(first.play_id)})
rows=[json.loads(line) for line in S.open()]; kept=[]; excluded=Counter()
for raw in rows:
 r=dict(raw); parts=r['event'].split('_')
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]:
  excluded['invalid_event_team']+=1; continue
 team=r['team']; opp=parts[3] if team==parts[2] else parts[2]
 def history(t): return [g for g in game_hist if g['date']<r['game_date'] and t in (g['home'],g['away'])]
 h1,h2=history(team),history(opp)
 if len(h1)<5 or len(h2)<5:
  excluded['insufficient_prior_games']+=1; continue
 n1=sum(g['first']==team for g in h1); n2=sum(g['first']==opp for g in h2)
 r.update(opponent=opp,team_games=len(h1),opponent_games=len(h2),team_first=n1,opponent_first=n2,team_history=[g['game'] for g in h1],opponent_history=[g['game'] for g in h2])
 r['feature']=(n1+2)/(len(h1)+4)-(n2+2)/(len(h2)+4)
 sign=1 if r['side'].lower()=='yes' else -1 if r['side'].lower()=='no' else 0
 if not sign: excluded['invalid_side']+=1; continue
 r['plus']=float(np.clip(r['p']+sign*.05*r['feature'],.001,.999));r['minus']=float(np.clip(r['p']-sign*.05*r['feature'],.001,.999));kept.append(r)
def losses(p,y):
 p=np.asarray(p,dtype=float); y=np.asarray(y,dtype=float); c=np.clip(p,.001,.999)
 return np.column_stack(((p-y)**2,-(y*np.log(c)+(1-y)*np.log1p(-c))))
y=np.array([r['hit'] for r in kept]); games=np.array([r['event'] for r in kept]); unique=sorted(set(games)); scores={};ls={}
for name,key in [('model','p'),('ask','ask'),('plus','plus'),('minus','minus')]:
 vals=[r[key] for r in kept]; ls[name]=losses(vals,y); scores[name]={'mean_p':float(np.mean(vals)),'brier':float(ls[name][:,0].mean()),'log_loss':float(ls[name][:,1].mean())}
comparisons={}; rng=np.random.default_rng(217); indices={g:np.flatnonzero(games==g) for g in unique}; draws=[]
if len(unique)>=10:
 for _ in range(5000): draws.append(np.concatenate([indices[g] for g in rng.choice(unique,size=len(unique),replace=True)]))
for x,z in [('model','ask'),('plus','model'),('minus','model'),('plus','ask'),('minus','ask')]:
 delta=ls[x]-ls[z]; point=delta.mean(axis=0); ci=np.quantile(np.array([delta[ind].mean(axis=0) for ind in draws]),[.025,.975],axis=0) if draws else None
 comparisons[x+'_minus_'+z]={'brier':float(point[0]),'log_loss':float(point[1]),'brier_ci':ci[:,0].tolist() if ci is not None else None,'log_loss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'319cc3bf5','hashes':{str(p):sha(p) for p in [S,*P,D/'PREREG.md']},'input_sides':len(rows),'excluded':dict(excluded),'conflicting_play_keys':len(conflicts),'invalid_history_games':len(invalid),'eligible_history_games':len(game_hist),'scored_sides':len(kept),'games':len(unique),'dates':len({r['game_date'] for r in kept}),'hits':int(y.sum()),'nonzero_feature':sum(r['feature']!=0 for r in kept),'feature_range':[min(r['feature'] for r in kept),max(r['feature'] for r in kept)],'prior_team_games_range':[min(r['team_games'] for r in kept),max(r['team_games'] for r in kept)],'prior_opponent_games_range':[min(r['opponent_games'] for r in kept),max(r['opponent_games'] for r in kept)],'scores':scores,'comparisons':comparisons}
(D/'history.json').write_text(json.dumps(game_hist,indent=2)+'\n');(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in kept));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
