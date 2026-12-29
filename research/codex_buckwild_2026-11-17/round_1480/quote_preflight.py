"""Structural quote preflight for the existing NCAAB forward study.

No source readers, outcome access, scoring, writing, or network. Passing this
check does not prove authenticity, lack of seal overlap, or executable size.
"""
from datetime import datetime
from math import isfinite

FORBIDDEN = {'outcome', 'result', 'settlement', 'settled', 'final_score', 'pnl', 'profit'}


def utc_timestamp(value):
    try:
        timestamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('invalid timestamp') from exc
    if timestamp.utcoffset() is None:
        raise ValueError('timestamp must include timezone')
    return timestamp


def preflight(forecast, quote):
    """Check a single mapped YES quote and return the side asks and midpoint.

    The caller must independently establish the evidence and avoid embargoed
    data. No attempt is made to choose contracts or evaluate their performance.
    """
    if FORBIDDEN.intersection(quote):
        raise ValueError('outcome-bearing quote inputs are not permitted')
    required = ('ticker', 'event_id', 'source', 'mapping_evidence',
                'settlement_terms_evidence', 'quote_id')
    if any(not isinstance(quote.get(k), str) or not quote[k].strip() for k in required):
        raise ValueError('missing source or mapping evidence')
    if quote.get('independent_archive') is not True:
        raise ValueError('independent archive provenance must be documented')
    if str(forecast.get('game_id')) != str(quote.get('game_id')):
        raise ValueError('game identity differs')
    if quote.get('family') not in ('winner', 'spread', 'total'):
        raise ValueError('unknown market family')
    if quote.get('yes_meaning') not in ('home_win', 'home_cover', 'over'):
        raise ValueError('unsupported or ambiguous YES meaning')
    meaning = {'winner': 'home_win', 'spread': 'home_cover', 'total': 'over'}
    if quote['yes_meaning'] != meaning[quote['family']]:
        raise ValueError('family and YES meaning disagree')
    if quote['family'] != 'winner':
        try:
            strike = float(quote['strike'])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError('missing half-point strike') from exc
        if not isfinite(strike) or abs((strike * 2) % 2 - 1) > 1e-9:
            raise ValueError('half-point strike required')
    try:
        bid, ask = float(quote['yes_bid']), float(quote['yes_ask'])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('invalid bid/ask') from exc
    if not (isfinite(bid) and isfinite(ask) and 0 < bid <= ask < 1):
        raise ValueError('invalid bid/ask')
    tip = utc_timestamp(forecast['start_utc'])
    if utc_timestamp(forecast['known_at']) >= tip:
        raise ValueError('forecast not strictly before tip')
    if utc_timestamp(quote['observed_at']) >= tip:
        raise ValueError('quote not strictly before tip')
    if utc_timestamp(quote['matched_start_utc']) != tip:
        raise ValueError('unresolved start-time mismatch')
    return {'yes_ask': ask, 'no_ask': 1 - bid,
            'yes_midpoint': (bid + ask) / 2,
            'no_midpoint': 1 - (bid + ask) / 2}
