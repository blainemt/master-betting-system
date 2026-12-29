import collections,datetime,hashlib,json,math,re
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_205'); src=Path('research/strategy_lab/real_legs_graded.json'); paths=[Path(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet') for y in (2025,2026)]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
cols=['game_id','play_id','game_date','season_type','home_team','away_team','posteam','play_type','penalty','play_deleted','field_goal_result','kick_distance','roof','wind']
a=pd.concat([pd.read_parquet(p,columns=cols) for p in paths],ignore_index=True);a=a[(a.season_type=='REG') & (a.game_date<'2026-11-29')].copy()
k=a[(a.play_type=='field_goal')&(a.penalty==0)&(a.play_deleted==0)&a.field_goal_result.isin(['made','missed'])&a.kick_distance.between(35,60)&a.game_id.notna()&a.play_id.notna()&a.posteam.notna()&(a.roof.str.lower().isin(['outdoors','outdoor']))&(pd.to_numeric(a.wind,errors='coerce')>=10)].drop_duplicates(subset=cols)
g=k.groupby(['game_id','play_id']).size(); bad=set(g[g>1].index);k=k[[tuple(v) not in bad for v in k[['game_id','play_id']].itertuples(index=False,name=None)]]
games={}
for gid,h in a.groupby('game_id'):
 def uniq(col):return sorted({str(x) for x in h[col].dropna().unique()})
 dates,homes,aways,roofs=map(uniq,['game_date','home_team','away_team','roof']); winds=sorted({float(x) for x in pd.to_numeric(h.wind,errors='coerce').dropna() if math.isfinite(float(x))})
 if len(dates)==len(homes)==len(aways)==1: games[gid]={'date':dates[0],'home':homes[0],'away':aways[0],'roofs':roofs,'winds':winds}
alias={'JAC':'JAX','WSH':'WAS','LAR':'LA','GB':'GB','KC':'KC','SF':'SF','NO':'NO','NE':'NE','TB':'TB'}
def convert(s):return alias.get(s,s)
rows=json.loads(src.read_text()); selection=[]; counts=collections.Counter()
for r in rows:
 if not r.get('ticker','').startswith('KXNFLTEAMTOTAL-') or str(r.get('date',''))>='2026-11-29':continue
 counts['source_rows']+=1
 p,ask=r.get('p'),r.get('ask')
 if r.get('hit') not in (0,1) or r.get('side') not in ('yes','no') or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in [p,ask]):counts['invalid_score_fields']+=1;continue
 selection.append(r)
groups=collections.defaultdict(list)
for r in selection:groups[(r['date'],r['ticker'],r['side'])].append(r)
kept=[]
for key,rs in sorted(groups.items()):
 if len({(x['p'],x['ask'],x['hit']) for x in rs})!=1:counts['conflicting_groups']+=1;continue
 counts['duplicate_occurrences_removed']+=len(rs)-1;r=rs[0];parts=r['ticker'].split('-')
 try:
  stamp=parts[1]; date=datetime.datetime.strptime(stamp[:7],'%y%b%d').date().isoformat(); rawmatch=stamp[7:]; team=re.fullmatch(r'([A-Z]+)\d+(?:\.\d+)?',parts[2]).group(1);team=convert(team)
 except (ValueError,IndexError,AttributeError):counts['invalid_ticker']+=1;continue
 matches=[(gid,g) for gid,g in games.items() if g['date']==date and any(convert(rawmatch[:j])==g['away'] and convert(rawmatch[j:])==g['home'] for j in range(1,len(rawmatch))) and team in (g['home'],g['away'])]
 if len(matches)!=1:counts['game_team_mapping_not_unique']+=1;continue
 gid,gm=matches[0]
 if len(gm['roofs'])!=1:counts['missing_or_conflicting_roof']+=1;continue
 roof=gm['roofs'][0].lower()
 if roof in ('dome','closed'):exposed=0
 elif roof in ('outdoors','outdoor','open'):
  if len(gm['winds'])!=1:counts['missing_or_conflicting_outdoor_wind']+=1;continue
  exposed=int(gm['winds'][0]>=10)
 else:counts['unknown_roof']+=1;continue
 h=k[(k.posteam==team)&(k.game_date<date)];n=len(h);made=int((h.field_goal_result=='made').sum())
 if n<3:counts['fewer_than_3_prior_kicks']+=1;continue
 factor=exposed*((made+2)/(n+3)-2/3);p=float(r['p']);cand=float(np.clip(p+(1 if r['side']=='yes' else -1)*.03*factor,.001,.999))
 out={x:r[x] for x in ('date','ticker','side','p','ask','hit')};out.update(game_id=gid,game_date=date,team=team,roof=roof,wind=gm['winds'][0] if len(gm['winds'])==1 else None,windy=exposed,prior_attempts=n,prior_makes=made,prior_keys=[f'{x.game_id}:{int(x.play_id)}' for x in h.itertuples()],factor=factor,candidate=cand);kept.append(out)
counts['unique_groups']=len(groups);counts['eligible']=len(kept)
def score(rs):
 if not rs:return None
 y=np.array([r['hit'] for r in rs]);out={}
 for key in ('p','ask','candidate'):
  p=np.array([r[key] for r in rs]);c=np.clip(p,.001,.999);out[key]={'mean_p':float(p.mean()),'brier':float(((p-y)**2).mean()),'log_loss':float((-y*np.log(c)-(1-y)*np.log1p(-c)).mean())}
 return out
result={'sha256':{str(p):sha(p) for p in [src,*paths,D/'PREREG.md']},'counts':dict(counts),'prior_qualifying_kicks':len(k),'conflicting_kick_keys':len(bad),'n_games':len({r['game_id'] for r in kept}),'n_dates':len({r['game_date'] for r in kept}),'hits':sum(r['hit'] for r in kept),'scores':score(kept),'strata':{str(i):{'n':sum(r['windy']==i for r in kept),'scores':score([r for r in kept if r['windy']==i])} for i in (0,1)}}
(D/'rows.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in kept));(D/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2,sort_keys=True))
