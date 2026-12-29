#!/usr/bin/env python3
"""Outcome-blind R803 screen feasibility; fictional inputs only."""
import json
import math

SHIFT = 0.12
THRESHOLD = 0.05

def moved(p, shift):
    e = math.exp(shift)
    return e*p/(1-p+e*p)

# Max change at p = logistic(-shift/2); the signed minimum is symmetric.
p_at_max = 1/(1+math.exp(SHIFT/2))
max_change = math.tanh(SHIFT/4)
grid_max = max(abs(moved(i/100000, s)-i/100000)
               for i in range(1,100000) for s in (SHIFT,-SHIFT))
assert abs(moved(p_at_max, SHIFT)-p_at_max-max_change) < 1e-14
assert abs(grid_max-max_change) < 1e-9
assert max_change < THRESHOLD

# If q_yes > p0 - (threshold - max_change), even the most
# favorable allowed shift cannot reach the YES screen; analogously NO.
required = THRESHOLD-max_change
assert abs(required-0.02000899676117991) < 1e-14
p0 = .50
no_screen_yes = moved(p0, SHIFT)-.49 < THRESHOLD
no_screen_no = (1-moved(p0,-SHIFT))-.49 < THRESHOLD
screen_yes = moved(p0,SHIFT)-.47 >= THRESHOLD
screen_no = (1-moved(p0,-SHIFT))-.47 >= THRESHOLD
assert all((no_screen_yes,no_screen_no,screen_yes,screen_no))
print(json.dumps({'fixed_log_odds_shift':SHIFT,'max_absolute_probability_move':max_change,
 'grid_max':grid_max,'minimum_required_baseline_to_ask_gap':required,
 'equality_can_screen_only_at_global_maximum':True,
 'fictional_p0':p0,'fictional_yes_and_no_ask_049_screen':False,
 'fictional_yes_and_no_ask_047_screen':True,
 'real_quotes_or_outcomes_read':False},indent=2))
