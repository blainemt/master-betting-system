"""Standalone research spread inputs; historical provenance is caller-asserted."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_results = _load('r155_results_158', 'round_155/versioned_team_results.py')
_spread = _load('r102_spread_158', 'round_102/spread_adapter.py')
_coach = _load('r149_coach_158', 'round_149/coaching_asof.py')


def prepare(*, team_result_versions, coach_assignments, **inputs):
    """Resolve result and coach revisions as of decision, then build spread inputs.

    IDs, timestamps and completeness must be authenticated independently.
    This function performs no I/O, training, scoring, or placement.
    """
    if 'games' in inputs or 'coaches' in inputs:
        raise ValueError('supply versioned results and coaching assignments only')
    games = _results.select_versions(team_result_versions, decision_at=inputs['decision_at'])
    output = _spread.prepare(games=games, coaches=[], **inputs)
    for key in ('team_features', 'opponent_features'):
        output[key].pop('coach_id', None)
    output['team_coaching'] = _coach.coach_tenure(
        coach_assignments, team_id=inputs['team'], decision_at=inputs['decision_at'])
    output['opponent_coaching'] = _coach.coach_tenure(
        coach_assignments, team_id=inputs['opponent'], decision_at=inputs['decision_at'])
    return output
