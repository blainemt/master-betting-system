import hashlib,json,math
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_201')
result=json.loads((D/'results.json').read_text()); saved=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; orig=[json.loads(x) for x in Path('research/model_continuous/round_199/rows.jsonl').read_text().splitlines()]
for name, h in result['input_sha256'].items(): assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h
records=[]
for year in [2025,2026]:
 df=pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{year}.parquet',columns=['game_id','play_id','game_date','season_type','posteam','down','yardline_100','play_type','penalty','play_deleted'])
 for p in df.itertuples(index=False):
  if p.season_type=='REG' and p.down==4 and p.yardline_100 in (34,35) and p.play_type in ('run','pass','field_goal','punt') and p.penalty==0 and p.play_deleted==0 and not any(pd.isna(getattr(p,k)) for k in ('game_id','play_id','game_date','posteam')): records.append(p)
bykey=defaultdict(set)
for p in records: bykey[(p.game_id,p.play_id)].add(tuple(p))
valid=[next(iter(v)) for v in bykey.values() if len(v)==1]
assert len(valid)==result['history_eligible_plays']; assert sum(len(v)>1 for v in bykey.values())==result['history_conflicting_keys_excluded']
assert len(orig)==94 and len(saved)==94
for src,r in zip(orig,saved):
 for k,v in src.items(): assert r[k]==v
 relevant=[q for q in valid if q[4]==r['team'] and q[2]<r['game_date']]
 assert r['prior_decisions']==len(relevant) and r['prior_aggressive']==sum(q[7] in ('run','pass') for q in relevant)
 assert abs(r['tendency']-(r['prior_aggressive']+1)/(r['prior_decisions']+2))<1e-14
 assert set(r['decision_keys'])=={f'{q[0]}:{int(q[1])}' for q in relevant}
rows=[r for r in saved if 'candidate_201' in r]; assert len(rows)==result['scored_sides']
def features(r,c):
 p=min(.999,max(.001,r['p'])); z=[math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short']]
 return z+([r['tendency']-.5] if c else [])
for g in sorted({r['event'] for r in rows}):
 tr=[r for r in saved if r['event']!=g]; te=[r for r in rows if r['event']==g]
 for flag,key in [(False,'additive_201'),(True,'candidate_201')]:
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit([features(r,flag) for r in tr],[r['hit'] for r in tr])
  pp=m.predict_proba([features(r,flag) for r in te])[:,1]
  assert all(abs(p-r[key])<1e-12 for p,r in zip(pp,te))
def losses(r,k):
 p=r[k]; c=min(.999,max(.001,p)); y=r['hit']; return ((p-y)**2,-y*math.log(c)-(1-y)*math.log1p(-c))
for name,k in [('model','p'),('ask','ask'),('additive','additive_201'),('candidate','candidate_201')]:
 ll=[losses(r,k) for r in rows]; assert abs(sum(r[k] for r in rows)/len(rows)-result['metrics'][name]['mean_p'])<1e-12
 for j,field in enumerate(['brier','log_loss']): assert abs(sum(v[j] for v in ll)/len(ll)-result['metrics'][name][field])<1e-12
rng=np.random.default_rng(201); groups=sorted(set(r['event'] for r in rows)); bygame={g:[r for r in rows if r['event']==g] for g in groups}
for name,k in [('additive','additive_201'),('ask','ask')]:
 samples=[]
 for _ in range(5000):
  chosen=rng.choice(groups,size=len(groups),replace=True); z=[r for g in chosen for r in bygame[g]]
  samples.append([sum(losses(r,'candidate_201')[j]-losses(r,k)[j] for r in z)/len(z) for j in (0,1)])
 for j,key in enumerate(['brier','log_loss']): assert np.allclose(np.quantile(np.array(samples)[:,j],[.025,.975]),result['intervals'][name][key],atol=1e-12)
assert sum(r['hit'] for r in rows)==result['hits']; assert len(groups)==result['games']; assert len({r['game_date'] for r in rows})==result['dates']
print(json.dumps({'verified_rows':len(rows),'games':len(groups),'history_plays':len(valid),'hashes':True,'features':True,'fold_refits':True,'losses':True,'bootstrap':True},indent=2))
