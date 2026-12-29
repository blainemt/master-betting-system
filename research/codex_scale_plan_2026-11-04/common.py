"""Read-only research utilities. No service or trading clients."""
import csv
import gzip
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PT = ZoneInfo('America/Los_Angeles')

def stamp(value):
    if not value:
        return None
    try:
        d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return d.replace(tzinfo=timezone.utc).timestamp() if d.tzinfo is None else d.timestamp()
    except (ValueError, TypeError):
        return None

def day(value):
    t = stamp(value)
    return datetime.fromtimestamp(t, PT).date().isoformat() if t is not None else None

def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def save(name, data):
    p = HERE/name
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix == '.gz':
        with gzip.open(p, 'wt') as stream:
            json.dump(data, stream, separators=(',', ':'), allow_nan=False)
    else:
        p.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')

def load(name):
    p = HERE/name
    with (gzip.open(p, 'rt') if p.suffix == '.gz' else p.open()) as stream:
        return json.load(stream)

def csvout(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (HERE/name).open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in rows)

def ro(name):
    c = sqlite3.connect(f'file:{ROOT/name}?mode=ro', uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c

def wilson(w, n):
    if not n:
        return [None, None]
    z=1.959963984540054; p=w/n; den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,center-half), min(1,center+half)]

def fee(price, count=1, rate=.07):
    """July 7 2026 schedule: round total debit UP to $0.0001.

    Historical actual fills always use saved fees instead of this scenario.
    """
    debit=price*count+rate*count*price*(1-price)
    return math.ceil(debit*10000-1e-8)/10000-price*count

def cost(price, count=1, rate=.07):
    return price*count+fee(price,count,rate)

def protected():
    return {str(p.relative_to(ROOT)):digest(p) for dirname in
            ['data/real_bets','data/lists','research/dabble_tracking/slips']
            for p in sorted((ROOT/dirname).rglob('*')) if p.is_file()}
