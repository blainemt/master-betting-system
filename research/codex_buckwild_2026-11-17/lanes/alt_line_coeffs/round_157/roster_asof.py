"""Research-only roster revision selector; source history is caller-asserted."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_time = _load('r149_time157', 'round_149/coaching_asof.py')
_integrated = _load('r155_team157', 'round_155/versioned_team_results.py')


def select_assignment(versions, *, player_id, team_id, decision_at):
    """Return exactly one current roster assertion, or fail closed.

    Resolve revisions globally before filtering; callers must independently
    authenticate IDs, coverage and receipt/effective timestamps.
    """
    decision = _time._instant(decision_at)
    player = _time._id(player_id)
    team = _time._id(team_id)
    latest, seen = {}, {}
    for original in versions:
        known = _time._instant(original['known_at'])
        if known > decision:
            continue
        ident = _time._id(original['assignment_id'])
        deleted = original.get('deleted', False)
        if not isinstance(deleted, bool):
            raise ValueError('deleted must be boolean')
        row = dict(original)
        row.update(assignment_id=ident, known_at=known.isoformat(), deleted=deleted)
        if not deleted:
            row['player_id'] = _time._id(original['player_id'])
            row['team_id'] = _time._id(original['team_id'])
            start = _time._instant(original['effective_from'])
            end = None if original.get('effective_until') is None else _time._instant(original['effective_until'])
            if end is not None and end <= start:
                raise ValueError('invalid effective interval')
            row['effective_from'] = start.isoformat()
            row['effective_until'] = None if end is None else end.isoformat()
        key = (ident, known)
        if key in seen and seen[key] != row:
            raise ValueError('conflicting roster versions at same receipt time')
        seen[key] = row
        if ident not in latest or known > latest[ident][0]:
            latest[ident] = known, row
    active = []
    for _, row in latest.values():
        if row['deleted'] or row['player_id'] != player:
            continue
        start = _time._instant(row['effective_from'])
        end = None if row['effective_until'] is None else _time._instant(row['effective_until'])
        if start <= decision and (end is None or decision < end):
            active.append(row)
    if len(active) != 1:
        raise ValueError('expected exactly one active roster assignment')
    if active[0]['team_id'] != team:
        raise ValueError('active roster assignment belongs to another team')
    return dict(active[0])


def prepare_player(*, roster_versions, **inputs):
    if 'player_assignment' in inputs:
        raise ValueError('supply roster_versions, not unversioned player_assignment')
    assignment = select_assignment(roster_versions, player_id=inputs['player_id'],
                                   team_id=inputs['team'], decision_at=inputs['decision_at'])
    return _integrated.prepare_player(player_assignment=assignment, **inputs)
