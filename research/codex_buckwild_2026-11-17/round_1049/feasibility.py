#!/usr/bin/env python3
"""Outcome-blind checks of two published fixed probability shifts; fictional inputs only."""
import json
import math


def shift(p, d):
    odds = math.exp(d)
    return p * odds / (1 - p + p * odds)


def maximum(d):
    return math.tanh(abs(d) / 4)


def check(d):
    best_p = 1 / (1 + math.exp(d / 2))
    signed = shift(best_p, d) - best_p
    bound = maximum(d)
    # Independent finite grid is only a numerical sanity check, not the proof.
    grid_max = max(abs(shift(i / 100000, d) - i / 100000) for i in range(1, 100000))
    assert abs(abs(signed) - bound) < 1e-14
    assert 0 <= bound - grid_max < 1e-9
    assert shift(0, d) == 0 and shift(1, d) == 1
    # If aligned-side ask equals its baseline probability, neither shift reaches 5c.
    assert bound < 0.05
    # At the maximizer a screen succeeds at the boundary and fails above it.
    baseline = best_p if d > 0 else 1 - best_p
    challenger = shift(best_p, d) if d > 0 else 1 - shift(best_p, d)
    threshold = challenger - 0.05
    assert abs((challenger - threshold) - 0.05) < 1e-14
    assert challenger - (threshold + 1e-6) < 0.05
    return {
        'log_odds_shift': d,
        'fictional_yes_p0_at_maximum': best_p,
        'max_aligned_side_probability_gain': bound,
        'grid_max': grid_max,
        'minimum_baseline_minus_ask_for_five_cent_screen': 0.05 - bound,
        'fictional_aligned_side_baseline': baseline,
        'fictional_aligned_side_ask_at_screen_boundary': threshold,
    }


if __name__ == '__main__':
    assert shift(0.41, 0) == 0.41
    print(json.dumps({'r807_yes': check(0.18), 'r805_favorite_no': check(-0.12),
                      'r805_nonfavorite_min_baseline_minus_ask': 0.05}, indent=2))
