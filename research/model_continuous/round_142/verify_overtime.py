#!/usr/bin/env python3
"""Independent streaming score and end-game period check for replay split."""
import csv,gzip,json,math
from collections import defaultdict
from pathlib import Path
root=Path('research/model_continuous/round_142')
base=json.loads((root/'overtime_audit.json').read_text())
groups=defaultdict(lambda: {'n':0,'hits':0,'games':set(),'bd':[],'ld':[]})
periods={}; differences=[]; duplicate_end_games=[]
with gzip.open('research/model_continuous/round_125/live_clock_rows.csv.gz','rt') as f:
 for r in csv.DictReader(f):
  gid=r['gid']
  if gid not in periods:
   plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
   ends=[e['p'] for e in plays if e.get('t')=='End Game' and isinstance(e.get('p'),int)]
   assert ends and len(set(ends))==1
   if len(ends)>1: duplicate_end_games.append(gid)
   maxp=max(e['p'] for e in plays if isinstance(e.get('p'),int))
   if (ends[0]>4)!=(maxp>4): differences.append(gid)
   periods[gid]=ends[0]>4
  g=groups['overtime' if periods[gid] else 'regulation_only']; y=int(r['y']); pc=float(r['p_clock']); pi=float(r['p_ignore'])
  g['n']+=1;g['hits']+=y;g['games'].add(gid);g['bd'].append((pc-y)**2-(pi-y)**2)
  a=min(.999,max(.001,pc));b=min(.999,max(.001,pi))
  g['ld'].append(-math.log(a if y else 1-a)+math.log(b if y else 1-b))
assert not differences
out={}
for k,g in groups.items():
 v={'n':g['n'],'games':len(g['games']),'hits':g['hits'],'brier_clock_minus_ignore':math.fsum(g['bd'])/g['n'],'ll_clock_minus_ignore':math.fsum(g['ld'])/g['n']}
 for field in v: assert abs(v[field]-base[k][field])<1e-11,(k,field)
 out[k]=v
out['classification_disagreements']=len(differences)
out['games_with_duplicate_same_period_end_markers']=len(duplicate_end_games)
out['method']='Independently classify from End Game period, stream rows and recompute with math.fsum; compare to max-period classification and prior audit.'
(root/'overtime_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
