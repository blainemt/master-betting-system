"""Outcome-blind chronology annotation for the existing NCAAB forward plan.

No data access, selection, scoring, registration, or automatic exclusions.
Review the frozen plan before applying any eligibility rule. Timestamps and
identities supplied here are claims, not independently authenticated evidence.
"""
from datetime import datetime


def _stamp(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be a string')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if result.utcoffset() is None:
        raise ValueError('timezone required')
    return result


def annotate(*, game_id, forecast_known_at, quote_observed_at, scheduled_start):
    """Describe timestamp order only; never attest a fill or eligibility.

    At identical timestamps the ordering is unknown: clock precision and
    source/receipt semantics require independent verification in every case.
    """
    if isinstance(game_id, bool) or not isinstance(game_id, (str, int)) or not str(game_id).strip():
        raise ValueError('game identity required')
    forecast = _stamp(forecast_known_at)
    quote = _stamp(quote_observed_at)
    start = _stamp(scheduled_start)
    relation = ('quote_before_forecast' if quote < forecast else
                'same_timestamp_order_unknown' if quote == forecast else
                'forecast_before_quote')
    return {'game_id': str(game_id), 'chronology': relation,
            'forecast_strictly_pretip': forecast < start,
            'quote_strictly_pretip': quote < start,
            'requires_independent_source_and_order_verification': True}
