"""Research-only NCAAB player inputs with globally versioned coach assignments.

Input coverage and historical provenance are caller assertions; this module
is not connected to a forecast logger, fitted model or production service.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_player = _load('r103_points_151', 'round_103/player_points_adapter.py')
_coach = _load('r149_coach_151', 'round_149/coaching_asof.py')


def prepare(*, coach_assignments, **player_inputs):
    """Assemble the existing player inputs and a corrected as-of coach.

    Unversioned coach observations are deliberately ignored: their presence
    does not establish an active assignment at the decision timestamp.
    """
    args = dict(player_inputs)
    args['coaches'] = []
    result = _player.prepare(**args)
    coach = _coach.coach_tenure(coach_assignments, team_id=result['team'],
                                decision_at=result['decision_at'])
    result['team_features'].pop('coach_id', None)
    result['coaching'] = coach
    return result
