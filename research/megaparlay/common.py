"""Task-local I/O. Source databases and operational files are read-only."""
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import gzip
import hashlib
import json
import math
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')


def stamp(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except ValueError:
        return None


def now():
    return datetime.now(timezone.utc).isoformat()


def read(p):
    p = Path(p)
    with (gzip.open(p, 'rt') if p.suffix == '.gz' else p.open()) as f:
        return json.load(f)


def write(p, value):
    p = Path(p).resolve()
    allowed = [HERE, ROOT/'research/live_snipe/nov5',
               ROOT/'research/overnight_nov3/megaparlay_round_1',
               ROOT/'research/overnight_nov3/megaparlay_round_2',
               ROOT/'research/overnight_nov3/megaparlay_round_3',
               ROOT/'research/overnight_nov3/megaparlay_round_4',
               ROOT/'research/overnight_nov3/megaparlay_round_5']
    if not any(p.is_relative_to(a) for a in allowed):
        raise ValueError('Output must stay in the task-owned research folders')
    p.parent.mkdir(parents=True, exist_ok=True)
    # Never replace a capture, a previous run, or another worker's output.
    with (gzip.open(p, 'xt') if p.suffix == '.gz' else p.open('x')) as f:
        json.dump(value, f, indent=None if p.suffix == '.gz' else 2, allow_nan=False)
        f.write('\n')


def digest(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def key(s):
    return ''.join(c.lower() for c in unicodedata.normalize('NFKD', str(s)) if c.isalnum())


def wilson(w, n, z=1.959963984540054):
    if not n:
        return [0., 1.]
    p = w/n
    d = 1+z*z/n
    c = (p+z*z/(2*n))/d
    h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0., c-h), min(1., c+h)]


def event_day(ticker):
    match = re.search(r'-(\d{2}[A-Z]{3}\d{2})', ticker)
    if match:
        try:
            return datetime.strptime(match[1], '%y%b%d').date().isoformat()
        except ValueError:
            pass
    return None


def sport_for(series, meta=None):
    prefix = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'wbb'), ('KXNCAAF', 'cfb'),
              ('KXNBA', 'nba'), ('KXWNBA', 'wnba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'),
              ('KXMLB', 'mlb'), ('KXATP', 'tennis'), ('KXWTA', 'tennis')]
    for p, s in prefix:
        if series.startswith(p):
            return s
    tags = (meta or {}).get('tags', [])
    return '/'.join(tags) or 'other'
