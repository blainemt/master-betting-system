"""Player-appearance features from explicitly timestamped supplied records.

No source access, market access, or model fitting is performed here.
"""
from datetime import date, datetime, timezone
import math


def _timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(timezone.utc)


def _date(value):
    if isinstance(value, datetime):
        raise ValueError('game date must be a date, not a datetime')
    if isinstance(value, str):
        value = date.fromisoformat(value)
    if not isinstance(value, date):
        raise ValueError('invalid game date')
    return value


def _id(value):
    if value is None or isinstance(value, bool) or not str(value).strip():
        raise ValueError('missing identifier')
    return str(value)


def _number(value, *, positive=False):
    if isinstance(value, bool):
        raise ValueError('invalid numeric value')
    try:
        n = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError('invalid numeric value') from exc
    if not math.isfinite(n) or n < 0 or (positive and n == 0):
        raise ValueError('invalid numeric value')
    return n


def player_features(appearances, *, player_id, game_date, decision_at):
    """Return prior-only form for a single player, with conservative missingness.

    Caller must supply source-version observation times and establish schedule,
    roster and source completeness separately. Dates share one league timezone.
    """
    player = _id(player_id)
    day = _date(game_date)
    decision = _timestamp(decision_at)
    prior = []
    seen_games = set()
    seen_dates = set()
    for row in appearances:
        if _id(row['player_id']) != player:
            continue
        row_day = _date(row['game_date'])
        if row_day >= day:
            continue
        if _timestamp(row['known_at']) > decision:
            continue
        game_id, team_id = _id(row['game_id']), _id(row['team_id'])
        if game_id in seen_games:
            raise ValueError('duplicate player/game')
        if row_day in seen_dates:
            raise ValueError('multiple player appearances on one date')
        seen_games.add(game_id)
        seen_dates.add(row_day)
        prior.append((row_day, game_id, team_id,
                      _number(row['points']), _number(row['minutes'], positive=True)))
    prior.sort(key=lambda r: r[0])
    selected = prior[-30:]
    ewm_points = ewm_minutes = trend = None
    if len(selected) >= 5:
        points = [r[3] for r in selected]
        minutes = [r[4] for r in selected]
        ewm_points, ewm_minutes = points[0], minutes[0]
        for p, m in zip(points[1:], minutes[1:]):
            ewm_points = (ewm_points + p) / 2
            ewm_minutes = (ewm_minutes + m) / 2
        trend = sum(points[-5:]) / 5 - sum(points) / len(points)
    return {'player_prior_appearances': len(prior),
            'latest_observed_team': prior[-1][2] if prior else None,
            'player_f_ewm3_points': ewm_points,
            'player_f_ewm3_minutes': ewm_minutes,
            'player_points_last5_minus_last30': trend}
