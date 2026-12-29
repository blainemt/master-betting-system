"""Exact sign-flip resolution drill for invented game contributions only.

No cohort, settlement, database, network, or command-line input. This is not
permission to score frozen outcomes and does not establish an economic edge.
"""
from fractions import Fraction
from itertools import product


def exact_two_sided(contributions):
    """Enumerate |mean signed difference| >= observed; exact arithmetic.

    Valid inference requires the relevant sign-symmetry/exchangeability
    assumption; this function only computes its reference distribution.
    """
    values = tuple(Fraction(x) for x in contributions)
    if not values:
        raise ValueError('at least one game required')
    observed = abs(sum(values))
    hits = sum(abs(sum(s * x for s, x in zip(signs, values))) >= observed
               for signs in product((-1, 1), repeat=len(values)))
    return Fraction(hits, 2 ** len(values))


def adjusted(p_values):
    """BH/BY adjusted p-values, preserving input order, exactly."""
    p = [Fraction(x) for x in p_values]
    if not p or any(x < 0 or x > 1 for x in p):
        raise ValueError('invalid p-values')
    n = len(p)
    harmonic = sum((Fraction(1, i) for i in range(1, n + 1)), Fraction(0))
    ranked = sorted(range(n), key=p.__getitem__)
    bh = [Fraction(1)] * n
    by = [Fraction(1)] * n
    prev_bh = prev_by = Fraction(1)
    for pos in range(n - 1, -1, -1):
        i = ranked[pos]
        unadjusted = p[i] * n / (pos + 1)
        prev_bh = min(prev_bh, unadjusted)
        prev_by = min(prev_by, unadjusted * harmonic)
        bh[i], by[i] = prev_bh, prev_by
    return bh, by


def main():
    for n in (1, 2, 5, 6, 7):
        p = exact_two_sided([1] * n)
        bh, by = adjusted([p] * 4)
        print(f'{n} games: exact p={p} ({float(p):.6f}), '
              f'best-case four-slot BH={float(bh[0]):.6f}, '
              f'BY={float(by[0]):.6f}')


if __name__ == '__main__':
    main()
