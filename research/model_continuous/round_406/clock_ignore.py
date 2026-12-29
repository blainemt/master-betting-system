"""Offline paper-only correction to the frozen clock-ignoring rule.

The caller must authenticate the snapshot, PMF, quote and outcome. No source or
production code is changed here. A model assigning zero probability to an
already-observed count is a model/data contradiction, not evidence of calibration.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_path = Path(__file__).resolve().parent.parent / 'round_388' / 'clock_math.py'
_spec = spec_from_file_location('round388_clock_math', _path)
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def p_ignore(pmf, current, threshold):
    """Apply the already-achieved branch before conditioning on PMF support.

    Keep input and PMF validation, and retain the prior zero-denominator error
    when the threshold has not yet been achieved. Only the known-achieved
    branch differs from round 388.
    """
    _prior._count(current, 'current')
    _prior._count(threshold, 'threshold', 1)
    if current >= threshold:
        _prior.p_ignore(pmf, 0, 1)  # Validate the complete PMF before returning.
        return 1.0
    return _prior.p_ignore(pmf, current, threshold)
