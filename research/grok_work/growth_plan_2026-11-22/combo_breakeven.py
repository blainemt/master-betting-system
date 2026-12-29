#!/usr/bin/env python3
"""Combo break-even: EV per $ of a k-leg deep-NO (avg ask 0.938) RFQ combo = r^k * haircut(M) * corr_lift.
Reports EV at r = 1 (fair legs), r = 0.9966 (measured NFL), r = 1.0117 (optimistic), and the corr_lift needed to break even. Paper only."""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
H = json.load(open(os.path.join(HERE, 'haircut_measured.json')))['fit']['log_ratio = a + b*log(posted)']
hc = lambda M: min(0.98, math.exp(H['a'] + H['b'] * math.log(M)))
out = []
for k in (10, 22, 36, 50, 61, 70):
    M = 0.938 ** -k; h = hc(M)
    row = {'k': k, 'posted_mult': round(M, 1), 'fill_ratio': round(h, 3), 'net_mult_all_in': round(M * h, 1)}
    for lab, r in (('fair', 1.0), ('meas', 0.9966), ('opt', 1.0117)):
        ev = r ** k * h; row[f'EV_{lab}'] = round(ev - 1, 3); row[f'lift_needed_{lab}'] = round(1 / ev, 3)
    out.append(row); print(row)
json.dump(out, open(os.path.join(HERE, 'combo_breakeven.json'), 'w'), indent=1)
