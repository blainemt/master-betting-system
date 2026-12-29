"""Synthetic-only sign-flip resolution and complementary log-score drill.

No data loading, database, network, or CLI. Exact calculations supplement but
never replace either frozen study's specified Monte Carlo test.
"""
import itertools
import math


def exact_two_sided(values):
    v = tuple(float(x) for x in values)
    if not v or len(v) > 20 or any(not math.isfinite(x) for x in v):
        raise ValueError('provide 1..20 finite game-level differences')
    observed = abs(sum(v))
    count = sum(abs(sum(s*x for s, x in zip(signs, v))) >= observed - 1e-12
                for signs in itertools.product((-1, 1), repeat=len(v)))
    return count / (2 ** len(v))


def log_loss(p, y):
    if not 0 < p < 1 or y not in (0, 1):
        raise ValueError('invalid binary forecast')
    return -math.log(p if y else 1-p)


def improvement(p, baseline, y):
    return log_loss(baseline, y) - log_loss(p, y)
