import json,sys
from pathlib import Path
O=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl16_bust_veto_and_steam_lag')
rows=[]
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 for j in json.load(open(b/'summary.json'))['jobs']:
  if j['status']=='succeeded':
   rows+=json.load(open(b/f"{j['index']:03d}"/'output/ledger.json'))
def f(x,m=1,d=1):
 return '-' if x is None else f'{x*m:.{d}f}'
for r in rows:
 h=r['description']
 if len(sys.argv)>1 and not any(h.startswith(p) if not p.startswith('~') else p[1:] in h for p in sys.argv[1:]):continue
 if r['track']=='T1' and r['market']=='Legs':
  print(f"{h} | n={r['n']} flag={r.get('flagged')} bust={f(r.get('flagged_bust_rate'),100)} ex={f(r.get('flagged_excess_bust_pp'))} red={f(r.get('excess_bust_reduction_pp'),1,2)} retROI={f(r.get('retained_roi'),100)} gain={f(r.get('effect'),100,2)} t={f(r.get('t_game'),1,2)}/{f(r.get('t_date'),1,2)}")
 elif r['track']=='T1':
  print(f"{h} | n={r['n']} flag={r.get('flagged')} base={f(r.get('baseline_pnl'),1,2)} save={f(r.get('profit'),1,2)} ret={f(r.get('retained_pnl'),1,2)} ROI={f(r.get('baseline_roi'),100)}->{f(r.get('retained_roi'),100)} t={f(r.get('t_game'),1,2)}/{f(r.get('t_date'),1,2)} exTop={f(r.get('ex_top'),100,2)} lodo={f(r.get('lodo_min'),100,2)}")
 else:
  print(f"{h} | n={r['n']} sig={r.get('signals')} ROI={f(r.get('roi'),100)} t={f(r.get('t_game'),1,2)}/{f(r.get('t_date'),1,2)} exTop={f(r.get('ex_top'),100)} lodo={f(r.get('lodo_min'),100)} CLV={f(r.get('clv_pp'),1,2)} closeEV={f(r.get('close_ev'),100)}")
