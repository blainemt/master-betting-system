import json,collections,sys
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl15_sharpsoft_exec_and_busts'
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
mode=sys.argv[1]
def f(x,d=2):
 return '-' if x is None else f'{x:.{d}f}'
if mode=='counts':
 c=collections.Counter(r['shard'] for r in rows)
 print({s:c[s] for s in range(36)})
 print(collections.Counter((r['track'],r['kind']) for r in rows))
 for r in rows:
  if r['track']=='T3' and r['sport']=='NCAAF':
   if r['n']:
    print(r['hypothesis'],r['n'],r['games'],f(r.get('roi')))
else:
 for r in rows:
  h=r['hypothesis']
  if any(x in h for x in sys.argv[2:]) and not r.get('superseded'):
   print(h,'n',r['n'],'g',r.get('games'),'roi',f(r.get('roi'),3),'t',f(r.get('t_game')),f(r.get('t_date')),
    'clv',f(r.get('clv_pp')),'fill',f(r.get('fill_rate')),'delay',f(r.get('median_delay_min'),1),
    'eff',f(r.get('effect'),4),'q',f(r.get('bh_q_full'),3),'bonf',f(r.get('bonferroni_p_full'),3))
