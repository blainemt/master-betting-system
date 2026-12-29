#!/usr/bin/env python3
"""Summarize the frozen Fox-style cell from the existing exposed clock replay."""
import collections, csv, gzip, json, math, random
from pathlib import Path
src=Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
groups=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.,0.,0.,0.]))
with gzip.open(src,'rt',newline='') as f:
 for row in csv.DictReader(f):
  if int(row['current']) != 0 or float(row['p_ignore']) < .8: continue
  y=int(row['y']); p=float(row['p_clock']); q=float(row['p_ignore'])
  pc=max(.001,min(.999,p)); qc=max(.001,min(.999,q))
  b=(p-y)**2-(q-y)**2
  ll=-math.log(pc if y else 1-pc)+math.log(qc if y else 1-qc)
  for label in ('all',row['market']):
   a=groups[label][row['gid']]; a[0]+=1; a[1]+=y; a[2]+=p; a[3]+=q; a[4]+=b; a[5]+=ll
rng=random.Random(133); out={}
for label in sorted(groups):
 values=list(groups[label].values()); n=sum(v[0] for v in values); draws=[]
 for _ in range(2000):
  draw=[values[rng.randrange(len(values))] for _ in values]; den=sum(v[0] for v in draw)
  draws.append((sum(v[4] for v in draw)/den,sum(v[5] for v in draw)/den))
 def ci(i):
  x=sorted(d[i] for d in draws); return [x[49],x[1949]]
 out[label]={'n':n,'games':len(values),'hits':sum(v[1] for v in values),'mean_p_clock':sum(v[2] for v in values)/n,'mean_p_ignore':sum(v[3] for v in values)/n,'brier_clock_minus_ignore':sum(v[4] for v in values)/n,'ll_clock_minus_ignore':sum(v[5] for v in values)/n,'brier_95_game_bootstrap':ci(0),'ll_95_game_bootstrap':ci(1)}
result={'source':str(src),'condition':'current=0 and p_ignore>=0.80','status':'exposed historical calibration only; no timed ask','bootstrap_draws':2000,'seed':133,'n_ask':0,'new_snapshots':0,'groups':out}
Path('research/model_continuous/round_133/clock_cell.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
