"""Paper review gate: captured Kalshi asks must be at most five minutes old.

Only quote capture fields qualify; report/snapshot/model generation times do not.
This is a review gate, not execution validation.
"""
from datetime import datetime, timezone

MAX_QUOTE_AGE_MINUTES = 5


def quote_age(leg, now=None):
    now = now or datetime.now(timezone.utc)
    stamp = leg.get('ask_captured_at') or leg.get('shown_at') or leg.get('fetched_at')
    try:
        captured = datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
        if captured.tzinfo is None or now.tzinfo is None:
            raise ValueError('timezone required')
        age = (now - captured).total_seconds() / 60
        if age < 0:
            return dict(age_minutes=age, fresh=False, reason='future quote timestamp')
        return dict(age_minutes=age, fresh=age <= MAX_QUOTE_AGE_MINUTES,
                    reason='fresh' if age <= MAX_QUOTE_AGE_MINUTES else 'stale quote')
    except (ValueError, TypeError, OverflowError):
        return dict(age_minutes=None, fresh=False, reason='missing or invalid quote capture time')


def ticket_freshness(tickets, now=None):
    now = now or datetime.now(timezone.utc)
    ages = [[quote_age(leg, now) for leg in ticket.get('legs', [])] for ticket in tickets]
    ready = bool(ages) and all(legs and all(a['fresh'] for a in legs) for legs in ages)
    return dict(status='READY' if ready else 'NOT-READY' if tickets else 'EMPTY',
                max_quote_age_minutes=MAX_QUOTE_AGE_MINUTES, evaluated_at=now.isoformat(), legs=ages)
