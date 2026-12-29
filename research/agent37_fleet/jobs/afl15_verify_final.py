import json,csv,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl15_sharpsoft_exec_and_busts'
s=json.load(open(O/'summary.json'))
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
with open(O/'multiple_testing_ledger.csv') as f:c=list(csv.DictReader(f))
print('ledger',len(rows),len(c),'primary',sum(bool(r['primary']) for r in rows),'superseded',sum(bool(r.get('superseded')) for r in rows))
print(s['multiple_testing'])
for r in s['telemetry']['runs']:
 print({k:r[k] for k in ['name','batch_id','shards','succeeded','deleted','cost_usd','cleanup_errors']})
d=s['details']['31']
print('dec26 wf',d.get('dec26'))
print('wf gain',d.get('dollar_gain'))
for r in rows:
 h=r['hypothesis']
 if r.get('superseded'):continue
 if (h.startswith('T3|dec26|') or h.startswith('T3|tickets|correlation|same_player_multi_stat|all') or h.startswith('T3|tickets|walkforward')) and r['n']:
  print(h,{k:r.get(k) for k in ['n','games','bust_rate','mean_ask','roi','effect','t_game','t_date','bh_q_full','bonferroni_p_full']})
import pandas as pd
T=pd.read_parquet(F/'jobs/afl15_inputs/tickets.parquet')
x=T[T.pnl < -T.stake-0.011]
print('loss beyond stake',len(x),'extra',float((-x.pnl-x.stake).sum()))
print(x.head(3).to_dict('records'))
print('columns',list(T.columns))
print('files',[(p.name,p.stat().st_size) for p in O.iterdir() if p.is_file()])
