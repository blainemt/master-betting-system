"""Paper-only guard for underflow in the round 388 Poisson clock calculation."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_path = Path(__file__).resolve().parent.parent / 'round_388' / 'clock_math.py'
_spec = spec_from_file_location('round388_clock_math', _path)
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def p_clock_poisson(current, threshold, per_minute_rate, effective_player_minutes, team_minutes):
    """Reject a positive rate and exposure whose product rounds to zero."""
    result = _prior.p_clock_poisson(current, threshold, per_minute_rate,
                                    effective_player_minutes, team_minutes)
    if per_minute_rate > 0 and effective_player_minutes > 0 and per_minute_rate * effective_player_minutes == 0:
        raise ValueError('remaining mean outside numeric precision')
    return result
