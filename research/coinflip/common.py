"""Small research utilities; no account or execution functionality."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from zoneinfo import ZoneInfo
import gzip
import hashlib
import json
import math
import sqlite3
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
API = 'https://api.elections.kalshi.com/trade-api/v2'


def stamp():
    return datetime.now(timezone.utc).isoformat()


def epoch(value):
    if value is None or value == '':
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d.timestamp() if d.tzinfo else None
    except (ValueError, TypeError):
        return None


def day(value):
    t = epoch(value)
    return datetime.fromtimestamp(t, PT).date().isoformat() if t is not None else None


def ro(path):
    c = sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c


def load(path):
    with gzip.open(path, 'rt') if str(path).endswith('.gz') else open(path) as f:
        return json.load(f)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, 'wt') if str(path).endswith('.gz') else open(path, 'w') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def public_get(url):
    """Hard allowlist: public sports feeds and Kalshi market data GET only."""
    u = urllib.parse.urlparse(url)
    allowed = (u.scheme == 'https' and not u.username and not u.password and (
        (u.hostname == 'api.elections.kalshi.com' and
         (u.path == '/trade-api/v2/markets' or u.path.startswith('/trade-api/v2/markets/'))) or
        (u.hostname == 'site.api.espn.com' and u.path.startswith('/apis/site/v2/sports/'))))
    if not allowed:
        raise ValueError('URL outside public market/sports data allowlist')
    request = urllib.request.Request(url, headers={'User-Agent': 'coinflip-paper-research/1.0'}, method='GET')
    # Do not forward a request through a redirect to an unapproved host.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
        body = response.read()
        receipt = dict(url=url, method='GET', fetched_at=stamp(), status=response.status,
                       sha256=hashlib.sha256(body).hexdigest(), server_date=response.headers.get('Date'),
                       cache_age=response.headers.get('Age'))
        return json.loads(body), receipt


def wilson(wins, n):
    if not n:
        return [None, None]
    z = 1.959963984540054
    p = wins/n
    den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    radius = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0., center-radius), min(1., center+radius)]


def fee(price, contracts=1, coefficient=.07):
    p, c, k = map(lambda x: Decimal(str(x)), (price, contracts, coefficient))
    if not 0 < p < 1 or c <= 0 or k < 0:
        raise ValueError('Invalid fee inputs')
    return float((k*c*p*(1-p)*100).to_integral_value(rounding=ROUND_CEILING)/100/c)


def fdr(pvalues, dependent=False):
    m = len(pvalues)
    harmonic = sum(1/k for k in range(1, m+1)) if dependent else 1.
    out, previous = [1.]*m, 1.
    for rank, (i, p) in reversed(list(enumerate(sorted(enumerate(pvalues), key=lambda x:x[1]), 1))):
        previous = min(previous, p*m*harmonic/rank)
        out[i] = min(1., previous)
    return out
