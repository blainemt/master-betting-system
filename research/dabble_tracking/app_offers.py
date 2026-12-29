"""App-side evidence gate. Public sportsbook flags do not prove US app offers.

Optional DABBLE_APP_OFFERS JSON is a list of observations with league, player,
stat (canonical), selection, line, start_utc, offered, source and observed_at;
source is 'app_screenshot' or 'verified_app_api'. No observation means unknown.
"""
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
import unicodedata


def _time(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (TypeError, ValueError, AttributeError):
        return None


def _name(value):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', value or '').lower() if not unicodedata.combining(c) and c not in ".'’").replace('-', ' ').split())


def load_offers():
    path = os.environ.get('DABBLE_APP_OFFERS')
    if not path:
        return []
    try:
        data = json.loads(Path(path).read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def offered(row, observations, now=None):
    """Return exact, recent positive observation, unless contradicted by a newer one."""
    now = now or datetime.now(timezone.utc)
    start = _time(row.get('start_utc'))
    side = row.get('selection') or row.get('side')
    side = {'less':'under','more':'over'}.get(side, side)
    stat = str(row.get('stat') or row.get('market') or '').removeprefix('PROP:player_')
    if start is None or start <= now or side not in ('over', 'under'):
        return None
    matches=[]
    for o in observations:
        if not isinstance(o, dict) or o.get('source') not in ('app_screenshot','verified_app_api'): continue
        when = _time(o.get('observed_at'))
        if when is None or not now-timedelta(minutes=15) <= when <= now: continue
        oside = {'less':'under','more':'over'}.get(o.get('selection'), o.get('selection'))
        if (o.get('league') != row.get('league') or _name(o.get('player')) != _name(row.get('player'))
            or o.get('stat') != stat or oside != side or _time(o.get('start_utc')) != start
            or o.get('line') != row.get('line')): continue
        if o.get('offered') not in (True, False): continue
        matches.append((when,o))
    if not matches: return None
    latest=max(t for t,_ in matches); recent=[o for t,o in matches if t==latest]
    if any(o['offered'] is not True for o in recent): return None
    if len({o.get('app_multiplier') for o in recent}) != 1: return None
    return recent[0]


def record_observations(path, observations):
    """Append app-screenshot observations (additive helper, 2026-12-08). Each observation needs the fields in the module
    docstring; extra keys (app_multiplier, tag, selected, note) are allowed. De-duplicates on
    (league, player, stat, selection, line, start_utc, observed_at). Returns the number added."""
    path = Path(path)
    try:
        existing = json.loads(path.read_text()) if path.exists() else []
    except ValueError:
        existing = []
    key = lambda o: (o.get('league'), _name(o.get('player')), o.get('stat'), o.get('selection'), o.get('line'), o.get('start_utc'), o.get('observed_at'))
    seen = {key(o) for o in existing if isinstance(o, dict)}
    added = [o for o in observations if key(o) not in seen]
    path.write_text(json.dumps(existing + added, indent=1))
    return len(added)
