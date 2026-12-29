import json,sys
from pathlib import Path
O=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl15_sharpsoft_exec_and_busts')
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
def f(x,m=1,d=1):
 return '-' if x is None else f'{x*m:.{d}f}'
for r in rows:
 h=r['hypothesis']
 if r.get('superseded'):continue
 if any(h.startswith(p) for p in sys.argv[1:]) and r['n'] and ('edge>=0.03' in h):
  print(h.replace('T1|CORE5|',''),'|',r['n'],'ROI',f(r.get('roi'),100),'CLV',f(r.get('clv_pp'),1,2),'fill',f(r.get('fill_rate'),100),'delay',f(r.get('median_delay_min'),1,0))
