"""Pregame college features; caller-supplied coverage is not authentication."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_player = _load('r103_points', 'round_103/player_points_adapter.py')
_coach = _load('r104_coach', 'round_104/coaching_tenure.py')


def prepare(*, coach_assignments, **player_inputs):
    """Assemble prior-only points proxies with versioned coach information.

    Historical observations supplied under `coaches` are deliberately ignored:
    a last-known identity is not evidence of the current assignment. A coach
    assignment's source and coverage still require independent authentication.
    """
    args = dict(player_inputs)
    args['coaches'] = []
    result = _player.prepare(**args)
    coach = _coach.coach_tenure(coach_assignments, team_id=result['team'],
                                 decision_at=result['decision_at'])
    # The unversioned field has no valid coverage semantics; remove it.
    result['team_features'].pop('coach_id', None)
    result['coaching'] = coach
    return result
