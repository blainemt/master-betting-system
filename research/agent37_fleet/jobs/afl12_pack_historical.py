
import sys,json,shutil,csv,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from afl12_build_inputs import *
import pyarrow as pa
import pyarrow.compute as pc
P=J/'afl12_hist_raw'
P.mkdir(exist_ok=True)
files=[
'afl7_inputs/team_mapping.json']
paths=[J/'afl7_inputs/team_mapping.json']
paths += [A/x for x in ['track_a/fs_legs.parquet','track_a/fs_forward.parquet','track_b_nba/box_pg.parquet','track_b_nba/nba_feat.jsonl','track_b_nhl/feat.jsonl','track_b_nhl/g_2026.jsonl','track_b_mlb/mlb_feat.jsonl','track_b_nfl/nfl_wf_legs.jsonl','track_a/mlb_wf_legs.parquet','track_b_nba/nba_wf_legs.jsonl','track_b_ncaab/ncaab_wf_legs.jsonl','track_b_nhl/wf_lr.jsonl','track_a/ncaaf_oof.parquet']]
paths += [R/x for x in ['data/raw/nfl_games.csv','research/freebuff_runs/fbq530_work/games_panel.parquet','data/raw/cfb/games.jsonl','research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet','research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet']]
keys={'nba_feat.jsonl':['d'],'feat.jsonl':['d'],'g_2026.jsonl':['d'],'mlb_feat.jsonl':['d'],'games.jsonl':['date'],'nfl_wf_legs.jsonl':[],'nba_wf_legs.jsonl':['fold'],'ncaab_wf_legs.jsonl':['fold'],'wf_lr.jsonl':['d']}
keep={
'fs_legs.parquet':['sport','season','date','gid','market','side','line','ask','fair','hit','price_source','f_z','f_prior_over','f_min_mean','f_rest_days','f_dvp','f_pace','f_ewm5_stat','f_ewm5_usage','f_snap','f_implied','f_rest','f_target_share','f_rate_prior','f_rate_prior3','f_toi','f_pp_toi','f_team_gf10','f_p_model','f_early','f_tempo','f_neutral','f_home_games','f_away_games'],
'box_pg.parquet':['gid','date_et','team','pts']}
nflids=set()
with open(safe(R/'data/raw/nfl_games.csv')) as f:
 for r in csv.DictReader(f):
  if r['gameday'] and r['gameday']<=MAX:nflids.add(r['game_id'])
for p in paths:
 safe(p)
 dest=P/p.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True)
 if p.suffix=='.parquet':
  f=pq.ParquetFile(p);cols=keep.get(p.name,f.schema_arrow.names)
  cols=[c for c in cols if not any(b in c.lower() for b in ['star_absent','co_star','cla-093','ctg_team'])]
  writer=None
  for batch in f.iter_batches(batch_size=100000,columns=cols):
   t=pa.Table.from_batches([batch])
   if p.name=='sharp_event_odds.parquet':
    # Exclude anything at or after Dec 27 UTC to avoid touching later outcomes.
    mask=pc.less(t['commence_time'],'2026-12-27')
    t=t.filter(mask)
   if writer is None:writer=pq.ParquetWriter(dest,t.schema,compression='zstd')
   writer.write_table(t)
  if writer:writer.close()
 elif p.suffix=='.jsonl':
  with open(p) as src,open(dest,'w') as out:
   for l in src:
    try:x=json.loads(l)
    except:continue
    if p.name=='nfl_wf_legs.jsonl':
     if str(x.get('g')) not in nflids:continue
    else:
     dt=next((str(x[k])[:10] for k in keys[p.name] if x.get(k) is not None),None)
     if not dt or not re.match(r'20\d\d-\d\d-\d\d',dt) or dt>MAX:continue
    if isinstance(x,dict):
     x={k:v for k,v in x.items() if not any(b in k.lower() for b in ['star_absent','co_star','cla-093','ctg_team'])}
    out.write(json.dumps(x,separators=(',',':'))+'\n')
 elif p.suffix=='.csv':
  with open(p,newline='') as src,open(dest,'w',newline='') as out:
   rd=csv.DictReader(src);w=csv.DictWriter(out,fieldnames=rd.fieldnames);w.writeheader()
   for r in rd:
    if r['gameday'] and r['gameday']<=MAX:w.writerow(r)
 else:shutil.copy2(p,dest)
 print(p.name,dest.stat().st_size,flush=True)
print('total',sum(p.stat().st_size for p in P.rglob('*') if p.is_file()))
