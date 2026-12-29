"""Arithmetic-only partial identification oracle; no market data or execution."""
from decimal import Decimal
from itertools import product
import json

PAYOFFS = tuple(map(Decimal, ('-0.4', '0', '0.3')))
STATES = ('no', 'yes', 'unknown')
ALLOWED = {'no': (0,), 'yes': (1,), 'unknown': (0, 1)}


def envelope(rows):
    """Return conservative per-intention mean endpoints; None for no intentions."""
    if not rows:
        return None
    lower = upper = Decimal(0)
    for payoff, state in rows:
        values = tuple(payoff * fill for fill in ALLOWED[state])
        lower += min(values)
        upper += max(values)
    return lower / len(rows), upper / len(rows)


def brute_force(rows):
    if not rows:
        return None
    totals = [sum((p * f for (p, _), f in zip(rows, fills)), Decimal(0)) / len(rows)
              for fills in product(*(ALLOWED[state] for _, state in rows))]
    return min(totals), max(totals)


def main():
    options = tuple(product(PAYOFFS, STATES))
    counts = {}
    for length in range(5):
        count = 0
        for rows in product(options, repeat=length):
            expected, observed = brute_force(rows), envelope(rows)
            if observed != expected:
                raise AssertionError((rows, observed, expected))
            count += 1
        counts[str(length)] = count
    example = ((Decimal('0.3'), 'unknown'), (Decimal('-0.4'), 'unknown'))
    result = {'fixture_counts_by_intentions': counts,
              'total_fixtures': sum(counts.values()),
              'counterexample': {'payoffs': ['0.3', '-0.4'],
                                 'fill_states': ['unknown', 'unknown'],
                                 'per_intention_interval': [str(x) for x in envelope(example)]},
              'note': 'Synthetic arithmetic only; no quote, fill, settlement, or economic inference.'}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
