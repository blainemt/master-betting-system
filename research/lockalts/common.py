"""lockalts_round_1: isolated paper research; no operational imports or writes."""
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import gzip
import hashlib
import json
import math
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
VERSION = 'lockalts_round_1'


def stamp(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt.timestamp() if dt.tzinfo else None
    except (ValueError, TypeError):
        return None


def day(value):
    ts = stamp(value)
    return datetime.fromtimestamp(ts, PT).date().isoformat() if ts is not None else None


def now():
    return datetime.now(timezone.utc).isoformat()


def norm(value):
    return ''.join(c.lower() for c in unicodedata.normalize('NFKD', str(value or '')) if c.isalnum())


def market(value):
    s = str(value or '').lower().removeprefix('prop:')
    return {'moneyline': 'ml', 'teamtotal': 'team_total', 'player_shots_on_goal': 'player_shots_on_goal'}.get(s, s)


def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError):
        return None


def ro(path):
    con = sqlite3.connect((ROOT/path).resolve().as_uri()+'?mode=ro', uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA query_only=ON')
    return con


def read(path):
    path = Path(path)
    with (gzip.open(path, 'rt') if path.suffix == '.gz' else path.open()) as stream:
        return json.load(stream)


def write(path, value):
    path = Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise ValueError('Research outputs must stay under research/lockalts')
    path.parent.mkdir(parents=True, exist_ok=True)
    with (gzip.open(path, 'wt') if path.suffix == '.gz' else path.open('w')) as stream:
        json.dump(value, stream, indent=None if path.suffix == '.gz' else 2, allow_nan=False)
        stream.write('\n')


def jsonl(path, rows):
    path = Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise ValueError('Research outputs must stay under research/lockalts')
    with gzip.open(path, 'wt') as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False, separators=(',', ':'))+'\n')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wilson(wins, n, z=1.959963984540054):
    if not n:
        return [0., 1.]
    p = wins/n
    den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0., center-half), min(1., center+half)]


def distance_bin(value):
    if value is None:
        return 'unknown'
    return ('adverse' if value < 0 else '0-0.5sd' if value < .5 else
            '0.5-1sd' if value < 1 else '1-2sd' if value < 2 else '2sd+')


def prob_bin(p):
    return '<95' if p < .95 else '95-97' if p < .97 else '97-99' if p < .99 else '99+'


def stats(rows):
    scored = [r for r in rows if r.get('y') in (0, 1)]
    wins = sum(r['y'] for r in scored)
    n = len(scored)
    return dict(n=n, wins=wins, losses=n-wins, hit_rate=wins/n if n else None,
                wilson95=wilson(wins, n), mean_p=sum(r['p'] for r in scored)/n if n else None,
                games=len({r['game_key'] for r in scored}), dates=len({r['date'] for r in scored}))


def american(price):
    p = number(price)
    if p is None or abs(p) < 100:
        return None
    return -p/(100-p) if p < 0 else 100/(100+p)


def devig(first, opposite):
    a, b = american(first), american(opposite)
    return a/(a+b) if a is not None and b is not None else None
