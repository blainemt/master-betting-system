"""Offline synthetic guard; identity and temporal provenance remain external."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round397_guard', Path(__file__).resolve().parent.parent / 'round_397' / 'game_identity_guard.py')
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def _id(value, name):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f'{name} must be a nonempty canonical string')
    return value


def guarded_scores(rows, *, bootstrap_draws=0, seed=0):
    """Validate one batch before scoring; callers must authenticate identifiers.

    Exact-ID comparison cannot detect aliases or overlaps with earlier batches.
    A reached count is rejected if predictions or outcome contradict the frozen
    YES-side rule; data corrections need adjudication outside this helper.
    """
    _prior._prior._reliability.reliability(rows)
    seen, legs = set(), {}
    for row in rows:
        observation = _id(row.get('observation_id'), 'observation_id')
        leg = _id(row.get('leg_id'), 'leg_id')
        if observation in seen:
            raise ValueError('duplicate observation_id')
        seen.add(observation)
        threshold = row.get('threshold')
        if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 1:
            raise ValueError('threshold must be a positive integer')
        identity = (row['game'], row['sport'], row['market'], threshold, row['y'])
        if leg in legs and legs[leg] != identity:
            raise ValueError('inconsistent leg identity or outcome')
        legs[leg] = identity
        if row['current'] >= threshold and (row['clock'] != 1 or row['ignore'] != 1 or row['y'] != 1):
            raise ValueError('reached threshold contradicts prediction or outcome')
    return _prior.guarded_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
