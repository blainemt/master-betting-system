#!/usr/bin/env python3
"""Independent arithmetic spot check; does not certify source or inference."""
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[v]='1'
from pathlib import Path
import hashlib,json,random
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
s=pd.read_csv(P/'clock_slice.csv.gz',dtype={'gid':str});r=json.loads((P/'results.json').read_text());src=P.parents[1]/'nba_sims/round_50'; checked=0;worst=0.
for yr in (2024,2025):
 season=f'{yr}-{str(yr+1)[-2:]}'
 raw=pd.read_parquet(src/f'game_logs_{season}.parquet',columns=['game_id','team','minutes']);raw['game_id']=raw.game_id.astype(str);raw['team']=raw.team.replace({'SAN':'SAS'})
 selected=s[s.season.eq(season)].sample(n=150,random_state=yr)
 for z in selected.itertuples():
  vals=raw[(raw.game_id==z.gid)&(raw.team==z.team)].minutes.tolist()
  seconds=[60*int(np.floor(v))+round(100*(v-np.floor(v))) for v in vals]
  seconds.sort(reverse=True);floors=sorted([v//60 for v in seconds],reverse=True)
  expected=100*(sum(floors[:5])/sum(floors)-sum(seconds[:5])/sum(seconds));worst=max(worst,abs(expected-z.error));assert abs(expected-z.error)<1e-10
  assert z.gap==floors[4]-floors[5];checked+=1
for season,label in [('2024-25','discovery'),('2025-26','validation')]:
 d=s[s.season.eq(season)]
 for kind in ('margin','rest','gap'):
  if kind=='margin':a,b=d.margin.ge(20),d.margin.le(5)
  elif kind=='rest':a,b=d.rest.eq(1),d.rest.ge(3)
  else:a,b=d.gap.eq(0),d.gap.ge(3)
  value=d[a].abserr.mean()-d[b].abserr.mean(); assert abs(value-r['comparisons'][kind][label]['difference'])<1e-10
out=dict(spot_checked_team_games=checked,max_abs_error_pp=worst,contrasts_recomputed=6,scope='Independent reconstruction of sampled clocks and all six point contrasts; no audit of source completeness, chronology, eligibility exclusions, clustering or CIs.')
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
