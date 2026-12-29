#!/usr/bin/env python3
"""Arithmetic on already-published R817 price-stage aggregates; no cohort reads."""
import json
from decimal import Decimal as D

outcomes = []
for w, s in ((0, 0), (1, 0), (1, 1)):
    payout = w + (1 - s)
    assert payout == 1 + int(w == 1 and s == 0)
    outcomes.append({'win': w, 'cover': s, 'package_payout': payout})

rows = []
for label, margin_cents in (('best', -5), ('median', -8)):
    for cost_increase_cents in (0, 2):
        margin = D(margin_cents - cost_increase_cents) / 100
        cost = D(1) - margin
        row = {'published_package': label, 'all_in_cost_increase_cents': cost_increase_cents,
               'net_zero_q': float(-margin), 'net_profit_at_q_5pct': float(D('.05') + margin),
               'net_profit_at_q_10pct': float(D('.10') + margin),
               'all_in_cost_dollars': float(cost)}
        rows.append(row)
        assert -margin >= 0 and cost > 1

a, b, f = D('.65'), D('.60'), D('.02')
q_bound = a - b
q_breakeven = a - b + f
assert q_bound == D('.05') and q_breakeven == D('.07') and q_bound < q_breakeven
print(json.dumps({'valid_binary_payoffs': outcomes, 'published_price_sensitivity': rows,
                  'fictional_marginals': {'winner_ask': float(a), 'spread_yes_bid': float(b),
                      'fee': float(f), 'max_q_if_marginals_inside_quotes': float(q_bound),
                      'q_for_zero_expected_profit': float(q_breakeven)},
                  'source': '../round_1083/REPORT.md; published aggregate quote screen, not settlements'}, indent=2))
