"""Research-only, caller-asserted as-of coaching tenure; no data I/O."""
from datetime import datetime, timezone


def _timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def _id(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('nonempty string identifier required')
    return value.strip()


def coach_tenure(rows, *, team_id, decision_at):
    """Return eligible head coach and elapsed days, or None.

    Source coverage is a caller assertion, not independent proof of an
    assignment. Each record is a version of a stable assignment ID. Interval
    end is exclusive, decision-time coverage inclusive. Only versions known
    by the decision may affect its result.
    """
    team = _id(team_id)
    decision = _timestamp(decision_at)
    latest = {}
    for raw in rows:
        if _id(raw['team_id']) != team:
            continue
        known = _timestamp(raw['known_at'])
        if known > decision:
            continue
        assignment = _id(raw['assignment_id'])
        coach = _id(raw['coach_id'])
        start = _timestamp(raw['effective_start'])
        end = None if raw['effective_end'] is None else _timestamp(raw['effective_end'])
        coverage = _timestamp(raw['coverage_through'])
        if end is not None and end <= start:
            raise ValueError('invalid effective interval')
        if coverage < known:
            raise ValueError('coverage cannot precede receipt')
        record = (known, coach, start, end, coverage)
        previous = latest.get(assignment)
        if previous is None or known > previous[0]:
            latest[assignment] = record
        elif known == previous[0] and record != previous:
            raise ValueError('conflicting versions at same known_at')
    active = []
    for assignment, (known, coach, start, end, coverage) in latest.items():
        if start <= decision and (end is None or decision < end):
            active.append((assignment, known, coach, start, coverage))
    if len(active) > 1:
        raise ValueError('ambiguous active assignments')
    if not active or active[0][4] < decision:
        return None
    assignment, known, coach, start, coverage = active[0]
    return {'assignment_id': assignment, 'coach_id': coach,
            'tenure_days': (decision - start).total_seconds() / 86400,
            'known_at': known.isoformat(), 'coverage_through': coverage.isoformat()}
