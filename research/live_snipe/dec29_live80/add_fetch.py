from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name in ('dec29_live','dec29_live80'):
 p=base/name/'build_full.py'
 s=p.read_text()
 old="t0=time.time()"
 assert old in s
 add="""t0=time.time()
from concurrent.futures import ThreadPoolExecutor
from fetch import markets as fetch_series
initial_pool=json.load(open(D+'pool_markets.json'))
fetch_pool=ThreadPoolExecutor(12)
fetch_futures={s:fetch_pool.submit(fetch_series,s) for s in initial_pool}
"""
 s=s.replace(old,add,1)
 old="pool=json.load(open(D+'pool_markets.json'))"
 assert old in s
 add="""pool=dict(initial_pool)
for s,future in fetch_futures.items():
 try:
  _,fresh_ms=future.result()
  if fresh_ms:pool[s]=fresh_ms
 except Exception as e:
  print('market refresh error',s,type(e).__name__)
fetch_pool.shutdown(wait=False)
"""
 s=s.replace(old,add,1)
 compile(s,str(p),'exec')
 tmp=p.with_suffix('.tmp')
 tmp.write_text(s)
 tmp.replace(p)
