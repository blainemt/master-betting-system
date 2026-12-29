#!/usr/bin/env python3
"""Independent decimal arithmetic on frozen pregame R140 cohort and audit output."""
import json
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parent
cohort = json.loads((root.parent/'round_140'/'cohort.json').read_text(), parse_float=Decimal)
audit = json.loads((root/'audit.json').read_text(), parse_float=Decimal)
fee = lambda x: Decimal('.07') * x * (1-x)
thresholds, stressed, checks = [], [], 0
assert len(cohort['rows']) == len(audit['rows']) == 5
for original, result in zip(cohort['rows'], audit['rows']):
    assert original['game_id'] == result['game_id']
    yes, no = original['market']['yes_ask'], original['market']['no_ask']
    middle = (yes+1-no)/2
    for i, sign in enumerate((-1, 1)):
        q = middle + sign*Decimal('.03')
        for side, prob, ask in [('yes', q, yes), ('no', 1-q, no)]:
            independently_computed = prob - ask - fee(ask)
            observed = result['scenarios'][i][side]['expected_profit']
            assert abs(independently_computed-observed) < Decimal('1e-12')
            checks += 1
    for ask in (yes,no):
        thresholds.append((yes+no-1)/2 + fee(ask))
        stressed.append((yes+no-1)/2 + Decimal('.01') + fee(ask+Decimal('.01')))
print(json.dumps({'decimal_profit_checks_passed':checks,
                  'minimum_base_shift':str(min(thresholds)),
                  'maximum_base_shift':str(max(thresholds)),
                  'minimum_stressed_shift':str(min(stressed)),
                  'maximum_stressed_shift':str(max(stressed)),
                  'limits':'arithmetic only; no independent price custody, targets, or fills'}))
