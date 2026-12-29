#!/usr/bin/env python3
"""Coverage audit for preregistered road-trip experiment; does not inspect labels."""
import os,json,hashlib
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
j=R/'research/gameline_backfill_2026-11-28/joined.parquet';e=R/'research/gameline_backfill_2026-11-28/events.json'
x=pd.read_parquet(j,columns=['sport','market','horizon','ticker','side','ask','bid','gid','fetched_at']);x=x[(x.sport=='nba')&(x.market=='TOTAL')&(x.horizon==60)&(x.side=='yes')].copy();x['dist']=((x.ask+x.bid)/2-.5).abs();x=x.sort_values(['gid','dist','ticker']).drop_duplicates('gid')
events=[r for r in json.loads(e.read_text()) if r['league']=='nba'];em={str(r['event_id']):r for r in events};seq={}
for r in sorted(events,key=lambda v:v['start_utc']):
 for team in (r['home_abbr'],r['away_abbr']):seq.setdefault(team,[]).append(r)
count={'distinct_games_with_quoted_total':len(x),'game_record_present':0,'own_schedule_record_updated_before_quote':0,'next_schedule_record_present':0,'next_schedule_record_updated_before_quote':0,'both_own_and_next_prequote':0}
for z in x.itertuples():
 g=em.get(str(z.gid))
 if not g:continue
 count['game_record_present']+=1;qt=pd.to_datetime(z.fetched_at,utc=True);upd=g.get('updated_at');own=bool(upd and pd.to_datetime(upd,utc=True)<=qt);count['own_schedule_record_updated_before_quote']+=own
 l=seq.get(g['away_abbr'],[]);post=[r for r in l if r['start_utc']>g['start_utc']]
 if not post:continue
 nxt=post[0];count['next_schedule_record_present']+=1;nu=nxt.get('updated_at');n=bool(nu and pd.to_datetime(nu,utc=True)<=qt);count['next_schedule_record_updated_before_quote']+=n;count['both_own_and_next_prequote']+=own and n
out={'counts':count,'limitation':'updated_at is record update, not an independently proven original receipt; a pass would still need independent custody. Missing timestamp is not prequote evidence. NBA event list ends Nov 28 and may omit next games. No outcomes read.','inputs_sha256':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (j,e)}}
(O/'experiment_coverage.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
