"""Deterministic exact exhaustive subset oracle for the preregistered drill."""
from fractions import Fraction
from itertools import combinations
import copy
import json
import random
from pathlib import Path
from bounds import bounds


def row(status, payout, price='1/2', fee='0'):
    return dict(status=status, payout=payout, price=price, fee=fee)


def oracle(rows, allowed=None):
    mandatory = [Fraction(x['payout']) - Fraction(x['price']) - Fraction(x['fee'])
                 for x in rows if x['status'] == 'fill']
    uncertain = [Fraction(x['payout']) - Fraction(x['price']) - Fraction(x['fee'])
                 for x in rows if x['status'] == 'ambiguous']
    nets, means = [], []
    for size in range(len(uncertain) + 1):
        for ids in combinations(range(len(uncertain)), size):
            if allowed is not None and not allowed(ids):
                continue
            selected = mandatory + [uncertain[i] for i in ids]
            total = sum(selected, Fraction(0))
            nets.append(total / len(rows))
            if selected:
                means.append(total / len(selected))
    return ((min(nets), max(nets)), (min(means), max(means)) if means else None)


def check(rows):
    original = copy.deepcopy(rows)
    result = bounds(rows)
    expected = oracle(rows)
    assert (result['per_intention'], result['per_fill']) == expected
    assert rows == original
    assert result['zero_fill_possible'] == all(x['status'] != 'fill' for x in rows)
    assert bounds(list(reversed(rows))) == result


def main():
    fixtures = [
        [row('fill', '1'), row('fill', '0')],
        [row('ambiguous', '1'), row('ambiguous', '0')],
        [row('no_fill', '1')],
        [row('ambiguous', '1/2')],
        [row('fill', '1'), row('ambiguous', '1'), row('ambiguous', '1')],
        [row('fill', '1/3', '2/5', '1/100'), row('ambiguous', '2/3', '1/4', '3/100')],
        [row('fill', '0'), row('no_fill', '1'), row('ambiguous', '1')],
        # A censored noncrossing receives ambiguous status, not no_fill.
        [row('ambiguous', '0'), row('no_fill', '0')],
        [row('fill', '1', '1/10'), row('ambiguous', '0', '9/10'), row('ambiguous', '1', '1/10')],
    ]
    for case in fixtures:
        check(case)
    no_fill = bounds(fixtures[2])
    assert no_fill['per_fill'] is None and no_fill['zero_fill_possible']
    assert bounds(fixtures[7])['per_intention'] == (Fraction(-1, 4), Fraction(0))
    # Feasible shared capacity permits at most one of these two losing fills.
    shared = [row('ambiguous', '0'), row('ambiguous', '0')]
    unrestricted = bounds(shared)['per_intention']
    restricted, _ = oracle(shared, lambda ids: len(ids) <= 1)
    assert unrestricted == (Fraction(-1, 2), Fraction(0))
    assert restricted == (Fraction(-1, 4), Fraction(0))
    assert unrestricted[0] < restricted[0] and unrestricted[1] >= restricted[1]

    invalid = [[], [row('?', '1')], [row('fill', None)], [row('fill', 'nan')],
               [row('fill', 'inf')], [row('fill', '-1')], [row('fill', '2')],
               [row('fill', '1', '-1')], [row('fill', '1', '1/2', '2')],
               [row('fill', True)], [row('fill', 0.5)], [dict(status='fill')],
               [row('fill', '1', '0/0')], [None]]
    for case in invalid:
        try:
            bounds(case)
        except ValueError:
            pass
        else:
            raise AssertionError(f'Invalid input accepted: {case!r}')

    rng = random.Random(134134)
    values = ['0', '1/4', '1/2', '3/4', '1']
    for _ in range(10_000):
        sample = [row(rng.choice(['fill', 'no_fill', 'ambiguous']),
                      rng.choice(values), rng.choice(values), rng.choice(['0', '1/100', '1/20']))
                  for _ in range(rng.randint(1, 9))]
        check(sample)
    results = dict(named_fixtures_passed=len(fixtures), invalid_cases_rejected=len(invalid),
                   randomized_batches_passed=10_000, seed=134134,
                   shared_capacity_fixture='outer envelope strictly wider',
                   economic_tests=0, planned_economic_cells=32)
    Path(__file__).with_name('test_results.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(results, sort_keys=True))


if __name__ == '__main__':
    main()
