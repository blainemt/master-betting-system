"""Paper-only identity consistency flag for a batch of clock observations."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_spec = spec_from_file_location(
    'round412_ladder_guard', Path(__file__).resolve().parent.parent / 'round_412' / 'ladder_guard.py'
)
_prior = module_from_spec(_spec)
_spec.loader.exec_module(_prior)


def guarded_scores(rows, *, bootstrap_draws=0, seed=0):
    """Reject an exact leg ID paired with different exact player IDs.

    Exact IDs, timing, contract rules and settlements must be independently
    authenticated. Aliases and cross-batch reuse are not detected. A rejection
    requires source adjudication; it does not prove a real data error.
    """
    result = _prior.guarded_scores(rows, bootstrap_draws=bootstrap_draws, seed=seed)
    players_by_leg = {}
    for row in rows:
        leg, player = row['leg_id'], row['player_id']
        if leg in players_by_leg and players_by_leg[leg] != player:
            raise ValueError('inconsistent player identity for leg_id')
        players_by_leg[leg] = player
    return result
