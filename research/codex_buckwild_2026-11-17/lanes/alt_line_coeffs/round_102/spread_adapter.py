"""Synthetic-only research adapter for pregame team-margin probabilities."""
from importlib.util import module_from_spec, spec_from_file_location
from math import erfc, isfinite, sqrt
from pathlib import Path
from statistics import mean, variance

_spec = spec_from_file_location('round101_total_adapter', Path(__file__).resolve().parent.parent / 'round_101' / 'team_total_adapter.py')
_total = module_from_spec(_spec)
_spec.loader.exec_module(_total)


def prepare(*, games, coaches, coverage, game_id, team, opponent, game_date,
            decision_at, tip_at, league_timezone, line):
    """Return unvalidated normal-margin proxy and as-of features for both teams.

    Caller must authenticate game, score, coach, coverage and tip timestamps.
    A positive line means the target team must win by more than that margin.
    """
    if isinstance(line, bool):
        raise ValueError('line must be a signed half-integer')
    line = float(line)
    if not isfinite(line) or abs(line * 2 - round(line * 2)) > 1e-9 or round(line * 2) % 2 != 1:
        raise ValueError('line must be a signed half-integer')
    games, coaches = list(games), list(coaches)
    common = dict(games=games, coaches=coaches, coverage=coverage,
                  game_id=game_id, game_date=game_date, decision_at=decision_at,
                  tip_at=tip_at, league_timezone=league_timezone, line=0.5)
    team_result = _total.prepare(team=team, opponent=opponent, **common)
    opp_result = _total.prepare(team=opponent, opponent=team, **common)
    day = _total.league_date(game_date)

    def margins(tid):
        start = _total.league_date(coverage[str(tid)]['start_date'])
        rows = [r for r in games if str(r['team_id']) == str(tid)
                and str(r['game_id']) != str(game_id)
                and start <= _total.league_date(r['game_date']) < day]
        rows.sort(key=lambda r: _total.league_date(r['game_date']))
        return [float(r['points_for']) - float(r['points_against']) for r in rows[-10:]]

    own, opp = margins(team), margins(opponent)
    mu = (mean(own) - mean(opp)) / 2
    sigma = max(14.0, sqrt((variance(own) + variance(opp)) / 2))
    p_yes = min(.999, max(.001, .5 * erfc((line - mu) / (sigma * sqrt(2)))))
    return {'game_id': str(game_id), 'team': str(team), 'opponent': str(opponent),
            'game_date': day.isoformat(), 'line': line,
            'base_p_yes': p_yes, 'base_p_no': 1 - p_yes,
            'prior_mean_margin': mu, 'prior_sd_floored': sigma,
            'team_prior_n': len(own), 'opponent_prior_n': len(opp),
            'team_features': team_result['features'], 'opponent_features': opp_result['features']}
