#!/usr/bin/env python3
"""Synthetic checks only; no saved predictions, quotes, outcomes, or network."""
import math
from engine import alt_ladder as a
from scripts.alt_parlay_build import rows_from

p = a.load_params()
assert p is not None
checks = []
def check(name, condition):
    checks.append((name, bool(condition)))

for raw, expected in [(0.949, .13 * .949 + .87 * .6), (.95, .6), (.951, .6), (None, .6), (float('nan'), .6)]:
    got = a.cal_prob(raw, .6, 'nba', 'PROP:player_points', p)
    check('NBA prop raw ' + str(raw), math.isclose(got, expected))
check('NHL prop configured blend', math.isclose(a.cal_prob(.9, .8, 'nhl', 'PROP:player_points', p), .35*.9+.65*.8))
check('NFL prop ask-only', a.cal_prob(.9, .8, 'nfl', 'PROP:player_points', p) == .8)
check('NBA game ask-only', a.cal_prob(.9, .8, 'nba', 'TOTAL', p) == .8)
check('missing ask abstains', a.cal_prob(.9, None, 'nba', 'PROP:player_points', p) is None)
scored = [dict(ticker='X-1', sport='nba', event_id='event', market='player_points', kind='PROP', raw_p=.9, price=.82, player='P')]
markets = [dict(ticker='X-1', yes_ask_dollars='.82', no_ask_dollars='.22')]
rows = rows_from(scored, markets)
by_side = {r['side']: r for r in rows}
check('YES uses YES ask and YES probability', len(rows) == 2 and math.isclose(by_side['yes']['ask'], .82) and math.isclose(by_side['yes']['model_p'], .9))
check('NO uses NO ask and complementary probability', math.isclose(by_side['no']['ask'], .22) and math.isclose(by_side['no']['model_p'], .1))
for name, ok in checks:
    print(('PASS' if ok else 'FAIL') + ' ' + name)
print(f'{sum(ok for _, ok in checks)}/{len(checks)} passed; synthetic data only')
if not all(ok for _, ok in checks):
    raise SystemExit(1)
