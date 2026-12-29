"""Standalone research schedule revisions; no source or timestamp authentication."""
from datetime import date, datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from zoneinfo import ZoneInfo


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_spread = _load('spread158_159', 'round_158/spread_asof.py')


def instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def identity(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('nonempty string identity required')
    return value.strip()


def local_date(value):
    if isinstance(value, datetime):
        raise ValueError('game_date must be a date')
    if isinstance(value, str):
        value = date.fromisoformat(value)
    if not isinstance(value, date):
        raise ValueError('invalid game_date')
    return value


def features(versions, *, team, opponent, game_id, game_date, decision_at,
             league_timezone, schedule_coverage):
    team, opponent, game_id = map(identity, (team, opponent, game_id))
    if team == opponent:
        raise ValueError('same team and opponent')
    decision, day, zone = instant(decision_at), local_date(game_date), ZoneInfo(league_timezone)
    for tid in (team, opponent):
        coverage = schedule_coverage[tid]
        if local_date(coverage['start_date']) > day - timedelta(days=6) or instant(coverage['through_at']) < decision:
            raise ValueError('incomplete schedule coverage')

    latest, seen = {}, {}
    for source in versions:
        known = instant(source['known_at'])
        if known > decision:
            continue
        row = dict(source)
        event_id = identity(row['event_id'])
        deleted = row.get('deleted', False)
        if not isinstance(deleted, bool):
            raise ValueError('deleted must be boolean')
        row.update(event_id=event_id, known_at=known.isoformat(), deleted=deleted)
        key = event_id, known
        if key in seen and seen[key] != row:
            raise ValueError('conflicting schedule versions at same receipt')
        seen[key] = row
        if event_id not in latest or known > latest[event_id][0]:
            latest[event_id] = known, row

    dates = {team: set(), opponent: set()}
    for known, row in latest.values():
        if row['deleted']:
            continue
        first, second = identity(row['team_id']), identity(row['opponent_id'])
        if first == second:
            raise ValueError('duplicate event participants')
        status = row['status']
        if status not in ('scheduled', 'postponed', 'cancelled', 'final'):
            raise ValueError('unknown status')
        start = instant(row['start_at'])
        if status != 'final':
            continue
        end = instant(row['end_at'])
        if end < start or known < end or end > decision:
            raise ValueError('invalid final timing')
        event_day = start.astimezone(zone).date()
        if row['event_id'] == game_id or not day - timedelta(days=6) <= event_day < day:
            continue
        for tid in (first, second):
            if tid in dates:
                if event_day in dates[tid]:
                    raise ValueError('ambiguous same-team same-day events')
                dates[tid].add(event_day)
    return {tid: {'b2b': int(day - timedelta(days=1) in days), 'games_last_6_days': len(days)}
            for tid, days in dates.items()}


def prepare(*, schedule_versions, schedule_coverage, **inputs):
    fatigue = features(schedule_versions, team=inputs['team'], opponent=inputs['opponent'],
                       game_id=inputs['game_id'], game_date=inputs['game_date'],
                       decision_at=inputs['decision_at'], league_timezone=inputs['league_timezone'],
                       schedule_coverage=schedule_coverage)
    output = _spread.prepare(**inputs)
    output['team_features'].update(fatigue[inputs['team']])
    output['opponent_features'].update(fatigue[inputs['opponent']])
    return output
