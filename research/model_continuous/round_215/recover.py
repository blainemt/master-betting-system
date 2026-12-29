import hashlib,json,re,unicodedata,math,collections
from pathlib import Path
import pandas as pd
R=Path('research/model_continuous/round_215');P=Path('research/model_continuous/round_208/rows.jsonl');B=Path('research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet');S=Path('research/ideas/data_dig/clean/schedule_rest_flags_2026-27.parquet');A=Path('data/nba_factors/athletes')
names=['Marvin Bagley III','Michael Porter Jr.','Deandre Ayton','DeMar DeRozan','Nikola Vucevic','Keldon Johnson','RJ Barrett','Brandon Miller','Miles Bridges','CJ McCollum']
def norm(n):
 w=re.findall('[a-z]+',unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode().lower())
 if w and w[-1] in ('jr','sr','ii','iii','iv','v'):w.pop()
 return ''.join(w)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def positive(m):
 try:
  s=str(m)
  if ':' in s:
   a,b=s.split(':');return int(a)*60+float(b)>0
  return math.isfinite(float(s)) and float(s)>0
 except (ValueError,TypeError):return False
def scores(rows,key):
 if not rows:return None
 pp=[float(x[key]) for x in rows]; ys=[x['hit'] for x in rows]
 return {'mean':sum(pp)/len(pp),'brier':sum((p-y)**2 for p,y in zip(pp,ys))/len(pp),'log_loss':sum(-(y*math.log(max(.001,min(.999,p)))+(1-y)*math.log(1-max(.001,min(.999,p)))) for p,y in zip(pp,ys))/len(pp)}
rows=[json.loads(x) for x in P.read_text().splitlines() if x.strip()]
ids=sorted({r['player_id'] for r in rows});files=[A/(i+'.json') for i in ids if (A/(i+'.json')).exists()];identity={p.stem:json.loads(p.read_text()).get('displayName','') for p in files};match={n:[i for i,v in identity.items() if norm(n)==norm(v)] for n in names}
box=pd.read_parquet(B,columns=['game_id','team_abbr','athlete_id','minutes','did_not_play','completed']);sched=pd.read_parquet(S,columns=['league','game_id','team','opp','board_date','completed']);sched=sched[(sched.league.str.lower()=='nba') & (sched.completed==True)].copy();sched['game_id']=sched.game_id.astype(str);sched['board_date']=sched.board_date.astype(str);box['game_id']=box.game_id.astype(str);box['athlete_id']=box.athlete_id.astype(str);box=box[box.completed==True];valid=box[box.minutes.map(positive)&(box.did_not_play==False)]
outputs=[];decisions=[];counts=collections.Counter()
for row in rows:
 nm=[n for n in names if match[n]==[row['player_id']]]
 if not nm:counts['not_uniquely_named']+=1;continue
 pid=row['player_id'];team=row['team'];date=row['game_date'];g=sched[(sched.team==team)&(sched.opp==row['opponent'])&(sched.board_date==date)]
 rec={'name':nm[0],'player_id':pid,'ticker':row['ticker'],'side':row['side'],'game':row['game'],'game_date':date,'target_game_ids':sorted(g.game_id.unique().tolist())}
 reason=None
 if len(rec['target_game_ids'])!=1:reason='target_schedule_not_unique'
 else:
  gid=rec['target_game_ids'][0];target=valid[(valid.game_id==gid)&(valid.athlete_id==pid)&(valid.team_abbr==team)]
  club=sched[(sched.team==team)&(sched.board_date>='2026-10-21')&(sched.board_date<=date)];clubids=set(club.game_id);covered=set(box[box.team_abbr==team].game_id);rec['team_games_missing_box']=sorted(clubids-covered)
  hist=valid[valid.athlete_id==pid].merge(sched[['game_id','team','board_date']],left_on=['game_id','team_abbr'],right_on=['game_id','team'],how='inner');hist=hist[(hist.board_date>='2026-10-21')&(hist.board_date<date)];rec['prior_game_ids']=sorted(hist.game_id.unique().tolist());rec['ordinal']=1+len(rec['prior_game_ids'])
  if len(target)!=1:reason='target_positive_minutes_not_unique'
  elif rec['team_games_missing_box']:reason='team_box_coverage_incomplete'
  elif rec['ordinal']>20:reason='after_game_20'
 rec['reason']=reason;decisions.append(rec)
 if reason:counts[reason]+=1;continue
 v=dict(rec);v.update({k:row[k] for k in ('p','ask','hit')});sign=1 if row['side']=='yes' else -1
 v['plus']=max(.001,min(.999,row['p']+sign*.03));v['minus']=max(.001,min(.999,row['p']-sign*.03));outputs.append(v)
counts['included']=len(outputs)
result={'source_hashes':{str(p):sha(p) for p in [P,B,S]+files},'matching_names':match,'counts':dict(counts),'decisions':decisions,'rows':outputs,'n_games':len({r['game'] for r in outputs}),'n_dates':len({r['game_date'] for r in outputs}),'n_players':len({r['player_id'] for r in outputs}),'hits':sum(r['hit'] for r in outputs),'scores':{key:scores(outputs,key) for key in ['p','ask','plus','minus']},'exposed_n':len(outputs),'held_out_oos_n':0,'timed_live_ask_n':0}
if result['n_games']>=10:raise RuntimeError('Need preregistered bootstrap')
(R/'recovery_results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['source_hashes','matching_names']},indent=2))
