import os,json,re,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
runs={}
for root in [F/'outputs',F/'runs',Path('/home/box/.local/state/agent37_fleet/results')]:
 if not root.exists():continue
 for p in root.glob('*/summary.json'):
  try:x=json.load(open(p))
  except Exception:continue
  if isinstance(x,dict) and 'batch_id' in x and isinstance(x.get('jobs'),list):
   runs.setdefault(x['batch_id'],dict(x,path=str(p)))
print('runs',len(runs))
for bid,x in sorted(runs.items(),key=lambda kv:kv[1]['path']):
 js=x['jobs']
 print(bid[:8],x['path'].replace(str(F)+'/',''),len(js),sum(j.get('status')=='succeeded' for j in js),round(sum(float(j.get('estimated_cost_usd') or 0) for j in js),6),js[0].get('name') if js else '',x.get('cleanup_errors'))
print('state',list(str(p) for p in Path('/home/box/.local/state/agent37_fleet').iterdir()))
for p in sorted((F/'outputs').glob('afl1[3-9]_*/summary.json')):
 x=json.load(open(p))
 if 'version' in x:
  print(p.parent.name,list(x))
