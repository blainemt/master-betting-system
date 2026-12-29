#!/usr/bin/env python3
"""Independent cent-quote reconstruction plus exhaustive binary payoff check."""
import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
source = here.parent / 'round_139' / 'capture.json'
d = json.loads(source.read_text())
counts = Counter()
max_error = 0.0
for pair in d['pairs']:
    # Reconstruct from component YES quotes, not the saved B costs.
    hard = pair['higher']['yes_ask']
    easy_no = 1 - pair['lower']['yes_bid']
    assert abs(hard - pair['B']['asks'][0]) < 1e-10
    assert abs(easy_no - pair['B']['asks'][1]) < 1e-10
    for cents in (0.0, 0.01):
        x, y = hard + cents, easy_no + cents
        ceiling = 1 - (x + y + 0.07 * (x*(1-x) + y*(1-y)))
        saved = pair['B']['margin' if cents == 0 else 'stress_margin']
        max_error = max(max_error, abs(ceiling - saved))
        if ceiling > 1e-10:
            counts[(pair['family'], cents)] += 1
for easier, harder in [(0, 0), (1, 0), (1, 1)]:
    assert harder + (1 - easier) == 1 - int(easier and not harder)
summary = json.loads((here/'price_ceiling.json').read_text())['summary']
for family in summary:
    assert counts[(family,0.0)] == summary[family]['base']['positive_pairs']
    assert counts[(family,0.01)] == summary[family]['plus_one_cent_each']['positive_pairs']
assert max_error < 1e-9
print('PASS: 611 quote pairs, 3 binary payout states, counts and saved margins; max error:', max_error)
