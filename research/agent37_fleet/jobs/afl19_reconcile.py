import pyarrow.parquet as pq
from pathlib import Path
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
for n in ['afl15_inputs/ticket_legs.parquet','afl16_inputs/ticket_legs16.parquet']:
 t=pq.read_table(J/n).to_pylist()
 out={}
 for r in t:
  if str(r.get('game_date'))[:10]!='2026-12-26':continue
  tk=r.get('ticker') or r.get('market_ticker')
  hit=r.get('hit')
  if hit is None and 'outcome' in r:hit=0 if r['outcome']=='miss' else (1 if r['outcome']=='hit' else None)
  if hit==0 and r.get('ask') is not None and r['ask']>=.8:out[(tk,r['side'])]=r['ask']
 print(n,len(out))
 if 'afl15' in n:a=out
 else:b=out
print('only15',set(a)-set(b));print('only16',[(k,b[k]) for k in set(b)-set(a)])
