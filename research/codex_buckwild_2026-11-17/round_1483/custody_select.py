"""Outcome-blind first-forecast/last-quote selection for the existing CBB plan.

No I/O, scoring, registration, or claim of verified provenance. Call only on
independently authorized, unsealed inputs. All source and mapping attestations
must be checked independently. Deterministic ties require identical records.
"""
from datetime import datetime
from math import isfinite

FORBIDDEN = {'outcome', 'result', 'settlement', 'settled', 'final_score',
             'pnl', 'profit', 'winner', 'home_score', 'away_score', 'grade'}
FAMILIES = {'winner': 'home_win', 'spread': 'home_cover', 'total': 'over'}


def check_no_outcomes(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).lower() in FORBIDDEN:
                raise ValueError('outcome-bearing input')
            check_no_outcomes(value)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            check_no_outcomes(item)


def stamp(value):
    try:
        t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('invalid timestamp') from exc
    if t.utcoffset() is None:
        raise ValueError('timezone required')
    return t


def game_id(value):
    if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
        raise ValueError('invalid game ID')
    return str(value)


def first_forecast(rows):
    """Return earliest strictly pre-tip forecast for one game and one model.

    Conflicting earliest-time records fail closed, including disagreeing start
    times. Identity and start time must be separately authenticated.
    """
    if not rows:
        raise ValueError('no forecasts')
    check_no_outcomes(rows)
    for row in rows:
        game_id(row.get('game_id'))
        if not isinstance(row.get('model_id'), str) or not row['model_id'].strip():
            raise ValueError('missing forecast identity')
    identities = {(game_id(r['game_id']), r['model_id'], stamp(r['start_utc'])) for r in rows}
    if len(identities) != 1:
        raise ValueError('conflicting forecast identity or start')
    tip = stamp(rows[0]['start_utc'])
    candidates = [r for r in rows if stamp(r['known_at']) < tip]
    if not candidates:
        raise ValueError('no pre-tip forecast')
    earliest = min(stamp(r['known_at']) for r in candidates)
    selected = [r for r in candidates if stamp(r['known_at']) == earliest]
    if any(r != selected[0] for r in selected[1:]):
        raise ValueError('ambiguous earliest forecast')
    return selected[0].copy()


def eligible_quote(forecast, row):
    """Validate structure, not authenticity, independence or fill capacity."""
    check_no_outcomes(row)
    required = ('ticker', 'event_id', 'source', 'mapping_evidence',
                'settlement_terms_evidence', 'quote_id')
    if any(not isinstance(row.get(k), str) or not row[k].strip() for k in required):
        return False
    try:
        same_game = game_id(row.get('game_id')) == game_id(forecast.get('game_id'))
    except ValueError:
        return False
    if row.get('independent_archive') is not True or not same_game:
        return False
    if row.get('family') not in FAMILIES or row.get('yes_meaning') != FAMILIES[row['family']]:
        return False
    try:
        tip = stamp(forecast['start_utc'])
        if stamp(row['matched_start_utc']) != tip or stamp(row['observed_at']) >= tip:
            return False
        if row['family'] != 'winner':
            strike = float(row['strike'])
            if not isfinite(strike) or abs((strike * 2) % 2 - 1) > 1e-9:
                return False
        bid, ask = float(row['yes_bid']), float(row['yes_ask'])
        return isfinite(bid) and isfinite(ask) and 0 < bid <= ask < 1
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def last_quotes(forecast, rows):
    """Choose last eligible quote per ticker, refusing conflicting top-time ties.

    Call once per game. Invalid quotes are excluded; callers must retain and
    audit their exclusion reasons and ticker-to-contract mappings. A changed
    family or strike for the same ticker is ambiguous and fails closed.
    """
    check_no_outcomes(forecast)
    check_no_outcomes(rows)
    if stamp(forecast['known_at']) >= stamp(forecast['start_utc']):
        raise ValueError('forecast not pre-tip')
    grouped = {}
    for row in rows:
        if eligible_quote(forecast, row):
            grouped.setdefault(row['ticker'], []).append(row)
    selected = []
    for ticker in sorted(grouped):
        group = grouped[ticker]
        identities = {(r['event_id'], r['family'], r['yes_meaning'],
                       float(r['strike']) if r['family'] != 'winner' else None)
                      for r in group}
        if len(identities) != 1:
            raise ValueError('ticker contract identity changed')
        latest = max(stamp(r['observed_at']) for r in group)
        top = [r for r in group if stamp(r['observed_at']) == latest]
        if any(r != top[0] for r in top[1:]):
            raise ValueError('ambiguous latest quote')
        quote = top[0].copy()
        bid, ask = float(quote['yes_bid']), float(quote['yes_ask'])
        selected.append({'quote': quote, 'yes_ask': ask, 'no_ask': 1-bid,
                         'yes_midpoint': (bid+ask)/2, 'no_midpoint': 1-(bid+ask)/2})
    return selected
