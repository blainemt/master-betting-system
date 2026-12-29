#!/usr/bin/env python3
"""Exact finite-sample synthetic null benchmark; no market data or network."""
from collections import defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path
import json

N = 20

def bench(price_cents):
    a = Fraction(price_cents, 100)
    fee = Fraction(7, 100) * a * (1 - a)
    cost = a + fee
    # Express both outcome magnitudes in a shared exact integer unit.
    den = cost.denominator
    lose = cost.numerator
    win = den - lose
    tail_pos = Fraction(0)
    tail_neg = Fraction(0)
    accepted = []
    rejected = []
    for k in range(N + 1):
        observed = k * win - (N - k) * lose
        count = 0
        for i in range(k + 1):
            for j in range(N - k + 1):
                signed = (2 * i - k) * win + (2 * j - (N - k)) * lose
                if abs(signed) >= abs(observed):
                    count += comb(k, i) * comb(N - k, j)
        # Independent dynamic-convolution enumeration, no closed-form combinations.
        dist = {0: 1}
        for magnitude in [win] * k + [lose] * (N - k):
            new = defaultdict(int)
            for value, frequency in dist.items():
                new[value + magnitude] += frequency
                new[value - magnitude] += frequency
            dist = new
        assert sum(dist.values()) == 2**N
        assert count == sum(freq for value, freq in dist.items() if abs(value) >= abs(observed))
        if count * 20 <= 2**N:
            rejected.append(k)
            probability = Fraction(comb(N, k)) * cost**k * (1-cost)**(N-k)
            if observed > 0:
                tail_pos += probability
            elif observed < 0:
                tail_neg += probability
            else:
                raise AssertionError('zero statistic cannot be rejected')
        else:
            accepted.append(k)
    result = tail_pos + tail_neg
    return {'ask_cents': price_cents, 'n_games': N, 'fee': float(fee),
            'break_even': float(cost), 'rejected_win_counts': rejected,
            'positive_tail_rejection': float(tail_pos), 'negative_tail_rejection': float(tail_neg),
            'rejection_probability': float(result), 'nominal_gap_pp': float((result-Fraction(1,20))*100),
            'rejection_exact_numerator': str(result.numerator), 'rejection_exact_denominator': str(result.denominator),
            'crosscheck': 'dynamic sign-sum convolution equals binomial sign enumeration for every win count'}

if __name__ == '__main__':
    out={'primary': [bench(50), bench(90)], 'stress_plus_one_cent': [bench(51), bench(91)],
         'economic_tests_scored': 0, 'primary_operating_characteristics': 2,
         'prereg_commit': 'ef0f130f4', 'outcomes_accessed': False}
    p=Path(__file__).with_name('signflip_results.json')
    p.write_text(json.dumps(out, indent=2)+'\n')
    print(json.dumps(out, indent=2))
