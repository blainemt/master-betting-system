#!/usr/bin/env python3
"""Independent reconciliation of source IDs and score/absence flags, not history propagation."""
import json, subprocess
from pathlib import Path
import pandas as pd
P=Path(__file__).resolve().parent;R=P.parents[4]
reg='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_133/PREREG.md'
assert subprocess.check_output(['git','show','0a18656a5:'+reg])==(P/'PREREG.md').read_bytes()
d=pd.read_csv(P/'attribution.csv.gz',dtype={'gid':str},keep_default_na=False);r=json.loads((P/'results.json').read_text())
old=pd.read_csv(P.parent/'round_132/attribution.csv.gz',dtype={'gid':str})
m=d.merge(old,on=['gid','season','date'],suffixes=('','_old'),validate='one_to_one',how='outer',indicator=True)
assert m['_merge'].eq('both').all()
for k in ['retained','warm','gap','elapsed','compression']:assert m[k].eq(m[k+'_old']).all()
period=pd.read_parquet(R/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','date','home','away','max_period']+[f'{s}_q{i}' for s in 'ha' for i in range(1,5)],filters=[('season','in',[2022,2023,2024,2025])])
period['gid']=period.game_id.map(lambda x:str(int(x)).zfill(10));period=period.set_index('gid',drop=False)
assert period.index.is_unique
sources=set(x for line in d.source_ids for x in line.split('|') if x);checked=0
for year in [2022,2023,2024,2025]:
 season=f'{year}-{str(year+1)[-2:]}'
 box=pd.read_parquet(P.parents[1]/'nba_sims'/f'round_50/game_logs_{season}.parquet',columns=['game_id','team','home','pts'])
 box.game_id=box.game_id.astype(str); groups={k:g for k,g in box.groupby('game_id')}
 for x in sources:
  gid,date,team,cats=x.split('~')
  if int(date[:4]) not in [year,year+1] or x not in set(y for line in d.loc[d.season.eq(season),'source_ids'] for y in line.split('|') if y):continue
  b=groups.get(gid); v=period.loc[gid] if gid in period.index else None
  absent=(b is None or v is None)
  mismatch=False
  if b is not None and v is not None and b.home.nunique()==2:
   h=b.loc[b.home.astype(bool),'pts'].sum();a=b.loc[~b.home.astype(bool),'pts'].sum();hs=sum(float(v[f'h_q{i}']) for i in range(1,5));aa=sum(float(v[f'a_q{i}']) for i in range(1,5));ot=int(v.max_period)>4
   mismatch=((not ot and (h!=hs or a!=aa)) or (ot and (h<hs or a<aa or (h==hs and a==aa))))
  assert ('A' in cats)==absent,(x,'absence')
  assert ('S' in cats)==mismatch,(x,'score')
  checked+=1
assert checked==len(sources)
for label,v in r['cells'].items():
 t=d[d.season.isin(['2024-25','2025-26'])] if label=='validation_pooled' else d[d.season.eq(label)]
 for c in 'SAO':
  z=t.source_ids.map(lambda x:int(any(c in entry.rsplit('~',1)[-1] for entry in x.split('|') if entry)))
  assert z.eq(t[c]).all() and int(z.sum())==v[c]
 assert len(t)==v['n'] and abs((t.S-t.A).mean()-v['difference'])<1e-12
(P/'verification.json').write_text(json.dumps({'prereg_commit':'0a18656a5','source_team_records_checked':checked,'round_132_flags_match':True,'score_and_absence_flags_match_raw_feeds':True,'counts_and_differences_match':True,'limitations':'Does not independently reconstruct propagation, bootstrap, sign flips, missing unseen sources, release timing or feed correctness.'},indent=2)+'\n')
print((P/'verification.json').read_text())
