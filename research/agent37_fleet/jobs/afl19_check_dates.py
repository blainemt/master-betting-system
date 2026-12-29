import pyarrow.parquet as pq,collections,gzip,json
from datetime import datetime
from zoneinfo import ZoneInfo
F='/workspace/master-betting/research/agent37_fleet/'
p=F+'outputs/afl19_staging_retry1/000/output/ticket_legs19.parquet'
t=pq.read_table(p,columns=['sport','game_date','history_date','t','player','hist_player','player_team']).to_pylist()
c=collections.Counter()
for r in t:
 if r['sport']=='NBA' and r['game_date']=='2026-12-26' and r['history_date']:
  d=datetime.fromtimestamp(r['t'],ZoneInfo('America/New_York')).strftime('%Y-%m-%d') if r['t'] is not None and r['t']==r['t'] else None
  c[d]+=1
print('placement',c)
c=collections.Counter()
with gzip.open(F+'jobs/afl19_raw_boxes.jsonl.gz','rt') as f:
 for l in f:
  z=json.loads(l)
  if z['date']>='2026-12-22':c[(z['sport'],z['date'])]+=1
print('raw',sorted(c.items()))
