"""Research-only lost-center on-court opportunity share; not a data authenticator."""
from datetime import datetime


def _time(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be a string')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('timestamp must include timezone')
    return parsed


def lost_share(games, absent_center_ids, issued_at):
    """Pool eligible prior chances; caller must authenticate every source and status.

    Each game contains game_id, completed_at, received_at, complete=True, and
    chances, each containing chance_id and exactly five defender IDs. Only
    chances already classified under PREREG belong here. This cannot verify
    whether chances, lineups, player statuses or the ten-game window are real.
    """
    issued = _time(issued_at)
    if not isinstance(games, list) or len(games) != 10:
        raise ValueError('exactly ten verified prior team games required')
    if not isinstance(absent_center_ids, (list, tuple, set)) or not absent_center_ids:
        raise ValueError('absent centers required')
    if any(not isinstance(p, str) or not p.strip() for p in absent_center_ids):
        raise ValueError('invalid center ID')
    absent = set(absent_center_ids)
    if len(absent) != len(absent_center_ids):
        raise ValueError('duplicate center ID')
    game_ids = set()
    chance_ids = set()
    total = exposed = 0
    for game in games:
        if not isinstance(game, dict) or game.get('complete') is not True:
            raise ValueError('game must be explicitly complete')
        gid = game.get('game_id')
        if not isinstance(gid, str) or not gid.strip() or gid in game_ids:
            raise ValueError('invalid or duplicate game ID')
        game_ids.add(gid)
        if _time(game.get('completed_at')) >= issued or _time(game.get('received_at')) > issued:
            raise ValueError('game result or source unavailable at issuance')
        chances = game.get('chances')
        if not isinstance(chances, list) or not chances:
            raise ValueError('game must have known eligible chances')
        for chance in chances:
            if not isinstance(chance, dict):
                raise ValueError('invalid chance')
            cid = chance.get('chance_id')
            key = (gid, cid) if isinstance(cid, str) else None
            if not key or not cid.strip() or key in chance_ids:
                raise ValueError('invalid or duplicate chance ID')
            chance_ids.add(key)
            lineup = chance.get('defenders')
            if (not isinstance(lineup, list) or len(lineup) != 5 or
                any(not isinstance(p, str) or not p.strip() for p in lineup) or
                len(set(lineup)) != 5):
                raise ValueError('exactly five unique defender IDs required')
            total += 1
            exposed += bool(absent.intersection(lineup))
    return {'exposed_chances': exposed, 'total_chances': total,
            'lost_share': exposed / total}
