"""Guard against overwriting frozen dated list files in data/lists/.

A dated list file is protected when it already exists and either
  * its date is before today (PT) -- games have started/finished, or
  * its content shows it was frozen (markdown "frozen as `tag` vN" with N>=1,
    JSON "frozen": true or "version" >= 1).
Protected files are never overwritten; the new render goes to
<stem>.rerender<suffix> instead.
"""
import json, re, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
_DATE = re.compile(r'(\d{4}-\d{2}-\d{2})')
_MD_FROZEN = re.compile(r'frozen as `[^`]*` v(\d+)')


def _today():
    return datetime.now(PT).date().isoformat()


def is_frozen(path, today=None):
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return False
    m = _DATE.search(path.name)
    if m and m.group(1) < (today or _today()):
        return True
    text = path.read_text(errors='replace')
    if path.suffix == '.json':
        try:
            doc = json.loads(text)
        except ValueError:
            return False
        if isinstance(doc, dict):
            v = doc.get('version')
            return bool(doc.get('frozen')) or (isinstance(v, int) and not isinstance(v, bool) and v >= 1)
        return False
    return any(int(n) >= 1 for n in _MD_FROZEN.findall(text))


def rerender_path(path):
    path = Path(path)
    return path.with_name(f'{path.stem}.rerender{path.suffix}')


def safe_write(path, text, today=None):
    """Write text to path unless path is a frozen dated list; returns the path written."""
    path = Path(path)
    if is_frozen(path, today):
        alt = rerender_path(path)
        print(f'list_guard: {path.name} is frozen; wrote {alt.name} instead', file=sys.stderr)
        path = alt
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path
