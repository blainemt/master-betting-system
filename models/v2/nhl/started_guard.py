"""BUG-044: keep the canonical NHL predictions file pregame.

predict_daily.py rewrote data/predictions/nhl_<day>.json on every app v2-predict run, including
after puck drop (Dec 11 7:08 PM PT run replaced the 10:53 AM pregame file). Like the NBA writer,
once any game on the slate has started and a canonical file already exists, the new output goes
to a timestamped sidecar and the canonical file is left untouched.
"""
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def first_start(scoreboard):
    starts = []
    for event in (scoreboard or {}).get('events', []):
        try:
            starts.append(datetime.fromisoformat(event['date'].replace('Z', '+00:00')))
        except Exception:
            continue
    return min(starts) if starts else None


def destination(path, scoreboard, now=None):
    """Return the path to write: canonical before first puck (or if missing), else a sidecar."""
    path = Path(path); now = now or datetime.now(timezone.utc)
    start = first_start(scoreboard)
    if start is None or now < start or not path.exists():
        return path
    stamp = now.astimezone(ZoneInfo('America/Los_Angeles')).strftime('%H%M')
    return path.with_name(f'{path.stem}_after_puck_{stamp}{path.suffix}')
