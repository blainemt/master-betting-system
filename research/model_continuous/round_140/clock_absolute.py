#!/usr/bin/env python3
"""Absolute loss of the two frozen estimators on previously scored replay rows."""
import csv, gzip, json, math
from pathlib import Path
from collections import defaultdict
root=Path('research/model_continuous')
stats={k:defaultdict(float) for k in ('all','unresolved','decided')}
games={k:set() for k in stats}; dates=set()
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['y']); pc=float(r['p_clock']); pi=float(r['p_ignore']); unresolved=int(r['current']) < int(r['threshold'])
  bc=(pc-y)**2; bi=(pi-y)**2
  def ll(p):
   p=max(.001,min(.999,p)); return -math.log(p if y else 1-p)
  lc,li=ll(pc),ll(pi)
  if not unresolved: assert pc==pi==1 and y==1
  for key in ('all', 'unresolved' if unresolved else 'decided'):
   s=stats[key]; s['n']+=1; s['hits']+=y; s['clock_sum']+=pc; s['ignore_sum']+=pi; s['clock_brier_sum']+=bc; s['ignore_brier_sum']+=bi; s['clock_ll_sum']+=lc; s['ignore_ll_sum']+=li; games[key].add(r['gid'])
  dates.add(r['date'])
out={'source':'round_125/live_clock_rows.csv.gz','dates':len(dates),'n_ask':0,'groups':{}}
for key,s in stats.items():
 n=int(s['n']); a={'n':n,'hits':int(s['hits']),'games':len(games[key]),'hit_rate':s['hits']/n}
 for measure in ('clock','ignore','clock_brier','ignore_brier','clock_ll','ignore_ll'): a[measure]=s[measure+'_sum']/n
 a['delta_brier']=a['clock_brier']-a['ignore_brier']; a['delta_ll']=a['clock_ll']-a['ignore_ll']; out['groups'][key]=a
(root/'round_140/clock_absolute.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
