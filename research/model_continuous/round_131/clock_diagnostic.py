#!/usr/bin/env python3
"""Exposed sensitivity analysis of the already-scored clock replay; no new prices."""
import collections, csv, gzip, json, math, random
from pathlib import Path
src=Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
rows=collections.defaultdict(lambda:[0,0,0.,0.])
all_n=hit_state_n=0
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  all_n+=1
  current=int(r['current']); threshold=int(r['threshold']); y=int(r['y'])
  p=float(r['p_clock']); q=float(r['p_ignore'])
  if current>=threshold:
   hit_state_n+=1
   assert p==q==1. and y==1
   continue
  pc=max(.001,min(.999,p)); qc=max(.001,min(.999,q))
  x=rows[r['gid']]; x[0]+=1; x[1]+=y; x[2]+=(p-y)**2-(q-y)**2
  x[3]+=(-math.log(pc if y else 1-pc))-(-math.log(qc if y else 1-qc))
values=list(rows.values()); n=sum(x[0] for x in values)
assert n+hit_state_n==all_n
b=sum(x[2] for x in values)/n; ll=sum(x[3] for x in values)/n
rng=random.Random(131); boots=[]
for _ in range(2000):
 draw=[values[rng.randrange(len(values))] for _ in values]; denom=sum(x[0] for x in draw)
 boots.append((sum(x[2] for x in draw)/denom,sum(x[3] for x in draw)/denom))
def interval(i):
 x=sorted(t[i] for t in boots); return [x[49],x[1949]]
out={'source':str(src),'scope':'Exposed historical sensitivity on prior replay, current<threshold only; repeated states; no timed prices; not an OOS Kalshi test.','replay_rows':all_n,'already_hit_rows_excluded':hit_state_n,'unresolved_rows':n,'games':len(values),'hits':sum(x[1] for x in values),'brier_clock_minus_ignore':b,'ll_clock_minus_ignore':ll,'game_cluster_bootstrap_95_brier':interval(0),'game_cluster_bootstrap_95_ll':interval(1),'bootstrap_draws':2000,'seed':131,'games_favor_clock_brier':sum(x[2]<0 for x in values),'games_favor_ignore_brier':sum(x[2]>0 for x in values),'games_tied_brier':sum(x[2]==0 for x in values),'games_favor_clock_ll':sum(x[3]<0 for x in values),'games_favor_ignore_ll':sum(x[3]>0 for x in values),'games_tied_ll':sum(x[3]==0 for x in values),'new_scored_snapshots':0,'new_timed_live_ask_comparisons':0}
Path('research/model_continuous/round_131/clock_diagnostic.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
