import hashlib,json,math
from pathlib import Path
import pandas as pd
R=Path('research/model_continuous/round_215');orig=json.loads((R/'results.json').read_text());res=json.loads((R/'recovery_results.json').read_text())
def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for c in iter(lambda:f.read(1<<20),b''):h.update(c)
 return h.hexdigest()
for hashes in [orig['source_sha256'],res['source_hashes']]:
 for p,h in hashes.items():assert sha(p)==h,p
assert orig['exposed_n']==0 and orig['counts']['target_positive_minutes_game_not_unique']==2 and orig['counts']['not_uniquely_named']==82
source=[json.loads(x) for x in Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines()]
box=pd.read_parquet('research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet',columns=['game_id','athlete_id','athlete_name','team_abbr','completed','did_not_play','minutes'])
s=pd.read_parquet('research/ideas/data_dig/clean/schedule_rest_flags_2026-27.parquet',columns=['league','game_id','team','opp','board_date','completed','tip_utc']);s=s[s.league=='nba'];s['game_id']=s.game_id.astype(str);box['game_id']=box.game_id.astype(str);box['athlete_id']=box.athlete_id.astype(str)
assert len(source)==84 and len(res['rows'])==2 and res['counts']=={'included':2,'not_uniquely_named':82}
for x in res['rows']:
 y=[q for q in source if q['ticker']==x['ticker'] and q['side']==x['side']];assert len(y)==1
 y=y[0];assert all(x[k]==y[k] for k in ['p','ask','hit','game','game_date','player_id'])
 games=s[(s.game_id==x['target_game_ids'][0])&(s.team==y['team'])&(s.opp==y['opponent'])];assert len(games)==1
 assert str(games.iloc[0].board_date)==x['game_date']
 assert str(games.iloc[0].tip_utc.tz_convert('America/Los_Angeles').date())==x['game_date']
 assert len(box[(box.game_id==x['target_game_ids'][0])&(box.athlete_id==x['player_id'])&(box.athlete_name==x['name'])&(box.completed==True)&(box.did_not_play==False)])==1
 subset=box[(box.athlete_id==x['player_id'])&(box.completed==True)&(box.did_not_play==False)].merge(s,left_on=['game_id','team_abbr'],right_on=['game_id','team'])
 dates=subset[(subset.board_date>='2026-10-21')&(subset.board_date<x['game_date'])]
 assert set(dates.game_id)==set(x['prior_game_ids']) and len(x['prior_game_ids'])+1==x['ordinal']<=20
 teamgames=s[(s.team==y['team'])&(s.completed==True)&(s.board_date>='2026-10-21')&(s.board_date<=x['game_date'])]
 assert set(teamgames.game_id)<=set(box[box.team_abbr==y['team']].game_id)
 sign=1 if x['side']=='yes' else -1
 assert x['plus']==max(.001,min(.999,x['p']+sign*.03)) and x['minus']==max(.001,min(.999,x['p']-sign*.03))
for metric in ['p','ask','plus','minus']:
 vals=[x[metric] for x in res['rows']];hits=[x['hit'] for x in res['rows']];p=[min(.999,max(.001,v)) for v in vals]
 vals2={'mean':sum(vals)/len(vals),'brier':sum((a-b)**2 for a,b in zip(vals,hits))/len(vals),'log_loss':sum(-math.log(a if b else 1-a) for a,b in zip(p,hits))/len(p)}
 for k,v in vals2.items():assert abs(v-res['scores'][metric][k])<1e-12
assert res['n_games']==2 and res['n_dates']==2 and res['n_players']==2 and res['hits']==2 and res['held_out_oos_n']==0 and res['timed_live_ask_n']==0
(R/'verification.json').write_text(json.dumps({'result':'pass','source_rows':len(source),'recovery_rows_verified':len(res['rows']),'games':res['n_games'],'dates':res['n_dates'],'hashes_checked':len(orig['source_sha256'])+len(res['source_hashes']),'independent_score_tolerance':1e-12,'note':'Does not prove source identity, quote custody, complete prior-team player appearances, historical contract status or pregame data receipt.'},indent=2)+'\n')
print((R/'verification.json').read_text())
