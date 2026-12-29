"""Synthetic-only R139 scenario integrity challenge. No cohort or network input.

This is a formula guard, not a settlement grader, authentication system, or
permission to access sealed outcomes. It deliberately accepts in-memory fixtures
only and never reads a frozen cohort.
"""
import math

SIGNS = (-0.08, 0.08)
SLOTS = ('-0.08_YES', '-0.08_NO', '+0.08_YES', '+0.08_NO')


def scenario(mid, count, coefficient):
    logit = math.log(mid) - math.log1p(-mid)
    return 1 / (1 + math.exp(-(logit + coefficient * count)))


def check_formula(row):
    """Check R139's four probabilities given a supplied mid and exposure.

    Does NOT authenticate exposure, market identity, prices, size, timing,
    rules, settlement, or provenance. Numeric tolerance is absolute.
    """
    mid, count = row['mid'], row['exposure']
    if not isinstance(mid, (float, int)) or isinstance(mid, bool) or not math.isfinite(mid) or not 0 < mid < 1:
        raise ValueError('bad midpoint')
    if type(count) is not int or count not in (1, 2):
        raise ValueError('bad exposure')
    scenarios = row['scenarios']
    if set(scenarios) != set(SLOTS):
        raise ValueError('wrong slot family')
    for coeff in SIGNS:
        p_yes = scenario(mid, count, coeff)
        for side, expected in (('YES', p_yes), ('NO', 1 - p_yes)):
            key = f'{coeff:+.2f}_{side}'
            actual = scenarios[key]['p']
            if (not isinstance(actual, (float, int)) or isinstance(actual, bool)
                    or not math.isfinite(actual) or abs(actual - expected) > 1e-12):
                raise ValueError(f'formula mismatch: {key}')
    return True


def fixture():
    """Entirely invented numbers, not an actual game or market."""
    result = {'ticker':'synthetic', 'game':'fake-game', 'mid':0.5, 'exposure':1, 'scenarios':{}}
    for c in SIGNS:
        p = scenario(result['mid'], result['exposure'], c)
        result['scenarios'][f'{c:+.2f}_YES'] = {'p':p, 'ask':0.53}
        result['scenarios'][f'{c:+.2f}_NO'] = {'p':1-p, 'ask':0.53}
    return result
