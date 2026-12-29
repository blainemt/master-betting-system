#!/usr/bin/env python3
"""Dabble slip payout estimator (research only; the app's slip total always wins).

Payout = base(n legs, all hit) x product(per-leg multipliers).  Base anchor: a 16/16 all-standard hedge slip ~= 7,000x
(Blaine); data/dabble_payouts.json lists 10,000x, so for hedge-only sizes (13-16) base = table x 0.7 (anchor_scale), and
n<=12 uses the All-In table unscaled. Boosts are confirmed multiplicative; SHIELDS ARE NOT FULLY UNDERSTOOD: observed 2-pick
payouts with one shield (0.5/0.6/0.7) all paid 2.1x (= 0.7 x 3) and 0.5x+0.6x paid 1.6x, not the product. So the result gives
`estimate` (pure product) plus `high` (every shield floored at 0.7x) as a bracket; trust neither for shield-heavy slips.
Per-leg multiplier from feed decimal: log-linear fit to Blaine's 30 screenshot sides (see shield_fit.py), rounded to 0.1,
forced to 1.0 when 1.95-2.05.  Importable: estimate_slip(legs), leg_multiplier(decimal).
CLI: slip_estimator.py --decimals 1.55 1.6 2.8 ... | --tags 0.6 0.6 1.0 1.4 | --example16 | --example15
"""
import argparse, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
_FIT = json.load(open(os.path.join(HERE, 'shield_fit_2026-12-08.json')))['cands_1257pm']['loglinear']
OBS_LO, OBS_HI = (1.47, 1.67), (2.50, 3.14)  # decimal ranges that have screenshot-verified tags
SHIELD_FLOOR = 0.7
TABLE = json.load(open(os.path.join(HERE, '../../../data/dabble_payouts.json')))


def leg_multiplier(decimal):
    """(multiplier, kind, confidence) for one side's feed decimal."""
    if 1.95 <= decimal <= 2.05:
        return 1.0, 'standard', 'medium'
    m = round(min(1.6, max(0.5, _FIT['a'] + _FIT['b'] * math.log(decimal))), 1)
    inside = OBS_LO[0] <= decimal <= OBS_LO[1] or OBS_HI[0] <= decimal <= OBS_HI[1]
    kind = 'standard' if abs(m - 1) < 1e-9 else ('shield' if m < 1 else 'boost')
    return m, kind, 'fit_screenshot_range' if inside else 'extrapolated_low'


def base_payout(n, anchor16=7000.0):
    if n < 2 or n > 16: raise ValueError('Dabble slips are 2-16 legs')
    if n <= 12: return float(TABLE['all_in'][str(n)])
    return TABLE['hedge'][str(n)]['0'] * (anchor16 / TABLE['hedge']['16']['0'])


def _mult(leg):
    if isinstance(leg, (int, float)): return float(leg)
    if isinstance(leg, str): return float(leg.lower().rstrip('x'))
    if leg.get('multiplier') is not None: return float(leg['multiplier'])
    if leg.get('tag') is not None: return _mult(leg['tag'])
    return leg_multiplier(float(leg['decimal']))[0]


def estimate_slip(legs, anchor16=7000.0):
    """legs: list of multipliers / '0.6x' tags / {'decimal':..} / {'tag':..}. Decimals are converted via leg_multiplier()."""
    ms = [_mult(l) for l in legs]; n = len(ms)
    base = base_payout(n, anchor16); prod = math.prod(ms)
    hi = math.prod(max(m, SHIELD_FLOOR) if m < 1 else m for m in ms)
    shields = sum(m < 1 for m in ms); boosts = sum(m > 1 for m in ms)
    flags = ['shield payouts are non-multiplicative in observed 2-pick slips; treat as a bracket'] if shields else []
    if n > 12: flags.append('13-16 legs are hedge-only; base = table x anchor scale (hedge, all legs hit)')
    return dict(n=n, base_all_hit=round(base, 2), multipliers=ms, product=prod, shields=shields, boosts=boosts,
                estimate=round(base * prod, 3), high=round(base * hi, 3), flags=flags)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--decimals', nargs='*', type=float); ap.add_argument('--tags', nargs='*')
    ap.add_argument('--example16', action='store_true'); ap.add_argument('--example15', action='store_true')
    a = ap.parse_args()
    if a.example16: legs = [1.0] * 16
    elif a.example15: legs = [.5, .6, .7, .6, .6, .6, .6, .6, .5, .6, .6, .5, .5, .6, .6]  # Blaine's 2026-12-08 2:01 PM all-shield slip
    elif a.tags: legs = a.tags
    else: legs = [{'decimal': d} for d in (a.decimals or [])]
    print(json.dumps(estimate_slip(legs), indent=1))
