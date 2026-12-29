"""Exact outer bounds on fill-selection economics; no exchange connectivity."""
from fractions import Fraction


def _unit(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Fraction)):
        raise ValueError('Use exact rational input')
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError('Invalid rational input') from exc
    if not 0 <= result <= 1:
        raise ValueError('Input outside [0,1]')
    return result


def bounds(rows):
    """Known-settlement fixed-cohort bounds; do not infer status from a quote.

    All input statuses are external assertions. A valid output is not evidence
    that any particular subset of paper orders could have filled simultaneously.
    """
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError('A nonempty fixed cohort is required')
    certain, possible = [], []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'status', 'payout', 'price', 'fee'}:
            raise ValueError('Malformed record')
        status = row['status']
        if status not in ('fill', 'no_fill', 'ambiguous'):
            raise ValueError('Unknown fill status')
        payoff = _unit(row['payout']) - _unit(row['price']) - _unit(row['fee'])
        if status == 'fill':
            certain.append(payoff)
        elif status == 'ambiguous':
            possible.append(payoff)
    n, base, k = len(rows), sum(certain, Fraction(0)), len(certain)
    lower = (base + sum((min(Fraction(0), r) for r in possible), Fraction(0))) / n
    upper = (base + sum((max(Fraction(0), r) for r in possible), Fraction(0))) / n

    def extrema(sequence):
        total, count, means = base, k, []
        if count:
            means.append(total / count)
        for payoff in sequence:
            total += payoff
            count += 1
            means.append(total / count)
        return means

    lows, highs = extrema(sorted(possible)), extrema(sorted(possible, reverse=True))
    return {'per_intention': (lower, upper),
            'per_fill': (min(lows), max(highs)) if lows else None,
            'zero_fill_possible': not certain,
            'n': n, 'certified_fills': k, 'ambiguous': len(possible)}
