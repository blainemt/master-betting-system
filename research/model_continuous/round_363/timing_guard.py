"""Fail closed before emitting a priced shadow-cohort score."""
from datetime import datetime


def _aware(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be a string')
    value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if value.utcoffset() is None:
        raise ValueError('timestamp has no timezone')
    return value


def timing_reason(row, score, commit_at):
    """Return a rejection reason, or None when all evidence precedes start."""
    try:
        start = _aware(score['start_evidence'])
        commit = _aware(commit_at)
        model = _aware(row['model_observed_at'])
        ask = _aware(row['ask_observed_at'])
    except (KeyError, TypeError, ValueError, OverflowError):
        return 'invalid_timing_evidence'
    if commit >= start:
        return 'freeze_not_before_start'
    if model >= start:
        return 'model_not_before_start'
    if ask >= start:
        return 'ask_not_before_start'
    return None
