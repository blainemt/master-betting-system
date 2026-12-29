"""Synthetic paper-only YES ladder settlement consistency check."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location('round411_sequence_guard', Path(__file__).resolve().parent.parent / 'round_411' / 'sequence_guard.py')
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def guarded_scores(rows, *, bootstrap_draws=0, seed=0):
    """Flag contradictory YES settlements by exact player, game and stat.

    The caller must establish common settlement semantics and authenticate IDs.
    Rejections require adjudication of source corrections and identity; aliases,
    custody, timing, pushes and outcomes cannot be authenticated here.
    """
    result = _prior.guarded_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
    groups = {}
    for row in rows:
        player = _prior._prior._id(row.get('player_id'), 'player_id')
        key = (row['game'], row['sport'], player, row['market'])
        wins, losses = groups.setdefault(key, ([], []))
        (wins if row['y'] == 1 else losses).append(row['threshold'])
    for wins, losses in groups.values():
        if wins and losses and max(wins) >= min(losses):
            raise ValueError('contradictory YES ladder settlements')
    return result
