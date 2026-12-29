import collections,hashlib,json,math
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_335');S=Path('research/model_continuous/round_199/rows.jsonl');paths=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','defteam','play_type','penalty','play_deleted','half_seconds_remaining','no_huddle','sack','qtr','yards_gained']
result=json.loads((D/'second_results.json').read_text());rows=[json.loads(x) for x in (D/'second_rows.jsonl').open()];source=[json.loads(x) for x in S.open()]
plays={}
for path in paths:
 for r in pq.read_table(path,columns=cols).to_pylist():
  if r['season_type']!='REG' or r['play_type'] not in ('field_goal','punt','run','pass') or r['penalty']!=0 or r['play_deleted']!=0:continue
  if any(r[k] is None for k in ('game_id','play_id','game_date','home_team','away_team','posteam','defteam')):continue
  plays[tuple(r[k] for k in cols)]=r
byid=collections.defaultdict(list)
for r in plays.values():byid[(r['game_id'],r['play_id'])].append(r)
conflicts={k for k,v in byid.items() if len(v)>1};plays=[v[0] for k,v in byid.items() if k not in conflicts];ids=collections.defaultdict(set)
for r in plays:ids[r['game_id']].add((r['game_date'],r['home_team'],r['away_team']))
invalid={g for g,v in ids.items() if len(v)!=1}
plays=[r for r in plays if r['game_id'] not in invalid and r['home_team']!=r['away_team'] and ((r['posteam']==r['home_team'] and r['defteam']==r['away_team']) or (r['posteam']==r['away_team'] and r['defteam']==r['home_team']))]
d=[r for r in plays if r['play_type']=='run' and r['yards_gained'] is not None and math.isfinite(r['yards_gained'])]
plays=[r for r in plays if r['play_type'] in ('run','pass')]
plays.sort(key=lambda r:(r['game_date'],r['game_id'],r['play_id']))
o=[]
for prev,r in zip(plays,plays[1:]):
 if prev['game_id']!=r['game_id'] or prev['posteam']!=r['posteam']:continue
 if prev['qtr'] not in (1,2,3,4) or r['qtr'] not in (1,2,3,4) or (prev['qtr']>2)!=(r['qtr']>2):continue
 if any(z['half_seconds_remaining'] is None or z['no_huddle'] not in (0,1) or z['sack'] not in (0,1) for z in (prev,r)):continue
 if not (0<=r['half_seconds_remaining']<=prev['half_seconds_remaining']):continue
 if prev['sack']==1:o.append(r)

assert len(conflicts)==result['conflicts'] and len(invalid)==result['bad_games']
idx={(r['ticket'],r['ticker'],r['side'],r['game_date']):r for r in rows};assert len(idx)==len(rows)
excluded=collections.Counter()
for r in source:
 key=(r['ticket'],r['ticker'],r['side'],r['game_date']);parts=r['event'].split('_')
 if r['game_date']>='2026-11-29':excluded['nov29']+=1;continue
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]:excluded['invalid_team_event']+=1;continue
 opp=parts[3] if r['team']==parts[2] else parts[2];h=[p for p in o if p['game_date']<r['game_date'] and p['posteam']==r['team']];v=[p for p in d if p['game_date']<r['game_date'] and p['defteam']==opp]
 if len(h)<5:excluded['offense_history_lt_5']+=1;continue
 if len(v)<50:excluded['defense_history_lt_50']+=1;continue
 if r['side'].lower() not in ('yes','no'):excluded['bad_side']+=1;continue
 z=idx[key]
 for k in ('p','ask','hit','event','team'):assert z[k]==r[k]
 n=sum(p['play_type']=='run' for p in h);success=sum(p['yards_gained']<=2 for p in v)
 assert (z['off_n'],z['off_runs'],z['def_n'],z['def_success'],z['opponent'])==(len(h),n,len(v),success,opp)
 x=(n+1)/(len(h)+2)-.5;v0=(success+1)/(len(v)+2)-.5;s=1 if r['side'].lower()=='yes' else -1;b=math.log(r['p']/(1-r['p']))+s*.2*(x+v0)
 assert abs(z['x']-x)<1e-12 and abs(z['z']-v0)<1e-12
 for k,m in [('control',0),('plus',1),('minus',-1)]:assert abs(z[k]-1/(1+math.exp(-b-m*s*.4*x*v0)))<1e-12
assert dict(excluded)==result['exclusions'] and len(source)==result['source'] and len(rows)==result['scored']
assert len({r['event'] for r in rows})==result['games'] and len({r['game_date'] for r in rows})==result['dates'] and sum(r['hit'] for r in rows)==result['hits']
assert dict(collections.Counter(r['side'] for r in rows))==result['sides'] and sum(r['x']*r['z']!=0 for r in rows)==result['nonzero_interaction']
for k,v in result['ranges'].items():assert v==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for k in ['p','ask','control','plus','minus']:
 v=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));v.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)))
 loss[k]=np.array(v);assert np.allclose(loss[k].mean(axis=0),[result['scores'][k]['brier'],result['scores'][k]['logloss']],atol=1e-12,rtol=0) and abs(sum(r[k] for r in rows)/len(rows)-result['scores'][k]['mean'])<1e-12
games=sorted({r['event'] for r in rows});idx={g:np.array([i for i,r in enumerate(rows) if r['event']==g]) for g in games};rng=np.random.default_rng(335);draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
for pair,v in result['paired'].items():
 a,b=pair.split('-');delta=loss[a]-loss[b];ci=np.quantile([delta[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 assert np.allclose(delta.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12,rtol=0)
 if draws:assert np.allclose(ci[:,0],v['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12,rtol=0)
for path,h in result['hashes'].items():
 digest=hashlib.sha256()
 with open(path,'rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):digest.update(chunk)
 assert digest.hexdigest()==h
out={'source_sides':len(source),'scored_sides':len(rows),'feature_reconstruction_scores_bootstrap_hashes':'pass','limit':'Does not establish original settlement, ask, execution, source completeness or point-in-time custody.'};(D/'second_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
