import json
from pathlib import Path
O=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl19_kalshi_role_bust_models/batch_main')
def f(x):
 return '—' if x is None else (f'{x:.3f}' if isinstance(x,float) else str(x))
for s in [0,10,11]:
 for r in json.load(open(O/f'{s:03d}/output/ledger.json')):
  print(r['description'], 'n',r['n'],'flag',r.get('flagged'),'bust',f(r.get('bust_rate')),'ex',f(r.get('excess_bust_pp')),'roi',f(r.get('roi')),'save',f(r.get('profit')),'t',f(r.get('t_game')),f(r.get('t_date')),'brier',f(r.get('brier_skill')))
for s in [16,17,18]:
 a=json.load(open(O/f'{s:03d}/output/details.json'))['autopsy']
 print('=== ',a['cohort'],{k:a[k] for k in ['tickets','stake','pnl','roi','high_prob_leg_occurrences','expected_high_prob_busts','coverage']})
 print('unique',a['unique']['n'],'occ',a['occurrences']['n'])
 for x,y in zip(a['unique']['factors']+[dict(factor='unflagged',count=a['unique']['unflagged'],pct=a['unique']['unflagged_pct'])],a['unique']['waterfall']):
  print(x['factor'],x['count'],f(x['pct']),'waterfall',y['factor'],y['count'],f(y['pct']))
 print('tickets',a['ticket_waterfall'])
for s in [24,25,27]:
 for r in json.load(open(O/f'{s:03d}/output/ledger.json')):
  print(r['description'],{k:f(r.get(k)) for k in ['n','games','dates','flagged','profit','gross_losses_prevented_usd','baseline_roi','retained_roi','excess_bust_reduction_pp','t_game','t_date','ex_top','lodo_min']})
