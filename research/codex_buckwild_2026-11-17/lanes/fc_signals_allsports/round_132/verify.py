#!/usr/bin/env python3
"""Independent saved-score and deterministic input spot-check, no sealed data."""
from pathlib import Path
from collections import defaultdict
import csv, gzip, json, math
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent; ROOT=P.parents[4]
r=pd.read_csv(P/'scored.csv'); result=json.loads((P/'results.json').read_text())
maxerr=0.
for key,part in [('discovery',r[r.season.isin([2021,2022])]),('2023',r[r.season==2023]),('2024',r[r.season==2024])]:
 for name in ('base','plus','minus'):
  p=part[name].to_numpy(); y=part.y.to_numpy()
  calc={'mean_p':p.mean(),'calibration':(p-y).mean(),'log_loss':(-y*np.log(p)-(1-y)*np.log(1-p)).mean(),'brier':((p-y)**2).mean()}
  for k,v in calc.items():maxerr=max(maxerr,abs(float(v)-result['summaries'][key][name][k]))
assert maxerr<1e-12
src=ROOT/'research/historical_trends/data/games_nfl.parquet'
g=pd.read_parquet(src,columns=['season','week','date','home','away','post','gid','hs','as_'],filters=[('season','>=',2021),('season','<=',2024)])
g=g[g.post.eq(0)].copy();g['date']=pd.to_datetime(g.date).dt.date
g['home']=g.home.replace({'LA':'LAR','JAC':'JAX','OAK':'LV'});g['away']=g.away.replace({'LA':'LAR','JAC':'JAX','OAK':'LV'})
lookup=defaultdict(list)
for v in g.to_dict('records'):
 if v['hs']==v['as_']:continue
 for team in (v['home'],v['away']):lookup[(v['season'],team)].append(v)
for a in lookup.values():a.sort(key=lambda z:(z['date'],z['gid']))
inj=defaultdict(list)
for season in range(2021,2025):
 with gzip.open(ROOT/f'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_80/injuries_{season}.csv.gz','rt') as f:
  for row in csv.DictReader(f):
   if row['season']==str(season) and row['game_type']=='REG' and row['week'].isdigit() and row['gsis_id']:
    t={'LA':'LAR','JAC':'JAX','OAK':'LV'}.get(row['team'],row['team']);inj[(season,int(row['week']),t)].append(row)
def flags(game,t):
 rs=inj[(game['season'],game['week'],t)]; assert rs and len({a['gsis_id'] for a in rs})==len(rs)
 for a in rs:
  d=pd.to_datetime(a['date_modified'],errors='coerce',utc=True);assert not pd.isna(d) and d.date()<game['date']
 relevant=[a for a in rs if a['position'].strip().upper() in ('OL','OT','OG','C','G','T','DL','DE','DT','NT')]
 assert all(a['report_status'].strip().upper() in ('','QUESTIONABLE','DOUBTFUL','OUT','PROBABLE') for a in relevant)
 flagged=[a for a in relevant if a['report_status'].strip().upper() in ('QUESTIONABLE','DOUBTFUL','OUT')]
 return min(2,sum(a['position'].strip().upper() in ('OL','OT','OG','C','G','T') for a in flagged)),min(2,sum(a['position'].strip().upper() in ('DL','DE','DT','NT') for a in flagged))
checked=0
for sample in pd.concat([part.sort_values('gid').iloc[::max(1,len(part)//8)].head(8) for _,part in r.groupby('season')]).to_dict('records'):
 game=g[g.gid.eq(sample['gid'])].iloc[0].to_dict(); old={}
 for t in (game['home'],game['away']):
  prior=[v for v in lookup[(game['season'],t)] if v['date']<game['date']]
  assert len(prior)>=3 and (game['date']-prior[-1]['date']).days>=2
  o,d=flags(game,t)
  old[t]=(o,d,sum((v['hs']-v['as_'])*(1 if v['home']==t else -1) for v in prior[-3:])/3)
 ho,hd,hm=old[game['home']];ao,ad,am=old[game['away']]
 x=ao*hd-ho*ad
 assert (ho,hd,ao,ad,x,ao-ho,ad-hd,int(game['hs']>game['as_']))==(sample['ho'],sample['hd'],sample['ao'],sample['ad'],sample['x'],sample['odiff'],sample['ddiff'],sample['y'])
 z=.15+(max(-28,min(28,hm))-max(-28,min(28,am)))/20+.15*(ao-ho)+.15*(ad-hd)
 for key,delta in [('base',0),('plus',.15*x),('minus',-.15*x)]:assert abs(sample[key]-max(.005,min(.995,1/(1+math.exp(-z-delta)))))<1e-12
 checked+=1
out={'scored_rows':len(r),'score_max_abs_error':maxerr,'source_spot_checks':checked,'limits':'Spot-check does not independently verify all exclusions, bootstrap, source vintage, pregame publication, native quotes or settlement.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
