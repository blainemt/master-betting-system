"""In-memory, pregame team-total research inputs; no I/O or grading."""
from datetime import date, datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from statistics import mean, stdev
from math import erfc, isfinite, sqrt
from zoneinfo import ZoneInfo

_spec = spec_from_file_location('round90_asof_features', Path(__file__).resolve().parent.parent / 'round_90' / 'asof_features.py')
_asof = module_from_spec(_spec)
_spec.loader.exec_module(_asof)


def timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def league_date(value):
    if isinstance(value, datetime):
        raise ValueError('game date must not be a datetime')
    if isinstance(value, str):
        value = date.fromisoformat(value)
    if not isinstance(value, date):
        raise ValueError('invalid game date')
    return value


def prepare(*, games, coaches, coverage, game_id, team, opponent, game_date,
            decision_at, tip_at, league_timezone, line):
    """Compute a historical proxy using caller-asserted availability and coverage.

    games: team-level rows with game_id, team_id, game_date, end_at,
      known_at, points_for, points_against. coverage maps each team to
      {'start_date': date, 'through_at': timestamp} and is an assertion of
      complete schedule and results from that date through decision time.
    Caller must independently authenticate event times, identities and coverage.
    """
    team, opponent, game_id = str(team), str(opponent), str(game_id)
    if not team or not opponent or team == opponent or not game_id:
        raise ValueError('invalid identities')
    decision, tip, day = timestamp(decision_at), timestamp(tip_at), league_date(game_date)
    if decision >= tip or tip.astimezone(ZoneInfo(league_timezone)).date() != day:
        raise ValueError('invalid decision or target date')
    if isinstance(line, bool):
        raise ValueError('line must be half-integer')
    line = float(line)
    if not isfinite(line) or line < 0 or abs(line * 2 - round(line * 2)) > 1e-9 or round(line * 2) % 2 != 1:
        raise ValueError('line must be a nonnegative half-integer')
    starts = {}
    for tid in (team, opponent):
        c = coverage[tid]
        start = league_date(c['start_date'])
        if start > day - timedelta(days=31) or timestamp(c['through_at']) < decision:
            raise ValueError('insufficient declared team coverage')
        starts[tid] = start
    eligible, keys, dates = [], set(), set()
    for row in games:
        tid = str(row['team_id'])
        if tid not in starts or str(row['game_id']) == game_id:
            continue
        d = league_date(row['game_date'])
        if d >= day or d < starts[tid]:
            continue
        end, known = timestamp(row['end_at']), timestamp(row['known_at'])
        if end > decision or known > decision:
            raise ValueError('game contradicts complete results through decision')
        if known < end:
            raise ValueError('score cannot be known before game end')
        if end.astimezone(ZoneInfo(league_timezone)).date() < d:
            raise ValueError('game ends before its league date')
        key, date_key = (tid, str(row['game_id'])), (tid, d)
        if key in keys or date_key in dates:
            raise ValueError('duplicate game or ambiguous same-day history')
        keys.add(key)
        dates.add(date_key)
        eligible.append(row)
    feature = _asof.features(eligible, coaches, team=team, opponent=opponent,
                             game_date=day, decision_at=decision)
    own = sorted((r for r in eligible if str(r['team_id']) == team),
                 key=lambda r: league_date(r['game_date']))[-10:]
    if len(own) < 7:
        raise ValueError('at least seven prior completed team games required')
    points = [float(r['points_for']) for r in own]
    mu, sigma = mean(points), max(10.0, stdev(points))
    p_yes = min(0.999, max(0.001, 0.5 * erfc((line - mu) / (sigma * sqrt(2)))))
    return {'game_id': game_id, 'team': team, 'opponent': opponent, 'game_date': day.isoformat(),
            'decision_at': decision.isoformat(), 'tip_at': tip.isoformat(), 'line': line,
            'base_p_yes': p_yes, 'base_p_no': 1.0 - p_yes, 'prior_n': len(own),
            'prior_mean': mu, 'prior_sd_floored': sigma, 'features': feature}
