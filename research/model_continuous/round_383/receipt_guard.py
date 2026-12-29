"""Offline paper guard for caller-supplied receipt chronology, not provenance."""
from datetime import datetime
import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'round_382/safe_batch.py'
spec = importlib.util.spec_from_file_location('safe_batch_382', path)
safe_batch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(safe_batch)


def aware(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be a string')
    timestamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if timestamp.utcoffset() is None:
        raise ValueError('timestamp must be timezone-aware')
    return timestamp


def chronology_reason(item, score, evaluated_at):
    try:
        start = aware(score['start_evidence'])
        settled = aware(item['market']['settlement_ts'])
        summary_at = aware(item['receipt_times']['summary_observed_at'])
        market_at = aware(item['receipt_times']['market_observed_at'])
        evaluated = aware(evaluated_at)
    except (KeyError, TypeError, ValueError, OverflowError):
        return 'invalid_receipt_chronology'
    if summary_at <= start or market_at <= start:
        return 'receipt_not_after_start'
    if settled <= start or settled > market_at:
        return 'settlement_outside_receipt_window'
    if summary_at > evaluated or market_at > evaluated:
        return 'receipt_after_evaluation'
    return None


def grade_batch(items, evaluated_at):
    """Filter scores; callers must authenticate receipts and previous scores."""
    result = safe_batch.grade_batch(items)
    item_by_id = {str(item['row']['game_id']): item for item in items}
    scores = []
    decisions = {decision['game_id']: decision for decision in result['decisions']}
    for score in result['scores']:
        game_id = str(score['game_id'])
        reason = chronology_reason(item_by_id[game_id], score, evaluated_at)
        if reason:
            decisions[game_id]['reason'] = reason
        else:
            scores.append(score)
    return {'decisions': result['decisions'], 'scores': scores}
