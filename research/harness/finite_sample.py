"""Research-only fixed-cohort support under independent bounded blocks.

No NumPy/pandas, venue access, implicit filtering or operational certificates.
The algebraic bound needs a fixed design and independent blocks. This module
cannot authenticate those assumptions, original offers or selection lineage.
"""
from collections import Counter, defaultdict
import math


NONBINARY = frozenset({'pending', 'unknown', 'missing', 'missing_native_observation',
                      'not_started', 'void', 'push', 'dnp', 'fractional',
                      'conflicting', 'invalid', 'invalid_evidence'})


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    return value


def tail_support(rows, *, alpha=.05, comparisons=1, tolerance=.02, min_games=200):
    """Bound the expected hit fraction, conditional on the documented design.

    Each row needs row_id, game_id, block, p, state, y. A cohort has one
    selected contract per physical game; duplicates fail instead of selecting
    by row ID. Nonbinary rows require y=None and block the full-cohort bound.
    Block IDs are caller-declared, never selected from outcomes. The returned
    numerical_support_gate is necessary research support only; it does not
    assert valid sampling/design, individual calibration or a certificate.
    """
    if not 0 < _number(alpha, 'alpha') < 1:
        raise ValueError('alpha must be inside (0,1)')
    if type(comparisons) is not int or comparisons < 1:
        raise ValueError('comparisons must be a positive integer')
    if type(min_games) is not int or min_games < 1:
        raise ValueError('min_games must be a positive integer')
    if not 0 <= _number(tolerance, 'tolerance') < 1:
        raise ValueError('tolerance must be in [0,1)')
    rows = list(rows)
    ids, games, blocks, states = set(), set(), defaultdict(list), Counter()
    for row in rows:
        for key in ('row_id', 'game_id', 'block'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f'nonempty {key} required')
        if row['row_id'] in ids or row['game_id'] in games:
            raise ValueError('repeated row or physical game in cohort')
        ids.add(row['row_id']); games.add(row['game_id'])
        if not 0 <= _number(row.get('p'), 'p') <= 1:
            raise ValueError('p must be inside [0,1]')
        state = row.get('state')
        if not isinstance(state, str) or state not in NONBINARY | {'binary'}:
            raise ValueError('unknown settlement state')
        if 'y' not in row:
            raise ValueError('explicit y required even for unresolved rows')
        if state == 'binary':
            if _number(row['y'], 'y') not in (0, 1):
                raise ValueError('binary y must be 0 or 1')
        elif row['y'] is not None:
            raise ValueError('nonbinary row cannot carry a binary label')
        states[state] += 1
        blocks[row['block']].append(row)
    n = len(rows)
    complete = bool(n and states['binary'] == n)
    counts = sorted((key, len(value)) for key, value in blocks.items())
    sum_w2 = math.fsum((count/n)**2 for _, count in counts) if n else None
    # Difference of logs avoids alpha/comparisons underflow.
    radius = math.sqrt((math.log(comparisons)-math.log(alpha))*sum_w2/2) if n else None
    mean_p = math.fsum(r['p'] for r in rows)/n if n else None
    hit = math.fsum(r['y'] for r in rows)/n if complete else None
    lower = max(0., hit-radius) if complete else None
    support = bool(complete and n >= min_games and lower >= mean_p-tolerance)
    reasons = []
    if not n: reasons.append('empty_cohort')
    elif not complete: reasons.append('nonbinary_selected_rows')
    if n < min_games: reasons.append('insufficient_games')
    if complete and lower < mean_p-tolerance: reasons.append('block_bound_below_claim_minus_tolerance')
    state_counts = dict(sorted({'binary': states['binary'], **states}.items()))
    return dict(selected_n=n, binary_n=states['binary'], states=state_counts,
        block_n=len(blocks), block_sizes=dict(counts),
        concentration_effective_blocks=1/sum_w2 if n else None,
        alpha=alpha, comparisons=comparisons, tolerance=tolerance, min_games=min_games,
        mean_p=mean_p, full_cohort_hit_rate=hit, radius=radius,
        conditional_expected_hit_lower=lower,
        conditional_expected_gap_lower=lower-mean_p if complete else None,
        numerical_support_gate=support, reasons=reasons,
        certified=False, statistical_validity_established=False,
        assumptions=['fixed outcome-independent roster, blocks, probabilities, horizon and check family',
                     'independent blocks; arbitrary dependence within a block'],
        estimand='expected row-weighted binary hit fraction of the fixed complete cohort')
