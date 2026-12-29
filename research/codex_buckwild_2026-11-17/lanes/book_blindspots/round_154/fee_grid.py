#!/usr/bin/env python3
"""Synthetic prices only. Does not read inputs, outcomes, credentials or network."""
from fractions import Fraction as F
import json
import math


def proxy(cents):
    p = F(cents, 100)
    return F(7, 100) * p * (1 - p)


def code_fee(cents):
    return F(math.ceil(100 * proxy(cents)), 100)


def main():
    rows = [(c, proxy(c), code_fee(c)) for c in range(1, 99)]
    diffs = [rounded - raw for _, raw, rounded in rows]
    # Verify the precise floating-point implementation from tests_k1.py on the grid.
    for c, raw, rounded in rows:
        p = c / 100
        original = math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100
        assert abs(original - float(rounded)) < 1e-12
        assert 0 <= rounded - raw < F(1, 100)
    changes = [code_fee(c + 1) - code_fee(c) for c, _, _ in rows]
    result = {
        'synthetic_price_grid_cents': [1, 98],
        'grid_size': len(rows),
        'mean_rounding_gap_cents': float(sum(diffs) / len(diffs) * 100),
        'maximum_rounding_gap_cents': float(max(diffs) * 100),
        'maximum_gap_price_cents': [c for (c, _, _), gap in zip(rows, diffs) if gap == max(diffs)],
        'rounded_fee_rises_after_1c_stress_count': sum(x > 0 for x in changes),
        'rounded_fee_falls_after_1c_stress_count': sum(x < 0 for x in changes),
        'rounded_fee_unchanged_after_1c_stress_count': sum(x == 0 for x in changes),
        'one_cent_stress_fee_boundaries': [
            {'price_cents': c, 'stressed_price_cents': c + 1,
             'old_rounded_fee_cents': float(code_fee(c) * 100),
             'new_rounded_fee_cents': float(code_fee(c + 1) * 100)}
            for c, _, _ in rows if code_fee(c + 1) != code_fee(c)
        ],
        'note': 'Fictional prices; arithmetic only; actual venue fee and order-quantity rules not verified.'
    }
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
