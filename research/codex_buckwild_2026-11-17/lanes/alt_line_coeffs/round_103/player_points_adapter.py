"""Caller-asserted pregame NCAAB player-points proxy; no data I/O or grading."""
from datetime import timedelta
from importlib.util import module_from_spec, spec_from_file_location
from math import erfc, isfinite, sqrt
from pathlib import Path
from statistics import mean, stdev
from zoneinfo import ZoneInfo


def _load(name, relative):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent.parent / relative)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_player = _load('round91_player', 'round_91/player_features.py')
_team = _load('round101_team', 'round_101/team_total_adapter.py')


def prepare(*, appearances, player_coverage, player_assignment, games, coaches,
            team_coverage, player_id, game_id, team, opponent, game_date,
            decision_at, tip_at, league_timezone, line):
    """Build pregame inputs from independently authenticated caller assertions.

    Appearance rows include player_id, game_id, team_id, game_date, end_at,
    known_at, points and positive minutes. player_coverage asserts complete
    appearance results from start_date through through_at; assignment asserts
    player_id, team_id and known_at. Neither is independently authenticated.
    """
    player_id, team = _player._id(player_id), _player._id(team)
    game_id = _player._id(game_id)
    day, decision, tip = (_team.league_date(game_date),
                          _team.timestamp(decision_at), _team.timestamp(tip_at))
    zone = ZoneInfo(league_timezone)
    if decision >= tip or tip.astimezone(zone).date() != day:
        raise ValueError('invalid decision or target date')
    if (_player._id(player_assignment['player_id']) != player_id
            or _player._id(player_assignment['team_id']) != team
            or _team.timestamp(player_assignment['known_at']) > decision):
        raise ValueError('player assignment must be known by decision')
    start = _team.league_date(player_coverage['start_date'])
    if start > day - timedelta(days=90) or _team.timestamp(player_coverage['through_at']) < decision:
        raise ValueError('insufficient declared player coverage')
    if isinstance(line, bool):
        raise ValueError('line must be a nonnegative half-integer')
    line = float(line)
    if not isfinite(line) or line < 0 or abs(line * 2 - round(line * 2)) > 1e-9 or round(line * 2) % 2 != 1:
        raise ValueError('line must be a nonnegative half-integer')
    eligible = []
    for row in appearances:
        if _player._id(row['player_id']) != player_id:
            continue
        row_day = _team.league_date(row['game_date'])
        if row_day < start or row_day >= day or _player._id(row['game_id']) == game_id:
            continue
        end, known = _team.timestamp(row['end_at']), _team.timestamp(row['known_at'])
        if end > decision or known > decision or known < end or end.astimezone(zone).date() < row_day:
            raise ValueError('appearance contradicts declared coverage or chronology')
        eligible.append(row)
    features = _player.player_features(eligible, player_id=player_id, game_date=day, decision_at=decision)
    ordered = sorted(eligible, key=lambda r: _team.league_date(r['game_date']))[-10:]
    if len(ordered) < 7:
        raise ValueError('at least seven prior appearances required')
    values = [_player._number(row['points']) for row in ordered]
    mu, sigma = mean(values), max(5.0, stdev(values))
    p_yes = min(.999, max(.001, .5 * erfc((line - mu) / (sigma * sqrt(2)))))
    team_result = _team.prepare(games=games, coaches=coaches, coverage=team_coverage,
        game_id=game_id, team=team, opponent=opponent, game_date=day,
        decision_at=decision, tip_at=tip, league_timezone=league_timezone, line=.5)
    return {'game_id': game_id, 'player_id': player_id, 'team': team,
            'opponent': str(opponent), 'game_date': day.isoformat(), 'line': line,
            'decision_at': decision.isoformat(), 'tip_at': tip.isoformat(),
            'base_p_yes': p_yes, 'base_p_no': 1 - p_yes, 'prior_n': len(ordered),
            'prior_mean': mu, 'prior_sd_floored': sigma,
            'player_features': features, 'team_features': team_result['features']}
