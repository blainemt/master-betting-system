#!/usr/bin/env python3
"""R812 analytic screen boundaries; fictional books only, no external inputs."""
import json
import importlib.util
import math
from pathlib import Path


def logit(p):
    return math.log(p / (1 - p))


def logistic(z):
    if z >= 0:
        return 1 / (1 + math.exp(-z))
    e = math.exp(z)
    return e / (1 + e)


def p1(h, f):
    return logistic(.75 * logit(f) + .25 * logit(h))


def boundaries(bid, ask):
    assert 0 < bid <= ask < 1
    f = (bid + ask) / 2
    qn = 1 - bid
    yes_t = ask + .07 * ask * (1 - ask) + .05
    no_t = 1 - qn - .07 * qn * (1 - qn) - .05
    inv = lambda t: logistic(4 * logit(t) - 3 * logit(f))
    return (f, None if yes_t >= 1 else inv(yes_t),
            None if no_t <= 0 else inv(no_t))


numerically_extreme = 0

def check(bid, ask):
    global numerically_extreme
    f, y, n = boundaries(bid, ask)
    qn = 1 - bid
    margin_y = lambda h: p1(h, f) - ask - .07 * ask * (1 - ask)
    margin_n = lambda h: 1 - p1(h, f) - qn - .07 * qn * (1 - qn)
    for bound, margin, direction in ((y, margin_y, 1), (n, margin_n, -1)):
        if bound is not None:
            if bound < 1e-6 or bound > 1 - 1e-6:
                numerically_extreme += 1
                continue
            assert abs(margin(bound) - .05) < 1e-11
            eps = min(bound, 1-bound) * .01
            assert margin(bound + direction * eps) > .05
            assert margin(bound - direction * eps) < .05
    return {'bid': bid, 'ask': ask, 'full_mid': f,
            'min_half_mid_for_yes': y, 'max_half_mid_for_no': n}


books = [(.48,.52), (.49,.51), (.39,.41), (.19,.21), (.05,.07), (.93,.95)]
rows = [check(*book) for book in books]
# Sweep fictional books, including spread and impossible extreme cases.
count = 0
for b in range(1, 99):
    for a in range(b, 100):
        check(b/100, a/100)
        count += 1
# Exercise the unchanged R812 transform on fictional books straddling each boundary.
source_path = Path(__file__).resolve().parents[1] / 'round_812' / 'capture.py'
spec = importlib.util.spec_from_file_location('r812_capture', source_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
transform_checks = 0
for b, a in ((.48,.52), (.39,.41), (.19,.21)):
    f, y, n = boundaries(b, a)
    for threshold, side in ((y,'yes_screen'), (n,'no_screen')):
        for delta in (-1e-4, 1e-4):
            h = threshold + delta
            sample = {'errors':[], 'pilot':False, 'selected':[{
              'schedule_id':'fictional', 'scheduled_start':'fictional',
              'first_half':{'bid':h,'ask':h,'ticker':'fictional-half'},
              'full_game':{'bid':b,'ask':a,'ticker':'fictional-full'}}]}
            row = module.transform(sample)[0]
            assert row[side] == (delta > 0 if side == 'yes_screen' else delta < 0)
            assert abs(row['full_p1'] - p1(h,f)) < 1e-12
            transform_checks += 1
payload = {'scope':'fictional valid books only', 'r812_transform_checks':transform_checks, 'grid_books_checked':count, 'boundary_checks_skipped_near_float_endpoints':numerically_extreme, 'examples':rows,
           'no_market_data_read':True}
Path(__file__).with_name('thresholds.json').write_text(json.dumps(payload,indent=2)+'\n')
print(json.dumps(payload,indent=2))
