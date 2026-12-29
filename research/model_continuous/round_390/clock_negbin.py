"""Paper-only negative-binomial remaining-count tail; no data access."""
import math
from numbers import Real

from scipy.stats import nbinom


def _real(value, name):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    return float(value)


def _count(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')
    return value


def p_clock_negbin(current, threshold, per_minute_rate, effective_player_minutes,
                   team_minutes, shape):
    """Tail for remaining count with NB shape and mean rate * exposure.

    Shape and exposure are supplied by the caller; no rule or parameter is fitted.
    """
    _count(current, 'current')
    _count(threshold, 'threshold', 1)
    rate = _real(per_minute_rate, 'per_minute_rate')
    player = _real(effective_player_minutes, 'effective_player_minutes')
    team = _real(team_minutes, 'team_minutes')
    r = _real(shape, 'shape')
    if rate < 0 or team < 0 or not 0 <= player <= team or r <= 0:
        raise ValueError('invalid rate, exposure or shape')
    mean = rate * player
    if not math.isfinite(mean) or (mean == 0 and rate > 0 and player > 0):
        raise ValueError('remaining mean outside numeric precision')
    if current >= threshold:
        return 1.0
    if mean == 0:
        return 0.0
    ratio = mean / r
    p = 1.0 / (1.0 + ratio)
    # A rounded endpoint would silently turn a nondegenerate NB into a point mass.
    if not math.isfinite(ratio) or not 0.0 < p < 1.0:
        raise ValueError('negative-binomial parameters exceed numeric precision')
    result = float(nbinom.sf(threshold - current - 1, r, p))
    if not math.isfinite(result) or not 0 <= result <= 1:
        raise ValueError('invalid negative-binomial tail')
    return result
