#!/usr/bin/env python3
import json, math
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit
p=Path(__file__).resolve().parent
s=json.loads((p/'results.json').read_text());rows=[json.loads(x) for x in (p.parent.parent/'model_continuous/round_199/rows.jsonl').read_text().splitlines() if x]
a=[r for r in rows if r['game_date']<='2026-11-22'];b=[r for r in rows if '2026-11-25'<=r['game_date']<='2026-11-27'];assert len(a)==82 and len(b)==12 and sum(r['hit'] for r in a)==81 and sum(r['hit'] for r in b)==7
assert len({r['event'] for r in b})==3 and len({r['game_date'] for r in b})==3
for name in ('intercept','x_prior','x_current','x_interaction'):
 def feat(r):
  return {'x_prior':r['prior_short'],'x_current':r['current_short'],'x_interaction':(r['share']-.2)*r['prior_short']}[name]
 def vec(r):return np.array([1.]) if name=='intercept' else np.array([1.,feat(r)])
 def equations(co):return sum((expit(logit(np.clip(r['p'],.001,.999))+co@vec(r))-r['hit'])*vec(r) for r in a)+10*co
 result=root(equations,[0.] if name=='intercept' else [0.,0.]);assert result.success and np.allclose(result.x,s['coefficients'][name],atol=1e-8)
 pp=[float(expit(logit(np.clip(r['p'],.001,.999))+result.x@vec(r))) for r in b]
 ll=sum(-r['hit']*math.log(v)-(1-r['hit'])*math.log1p(-v) for r,v in zip(b,pp))/len(b)
 br=sum((r['hit']-v)**2 for r,v in zip(b,pp))/len(b)
 assert abs(ll-s['test']['predictions'][name]['logloss'])<1e-8 and abs(br-s['test']['predictions'][name]['brier'])<1e-8, (name,ll,br)
for key in ['p','ask']:
 ll=sum(-r['hit']*math.log(np.clip(r[key],.001,.999))-(1-r['hit'])*math.log1p(-np.clip(r[key],.001,.999)) for r in b)/len(b)
 assert abs(ll-s['test']['predictions']['raw' if key=='p' else 'ask']['logloss'])<1e-10
cost=sum(r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask'])-1e-12)/100 for r in b);assert abs(cost-s['test']['paper']['cost'])<1e-10 and abs(7-cost-s['test']['paper']['net'])<1e-10
assert sum(s['markets'][x]['n'] for x in s['markets'])==12
print('PASS: split, independent optimizer and predictions, Brier/log loss, cost and market counts')
