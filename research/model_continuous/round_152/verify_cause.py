#!/usr/bin/env python3
"""Independently count score jumps and verify point and three discrepancies."""
from pathlib import Path
import collections,json
import pandas as pd
root=Path('research/model_continuous/round_152')
r=pd.read_csv(root/'reconciliation_deltas.csv.gz',dtype={'gid':str,'pid':str})
out=json.loads((root/'reconciliation_cause.json').read_text())
counts=collections.Counter(); events=0; game_ids=set()
for gid in sorted(r.gid.unique()):
 p=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 for prev,e in zip([{'h':0,'a':0}]+p[:-1],p):
  text=e.get('x') or ''; low=text.lower(); ids=e.get('ath') or []
  try: dh=e['h']-prev['h']; da=e['a']-prev['a']
  except (KeyError,TypeError): continue
  if ids and ' makes ' in text and not any(term in low for term in ('free throw','three point','three pointer')) and (dh,da) in ((3,0),(0,3)):
   counts[(gid,str(ids[0]))]+=1; events+=1; game_ids.add(gid)
assert events==out['ambiguous_makes_with_3point_score_jump'] and len(game_ids)==out['games_with_candidates']
for market in ('pts','tpm'):
 g=r[r.market==market].copy()
 g['added']=[counts[(gid,pid)] for gid,pid in zip(g.gid,g.pid)]
 # For these individual-stat markets, the adjusted mismatch is exactly signed difference plus candidate count.
 assert ((g.signed_delta+g.added!=0).astype(int)==g.adjusted_excluded).all()
 x=out['markets'][market]
 assert int(((g.excluded==1)&(g.adjusted_excluded==0)).sum())==x['would_reconcile_by_score_jump_heuristic']
 assert int(((g.excluded==0)&(g.adjusted_excluded==1)).sum())==x['new_mismatches_from_heuristic']
 assert int(g.adjusted_excluded.sum())==x['remaining_mismatches']
for sample in out['sample_events']:
 plays=json.loads((Path('data/nba_factors/summary_slim')/(sample['gid']+'.json')).read_text())['plays']
 assert any(e.get('p')==sample['period'] and e.get('c')==sample['clock'] and e.get('x')==sample['text'] and [e.get('h'),e.get('a')]==sample['after'] and [p.get('h'),p.get('a')]==sample['before'] for p,e in zip([{'h':0,'a':0}]+plays[:-1],plays))
res={'events_independently_verified':events,'games_with_candidates':len(game_ids),'individual_market_records_checked':int(r.market.isin(['pts','tpm']).sum()),'sample_events_verified':len(out['sample_events']),'method':'Independent shifted-score reconstruction and arithmetic for all points and threes records; checked saved event examples against source.'}
(root/'cause_verification.json').write_text(json.dumps(res,indent=2)+'\n'); print(json.dumps(res,indent=2))
