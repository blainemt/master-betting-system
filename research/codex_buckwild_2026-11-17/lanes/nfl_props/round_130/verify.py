#!/usr/bin/env python3
"""Reconstruct lagged QB leader/share and current-row count independently for retained rows."""
import csv, json
from pathlib import Path
import pandas as pd
import numpy as np
R=Path('/workspace/master-betting'); D=Path(__file__).resolve().parent
co=pd.read_csv(D/'cohort.csv',dtype={'game':str,'team':str})
s=[]
with (R/'research/historical_trends/raw/nflverse_games.csv').open(newline='') as f:
 for row in csv.DictReader(f):
  if row['season'] not in ('2021','2022','2023','2024','2025') or row['game_type']!='REG': continue
  for t in (row['home_team'],row['away_team']):
   s.append((int(row['season']),t,row['gameday'],int(row['week']),row['game_id']))
s=pd.DataFrame(s,columns=['season','team','date','week','game']).sort_values(['season','team','date','week','game'])
lookup={}
for _,g in s.groupby(['season','team']):
 records=g.to_dict('records')
 for i in range(3,len(records)):
  lookup[(records[i]['season'],records[i]['team'],records[i]['game'])]=[r['game'] for r in records[i-3:i]]
check=0; maxerr=0.; distinct=set(); low=[]
for yr in range(2021,2026):
 x=pd.read_csv(R/f'data/raw/nfl_week_{yr}.csv',usecols=['season','season_type','game_id','team','player_id','position','attempts'],low_memory=False)
 x=x[(x.season==yr)&(x.season_type=='REG')].copy(); x['attempts']=pd.to_numeric(x['attempts'],errors='coerce')
 by={(g,t):d for (g,t),d in x.groupby(['game_id','team'])}
 for a in co[co.season==yr].itertuples(index=False):
  prev=lookup[(yr,a.team,a.game)]; frames=[by[(g,a.team)] for g in prev]
  qs=[]
  for d in frames:
   q=d[d.position=='QB'].set_index('player_id')['attempts']; qs.append(q)
  common=set(qs[0].index)&set(qs[1].index)&set(qs[2].index)
  scores=sorted(((str(i),sum(float(q.loc[i]) for q in qs)) for i in common if sum(float(q.loc[i]) for q in qs)>0),key=lambda z:(-z[1],z[0]))
  assert scores
  pid=scores[0][0]; amount=float(qs[-1].loc[pid]); total=float(frames[-1].attempts.sum()); share=amount/total
  n=int((by[(a.game,a.team)].player_id==pid).sum())
  assert n==a.qn and int(n!=1)==a.missing and int(share<.5)==a.short
  maxerr=max(maxerr,abs(share-a.share));check+=1
  if a.short: distinct.add((yr,pid)); low.append((yr,a.game,a.team,pid))
print(json.dumps({'cohort_rows_rebuilt':check,'max_share_difference':maxerr,'low_share_rows':len(low),'low_share_unique_player_seasons':len(distinct),'scope':'Retained rows only; no independent audit of upstream excluded candidates, original data vintage, venue settlement or bootstrap.'},indent=2))
(D/'verification.json').write_text(json.dumps({'cohort_rows_rebuilt':check,'max_share_difference':maxerr,'low_share_rows':len(low),'low_share_unique_player_seasons':len(distinct),'scope':'Retained rows only; no independent audit of upstream excluded candidates, original data vintage, venue settlement or bootstrap.'},indent=2)+'\n')
