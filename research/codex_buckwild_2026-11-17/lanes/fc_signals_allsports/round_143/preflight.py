#!/usr/bin/env python3
"""Advisory checks only. Never reads files, fetches data, or grades a market."""
from datetime import datetime, timezone


def _time(value):
    if not isinstance(value, str):
        raise ValueError('missing timestamp')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if parsed.tzinfo is None:
        raise ValueError('timestamp must have timezone')
    return parsed.astimezone(timezone.utc)


def preflight(x, market, game, expected_team_ids):
    """Raise on obvious contradictions; passing is not authorization to score.

    Expected team IDs are external assertions requiring independent authentication.
    The strict final-status representation intentionally fails closed when unknown.
    """
    if not isinstance(expected_team_ids, (list, tuple)) or len(expected_team_ids) != 2:
        raise ValueError('two expected team IDs required')
    if any(not isinstance(t, str) or not t for t in expected_team_ids):
        raise ValueError('invalid expected team ID')
    if len(set(expected_team_ids)) != 2:
        raise ValueError('duplicate expected teams')
    m = market.get('market')
    if not isinstance(m, dict) or m.get('ticker') != x.get('ticker'):
        raise ValueError('market identity')
    if _time(m.get('settlement_time')) <= _time(x.get('start_utc')):
        raise ValueError('settlement not after scheduled start')
    header = game.get('header')
    if not isinstance(header, dict) or str(header.get('id')) != str(x.get('game_id')):
        raise ValueError('game identity')
    comps = header.get('competitions')
    if not isinstance(comps, list) or len(comps) != 1 or not isinstance(comps[0], dict):
        raise ValueError('competition count')
    comp = comps[0]
    status = comp.get('status')
    typ = status.get('type') if isinstance(status, dict) else None
    if not isinstance(typ, dict) or typ.get('name') != 'STATUS_FINAL' or typ.get('state') != 'post' or typ.get('completed') is not True:
        raise ValueError('normal final status not established')
    competitors = comp.get('competitors')
    if not isinstance(competitors, list) or len(competitors) != 2:
        raise ValueError('two competitors required')
    ids = []
    for competitor in competitors:
        if not isinstance(competitor, dict) or not isinstance(competitor.get('team'), dict):
            raise ValueError('team missing')
        team_id = competitor['team'].get('id')
        if not isinstance(team_id, str) or not team_id:
            raise ValueError('team ID missing')
        ids.append(team_id)
    if len(set(ids)) != 2 or set(ids) != set(expected_team_ids):
        raise ValueError('team identities mismatch')
    return True
