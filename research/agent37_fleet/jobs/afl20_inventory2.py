import json,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
d=json.load(open('/home/box/.local/state/agent37_fleet/ledger.json'))
print(type(d).__name__,list(d)[:20] if isinstance(d,dict) else len(d))
print(str(d)[:1500])
for p in sorted((F/'outputs').glob('afl1[3-9]_*/summary.json')):
 x=json.load(open(p))
 if 'version' not in x:continue
 t=x.get('telemetry',x.get('batch'))
 print('\n===',p.parent.name,type(t).__name__)
 if isinstance(t,dict):
  for k,v in t.items():
   print(k, str(v)[:650])
 else:print(str(t)[:1000])
 print('verification',x.get('verification'))
