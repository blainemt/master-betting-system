"""Fail-closed timing gate for current confident-pick availability."""
from datetime import datetime, timezone


def pregame(row, now=None):
    now = now or datetime.now(timezone.utc)
    try:
        start = datetime.fromisoformat(str(row.get('start_utc', '')).replace('Z', '+00:00'))
        if start.tzinfo is None or now.tzinfo is None or start <= now:
            return False
    except (ValueError, TypeError):
        return False
    if any(row.get(key) in (True, 1, 'true', '1') for key in ('live', 'in_progress', 'completed')):
        return False
    for key in ('status', 'game_status', 'event_status', 'state', 'game_state'):
        status = str(row.get(key) or '').lower().replace('_', ' ').replace('-', ' ')
        if any(word in status for word in ('live', 'progress', 'started', 'final', 'completed', 'postponed', 'cancel', 'suspend')) or status in ('in', 'post'):
            return False
    return True
