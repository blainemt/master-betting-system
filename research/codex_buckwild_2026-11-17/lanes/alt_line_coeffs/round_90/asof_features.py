"""Conservative as-of NCAAB team features; no data-source or market access."""
from datetime import date, datetime, timedelta, timezone
import math


def _stamp(value):
    value = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('timezone-aware datetime required')
    return value.astimezone(timezone.utc)


def _date(value):
    if isinstance(value, datetime):
        raise ValueError('use the source game calendar date, not a datetime')
    return date.fromisoformat(value) if isinstance(value, str) else value


def features(games, coaches, *, team, opponent, game_date, decision_at):
    """Compute only from explicitly observed inputs, never from target-day results.

    Each game row must contain game_id, team_id, game_date, known_at,
    points_for and points_against. Coach rows have team_id, coach_id, known_at.
    Input game dates must all use the same league-local calendar convention.
    """
    day = _date(game_date)
    if not isinstance(day, date):
        raise ValueError('invalid decision game date')
    decision = _stamp(decision_at)
    team, opponent = str(team), str(opponent)
    if team == opponent:
        raise ValueError('team and opponent must differ')
    prior, keys = [], set()
    for row in games:
        row_day = _date(row['game_date'])
        if row_day >= day:
            continue
        known = _stamp(row['known_at'])
        if known > decision:
            continue
        tid = str(row['team_id'])
        if tid not in (team, opponent):
            continue
        key = (tid, str(row['game_id']))
        if key in keys:
            raise ValueError('ambiguous duplicate team/game')
        keys.add(key)
        pf, pa = float(row['points_for']), float(row['points_against'])
        if not all(math.isfinite(x) and x >= 0 for x in (pf, pa)):
            raise ValueError('invalid score')
        prior.append((tid, row_day, str(row['game_id']), pf, pa))
    own = sorted((r for r in prior if r[0] == team), key=lambda r: (r[1], r[2]))
    opp = sorted((r for r in prior if r[0] == opponent), key=lambda r: (r[1], r[2]))
    # Date-only ordering within a day cannot establish the EWM order. Refuse
    # ambiguity instead of allowing game IDs to choose a synthetic chronology.
    if len({r[1] for r in own}) != len(own) or len({r[1] for r in opp}) != len(opp):
        raise ValueError('multiple games on one date lack authenticated order')
    scores = [r[3] for r in own]
    streak = ewm = None
    if len(scores) >= 5:
        last30 = scores[-30:]
        streak = sum(last30[-5:]) / 5 - sum(last30) / len(last30)
        ewm = last30[0]
        for x in last30[1:]:
            ewm = 0.5 * x + 0.5 * ewm
    matchup = None
    if len(opp) >= 5:
        values = [r[4] for r in opp[-15:]]
        matchup = sum(values) / len(values)
    eligible_coaches = []
    for row in coaches:
        if str(row['team_id']) != team:
            continue
        known = _stamp(row['known_at'])
        if known <= decision:
            eligible_coaches.append((known, str(row['coach_id'])))
    coach = None
    if eligible_coaches:
        latest = max(t for t, _ in eligible_coaches)
        ids = {c for t, c in eligible_coaches if t == latest}
        if len(ids) != 1:
            raise ValueError('ambiguous coach observations')
        coach = ids.pop()
    return {'coach_id': coach,
            'b2b': None if not own else int(own[-1][1] == day - timedelta(days=1)),
            'games_last_6_days': None if not own else sum(day - timedelta(days=6) <= r[1] < day for r in own),
            'streak_last5_minus_last30': streak, 'f_ewm3_points': ewm,
            'opponent_points_allowed_last15': matchup,
            'team_prior_games': len(own), 'opponent_prior_games': len(opp)}
