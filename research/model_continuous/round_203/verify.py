import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_203'); out=json.loads((D/'results.json').read_text()); rows=[json.loads(s) for s in (D/'rows.jsonl').open()]; original=[json.loads(s) for s in Path('research/model_continuous/round_199/rows.jsonl').open()]
for p,h in out['input_sha256'].items():
 with open(p,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==h
cols=['game_id','play_id','game_date','season_type','posteam','play_type','penalty','play_deleted','field_goal_result','kick_distance']
keys={}; conflicts=set()
for year in (2025,2026):
 for p in pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{year}.parquet',columns=cols).to_dict('records'):
  if p['season_type']!='REG' or p['penalty']!=0 or p['play_deleted']!=0 or not isinstance(p['posteam'],str) or not isinstance(p['game_date'],str) or pd.isna(p['game_id']) or pd.isna(p['play_id']) or p['play_type']!='field_goal' or p['field_goal_result'] not in ('made','missed') or not 35<=p['kick_distance']<=60: continue
  key=(p['game_id'],p['play_id']); value=tuple(None if pd.isna(p[c]) else p[c] for c in cols)
  if key in keys and keys[key][0]!=value: conflicts.add(key)
  else: keys[key]=(value,p)
history=[v[1] for k,v in keys.items() if k not in conflicts]
assert len(conflicts)==out['conflicting_keys_excluded'] and len(history)==out['history_kicks']
def sid(r): return (r['ticket_date_pt'],r['ticker'],r['side'])
sources={sid(r):r for r in original}; assert len(sources)==len(original)==out['input_sides']
for r in rows:
 for k,v in sources[sid(r)].items(): assert r[k]==v
 h=[p for p in history if p['posteam']==r['team'] and p['game_date']<r['game_date']]; k=[p for p in h if p['kick_distance']>=45]; far=[p for p in h if p['kick_distance']>=50]
 assert {f"{p['game_id']}:{int(p['play_id'])}" for p in h}==set(r['kick_keys'])
 made=sum(p['field_goal_result']=='made' for p in k)
 assert (len(h),len(k),made,len(far))==(r['kicks'],r['long_kicks'],r['made_long'],r['far_kicks'])
 assert math.isclose(r['success'],(made+2)/(len(k)+3)) and math.isclose(r['concentration'],(len(far)+1)/(len(h)+2))
def feat(r):
 p=max(.001,min(.999,r['p'])); s=r['success']-2/3; c=r['concentration']-.5
 return [math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short'],s,c,s*c]
X=np.array([feat(r) for r in rows]); y=np.array([r['hit'] for r in rows]); game=np.array([r['event'] for r in rows]); assert len(rows)==out['eligible_sides']==out['scored_sides']==94
for g in sorted(set(game)):
 for name,n in [('additive_203',6),('candidate_203',7)]:
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(X[game!=g,:n],y[game!=g]); assert np.allclose(m.predict_proba(X[game==g,:n])[:,1],[r[name] for r in rows if r['event']==g],rtol=0,atol=1e-12)
loss={}
for name,key in [('model','p'),('ask','ask'),('additive','additive_203'),('candidate','candidate_203')]:
 b=[]; l=[]
 for r in rows:
  p=r[key]; z=r['hit']; b.append((p-z)**2); p=max(.001,min(.999,p)); l.append(-(z*math.log(p)+(1-z)*math.log(1-p)))
 loss[name]=(np.array(b),np.array(l)); assert math.isclose(np.mean(b),out['metrics'][name]['brier'],abs_tol=1e-12) and math.isclose(np.mean(l),out['metrics'][name]['log_loss'],abs_tol=1e-12)
 assert math.isclose(np.mean([r[key] for r in rows]),out['metrics'][name]['mean_p'],abs_tol=1e-12)
rng=np.random.default_rng(203); gs=sorted(set(game)); ix={g:np.flatnonzero(game==g) for g in gs}
for base in ('additive','ask'):
 samples=[]
 for _ in range(5000):
  idx=np.concatenate([ix[g] for g in rng.choice(gs,len(gs),replace=True)]); samples.append([float(np.mean(loss['candidate'][j][idx]-loss[base][j][idx])) for j in range(2)])
 for j,n in enumerate(('brier','log_loss')): assert np.allclose(np.percentile(np.array(samples)[:,j],[2.5,97.5]),out['intervals'][base][n],rtol=0,atol=1e-12)
assert len(gs)==out['games']==15 and len({r['game_date'] for r in rows})==out['dates']==5 and sum(y)==out['hits']==88
verification={'verified_rows':len(rows),'games':len(gs),'dates':out['dates'],'hits':int(sum(y)),'history_kicks':len(history),'conflicts':len(conflicts),'series_counts':dict(collections.Counter(r['ticker'].split('-')[0] for r in rows)),'checks':'input hashes, side identities, kick keys and counts, prior-only dates, features, fold refits, losses and bootstrap independently recomputed'}
(D/'verification.json').write_text(json.dumps(verification,indent=2)+'\n'); print(json.dumps(verification,indent=2))
