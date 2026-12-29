
import sys,json,collections,bisect
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
from afl14_fetch_nfl import code
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';S=F/'jobs/afl14_stage'
I=F/'jobs/afl14_inputs';I.mkdir(exist_ok=True)
MAX='2026-12-26'

G=pd.read_parquet(F/'jobs/afl13_inputs/nfl_games.parquet')
keep=['sport','gid','game_key','game_date','season','home','away','hs','away_score','sp','tl','indoor','division',
 'rest_diff','short_rest','pace','turf','prior_total','prior_margin','prior_ats','prior_ou','home_field']
G=G[keep].copy()
G=G[G.game_date.astype(str)<=MAX]
G.to_parquet(I/'nfl_train.parquet',index=False,compression='zstd')
dates=dict(zip(G.gid.astype(str),G.game_date.astype(str)))
rows=[]
with open(R/'research/claude_architect/reports/CLA-086_scripts/nfl_team_plays.jsonl') as f:
 for l in f:
  x=json.loads(l);g=str(x['g'])
  if g in dates and x.get('pl') is not None:
   rows.append(dict(sport='NFL',gid=g,game_date=dates[g],team=code(x['tm']),plays=float(x['pl'])))
pd.DataFrame(rows).to_parquet(I/'nfl_plays.parquet',index=False,compression='zstd')

# MLB recorded multi-book prices: timing is unknown, so this is diagnostic only.
m=pd.read_parquet(R/'research/freebuff_runs/fbq530_work/games_panel.parquet',
 columns=['game_pk','official_date','home_abbr','away_abbr','home_score','away_score','settled',
 'betmgm_total','betmgm_over','betmgm_under','fanduel_total','fanduel_over','fanduel_under',
 'caesars_total','caesars_over','caesars_under','draftkings_total','draftkings_over','draftkings_under',
 'bet_rivers_ny_total','bet_rivers_ny_over','bet_rivers_ny_under'])
m=m[(m.official_date.astype(str)<=MAX)&(m.settled==1)].sort_values(['official_date','game_pk'])
hist=collections.defaultdict(list)
out=[]
for day,block in m.groupby('official_date',sort=True):
 for r in block.to_dict('records'):
  quotes=[]
  for b in ['betmgm','fanduel','caesars','draftkings','bet_rivers_ny']:
   l,o,u=r[b+'_total'],r[b+'_over'],r[b+'_under']
   if all(pd.notna(v) for v in [l,o,u]) and o>1 and u>1 and .95<=1/o+1/u<=1.25:
    quotes.append((float(l),1/o,1/u))
  if not quotes:continue
  lines=collections.Counter(q[0] for q in quotes)
  line=sorted(lines,key=lambda l:(-lines[l],l))[0]
  q=[x for x in quotes if x[0]==line]
  p1=float(np.median([x[1] for x in q]));p2=float(np.median([x[2] for x in q]))
  H=hist[r['home_abbr']][-10:];A=hist[r['away_abbr']][-10:]
  dt=pd.Timestamp(day)
  def rest(z):return min((dt-pd.Timestamp(z[-1][0])).days,14) if z else np.nan
  hr,ar=rest(H),rest(A)
  def av(z,j):return float(np.mean([x[j] for x in z])) if z else np.nan
  v=r['home_score']+r['away_score']-line
  out.append(dict(sport='MLB',gid=str(r['game_pk']),game_key='MLB:'+str(r['game_pk']),game_date=str(day),
   market='Total',line=line,p1=p1,p2=p2,fair=p1/(p1+p2),hs=r['home_score'],away_score=r['away_score'],
   hit=float(v>0),pay=p1 if abs(v)<1e-9 else float(v>0),
   f_rest_diff=hr-ar,f_home_b2b=float(hr<=1) if np.isfinite(hr) else np.nan,
   f_away_b2b=float(ar<=1) if np.isfinite(ar) else np.nan,f_travel=np.nan,f_tz=np.nan,
   f_prior_total_vs_line=((av(H,1)+av(H,2)+av(A,1)+av(A,2))/2-line)/4.5,
   f_prior_margin=((av(H,1)-av(H,2))-(av(A,1)-av(A,2)))/4.4,f_open_line=line/4.5))
 for r in block.to_dict('records'):
  hist[r['home_abbr']].append((day,r['home_score'],r['away_score']))
  hist[r['away_abbr']].append((day,r['away_score'],r['home_score']))
M=pd.DataFrame(out)
M.to_parquet(I/'mlb_supplement.parquet',index=False,compression='zstd')
print('nfl',len(G),'plays',len(rows),'mlb',len(M))
