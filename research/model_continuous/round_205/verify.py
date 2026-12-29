import collections,datetime,json,math,re
from pathlib import Path
import pandas as pd
D=Path('research/model_continuous/round_205');res=json.loads((D/'results.json').read_text());out=[json.loads(l) for l in (D/'rows.jsonl').open()];source=json.load(open('research/strategy_lab/real_legs_graded.json'))
selected=[r for r in source if r.get('ticker','').startswith('KXNFLTEAMTOTAL-') and r.get('date','')<'2026-11-29' and r.get('side') in ('yes','no') and r.get('hit') in (0,1) and all(isinstance(r.get(c),(int,float)) and math.isfinite(r[c]) and 0<=r[c]<=1 for c in ['p','ask'])]
assert len(selected)==15 and len({(r['date'],r['ticker'],r['side']) for r in selected})==15
fields=['game_id','game_date','home_team','away_team','roof','wind','play_id','posteam','season_type','play_type','penalty','play_deleted','field_goal_result','kick_distance']
a=pd.concat([pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet',columns=fields) for y in (2025,2026)],ignore_index=True);a=a[(a.season_type=='REG') & (a.game_date<'2026-11-29')]
games={g:(list(x.home_team.dropna().unique()),list(x.away_team.dropna().unique()),list(x.game_date.dropna().unique()),list(x.roof.dropna().unique()),list(x.wind.dropna().unique())) for g,x in a.groupby('game_id')}
alias={'JAC':'JAX','WSH':'WAS','LAR':'LA'}; convert=lambda x:alias.get(x,x)
classes=collections.Counter()
for r in selected:
 _,event,contract=r['ticker'].split('-'); date=datetime.datetime.strptime(event[:7],'%y%b%d').strftime('%Y-%m-%d'); code=event[7:];team=convert(re.match(r'^([A-Z]+)',contract).group(1)); matches=[]
 for gid,(homes,aways,dates,roofs,winds) in games.items():
  if len(homes)!=1 or len(aways)!=1 or len(dates)!=1 or dates[0]!=date:continue
  if team in (homes[0],aways[0]) and any(convert(code[:i])==aways[0] and convert(code[i:])==homes[0] for i in range(1,len(code))):matches.append((gid,roofs,winds))
 assert len(matches)==1
 gid,roofs,winds=matches[0];assert len(roofs)==1
 if roofs[0].lower() in ('dome','closed'):classes['indoor']+=1
 else:
  assert roofs[0].lower() in ('open','outdoor','outdoors') and len(winds)==0
  classes['missing_wind']+=1
assert classes=={'indoor':1,'missing_wind':14}; assert len(out)==1
r=out[0]; assert r['roof']=='dome' and r['windy']==0 and r['factor']==0 and r['candidate']==r['p'] and r['hit']==1
assert any(all(r[k]==s[k] for k in ('date','ticker','side','p','ask','hit')) for s in selected)
h=a[(a.posteam==r['team'])&(a.game_date<r['game_date'])&(a.roof.str.lower().isin(['outdoors','outdoor']))&(pd.to_numeric(a.wind,errors='coerce')>=10)&(a.play_type=='field_goal')&(a.penalty==0)&(a.play_deleted==0)&a.field_goal_result.isin(['made','missed'])&a.kick_distance.between(35,60)].drop_duplicates(subset=fields)
keys=collections.Counter((v.game_id,int(v.play_id)) for v in h.itertuples()); assert all(v==1 for v in keys.values())
assert len(h)==r['prior_attempts']==4 and int((h.field_goal_result=='made').sum())==r['prior_makes']==3 and set(r['prior_keys'])=={f'{g}:{p}' for g,p in keys}
for key in ('p','ask','candidate'):
 assert abs(res['scores'][key]['brier']-(r[key]-r['hit'])**2)<1e-14
 assert abs(res['scores'][key]['log_loss']+math.log(r[key]))<1e-14
assert res['counts']['eligible']==1 and res['counts']['missing_or_conflicting_outdoor_wind']==14 and res['n_games']==res['n_dates']==res['hits']==1
v={'independent_checks':'PASS','selected_sides':len(selected),'indoor_eligible':1,'outdoor_missing_wind':14,'prior_attempts':len(h),'prior_makes':r['prior_makes'],'candidate_equals_model':True,'brier_and_log_loss_checked':True}
(D/'verification.json').write_text(json.dumps(v,indent=2,sort_keys=True)+'\n');print(json.dumps(v,indent=2))
