#!/usr/bin/env python3
"""Synthetic-only sensitivity of fill-uncertain intention P&L, not an EV estimator."""
from decimal import Decimal
from fractions import Fraction
from itertools import product

ZERO = Decimal('0')


def threshold(base, positive):
    """Return exact infimum and whether that point itself is strictly positive."""
    if positive < 0:
        raise ValueError('positive payoff sum cannot be negative')
    if base > 0:
        return Fraction(0), True
    if positive == 0 or base + positive <= 0:
        return None, False
    return Fraction(-base) / Fraction(positive), False


def analyze(rows):
    if not rows:
        return None
    certified = ZERO
    upside = ZERO
    downside = ZERO
    for payoff, state in rows:
        if not isinstance(payoff, Decimal) or not payoff.is_finite():
            raise ValueError('payoff must be finite Decimal')
        if state == 'certified':
            certified += payoff
        elif state == 'ambiguous':
            upside += max(payoff, ZERO)
            downside += min(payoff, ZERO)
        elif state != 'no-fill':
            raise ValueError('unknown fill state')
    count = Decimal(len(rows))
    return {'lower': (certified + downside) / count,
            'upper': (certified + upside) / count,
            'favorable_threshold': threshold(certified, upside),
            'unfavorable_threshold': threshold(certified + downside, upside)}


def oracle(rows):
    values = []
    unknown = sum(state == 'ambiguous' for _, state in rows)
    for fills in product((0, 1), repeat=unknown):
        it = iter(fills)
        total = ZERO
        for payoff, state in rows:
            if state == 'certified' or (state == 'ambiguous' and next(it)):
                total += payoff
        values.append(total / Decimal(len(rows)))
    return min(values), max(values)


def main():
    atoms = list(product(map(Decimal, ('-0.4', '0', '0.3')),
                         ('certified', 'no-fill', 'ambiguous')))
    assert analyze([]) is None
    cases = 0
    for n in range(1, 5):
        for rows in product(atoms, repeat=n):
            got = analyze(rows)
            assert (got['lower'], got['upper']) == oracle(rows)
            c = sum((Fraction(x) for x, s in rows if s == 'certified'), Fraction(0))
            p = sum((Fraction(x) for x, s in rows if s == 'ambiguous' and x > 0), Fraction(0))
            m = sum((Fraction(x) for x, s in rows if s == 'ambiguous' and x < 0), Fraction(0))
            for label, b in (('favorable_threshold', c), ('unfavorable_threshold', c + m)):
                t, included = got[label]
                for test_t in (Fraction(0), Fraction(1, 2), Fraction(1)):
                    predicted = t is not None and (test_t > t or (test_t == t and included))
                    assert predicted == (b + test_t * p > 0)
                if t is not None:
                    assert (b + t * p > 0) == included
            cases += 1
    assert threshold(Decimal('-0.3'), Decimal('0.3')) == (None, False)
    assert threshold(Decimal('0.1'), Decimal('0')) == (Fraction(0), True)
    assert threshold(Decimal('0'), Decimal('0')) == (None, False)
    assert threshold(Decimal('0'), Decimal('0.3')) == (Fraction(0), False)
    print(f'PASS: {cases} nonempty vectors; exhaustive binary fill assignments and exact threshold boundaries; 1 empty case')


if __name__ == '__main__':
    main()
