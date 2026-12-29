#!/usr/bin/env python3
"""Reconcile R1001's previously published aggregates; no individual rows or network."""
import json, subprocess
from decimal import Decimal as D
p = 'research/codex_buckwild_2026-11-17/round_1001/score.json'
x = json.loads(subprocess.check_output(['git', 'show', 'HEAD:' + p]))
a, b = (x['results'][s] for s in ('over', 'under'))
assert a['n'] == b['n'] == x['games'] == 12
assert a['wins'] + b['wins'] == 12
for side in (a,b):
    assert abs(D(str(side['wins'])) - D(str(side['cost'])) - D(str(side['profit']))) < D('1e-10')
    assert abs((D(str(side['profit'])) / D(str(side['cost']))) - D(str(side['roi']))) < D('1e-10')
cost = sum(D(str(z['cost'])) for z in (a,b))
stress = sum(D(str(z['stress_cost'])) for z in (a,b))
payout = D(a['wins'] + b['wins'])
out = {'source':'R1001 published 12-game aggregate; not independent new outcomes',
       'games':12, 'side_observations':24, 'complete_side_pairs':12,
       'pair_payout':float(payout), 'paper_cost_fee_proxy':float(cost),
       'paper_profit_fee_proxy':float(payout-cost),
       'paper_roi_fee_proxy':float((payout-cost)/cost),
       'stress_cost':float(stress), 'stress_profit':float(payout-stress),
       'stress_roi':float((payout-stress)/stress),
       'newly_scored_outcomes':0, 'forecast_available':False, 'verified_fills':False}
print(json.dumps(out, indent=2))
