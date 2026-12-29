"""Offline paper primitives. No data access, rule selection, or production wiring."""
import math
from numbers import Real

from scipy.stats import poisson


def _real(value, name):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    return float(value)


def _count(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')
    return value


def remaining_team_minutes(sport, period, seconds_left):
    """Regulation time remaining, or current NBA overtime time once in OT."""
    period = _count(period, 'period', 1)
    seconds = _real(seconds_left, 'seconds_left')
    if sport == 'NBA':
        if period <= 4:
            period_minutes, later_minutes = 12, 12 * (4 - period)
        else:
            period_minutes, later_minutes = 5, 0
    elif sport == 'NFL' and period <= 4:
        period_minutes, later_minutes = 15, 15 * (4 - period)
    else:
        raise ValueError('unsupported sport or period')
    if not 0 <= seconds <= 60 * period_minutes:
        raise ValueError('clock outside period')
    return later_minutes + seconds / 60


def p_ignore(pmf, current, threshold):
    """P_pre(X >= threshold | X >= current), with a complete finite PMF."""
    _count(current, 'current')
    _count(threshold, 'threshold', 1)
    if not isinstance(pmf, (list, tuple)) or not pmf:
        raise ValueError('pmf must be a nonempty list or tuple')
    probs = [_real(p, 'pmf probability') for p in pmf]
    if any(p < 0 or p > 1 for p in probs) or not math.isclose(math.fsum(probs), 1.0, rel_tol=0, abs_tol=1e-10):
        raise ValueError('invalid or incomplete pmf')
    denom = math.fsum(probs[current:])
    if denom <= 0:
        raise ValueError('zero probability conditioning event')
    if current >= threshold:
        return 1.0
    return math.fsum(probs[threshold:]) / denom


def p_clock_poisson(current, threshold, per_minute_rate, effective_player_minutes, team_minutes):
    """Poisson remaining-count tail; the caller supplies the frozen exposure rule."""
    _count(current, 'current')
    _count(threshold, 'threshold', 1)
    rate = _real(per_minute_rate, 'per_minute_rate')
    player = _real(effective_player_minutes, 'effective_player_minutes')
    team = _real(team_minutes, 'team_minutes')
    if rate < 0 or team < 0 or not 0 <= player <= team:
        raise ValueError('invalid rate or exposure')
    mean = rate * player
    if not math.isfinite(mean):
        raise ValueError('nonfinite remaining mean')
    if current >= threshold:
        return 1.0
    return float(poisson.sf(threshold - current - 1, mean))
