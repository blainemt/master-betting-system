"""Research-only coach assignment selection; input provenance is caller-asserted.

Assignment IDs must be globally stable across team corrections. This adapter
is not connected to any model, and it cannot authenticate source coverage.
"""
from datetime import datetime, timezone


def _instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def _id(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('nonempty string identifier required')
    return value.strip()


def coach_tenure(rows, *, team_id, decision_at):
    decision = _instant(decision_at)
    team_id = _id(team_id)
    latest = {}
    seen_versions = {}
    for row in rows:
        known = _instant(row['known_at'])
        if known > decision:
            continue
        assignment = _id(row['assignment_id'])
        team = _id(row['team_id'])
        coach = _id(row['coach_id'])
        start = _instant(row['effective_start'])
        end = None if row['effective_end'] is None else _instant(row['effective_end'])
        coverage = _instant(row['coverage_through'])
        if end is not None and end <= start:
            raise ValueError('invalid effective interval')
        if coverage < known:
            raise ValueError('coverage cannot precede receipt')
        version = (known, team, coach, start, end, coverage)
        version_key = (assignment, known)
        if version_key in seen_versions and seen_versions[version_key] != version:
            raise ValueError('conflicting versions at same known_at')
        seen_versions[version_key] = version
        previous = latest.get(assignment)
        if previous is None or known > previous[0]:
            latest[assignment] = version
    active = [(key, *version) for key, version in latest.items()
              if version[1] == team_id and version[3] <= decision
              and (version[4] is None or decision < version[4])]
    if len(active) > 1:
        raise ValueError('ambiguous active assignments')
    if not active or active[0][6] < decision:
        return None
    assignment, known, team, coach, start, end, coverage = active[0]
    return {'assignment_id': assignment, 'coach_id': coach,
            'tenure_days': (decision - start).total_seconds() / 86400,
            'known_at': known.isoformat(), 'coverage_through': coverage.isoformat()}
