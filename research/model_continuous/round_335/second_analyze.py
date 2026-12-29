import hashlib,json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

D=Path('research/model_continuous/round_335')
S=Path('research/model_continuous/round_199/rows.jsonl')
P=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','defteam','play_type','penalty','play_deleted','half_seconds_remaining','no_huddle','sack','qtr','yards_gained']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
a=pd.concat([pd.read_parquet(p,columns=cols) for p in P],ignore_index=True)
a=a[(a.season_type=='REG') & a.play_type.isin(['field_goal','punt','run','pass']) & (a.penalty==0) & (a.play_deleted==0)].dropna(subset=['game_id','play_id','game_date','home_team','away_team','posteam','defteam']).drop_duplicates()
sizes=a.groupby(['game_id','play_id']).size(); conflicts=set(sizes[sizes>1].index)
a=a[[tuple(x) not in conflicts for x in a[['game_id','play_id']].itertuples(index=False,name=None)]]
g=a.groupby('game_id')[['game_date','home_team','away_team']].nunique(dropna=False);bad=set(g[(g!=1).any(axis=1)].index)
a=a[~a.game_id.isin(bad)&(a.home_team!=a.away_team)&(((a.posteam==a.home_team)&(a.defteam==a.away_team))|((a.posteam==a.away_team)&(a.defteam==a.home_team)))].sort_values(['game_date','game_id','play_id'])
d=a[(a.play_type=='run') & a.yards_gained.notna()].copy()
a=a[a.play_type.isin(['run','pass'])].copy()
a['half']=np.where(a.qtr.isin([1,2]),0,np.where(a.qtr.isin([3,4]),1,np.nan))
for col in ['posteam','half','half_seconds_remaining','sack','no_huddle']:
 a['prev_'+col]=a.groupby('game_id')[col].shift(1)
a=a[a.no_huddle.isin([0,1]) & a.prev_no_huddle.isin([0,1]) & a.sack.isin([0,1]) & a.prev_sack.isin([0,1])].copy()
a=a[(a.posteam==a.prev_posteam)&(a.half==a.prev_half)&a.half_seconds_remaining.notna()&a.prev_half_seconds_remaining.notna()&(a.half_seconds_remaining>=0)&(a.half_seconds_remaining<=a.prev_half_seconds_remaining)].copy()
o=a[a.prev_sack==1].copy()
source=[json.loads(x) for x in S.open()];rows=[];ex=Counter()
for src in source:
 r=dict(src);parts=r['event'].split('_')
 if r['game_date']>='2026-11-29':ex['nov29']+=1;continue
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]:ex['invalid_team_event']+=1;continue
 opp=parts[3] if r['team']==parts[2] else parts[2]
 h=o[(o.game_date<r['game_date'])&(o.posteam==r['team'])];v=d[(d.game_date<r['game_date'])&(d.defteam==opp)]
 if len(h)<5:ex['offense_history_lt_5']+=1;continue
 if len(v)<50:ex['defense_history_lt_50']+=1;continue
 sign={'yes':1,'no':-1}.get(r['side'].lower())
 if sign is None:ex['bad_side']+=1;continue
 nh=int((h.play_type=='run').sum());succ=int((v.yards_gained<=2).sum())
 off=(nh+1)/(len(h)+2);de=(succ+1)/(len(v)+2)
 r.update(opponent=opp,off_n=len(h),off_runs=nh,def_n=len(v),def_success=succ,off=off,defense=de,interaction=off*de,sign=sign)
 rows.append(r)

import math
assert all(0<r['p']<1 and 0<r['ask']<1 and r['hit'] in (0,1) for r in rows)
for r in rows:
 x=r['off']-.5;z=r['defense']-.5;s=r['sign'];b=math.log(r['p']/(1-r['p']))+s*.2*(x+z)
 sig=lambda t:1/(1+math.exp(-t))
 r.update(x=x,z=z,control=sig(b),plus=sig(b+s*.4*x*z),minus=sig(b-s*.4*x*z))
games=sorted({r['event'] for r in rows});y=np.array([r['hit'] for r in rows]);loss={};scores={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));scores[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
rng=np.random.default_rng(335);idx={g:np.array([i for i,r in enumerate(rows) if r['event']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
 v=loss[a]-loss[b];ci=np.quantile([v[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None;paired[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'84bfe3562','hashes':{str(p):sha(p) for p in [S,*P,D/'PREREG_SECOND.md']},'source':len(source),'scored':len(rows),'exclusions':dict(ex),'conflicts':len(conflicts),'bad_games':len(bad),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(y.sum()),'sides':dict(Counter(r['side'] for r in rows)),'nonzero_interaction':sum(r['x']*r['z']!=0 for r in rows),'ranges':{k:[min(r[k] for r in rows),max(r[k] for r in rows)] for k in ['off_n','off_runs','def_n','def_success','x','z']},'scores':scores,'paired':paired}
(D/'second_rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'second_results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='hashes'},indent=2))
