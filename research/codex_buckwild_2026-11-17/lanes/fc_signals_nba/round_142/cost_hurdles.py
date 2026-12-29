#!/usr/bin/env python3
"""Exact, synthetic cost arithmetic; no files, network, or real observations."""
from fractions import Fraction as F
import json

FEE = F(7, 100)
CENT = F(1, 100)


def hurdle(ask):
    assert F(0) <= ask <= F(1)
    return ask + FEE * ask * (1 - ask)


def analyze(a, b):
    assert 0 <= a <= 1 - CENT and 0 <= b <= 1 - CENT
    t_a, t_b = hurdle(a), hurdle(b)
    s_a, s_b = hurdle(a + CENT), hurdle(b + CENT)
    # On side A probability p, B has probability 1-p; a positive expected
    # net exists iff p > t_a, respectively p < 1-t_b.
    vals = {
        'ask_A': float(a), 'ask_B': float(b),
        'A_positive_if_p_greater_than': float(t_a),
        'B_positive_if_p_less_than': float(1 - t_b),
        'both_side_hurdles_sum': float(t_a + t_b),
        'A_stressed_positive_if_p_greater_than': float(s_a),
        'B_stressed_positive_if_p_less_than': float(1 - s_b),
        'stressed_hurdles_sum': float(s_a + s_b),
    }
    assert s_a > t_a and s_b > t_b
    assert (t_a < 1 - t_b) == (t_a + t_b < 1)
    assert (s_a < 1 - s_b) == (s_a + s_b < 1)
    return vals


def main():
    assert hurdle(F(1, 2)) == F(207, 400)
    assert hurdle(F(51, 100)) == F(527493, 1000000)
    a = analyze(F(45, 100), F(58, 100))
    b = analyze(F(50, 100), F(50, 100))
    assert a['A_positive_if_p_greater_than'] == 0.467325
    assert a['B_positive_if_p_less_than'] == 0.402948
    assert a['A_stressed_positive_if_p_greater_than'] == 0.477388
    assert a['B_stressed_positive_if_p_less_than'] == 0.393067
    print(json.dumps({'synthetic_45_58': a, 'synthetic_50_50': b}, indent=2))


if __name__ == '__main__':
    main()
