#!/usr/bin/env python3
"""Independently calculate pooled paired losses on the saved historical replay."""
import csv, gzip, json, math
from pathlib import Path
root=Path('research/model_continuous')
games=set(); dates=set(); n=0; b=[]; l=[]
with gzip.open(root/'round_125/live_clock_rows.csv.gz', 'rt', newline='') as f:
 for r in csv.DictReader(f):
  pc=float(r['p_clock']); pi=float(r['p_ignore']); y=int(r['y'])
  assert y in (0,1) and 0<=pc<=1 and 0<=pi<=1
  b.append((pc-y)**2-(pi-y)**2)
  a=min(.999,max(.001,pc)); z=min(.999,max(.001,pi))
  l.append(-math.log(a if y else 1-a)+math.log(z if y else 1-z))
  games.add(r['gid']); dates.add(r['date']); n+=1
out={'rows':n,'games':len(games),'dates':len(dates),'n_ask':0,'brier_clock_minus_ignore':math.fsum(b)/n,'log_loss_clock_minus_ignore':math.fsum(l)/n,'new_rows_scored':0,'source':'round_125/live_clock_rows.csv.gz','caveat':'Reconstructed historical PBP; no authenticated wall-clock receipt or synchronized Kalshi asks.'}
prior=json.loads((root/'round_125/live_clock_results.json').read_text())['overall']
assert n == prior['n'] and len(games) == prior['games']
assert abs(out['brier_clock_minus_ignore']-prior['brier_clock_minus_ignore']) < 1e-12
assert abs(out['log_loss_clock_minus_ignore']-prior['ll_clock_minus_ignore']) < 1e-12
print(json.dumps(out,indent=2))
(root/'round_136/clock_verification.json').write_text(json.dumps(out,indent=2)+'\n')
