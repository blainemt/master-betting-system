import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_202'); out=json.loads((D/'results.json').read_text()); rows=[json.loads(s) for s in (D/'rows.jsonl').open()]; original=[json.loads(s) for s in Path('research/model_continuous/round_199/rows.jsonl').open()]
for p,h in out['input_sha256'].items():
 with open(p,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==h
cols=['game_id','play_id','game_date','season_type','posteam','down','yardline_100','play_type','penalty','play_deleted','field_goal_result']
history=[]
for y in (2025,2026): history.extend(pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet',columns=cols).to_dict('records'))
keys={}; conflicts=set()
for p in history:
 if p['season_type']!='REG' or p['penalty']!=0 or p['play_deleted']!=0 or not isinstance(p['posteam'],str): continue
 key=(p['game_id'],p['play_id']); old=keys.get(key)
 def normalized(t): return tuple(None if pd.isna(t[c]) else t[c] for c in cols)
 if old is not None and normalized(old)!=normalized(p): conflicts.add(key)
 else: keys[key]=p
assert len(conflicts)==out['conflicting_keys_excluded']==0
history=list(keys.values()); original_keys={(x['ticket_date_pt'],x['ticker'],x['side']) for x in original}; assert len(original_keys)==len(original)==94
for r in rows:
 source=next(x for x in original if (x['ticket_date_pt'],x['ticker'],x['side'])==(r['ticket_date_pt'],r['ticker'],r['side']))
 for k,v in source.items(): assert r[k]==v
 h=[p for p in history if p['posteam']==r['team'] and isinstance(p['game_date'],str) and p['game_date']<r['game_date']]
 q=[p for p in h if p['down']==4 and p['yardline_100'] in (34,35) and p['play_type'] in ('run','pass','field_goal','punt')]
 k=[p for p in h if p['play_type']=='field_goal' and 35<=p['yardline_100']<=50 and p['field_goal_result'] in ('made','missed')]
 def ids(a):return {f"{p['game_id']}:{int(p['play_id'])}" for p in a}
 assert ids(q)==set(r['decision_keys']) and ids(k)==set(r['kick_keys'])
 aggressive=sum(p['play_type'] in ('run','pass') for p in q); made=sum(p['field_goal_result']=='made' for p in k)
 assert (len(q),aggressive,len(k),made)==(r['decisions'],r['aggressive'],r['kicks'],r['made'])
 assert math.isclose(r['tendency'],(aggressive+1)/(len(q)+2)) and math.isclose(r['success'],(made+2)/(len(k)+3))
def feats(r):
 p=max(.001,min(.999,r['p'])); a=r['tendency']-.5; b=r['success']-2/3
 return [math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short'],a,b,a*b]
X=np.array([feats(r) for r in rows]); y=np.array([r['hit'] for r in rows]); game=np.array([r['event'] for r in rows]); scored=[r for r in rows if 'candidate_202' in r]
assert len(rows)==out['eligible_sides']==out['scored_sides']==len(scored)==94
for g in sorted(set(game)):
 for name,n in [('additive_202',6),('candidate_202',7)]:
  fit=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(X[game!=g,:n],y[game!=g]); pred=fit.predict_proba(X[game==g,:n])[:,1]
  assert np.allclose(pred,[r[name] for r in rows if r['event']==g],rtol=0,atol=1e-12)
loss={}
for name,key in [('model','p'),('ask','ask'),('additive','additive_202'),('candidate','candidate_202')]:
 b=[]; l=[]
 for r in rows:
  p=r[key]; z=r['hit']; b.append((p-z)**2); p=max(.001,min(.999,p)); l.append(-(z*math.log(p)+(1-z)*math.log(1-p)))
 loss[name]=(np.array(b),np.array(l)); assert math.isclose(np.mean(b),out['metrics'][name]['brier'],abs_tol=1e-12); assert math.isclose(np.mean(l),out['metrics'][name]['log_loss'],abs_tol=1e-12)
rng=np.random.default_rng(202); gs=sorted(set(game)); ix={g:np.flatnonzero(game==g) for g in gs}
for base in ('additive','ask'):
 samples=[]
 for i in range(5000):
  idx=np.concatenate([ix[g] for g in rng.choice(gs,len(gs),replace=True)])
  samples.append([float(np.mean(loss['candidate'][j][idx]-loss[base][j][idx])) for j in range(2)])
 for j,n in enumerate(('brier','log_loss')): assert np.allclose(np.percentile(np.array(samples)[:,j],[2.5,97.5]),out['intervals'][base][n],rtol=0,atol=1e-12)
assert len(set(game))==out['games']==15 and len({r['game_date'] for r in rows})==out['dates']==5 and sum(y)==out['hits']==88
verification={'verified_rows':len(rows),'games':len(gs),'dates':out['dates'],'hits':sum(y).item(),'excluded':out['excluded'],'conflicts':len(conflicts),'series_counts':dict(collections.Counter(r['ticker'].split('-')[0] for r in rows)),'max_abs_interaction_probability_change':max(abs(r['candidate_202']-r['additive_202']) for r in rows),'checks':'input hashes, side identities, feature play keys and counts, no target-date history, fold refits, losses and bootstrap independently recomputed'}
(D/'verification.json').write_text(json.dumps(verification,indent=2)+'\n'); print(json.dumps(verification,indent=2))
