"""Offline clock scoring guard; identity authentication remains the caller's job."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round396_stratified_scores', Path(__file__).resolve().parent.parent / 'round_396' / 'stratified_scores.py')
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def guarded_scores(rows, *, bootstrap_draws=0, seed=0):
    """Reject game strings shared across sports, then use the existing scorer.

    This does not authenticate game identities, detect collisions within a
    sport, or resolve different strings referring to the same game. It does
    not establish timestamps, custody, exposure, or settlement.
    """
    _prior._reliability.reliability(rows)
    sports_by_game = {}
    for row in rows:
        sports_by_game.setdefault(row['game'], set()).add(row['sport'])
    if any(len(sports) > 1 for sports in sports_by_game.values()):
        raise ValueError('game identifier is shared across sports')
    return _prior.stratified_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
