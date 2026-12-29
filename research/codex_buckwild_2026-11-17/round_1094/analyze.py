#!/usr/bin/env python3
"""Price-only R814 smoothing feasibility on the excluded R811 pilot; no outcomes."""
import hashlib
import json
import math
import statistics
import subprocess
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = 'research/codex_buckwild_2026-11-17/round_811/cohort_pilot_2026-12-01.json'
REV = '66a9149a4'
raw = subprocess.check_output(['git', 'show', f'{REV}:{SOURCE}'])
data = json.loads(raw, parse_float=D)
assert data['pilot_excluded'] is True and data['errors'] == []
rows = data['selected']
assert len(rows) == data['counts']['selected_games'] == 39
assert len({x['schedule_id'] for x in rows}) == len(rows)
zero, one, cent, threshold = D(0), D(1), D('.01'), D('.05')
def fee(q):
    return D('.07') * q * (one - q)
def gap(p, q):
    return p - q - fee(q)
def screen(p, q):
    return gap(p, q) >= threshold
assert fee(D('.5')) == D('.0175')
assert gap(D('.6'), D('.5')) == D('.0825')
assert screen(D('.5675'), D('.5'))
assert not screen(D('.5674'), D('.5'))
assert gap(D('.6'), D('.51')) < gap(D('.6'), D('.5'))
values = {'yes': [], 'no': [], 'yes_plus_1c': [], 'no_plus_1c': []}
excluded = {'yes_plus_1c': 0, 'no_plus_1c': 0}
baseline_screens = {'yes': 0, 'no': 0}
for x in rows:
    lower, target, upper = x['lower'], x['target'], x['upper']
    for rung in (lower, target, upper):
        assert zero < rung['bid'] <= rung['ask'] < one
        assert abs(rung['mid'] - (rung['bid'] + rung['ask']) / 2) < D('1e-12')
    assert lower['strike'] < target['strike'] < upper['strike']
    assert lower['mid'] >= upper['mid']
    w = (target['strike'] - lower['strike']) / (upper['strike'] - lower['strike'])
    linear = (one - w) * lower['mid'] + w * upper['mid']
    assert zero < linear < one and abs(linear - x['p0_yes']) < D('1e-12')
    assert abs(target['ask'] - x['ask_yes']) < D('1e-12')
    assert abs(one - target['bid'] - x['ask_no']) < D('1e-12')
    # Independently reconstruct the existing log-odds pilot screen.
    low, high, weight = float(lower['mid']), float(upper['mid']), float(w)
    odds = (low / (1-low)) ** (1-weight) * (high / (1-high)) ** weight
    original = odds / (1 + odds)
    assert math.isclose(original, float(x['p1_yes']), abs_tol=1e-12)
    assert screen(D(str(original)), target['ask']) == x['yes_screen']
    assert screen(one-D(str(original)), one-target['bid']) == x['no_screen']
    baseline_screens['yes'] += x['yes_screen']
    baseline_screens['no'] += x['no_screen']
    midpoint = (target['bid'] + target['ask']) / 2
    p = (midpoint + linear) / 2
    for side, prob, q in [('yes', p, target['ask']), ('no', one-p, one-target['bid'])]:
        values[side].append(gap(prob, q))
        key = side + '_plus_1c'
        if q + cent >= one:
            excluded[key] += 1
        else:
            values[key].append(gap(prob, q + cent))
assert baseline_screens == {'yes': data['counts']['yes_screens'], 'no': data['counts']['no_screens']}
def summary(v):
    return {'n': len(v), 'min': float(min(v)) if v else None,
            'median': float(statistics.median(v)) if v else None,
            'max': float(max(v)) if v else None,
            'screens_ge_5pp': sum(z >= threshold for z in v)}
out = {'source_revision': REV, 'source_path': SOURCE,
       'source_sha256': hashlib.sha256(raw).hexdigest(),
       'games': len(rows), 'r811_original_screens': baseline_screens,
       'r814_price_feasibility': {k: summary(v) for k,v in values.items()},
       'stress_excluded': excluded,
       'limitations': 'Already-exposed excluded pilot; forecast unvalidated, NO ask inferred, fee proxy, size and simultaneous fills unverified; no outcome or prospective evidence.'}
(HERE / 'results.json').write_text(json.dumps(out, sort_keys=True, indent=2) + '\n')
print(json.dumps(out, sort_keys=True))
