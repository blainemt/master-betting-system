#!/usr/bin/env python3
"""Synthetic grid only; no market, game, or settlement input."""
import json
import math

n = 0
violations = 0
max_surplus = float('-inf')
worst = None
for ai in range(400, 951):
    for bi in range(50, min(ai, 950) + 1):
        mi = ai + bi - 1000
        if not 0 <= mi <= 200:
            continue
        a, b, m = ai / 1000, bi / 1000, mi / 1000
        n += 1
        base = math.log(a / b)
        for sign in (-1, 1):
            p = 1 / (1 + math.exp(-(base + sign * 0.5 * m)))
            for side, forecast, ask in [('favorite', p, a), ('underdog', 1-p, b)]:
                surplus = forecast - ask - 0.07 * ask * (1-ask)
                if surplus > max_surplus:
                    max_surplus = surplus
                    worst = [ai, bi, sign, side]
                if surplus > 1e-12:
                    violations += 1
print(json.dumps({'grid_step': 0.001, 'eligible_pairs': n, 'scenario_side_checks': 4*n,
                  'positive_entries': violations, 'largest_net_surplus': max_surplus,
                  'max_at_thousandths_a_b_sign_side': worst}, indent=2))
assert violations == 0
