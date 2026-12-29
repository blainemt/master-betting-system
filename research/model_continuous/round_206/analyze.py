import collections, datetime, hashlib, json, math, re
from pathlib import Path
import numpy as np
import pandas as pd

D=Path('research/model_continuous/round_206')
base=Path('research/ideas/data_dig/clean')
paths=[Path('research/strategy_lab/real_legs_graded.json'),base/'nhl_games_2026-10-07_2026-11-30.parquet',base/'nhl_pbp_2026-10-07_2026-11-30.parquet',D/'PREREG.md']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
games=pd.read_parquet(paths[1],columns=['game_id','game_date_local','state','home_abbr','away_abbr'])
games=games[(games.game_date_local<'2026-11-29') & games.state.isin(['OFF','FINAL'])].copy()
pbp=pd.read_parquet(paths[2],columns=['game_id','period','time_remaining','situation'])
pbp=pbp[(pbp.period==3)&pbp.game_id.isin(games.game_id)].copy()
def valid_clock(t):
 m=re.fullmatch(r'(\d{1,2}):(\d{2})',str(t))
 if not m or int(m[2])>=60:return False
 return int(m[1])*60+int(m[2])<=300
pbp=pbp[pbp.time_remaining.map(valid_clock) & pbp.situation.map(lambda x:bool(re.fullmatch(r'[01][0-6][0-6][01]',str(x))))].copy()
hist={}
for gid,g in pbp.groupby('game_id'):
 if len(g)<10:continue
 codes=g.situation.astype(str)
 hist[int(gid)]={'events':len(g),'away':bool(((codes.str[0]=='0') & codes.str[1].isin(['5','6'])).any()),'home':bool(((codes.str[3]=='0') & codes.str[2].isin(['5','6'])).any())}
alias={'TB':'TBL','LA':'LAK','NJ':'NJD','SJ':'SJS','UTAH':'UTA','WSH':'WSH'}
def norm(s):return alias.get(str(s),str(s))
games['home']=games.home_abbr.map(norm); games['away']=games.away_abbr.map(norm)
counts=collections.Counter(); groups=collections.defaultdict(list)
for r in json.loads(paths[0].read_text()):
 if not r.get('ticker','').startswith('KXNHLGAME-') or str(r.get('date',''))>='2026-11-29':continue
 counts['source_rows']+=1
 if r.get('hit') not in (0,1) or r.get('side') not in ('yes','no') or not all(isinstance(v,(float,int)) and math.isfinite(v) and 0<=v<=1 for v in (r.get('p'),r.get('ask'))):
  counts['invalid_score_fields']+=1;continue
 groups[(r['date'],r['ticker'],r['side'])].append(r)
rows=[]
for key,rs in sorted(groups.items()):
 if len({(r['p'],r['ask'],r['hit']) for r in rs})!=1:counts['conflicting_groups']+=1;continue
 counts['duplicate_occurrences_removed']+=len(rs)-1;r=rs[0]
 try:
  _,event,rawteam=r['ticker'].split('-'); date=datetime.datetime.strptime(event[:7],'%y%b%d').date().isoformat();teams=event[7:]; subject=norm(rawteam)
 except (ValueError,IndexError):counts['invalid_ticker']+=1;continue
 possible=games[games.game_date_local==date]
 possible=possible[[any(norm(teams[:j])==a and norm(teams[j:])==h for j in range(1,len(teams))) and subject in (a,h) for a,h in zip(possible.away,possible.home)]]
 if len(possible)!=1:counts['ambiguous_game']+=1;continue
 game=possible.iloc[0]; opponent=game.away if subject==game.home else game.home
 def history(team):
  gs=games[(games.game_date_local<date)&((games.home==team)|(games.away==team))]
  return [{'game_id':int(x.game_id),'date':x.game_date_local,'side':'home' if x.home==team else 'away','events':hist[int(x.game_id)]['events'],'appearance':hist[int(x.game_id)]['home' if x.home==team else 'away']} for x in gs.itertuples() if int(x.game_id) in hist]
 hs,ho=history(subject),history(opponent)
 if len(hs)<3 or len(ho)<3:counts['insufficient_history']+=1;continue
 a,b=sum(x['appearance'] for x in hs),sum(x['appearance'] for x in ho); x=(a+1)/(len(hs)+2)-(b+1)/(len(ho)+2);sign=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('date','ticker','side','p','ask','hit')};row.update(game_id=int(game.game_id),game_date=date,subject=subject,opponent=opponent,subject_history=hs,opponent_history=ho,x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
counts['unique_groups']=len(groups);counts['eligible']=len(rows)
def scores(rows):
 if not rows:return None
 y=np.array([r['hit'] for r in rows]); out={}
 for k in ('p','ask','plus','minus'):
  q=np.array([r[k] for r in rows]); c=np.clip(q,.001,.999);out[k]={'mean_p':float(q.mean()),'brier':float(((q-y)**2).mean()),'log_loss':float((-y*np.log(c)-(1-y)*np.log1p(-c)).mean())}
 return out
result={'sha256':{str(p):sha(p) for p in paths},'counts':dict(counts),'eligible_history_games':len(hist),'n_games':len({r['game_id'] for r in rows}),'n_dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'x_min':min((r['x'] for r in rows),default=None),'x_max':max((r['x'] for r in rows),default=None),'scores':scores(rows)}
if result['n_games']>=10:
 rng=np.random.default_rng(206); groups2={g:[r for r in rows if r['game_id']==g] for g in sorted({r['game_id'] for r in rows})}; ids=list(groups2); diffs=collections.defaultdict(list)
 for _ in range(5000):
  sample=[r for gid in rng.choice(ids,size=len(ids),replace=True) for r in groups2[gid]]; sc=scores(sample)
  for k in ('plus','minus'):
   for ref in ('p','ask'):
    for metric in ('brier','log_loss'):diffs[f'{k}-{ref}-{metric}'].append(sc[k][metric]-sc[ref][metric])
 result['bootstrap_95']={k:list(map(float,np.percentile(v,[2.5,97.5]))) for k,v in diffs.items()}
(D/'rows.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in rows));(D/'results.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True,indent=2))
