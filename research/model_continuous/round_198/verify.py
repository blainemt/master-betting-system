#!/usr/bin/env python3
import json, math
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path
R=Path('/workspace/master-betting')
r=json.loads((R/'research/model_continuous/round_198/results.json').read_text())
t=r['ticket']; original=json.loads((R/'data/real_bets/kalshi_soft_stack_2026-10-28_legs.json').read_text())
rows=[json.loads(s) for s in (R/'research/model_continuous/round_194/legs.jsonl').open()]
rows=sorted((x for x in rows if x['ticket']==t['ticket'] and x['legs_file']=='data/real_bets/kalshi_soft_stack_2026-10-28_legs.json'), key=lambda x:x['leg_index'])
assert len(rows)==len(original)==t['n_legs']==42
for i,(a,b) in enumerate(zip(original,rows)):
 assert b['leg_index']==i and a['kalshi_ticker']==b['ticker'] and a['side']==b['side']=='yes'
 assert a['yes_ask']==b['ask'] and a['hit_prob']==b['p'] and b['hit']==int(b['market_result']=='yes') and b['market_status']=='finalized'
assert len({x['ticker'] for x in rows})==42
assert len({x['game'] for x in rows})==3 and sum(x['hit'] for x in rows)==41
assert len(r['stages'])==11
product=D(1)
for i, stage in enumerate(r['stages']):
 group=rows[4*i:4*i+4]
 price=min(D(1),D('1.011')*math.prod(D(str(x['ask'])) for x in group))
 fee=(D(100)*D('.07')*price*(D(1)-price)).to_integral_value(rounding=ROUND_CEILING)/D(100)
 factor=D(1)/(price+fee)
 assert stage['leg_indices']==[x['leg_index'] for x in group] and stage['games']==sorted({x['game'] for x in group})
 assert abs(float(price)-stage['price'])<1e-12 and abs(float(fee)-stage['fee_per_contract'])<1e-12 and abs(float(factor)-stage['gross_factor'])<1e-12
 assert stage['hit']==int(all(x['hit'] for x in group))
 product*=factor
assert sum(x['hit'] for x in r['stages'])==10 and abs(float(product)-r['chain']['gross_factor_if_all_hit'])<1e-10
assert set(r['stages'][0]['games']) & set(r['stages'][1]['games'])
assert t['hit']==0 and r['chain']['realized_factor']==r['chain']['actual_combo_factor_pre_fee']==0
for k in ('p','ask'):
 label='model' if k=='p' else 'ask'; z=r['individual'][label]
 b=sum((x[k]-x['hit'])**2 for x in rows)/len(rows)
 ll=sum(-x['hit']*math.log(max(.001,min(.999,x[k])))-(1-x['hit'])*math.log1p(-max(.001,min(.999,x[k]))) for x in rows)/len(rows)
 assert abs(z['brier']-b)<1e-12 and abs(z['log_loss']-ll)<1e-12 and abs(z['mean']-sum(x[k] for x in rows)/len(rows))<1e-12
print('PASS: original 42 leg probabilities and YES asks, settlements, stage arithmetic, repeated-game timing and individual scores')
