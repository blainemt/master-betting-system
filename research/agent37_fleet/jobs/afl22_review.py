import json,collections,statistics
from pathlib import Path
O=Path('/workspace/master-betting/research/agent37_fleet/outputs/afl22_rest_fade_and_biases')
s=json.load(open(O/'summary.json'))
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
L={r['hypothesis']:r for r in rows}
def f(x):return '—' if x is None else f'{x*100:+.1f}%'
def n(x):return '—' if x is None else f'{x:+.2f}'
def show(k):
 r=L.get(k)
 if not r:print('missing',k);return
 print(k, r['n'],f(r.get('roi')),'t',n(r.get('t_game')),n(r.get('t_date')),'clv',n(r.get('clv_pp')),'cev',f(r.get('close_ev')),'ex',f(r.get('ex_top')),'lodo',n(r.get('lodo_min')*100 if r.get('lodo_min') is not None else None),
       'rev',f(r.get('continuation_rate')) if r['track']=='T2' else '',f(r.get('reversion_rate')) if r['track']=='T2' else '')
print('DETAILS',json.dumps(s['details']))
print('COUNTS',s['track_counts'])
print('T2 pooled')
for r in rows:
 if r['track']=='T2' and r['kind']=='strategy' and r['sport']=='ALL' and '|season=' not in r['description']:
  show(r['hypothesis'])
print('TOP')
for r in json.load(open(O/'candidates.json'))['exploratory_watchlist']:show(r['hypothesis'])
print('BIAS',collections.Counter(b['classification'] for b in s['structural_bias_classification']))
print('SEASONS')
for r in rows:
 if r['hypothesis'] in [
 'T1|all|ALL|Spread|rest_diff_3|early|all_best','T1|all|NBA|Spread|rest_diff_2|early|all_best','T1|all|NHL|Spread|rest_diff_3|early|all_best',
 'T1|all|NHL|Spread|altitude_b2b|early|all_best','T2|all|ALL|Total|sharp:prob3|delayed|all_best','T2|all|ALL|Spread|sharp:prob3|delayed|all_best']:
  print(r['hypothesis'],{k:(v['n'],f(v['roi'])) for k,v in r.get('seasonal',{}).items()})
