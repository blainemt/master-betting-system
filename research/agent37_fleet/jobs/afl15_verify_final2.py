import json,collections,os
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl15_sharpsoft_exec_and_busts'
s=json.load(open(O/'summary.json'))
d=s['details']['31']
print({k:d[k] for k in ['baseline','retained','vetoed']})
print(collections.Counter(n for f in d['folds'] for n in f['chosen']))
print('last fold',d['folds'][-1]['date'],d['folds'][-1]['chosen'])
print('prereg mtime',os.path.getmtime(F/'jobs/afl15_inputs/preregistration.json'),'main',os.path.getmtime(O/'batch_main'))
rows=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
for r in rows:
 if r['hypothesis'] in ['T1|CORE5|Total|anchor_lowvig|edge>=0.03','T3|CORE5|steam|causal|ask>=0.80|against>=0.02|veto_gain']:
  print(r['hypothesis'],r.get('bh_q_full'),r.get('bonferroni_p_full'))
