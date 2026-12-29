import json,sys
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl15_sharpsoft_exec_and_busts')
rows={}
for b in [F/'batch_main']+sorted(F.glob('batch_retry*')):
 for p in sorted(b.glob('*/output/ledger.json')):
  for r in json.load(open(p)):rows.setdefault(r['hypothesis'],r)
def f(x,d=2):
 return '-' if x is None else f'{x:.{d}f}'
for prefix in sys.argv[1:]:
 for h,r in rows.items():
  if h.startswith(prefix):
   extra=''
   if 'signals' in r:extra=f" fill {r['filled']}/{r['signals']} delay {f(r.get('median_delay_min'),1)}"
   if 'bust_rate' in r:extra+=f" bust {f(100*r['bust_rate'],1)} ask {f(r['mean_ask'],3)} ex {f(r['excess_bust_pp'],2)}"
   print(h,'|',r['n'],'roi',f(None if r['roi'] is None else 100*r['roi'],1),'t',f(r['t_game']),f(r['t_date']),'clv',f(r['clv_pp']),'exec',f(r['exec_clv_pp']),extra)
