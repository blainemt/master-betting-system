"""Research-only reconstruction of caller-supplied appearance revisions.

A source must independently prove stable IDs and complete, authentic receipt
history. This module does not fetch data, fit a model, or verify provenance.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_integrated = _load('round151_integrated_152', 'round_151/integrated_features.py')
_time = _load('round149_time_152', 'round_149/coaching_asof.py')


def select_versions(versions, *, decision_at):
    """Select known revisions globally before any player or game filtering.

    Each row requires appearance_id, known_at and an optional boolean deleted.
    A non-deleted row additionally supplies the round 103 appearance fields.
    All duplicate versions, including superseded versions, must agree exactly.
    """
    decision = _time._instant(decision_at)
    latest = {}
    seen = {}
    for original in versions:
        known = _time._instant(original['known_at'])
        if known > decision:
            continue
        appearance_id = _time._id(original['appearance_id'])
        row = dict(original)
        deleted = row.get('deleted', False)
        if not isinstance(deleted, bool):
            raise ValueError('deleted must be boolean')
        # Timestamps with different timezone spellings represent the same receipt.
        row['known_at'] = known.isoformat()
        row['appearance_id'] = appearance_id
        row['deleted'] = deleted
        key = (appearance_id, known)
        if key in seen and seen[key] != row:
            raise ValueError('conflicting appearance versions at same receipt time')
        seen[key] = row
        if appearance_id not in latest or known > latest[appearance_id][0]:
            latest[appearance_id] = (known, row)
    return [dict(row) for _, row in sorted(latest.values(), key=lambda item: item[1]['appearance_id'])
            if not row['deleted']]


def prepare(*, appearance_versions, coach_assignments, **inputs):
    """Build the existing player/coach feature contract from selected versions."""
    if 'appearances' in inputs:
        raise ValueError('supply appearance_versions, not unversioned appearances')
    appearances = select_versions(appearance_versions, decision_at=inputs['decision_at'])
    return _integrated.prepare(appearances=appearances,
                               coach_assignments=coach_assignments, **inputs)
