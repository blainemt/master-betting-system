from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
SLOTS = (('T-6h',360),('T-2h',120),('T-60m',60),('T-15m',15),('T-3m',3))
LOCAL=ZoneInfo('America/Los_Angeles')
def utc(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
    if d.tzinfo is None:raise ValueError('timezone required')
    return d.astimezone(timezone.utc)
def due_slots(start, now, completed=()):
    start,now=utc(start),utc(now)
    return [slot for slot,mins in SLOTS if start-timedelta(minutes=mins)<=now<start and slot not in completed]
def morning_slot(now):
    local=utc(now).astimezone(LOCAL)
    return 'morning:'+local.date().isoformat() if local.hour>=8 else None

def background_deadline(events, now, guard_seconds=300):
    """Defer slow background work before a fixed slot and through the last 3m.

    News HTTP spacing can take several minutes. Recheck the wall clock between
    background stages, so one late stage cannot consume the next capture slot.
    """
    now = utc(now)
    deadlines = []
    for event in events:
        start = utc(event['start_utc'])
        remaining = (start-now).total_seconds()
        if remaining <= 0:
            continue
        if remaining <= 180:
            deadlines.append(start)
        deadlines.extend(start-timedelta(minutes=mins) for _,mins in SLOTS
                         if 0 <= (start-timedelta(minutes=mins)-now).total_seconds() <= guard_seconds)
    return min(deadlines).isoformat() if deadlines else None
