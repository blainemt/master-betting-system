import json,re
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
d=json.load(open(F/'outputs/afl13_forensic_and_multiszn/master_afl1_to_12_registry.json'))
print('registry keys',list(d))
for k,v in d.items():
 print(k,str(v)[:700])
for p in sorted((F/'outputs').glob('afl1[3-9]_*/summary.json')):
 x=json.load(open(p))
 print('\n===',p.parent.name)
 for k,v in x.items():
  if isinstance(v,(str,int,float,bool)) or v is None:print(k,':',str(v)[:250])
  elif re.search('cost|batch|run|account|odds|credit|cleanup|verif|date|shard|promot|count|test',k,re.I):
   print(k,':',str(v)[:1200])
