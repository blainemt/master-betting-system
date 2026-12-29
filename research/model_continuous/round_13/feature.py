"""Research-only aggregation of already classified possessions, never a classifier.

The caller must independently establish completeness, correct lineups, transition
labels, the ten-game window, player availability, timestamps and data custody.
"""
from datetime import datetime


def _time(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.utcoffset() is None:
        raise ValueError('timestamp must have timezone')
    return t


def _game(game, offense, defense, asof):
    if not game['id'] or game['offense'] != offense or game['defense'] != defense:
        raise ValueError('game identity mismatch')
    if not (_time(game['ended_at']) <= _time(game['received_at']) <= asof):
        raise ValueError('game must be complete and received before forecast')
    if game.get('complete') is not True or not game['possessions']:
        raise ValueError('incomplete game')
    seen = set()
    for p in game['possessions']:
        if not p['id'] or p['id'] in seen:
            raise ValueError('missing or duplicate possession')
        seen.add(p['id'])
        lineup = p['defenders']
        if len(lineup) != 5 or len(set(lineup)) != 5 or not all(lineup):
            raise ValueError('invalid defending lineup')
        if type(p['transition']) is not bool:
            raise ValueError('unknown transition label')
    return game['possessions']


def calculate(prior_game, opponent_games, player, player_team, target_opponent, asof):
    """Return uncentered fractions and product, or raise on incomplete input."""
    asof = _time(asof)
    if not player or not player_team or not target_opponent or player_team == target_opponent:
        raise ValueError('invalid target identity')
    # Prior game can have any opponent other than the target player's own team.
    previous_opponent = prior_game['offense']
    if not previous_opponent or previous_opponent == player_team:
        raise ValueError('invalid prior opponent')
    prior = _game(prior_game, previous_opponent, player_team, asof)
    on_court = [p for p in prior if player in p['defenders']]
    if len(on_court) < 20:
        raise ValueError('fewer than 20 defensive possessions')
    if len(opponent_games) != 10 or len({g['id'] for g in opponent_games}) != 10:
        raise ValueError('need ten distinct opponent games')
    all_opponent = []
    for game in opponent_games:
        if not game['defense'] or game['defense'] == target_opponent:
            raise ValueError('invalid opponent history')
        all_opponent.extend(_game(game, target_opponent, game['defense'], asof))
    player_share = sum(p['transition'] for p in on_court) / len(on_court)
    opponent_share = sum(p['transition'] for p in all_opponent) / len(all_opponent)
    return {'player_transition_share': player_share, 'opponent_transition_share': opponent_share,
            'uncentered_interaction': player_share * opponent_share}
