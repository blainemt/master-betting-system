import json,collections,statistics
from pathlib import Path
O=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl22_rest_fade_and_biases')
s=json.load(open(O/'summary.json'))
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
def f(x):return '—' if x is None else f'{x*100:+.1f}%'
for scope in ['forward','all']:
 for mode in ['all_best','soft_median']:
  z=[r for r in rows if r['track']=='T2' and r['kind']=='strategy' and r['scope']==scope and r['sport']=='ALL' and r['description'].endswith('|'+mode) and r['roi'] is not None]
  print('T2',scope,mode,'tests',len(z),'positive',sum(r['roi']>0 for r in z),'range',f(min(r['roi'] for r in z)),f(max(r['roi'] for r in z)),'median',f(statistics.median(r['roi'] for r in z)))
for sp in ['NBA','NHL','MLB','NFL']:
 z=[r for r in rows if r['track']=='T2' and r['kind']=='strategy' and r['forward'] and r['sport']==sp and r['roi'] is not None]
 print('T2 sport',sp,len(z),'positive',sum(r['roi']>0 for r in z),'median',f(statistics.median(r['roi'] for r in z)))
 for r in z:
  if r['description'].split('|')[3] in ['sharp:prob3','sharp:line1'] and r['description'].endswith('all_best'):
   print(' ',r['market'],r['description'].split('|')[3],r['n'],f(r['roi']),'clv',None if r['clv_pp'] is None else round(r['clv_pp'],2))
print('T3')
B={(b['sport'],b['signal'],b['phase']):b for b in s['structural_bias_classification']}
for sp,sig in dict.fromkeys((b['sport'],b['signal']) for b in s['structural_bias_classification']):
 out=[]
 for ph in ['early','close']:
  b=B.get((sp,sig,ph))
  if b:out.append(f"{ph}: F {f(b['forward_roi'])}/{b['forward_n']} A {f(b['all_roi'])}/{b['all_n']} {b['classification']}")
 print(sp,sig,' | '.join(out))
print('empty',sum(r['n']==0 for r in rows))
print('max dates',max(r['max_game_date'] for r in rows if r.get('max_game_date')))
print('full',s['date_checks'].keys())
