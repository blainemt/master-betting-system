import json
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
d=json.load(open(F/'jobs/afl20_registry_stage/registry_pack.json'))
for b in d['batches']:
 p=b.get('previous',{})
 print(b['batch'],{k:v for k,v in p.items() if k not in ['files','title']},b.get('summary_meta'))
