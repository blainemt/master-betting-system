
import json,collections
from pathlib import Path
import sys
B=Path(sys.argv[1])
d=json.load(open(B/'summary.json'))
print('batch',d['batch_id'],collections.Counter(j['status'] for j in d['jobs']),'cleanup',d['cleanup_errors'])
groups=collections.defaultdict(list)
for j in d['jobs']:
 if j['status']=='succeeded':continue
 p=B/f"{j['index']:03d}"/'logs'/'stderr.log'
 t=p.read_text(errors='replace') if p.exists() else str(j)
 lines=t.splitlines()
 if 'Traceback (most recent call last):' in t:
  t=t[t.rfind('Traceback (most recent call last):'):]
 else:t='\n'.join(lines[-8:])+str(j.get('error',''))
 groups[t].append(j['index'])
for t,ids in groups.items():
 print('=== shards',ids);print(t[-3000:])
