import json,sys
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl20_slate_caps_and_prop_fv')
rows=[]
for p in sorted(F.glob('batch_*/*/output/ledger.json')):
 rows+=json.load(open(p))
def f(x,k='p'):
 if x is None:return '-'
 if k=='p':return f'{100*x:+.1f}%'
 if k=='d':return f'USD {x:.2f}'
 return f'{x:.2f}'
track=sys.argv[1] if len(sys.argv)>1 else 'T2'
for r in sorted(rows,key=lambda r:r['description']):
 if r['track']!=track:continue
 if track=='T1':
  if len(sys.argv)>2 and r['cohort']!=sys.argv[2]:continue
  print(r['description'],f"{r['retained']}/{r['n']}",'gross',f(r['gross_losses_prevented_usd'],'d'),'net',f(r['profit'],'d'),'inc',f(r['incremental_savings_usd'],'d'),'roi',f(r['retained_roi']),'pnl',f(r['retained_pnl'],'d'),'worst',f(r['worst_day_retained_usd'],'d'),'t',f(r['t_game'],'n'),f(r['t_date'],'n'))
 else:
  if r['kind']=='inverse_veto':
   print(r['description'],'flag',r['flagged'],r['unflagged'],'bust',f(r['flagged_bust_rate']),f(r['unflagged_bust_rate']),'diff',f(r['effect']),'t',f(r['t_game'],'n'),f(r['t_date'],'n'))
  else:
   print(r['description'],r['n'],r['games'],r['dates'],'hit',f(r.get('hit_rate')),'roi',f(r['roi']),'t',f(r['t_game'],'n'),f(r['t_date'],'n'),'ex',f(r['ex_top']),'lodo',f(r['lodo_min']))
