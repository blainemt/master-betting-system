import json,hashlib,subprocess,shutil
from pathlib import Path
import pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl19_kalshi_role_bust_models';I=F/'jobs/afl19_inputs'
L=pq.read_table(I/'ticket_legs19.parquet',columns=['ticker','side','game_date','ask','hit']).to_pylist()
seen=set();n=0;extra=[]
for r in L:
 if r['game_date']!='2026-12-26' or r['hit'] not in (0,1):continue
 k=(r['ticker'],r['side'])
 if k not in seen:
  seen.add(k)
  if r['ask'] is not None and r['ask']>=.8 and r['hit']==0:n+=1
 elif r['ask'] is not None and r['ask']>=.8 and r['hit']==0:
  pass
first={}
for r in L:
 if r['game_date']=='2026-12-26' and r['hit'] in (0,1):
  first.setdefault((r['ticker'],r['side']),r)
for r in L:
 if r['game_date']=='2026-12-26' and r['hit']==0 and r['ask'] is not None and r['ask']>=.8:
  a=first[(r['ticker'],r['side'])]['ask']
  if a is None or a<.8:
   if r['ticker'] not in [x[0] for x in extra]:extra.append((r['ticker'],a,r['ask']))
print('afl15-style',n,'extra',extra)
bad=0
for p in I.glob('*.parquet'):
 t=pq.read_table(p)
 for c in ['game_date','date_min','date_max','history_date']:
  if c in t.column_names:
   vals=[str(v)[:10] for v in t[c].to_pylist() if v is not None]
   bad+=sum(v>='2026-12-27' for v in vals)
print('future rows',bad)
st=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
s=json.load(open(O/'summary.json'))
ids={i for r in s['telemetry']['runs'] for i in r['instance_ids']}
print('active',[(i['id'],i['name']) for i in st['instances']],'afl19 remaining',[i['id'] for i in st['instances'] if i['id'] in ids])
print('balance',st['billing'])
for r in s['telemetry']['runs']:print(r['name'],r['batch_id'],r['succeeded'],r['shards'],r['deleted'],r['cleanup_errors'])
for p in [F/'jobs/afl19_worker.py',F/'jobs/afl19_aggregate.py',F/'jobs/afl19_stage.py']:
 shutil.copy2(p,F/'jobs/afl19_versions'/(p.stem+'_final.py'))
print(sorted(p.name for p in O.iterdir() if p.is_file()))
