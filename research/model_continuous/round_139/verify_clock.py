#!/usr/bin/env python3
"""Independent streaming arithmetic check of outcome decomposition."""
import csv,gzip,json,math,collections
from pathlib import Path
root=Path('research/model_continuous'); saved=json.loads((root/'round_139/clock_decomposition.json').read_text())
values={y:[[],[],[],[]] for y in (0,1)}; games={y:set() for y in (0,1)}; dates=set()
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
 for row in csv.DictReader(f):
  y=int(row['y']); a=float(row['p_clock']); b=float(row['p_ignore']); c=min(.999,max(.001,a)); d=min(.999,max(.001,b))
  rowvalues=[a,b,(a-b)*(a+b-2*y),math.log((d if y else 1-d)/(c if y else 1-c))]
  for vec,v in zip(values[y],rowvalues):vec.append(v)
  games[y].add(row['gid']); dates.add(row['date'])
for y in (0,1):
 vals=values[y]; n=len(vals[0]); s=saved['outcomes'][str(y)]
 assert n==s['n'] and len(games[y])==s['games']
 for field,vec in zip(('mean_clock','mean_ignore','clock_minus_ignore_brier','clock_minus_ignore_log_loss'),vals):
  assert math.isclose(math.fsum(vec)/n,s[field],rel_tol=1e-12,abs_tol=1e-12),(y,field)
assert sum(len(values[y][0]) for y in (0,1))==saved['n']
assert len(games[0]|games[1])==saved['games'] and len(dates)==saved['dates']
for field,i in [('pooled_clock_minus_ignore_brier',2),('pooled_clock_minus_ignore_log_loss',3)]:
 independent=math.fsum(math.fsum(values[y][i]) for y in (0,1))/saved['n']
 assert math.isclose(independent,saved[field],rel_tol=1e-12,abs_tol=1e-12)
 assert math.isclose(independent,sum(saved['outcomes'][str(y)]['n']*saved['outcomes'][str(y)][field.removeprefix('pooled_')] for y in (0,1))/saved['n'],abs_tol=1e-12)
out={'verified':True,'n':saved['n'],'outcome_counts':{str(y):len(values[y][0]) for y in (0,1)},'games':len(games[0]|games[1]),'dates':len(dates),'method':'Independent rowwise alternate Brier and log-ratio expressions, math.fsum and weighted decomposition; bootstrap intervals not independently reproduced.'}
(root/'round_139/clock_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
