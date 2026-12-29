"""Research-only route-overlap arithmetic. Not a source or custody verifier."""
from datetime import datetime, timezone
import math


def _instant(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be an ISO string')
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if stamp.utcoffset() is None:
        raise ValueError('timestamp needs a timezone')
    return stamp.astimezone(timezone.utc)


def mean_overlap(games, receiver_a, receiver_b, issued_at):
    """Equal-game mean of both-ran/either-ran; unknown fields fail closed.

    Caller must establish complete pass-play enumeration, the previous-five-team-
    games window, source authenticity, participation, roster mapping and custody.
    Declared receipt/end times are checked but not independently authenticated.
    Eligible games must contain both confirmed active players and nonzero either
    routes. Any malformed or ineligible supplied game rejects the entire batch.
    """
    if not isinstance(receiver_a, str) or not receiver_a or not isinstance(receiver_b, str) or not receiver_b or receiver_a == receiver_b:
        raise ValueError('two distinct receiver IDs required')
    if not isinstance(games, list) or not 3 <= len(games) <= 5:
        raise ValueError('three to five eligible prior games required')
    issued = _instant(issued_at)
    seen_games = set()
    ratios = []
    for game in games:
        if not isinstance(game, dict):
            raise ValueError('invalid game')
        game_id = game.get('game_id')
        if not isinstance(game_id, str) or not game_id or game_id in seen_games:
            raise ValueError('missing or duplicate game ID')
        seen_games.add(game_id)
        ended = _instant(game.get('ended_at'))
        received = _instant(game.get('received_at'))
        if ended >= issued or received < ended or received > issued:
            raise ValueError('invalid game/receipt chronology')
        active = game.get('active')
        if not isinstance(active, dict) or active.get(receiver_a) is not True or active.get(receiver_b) is not True:
            raise ValueError('both players must be confirmed active')
        plays = game.get('pass_plays')
        if not isinstance(plays, list) or not plays:
            raise ValueError('pass plays required')
        both = either = 0
        seen_plays = set()
        for play in plays:
            if not isinstance(play, dict):
                raise ValueError('invalid play')
            pid = play.get('play_id')
            if not isinstance(pid, str) or not pid or pid in seen_plays:
                raise ValueError('missing or duplicate play ID')
            seen_plays.add(pid)
            routes = play.get('routes')
            if not isinstance(routes, dict) or type(routes.get(receiver_a)) is not bool or type(routes.get(receiver_b)) is not bool:
                raise ValueError('both route indicators must be known booleans')
            a, b = routes[receiver_a], routes[receiver_b]
            both += a and b
            either += a or b
        if not either:
            raise ValueError('no routes for either receiver')
        ratios.append(both / either)
    return math.fsum(ratios) / len(ratios)
