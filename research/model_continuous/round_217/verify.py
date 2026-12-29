import collections,hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_217'); result=json.loads((D/'results.json').read_text()); records=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; src=[json.loads(x) for x in Path('research/model_continuous/round_199/rows.jsonl').read_text().splitlines()]; stored=json.loads((D/'history.json').read_text())
for path,expected in result['hashes'].items():
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 assert h.hexdigest()==expected
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','down','play_type','penalty','play_deleted']; keys=collections.defaultdict(set)
for year in (2025,2026):
 for row in pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{year}.parquet',columns=cols).itertuples(index=False,name=None):
  gid,pid,date,season,home,away,posteam,down,typ,pen,deleted=row
  if season!='REG' or down!=4 or typ not in ('run','pass') or pen!=0 or deleted!=0 or any(pd.isna(x) for x in (gid,pid,date,home,away,posteam)):continue
  keys[(gid,pid)].add((str(date),home,away,posteam))
groups=collections.defaultdict(list)
for (gid,pid),items in keys.items():
 if len(items)==1:
  date,home,away,posteam=next(iter(items));groups[gid].append((pid,date,home,away,posteam))
independent={}
for gid,plays in groups.items():
 identity={(x[1],x[2],x[3]) for x in plays}
 if len(identity)!=1:continue
 date,home,away=next(iter(identity))
 if home==away or any(x[4] not in (home,away) for x in plays):continue
 p=min(plays);independent[gid]={'game':gid,'date':date,'home':home,'away':away,'first':p[4],'play_id':int(p[0])}
assert len(independent)==len(stored)==result['eligible_history_games']
assert all(independent[x['game']]==x for x in stored)
assert len(records)==len(src)==result['scored_sides']
for r,s in zip(records,src):
 for k in ['event','game_date','team','ticker','side','p','ask','hit']:assert r[k]==s[k]
 parts=r['event'].split('_'); assert r['team'] in parts[2:] and r['opponent'] in parts[2:] and r['opponent']!=r['team']
 for team,prefix in [(r['team'],'team'),(r['opponent'],'opponent')]:
  eligible=[v for v in independent.values() if v['date']<r['game_date'] and team in (v['home'],v['away'])]
  assert {v['game'] for v in eligible}==set(r[prefix+'_history']);assert len(eligible)==r[prefix+'_games'];assert sum(v['first']==team for v in eligible)==r[prefix+'_first']
 factor=(r['team_first']+2)/(r['team_games']+4)-(r['opponent_first']+2)/(r['opponent_games']+4); assert abs(factor-r['feature'])<1e-14
 sign=1 if r['side']=='yes' else -1
 for name,k in [('plus',1),('minus',-1)]:assert abs(r[name]-max(.001,min(.999,r['p']+k*sign*.05*factor)))<1e-14
assert len({r['event'] for r in records})==result['games'];assert len({r['game_date'] for r in records})==result['dates'];assert sum(r['hit'] for r in records)==result['hits'];assert sum(r['feature']!=0 for r in records)==result['nonzero_feature']
losses={}
for name,key in [('model','p'),('ask','ask'),('plus','plus'),('minus','minus')]:
 vals=[]
 for r in records:
  p=r[key]; y=r['hit']; q=max(.001,min(.999,p)); vals.append(((p-y)**2,-(y*math.log(q)+(1-y)*math.log1p(-q))))
 losses[name]=np.array(vals); assert abs(np.mean([r[key] for r in records])-result['scores'][name]['mean_p'])<1e-12
 for i,stat in enumerate(['brier','log_loss']):assert abs(losses[name][:,i].mean()-result['scores'][name][stat])<1e-12
games=np.array([r['event'] for r in records]);unq=sorted(set(games));rng=np.random.default_rng(217); inds={g:np.flatnonzero(games==g) for g in unq}; draws=[np.concatenate([inds[g] for g in rng.choice(unq,size=len(unq),replace=True)]) for _ in range(5000)]
for a,b in [('model','ask'),('plus','model'),('minus','model'),('plus','ask'),('minus','ask')]:
 d=losses[a]-losses[b]; out=result['comparisons'][a+'_minus_'+b]; ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0)
 for i,k in enumerate(['brier','log_loss']):assert abs(d[:,i].mean()-out[k])<1e-12 and np.allclose(ci[:,i],out[k+'_ci'],rtol=0,atol=1e-12)
output={'status':'pass','hashes_checked':len(result['hashes']),'history_games_rebuilt':len(independent),'source_sides_checked':len(records),'paired_metrics_checked':10,'bootstrap_draws':len(draws),'limitations':'Source archive provenance, prequote timing, settlement identity, and fills are not independently authenticated.'}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output))
