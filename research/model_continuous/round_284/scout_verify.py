import collections,hashlib,json,math
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
D=Path('research/model_continuous/round_284');S=Path('research/model_continuous/round_199/rows.jsonl');paths=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','defteam','play_type','penalty','play_deleted','half_seconds_remaining','no_huddle','first_down','defteam_timeouts_remaining','qtr']
result=json.loads((D/'scout_results.json').read_text());rows=[json.loads(x) for x in (D/'scout_rows.jsonl').open()];source=[json.loads(x) for x in S.open()]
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
plays=[r for r in plays if r['play_type'] in ('run','pass')]
plays.sort(key=lambda r:(r['game_date'],r['game_id'],r['play_id']))
pairs=[]
for prev,r in zip(plays,plays[1:]):
 if prev['game_id']!=r['game_id'] or prev['posteam']!=r['posteam']:continue
 if prev['qtr'] not in (1,2,3,4) or r['qtr'] not in (1,2,3,4) or (prev['qtr']>2)!=(r['qtr']>2):continue
 if any(z['half_seconds_remaining'] is None or z['no_huddle'] not in (0,1) or z['first_down'] not in (0,1) or z['defteam_timeouts_remaining'] is None for z in (prev,r)):continue
 if not (0<=r['half_seconds_remaining']<=prev['half_seconds_remaining']<=120):continue
 if r['defteam_timeouts_remaining']>prev['defteam_timeouts_remaining']:continue
 z=dict(r);z['prev_first_down']=prev['first_down'];z['def_timeout_drop']=int(r['defteam_timeouts_remaining']<prev['defteam_timeouts_remaining']);pairs.append(z)
o=[r for r in pairs if r['prev_first_down']==1];d=pairs
assert (len(o),len(d),len(conflicts),len(invalid))==(result['off_history_all_dates'],result['def_history_all_dates'],result['excluded_conflicting_play_keys'],result['invalid_identity_games'])
idx={(r['ticket'],r['ticker'],r['side'],r['game_date']):r for r in rows};assert len(idx)==len(rows)
excluded=collections.Counter()
for r in source:
 key=(r['ticket'],r['ticker'],r['side'],r['game_date']);parts=r['event'].split('_')
 if r['game_date']=='2026-11-29':excluded['nov29']+=1;continue
 if len(parts)!=4 or r['team'] not in parts[2:] or parts[2]==parts[3]:excluded['invalid_team_event']+=1;continue
 opp=parts[3] if r['team']==parts[2] else parts[2];h=[p for p in o if p['game_date']<r['game_date'] and p['posteam']==r['team']];v=[p for p in d if p['game_date']<r['game_date'] and p['defteam']==opp]
 if len(h)<5:excluded['offense_history_lt_5']+=1;continue
 if len(v)<10:excluded['defense_history_lt_10']+=1;continue
 if r['side'].lower() not in ('yes','no'):excluded['bad_side']+=1;continue
 assert key in idx;z=idx[key]
 for k in ('p','ask','hit','event','team'):assert z[k]==r[k]
 nh=sum(p['no_huddle'] for p in h);success=sum(p['def_timeout_drop'] for p in v)
 off=(nh+1)/(len(h)+2);de=(success+1)/(len(v)+2)
 assert (z['off_n'],z['off_no_huddle'],z['def_n'],z['def_success'],z['opponent'])==(len(h),nh,len(v),success,opp)
 assert abs(z['off']-off)<1e-12 and abs(z['defense']-de)<1e-12 and abs(z['interaction']-off*de)<1e-12
assert dict(excluded)==result['exclusions'] and len(source)==result['input_sides'] and len(rows)==result['scored_sides'] and len(rows)==result['eligible_sides']
y=np.array([r['hit'] for r in rows]);games=np.array([r['event'] for r in rows]);p=np.clip([r['p'] for r in rows],.001,.999);features=np.array([[r['sign']*r['off'],r['sign']*r['defense'],r['sign']*r['interaction']] for r in rows]);X=np.column_stack((np.log(p/(1-p)),features[:,:2]));XX=np.column_stack((X,features[:,2]));unique=sorted(set(games))
assert len(unique)==result['games'] and len({r['game_date'] for r in rows})==result['dates'] and sum(y)==result['hits'] and sum(r['interaction']!=0 for r in rows)==result['nonzero_interaction']
for game in unique:
 tr=games!=game;te=~tr
 for k,mat in [('additive',X),('candidate',XX)]:
  fit=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(mat[tr],y[tr]);vals=fit.predict_proba(mat[te])[:,1];assert np.allclose(vals,[r[k] for r in rows if r['event']==game],atol=1e-12,rtol=0)
loss={}
for name,key in [('model','p'),('ask','ask'),('additive','additive'),('candidate','candidate')]:
 ps=np.array([r[key] for r in rows]);l=[]
 for p0,hit in zip(ps,y):
  q=max(.001,min(.999,p0));l.append(((p0-hit)**2,-hit*math.log(q)-(1-hit)*math.log1p(-q)))
 loss[name]=np.array(l)
 for col,val in [('mean_p',sum(ps)/len(ps)),('brier',sum(x[0] for x in l)/len(l)),('log_loss',sum(x[1] for x in l)/len(l))]:assert abs(val-result['scores'][name][col])<1e-12
rng=np.random.default_rng(284);index={g:np.flatnonzero(games==g) for g in unique};draws=[np.concatenate([index[g] for g in rng.choice(unique,len(unique),replace=True)]) for _ in range(5000)]
for name,res in result['comparisons'].items():
 a,b=name.split('_minus_');delta=loss[a]-loss[b];ci=np.quantile([delta[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0)
 assert np.allclose(delta.mean(axis=0),[res['brier'],res['log_loss']],atol=1e-12,rtol=0)
 assert np.allclose(ci[:,0],res['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],res['log_loss_ci'],atol=1e-12,rtol=0)
assert abs(max(abs(r['candidate']-r['additive']) for r in rows)-result['max_candidate_change'])<1e-12
for path,digest in result['hashes'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
print(json.dumps({'status':'PASS','source_sides':len(source),'scored_sides':len(rows),'history_offense':len(o),'history_defense':len(d),'folds':len(unique),'score_comparisons':len(result['comparisons']),'hashes':len(result['hashes'])},indent=2))
