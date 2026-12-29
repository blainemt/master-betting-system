#!/usr/bin/env python3
"""Fixed-k exact one-sided bounds; no market or outcome inputs."""
import json
import math
from scipy.stats import binom, beta

ALPHA = 0.05

def survival(n, k, p):
    # Sum P[X < k] by recurrence. All chosen tails are far from cancellation.
    term = math.exp(n * math.log1p(-p))
    terms = [term]
    for j in range(1, k):
        term *= (n - j + 1) / j * p / (1 - p)
        terms.append(term)
    return 1 - math.fsum(terms)

def largest_significant_n(k, p):
    lo, hi = k, k
    assert survival(lo, k, p) < ALPHA
    while survival(hi, k, p) < ALPHA:
        hi *= 2
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if survival(mid, k, p) < ALPHA:
            lo = mid
        else:
            hi = mid
    return lo

out = {'alpha_one_sided': ALPHA, 'assumptions': 'independent identically distributed binary tickets; fixed gross payout; no costs', 'multiples': {}}
for multiple in (750, 1000):
    p = 1 / multiple
    rows = []
    for k in (1, 2, 3, 5, 10):
        n = largest_significant_n(k, p)
        tail = survival(n, k, p)
        next_tail = survival(n + 1, k, p)
        lower = beta.ppf(ALPHA, k, n-k+1)
        lower_next = beta.ppf(ALPHA, k, n-k+2)
        assert abs(tail - binom.sf(k-1, n, p)) < 1e-11
        assert abs(next_tail - binom.sf(k-1, n+1, p)) < 1e-11
        assert tail < ALPHA <= next_tail and lower > p >= lower_next
        rows.append({'hits': k, 'largest_n': n, 'losses': n-k, 'null_tail_at_n': tail, 'null_tail_at_n_plus_1': next_tail, 'cp_lower_at_n': lower})
    at_least_one = math.ceil(math.log(ALPHA) / math.log1p(-p))
    assert 1 - (1-p)**at_least_one >= .95
    assert 1 - (1-p)**(at_least_one-1) < .95
    out['multiples'][str(multiple)] = {'fair_p': p, 'fixed_hits': rows, 'n_for_95pct_at_least_one_fair_hit': at_least_one}
out['zero_hits_n_1000_upper_one_sided_95pct'] = -math.expm1(math.log(ALPHA)/1000)
assert abs(out['zero_hits_n_1000_upper_one_sided_95pct'] - beta.ppf(.95, 1, 1000)) < 1e-12
print(json.dumps(out, indent=2, sort_keys=True))
