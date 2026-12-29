"""Research-only NCAAB inputs from caller-asserted team result revisions.

Global IDs, complete histories, receipt times and coverage need independent
verification. This module neither authenticates them nor performs data I/O.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_time = _load('r149_time155', 'round_149/coaching_asof.py')
_team = _load('r101_team155', 'round_101/team_total_adapter.py')
_player = _load('r152_player155', 'round_152/versioned_appearances.py')


def select_versions(versions, *, decision_at):
    """Resolve globally before filtering team/game; tombstones remove rows."""
    decision = _time._instant(decision_at)
    latest, seen = {}, {}
    for original in versions:
        known = _time._instant(original['known_at'])
        if known > decision:
            continue
        row = dict(original)
        ident = _time._id(row['team_result_id'])
        deleted = row.get('deleted', False)
        if not isinstance(deleted, bool):
            raise ValueError('deleted must be boolean')
        row.update(team_result_id=ident, known_at=known.isoformat(), deleted=deleted)
        key = (ident, known)
        if key in seen and seen[key] != row:
            raise ValueError('conflicting team-result versions at same receipt time')
        seen[key] = row
        if ident not in latest or known > latest[ident][0]:
            latest[ident] = known, row
    return [dict(row) for _, row in sorted(latest.values(), key=lambda item: item[1]['team_result_id'])
            if not row['deleted']]


def prepare_team(*, team_result_versions, **inputs):
    if 'games' in inputs:
        raise ValueError('supply team_result_versions, not unversioned games')
    games = select_versions(team_result_versions, decision_at=inputs['decision_at'])
    return _team.prepare(games=games, **inputs)


def prepare_player(*, team_result_versions, appearance_versions, coach_assignments, **inputs):
    if 'games' in inputs:
        raise ValueError('supply team_result_versions, not unversioned games')
    games = select_versions(team_result_versions, decision_at=inputs['decision_at'])
    return _player.prepare(games=games, appearance_versions=appearance_versions,
                           coach_assignments=coach_assignments, **inputs)
