import hashlib,json,math
from collections import Counter,defaultdict
from pathlib import Path
import pyarrow.parquet as pq
D=Path('research/model_continuous/round_218');S=Path('research/model_continuous/round_199/rows.jsonl');P=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
result=json.loads((D/'results.json').read_text()); kept=[json.loads(x) for x in (D/'rows.jsonl').open()]; source=[json.loads(x) for x in S.open()]
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','down','play_type','penalty','play_deleted','yardline_100']
unique={}
for path in P:
 for r in pq.read_table(path,columns=cols).to_pylist():
  if r['season_type']!='REG' or r['down']!=4 or r['yardline_100'] is None or not 34<=r['yardline_100']<=36 or r['play_type'] not in ('field_goal','punt','run','pass') or r['penalty']!=0 or r['play_deleted']!=0:continue
  if any(r[k] is None for k in ('game_id','play_id','game_date','home_team','away_team','posteam')):continue
  unique[tuple(r[k] for k in cols)]=r
plays=defaultdict(list)
for r in unique.values():plays[(r['game_id'],r['play_id'])].append(r)
conflicts={k for k,v in plays.items() if len(v)>1};plays=[v[0] for k,v in plays.items() if k not in conflicts]
ident=defaultdict(set)
for r in plays:ident[r['game_id']].add((r['game_date'],r['home_team'],r['away_team']))
invalid={k for k,v in ident.items() if len(v)!=1}
plays=[r for r in plays if r['game_id'] not in invalid and r['home_team']!=r['away_team'] and r['posteam'] in (r['home_team'],r['away_team'])]
assert len(plays)==result['historical_decisions_all_dates'] and len(conflicts)==result['conflicting_play_keys'] and len(invalid)==result['invalid_identity_games']
hist=json.loads((D/'history.json').read_text());assert {(r['game_id'],int(r['play_id']),r['posteam'],r['play_type'],int(r['yardline_100']),r['game_date']) for r in plays}=={(r['game'],r['play_id'],r['team'],r['type'],r['yardline'],r['date']) for r in hist}
indexed={(r['ticket'],r['ticker'],r['side'],r['game_date']):r for r in source};seen=set()
for r in kept:
 key=(r['ticket'],r['ticker'],r['side'],r['game_date']);assert key in indexed and key not in seen;seen.add(key);orig=indexed[key]
 for k in ('p','ask','hit','team','event'): assert r[k]==orig[k]
 parts=r['event'].split('_');assert r['team'] in parts[2:] and r['opponent']==next(t for t in parts[2:] if t!=r['team'])
 values=[]
 for team in (r['team'],r['opponent']):
  h=[p for p in plays if p['posteam']==team and p['game_date']<r['game_date']];values.append((len(h),sum(p['play_type']=='field_goal' for p in h)))
 (n1,k1),(n2,k2)=values;assert n1>=5 and n2>=5 and (n1,k1,n2,k2)==(r['team_n'],r['team_fg'],r['opponent_n'],r['opponent_fg'])
 f=(k1+2)/(n1+4)-(k2+2)/(n2+4);assert abs(f-r['feature'])<1e-12
 sign={'yes':1,'no':-1}[r['side'].lower()]
 for key,delta in [('plus',1),('minus',-1)]:assert abs(r[key]-max(.001,min(.999,r['p']+delta*sign*.05*f)))<1e-12
assert len(source)==result['input_sides'] and len(kept)==result['scored_sides'] and len(source)-len(kept)==sum(result['exclusions'].values())
assert len({r['event'] for r in kept})==result['games'] and len({r['game_date'] for r in kept})==result['dates'] and sum(r['hit'] for r in kept)==result['hits']
for name,key in [('model','p'),('ask','ask'),('plus','plus'),('minus','minus')]:
 ps=[r[key] for r in kept];y=[r['hit'] for r in kept];n=len(y);b=sum((p-z)**2 for p,z in zip(ps,y))/n;ll=sum(-(z*math.log(max(.001,min(.999,p)))+(1-z)*math.log1p(-max(.001,min(.999,p)))) for p,z in zip(ps,y))/n
 for col,v in [('mean_p',sum(ps)/n),('brier',b),('log_loss',ll)]:assert abs(result['scores'][name][col]-v)<1e-12
for key,d in result['comparisons'].items():
 x,z=key.split('_minus_')
 for metric in ('brier','log_loss'):assert abs(d[metric]-(result['scores'][x][metric]-result['scores'][z][metric]))<1e-12 and d[metric+'_ci'] is None
for path,digest in result['hashes'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
print(json.dumps({'status':'PASS','source_sides_checked':len(source),'included_sides_checked':len(kept),'historical_plays_checked':len(plays),'comparisons_checked':len(result['comparisons']),'hashes_checked':len(result['hashes'])},indent=2))
