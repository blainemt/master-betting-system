#!/usr/bin/env python3
"""Compare old-source minute interpretations and available game-ID spines; no current-season reads."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import hashlib,json
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
R=P.parents[4]
src=R/'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50'
pbp=R/'research/quirky_edges/data/nba_games_pbp.parquet'
f=pd.read_parquet(pbp,columns=['season','game_id'],filters=[('season','in',[2022,2023,2024,2025])])
f['gid']=f.game_id.map(lambda x:str(int(x)).zfill(10));f=f[f.gid.str.startswith('002')]
out={'scope':'Internal source comparisons only; neither source is independently authenticated and neither proves complete schedule or publication timing.','seasons':{}}
for year in range(2022,2026):
 season=f'{year}-{str(year+1)[-2:]}'
 path=src/f'game_logs_{season}.parquet'
 d=pd.read_parquet(path,columns=['game_id','team','minutes']);d['gid']=d.game_id.astype(str);d=d[d.gid.str.fullmatch(r'002\d{7}',na=False)].copy()
 x=pd.to_numeric(d.minutes,errors='coerce');whole=np.floor(x);sec=np.rint((x-whole)*100);d['decimal']=x;d['mmss']=whole+sec/60
 sums=d.groupby(['gid','team'])[['decimal','mmss']].sum()
 # Regulation and one-overtime totals: higher OT periods deliberately excluded from this simple consistency diagnostic.
 err=lambda z:np.minimum(abs(z-240),abs(z-265))
 eraw=err(sums.decimal);em=err(sums.mmss)
 ids=set(d.gid); pids=set(f.loc[f.season.eq(year),'gid'])
 out['seasons'][season]={'box_ids':len(ids),'period_ids':len(pids),'period_only_ids':len(pids-ids),'box_only_ids':len(ids-pids),'team_box_groups':len(sums),'raw_group_sum_quantiles':{str(q):float(sums.decimal.quantile(q)) for q in [0.0,0.1,0.5,0.9,1.0]},'raw_minute_quantiles':{str(q):float(x.quantile(q)) for q in [0.0,0.5,0.9,1.0]},'raw_within_1_min_of_240_or_265':int((eraw<=1).sum()),'mmss_within_1_min_of_240_or_265':int((em<=1).sum()),'raw_closer_by_over_1_min':int((eraw+1<em).sum()),'mmss_closer_by_over_1_min':int((em+1<eraw).sum()),'raw_whole_minute_rows':int((x==whole).sum()),'rows_with_decimal_part':int((x!=whole).sum()),'fractional_base100_seconds_invalid':int((sec>=60).sum())}
(P/'source_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
