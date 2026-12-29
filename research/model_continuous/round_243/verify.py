#!/usr/bin/env python3
"""Independent recalculation of the restricted test; never reads training or Nov 28/29 grades."""
import collections, gzip, hashlib, json, math
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
root=Path('research/model_researcher/round_243')
r=json.loads((root/'results.json').read_text())
p=json.loads(Path('data/engine/alt_ladder_v1.json').read_text())['leg_prob']
fit=json.loads(Path('research/model_continuous/round_228/fit.json').read_text())
assert all(x['weight']==0 for x in fit['fits'].values())
rows=[]
for day in range(21,28):
 d=f'2026-11-{day:02d}'
 folder=Path('data/paper_trial_2026-11-06_to_2026-12-05/days')/d
 gp=sorted(folder.glob('leg_grades_*.json.gz'))[-1]
 cp=folder/'candidates.json.gz'
 for path in (gp,cp):
  assert hashlib.sha256(path.read_bytes()).hexdigest()==r['test_hashes'][str(path)]
 with gzip.open(cp,'rt') as f: candidates={(x['ticker'],x['side']):x for x in json.load(f)['candidates_included']}
 with gzip.open(gp,'rt') as f: grade_rows=json.load(f)
 for x in grade_rows:
  if x.get('grade') not in ('win','loss') or x.get('model_p') is None or x.get('ask') is None: continue
  model,ask=float(x['model_p']),float(x['ask'])
  if not math.isfinite(model) or not math.isfinite(ask) or not 0<=model<=1 or not 0<ask<1: continue
  kind='game' if x['ticker'].split('-')[0] in ('KXNFLSPREAD','KXNFLTOTAL') else 'prop'
  cell=f"{x['league']}|{kind}"
  # The only eligible nonzero weights in this fixed gate are these cells.
  if cell not in p: continue
  w=p[cell]['w']; cap=p[cell]['model_cap']
  original=ask if model>=cap or w<=0 else w*model+(1-w)*ask
  a=Decimal(str(ask)); fee=float(((a+Decimal('.07')*a*(1-a))*10000).to_integral_value(rounding=ROUND_CEILING)/10000-a)
  if original < ask+fee+.01: continue
  assert cell in fit['fits']
  c=candidates.get((x['ticker'],x['side']),{})
  ev=c.get('event_id') or x['ticker'].split('-')[1]
  rows.append({'day':d,'event':d+'|'+str(ev),'cell':cell,'p':model,'ask':ask,'old':original,'fee':fee,'y':int(x['grade']=='win')})

def check(rs,expected):
 n=len(rs); assert n==expected['n'] and sum(x['y'] for x in rs)==expected['hits']
 assert len({x['day'] for x in rs})==expected['dates'] and len({x['event'] for x in rs})==expected['games_event_keys']
 for k in ('p','ask','old','fee','y'):
  assert math.isclose(math.fsum(x[k] for x in rs)/n,expected['mean'][k],abs_tol=1e-12)
 for k in ('p','ask','old'):
  b=math.fsum((x[k]-x['y'])**2 for x in rs)/n
  ll=math.fsum(-x['y']*math.log(max(.001,min(.999,x[k])))-(1-x['y'])*math.log1p(-max(.001,min(.999,x[k]))) for x in rs)/n
  assert math.isclose(b,expected['brier'][k],abs_tol=1e-12)
  assert math.isclose(ll,expected['logloss'][k],abs_tol=1e-12)
 assert math.isclose(math.fsum(x['y']-x['ask']-x['fee'] for x in rs)/n,expected['paper_net_per_contract_dollars'],abs_tol=1e-12)
 assert expected['brier']['new']==expected['brier']['ask'] and expected['logloss']['new']==expected['logloss']['ask']
check(rows,r['test'])
for cell, summary in r['test_by_cell'].items(): check([x for x in rows if x['cell']==cell],summary)
out={'total':len(rows),'hits':sum(x['y'] for x in rows),'by_cell':dict(collections.Counter(x['cell'] for x in rows)),'verified':'direct independent original gate, fee, event keys, means, Brier, log loss and paper return; 21–27 only','results_sha256':hashlib.sha256((root/'results.json').read_bytes()).hexdigest()}
(root/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
