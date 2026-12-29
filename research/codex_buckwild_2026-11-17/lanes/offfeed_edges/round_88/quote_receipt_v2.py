"""Research-only single-market public quote receipt; never places or simulates orders."""
import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

BASE = 'https://external-api.kalshi.com/trade-api/v2/markets/'
HERE = Path(__file__).resolve().parent
TICKER = re.compile(r'[A-Z0-9][A-Z0-9._-]{0,199}\Z')
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.json\Z')

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def fetch(path, opener=None):
    if opener is None:
        opener = urllib.request.build_opener(NoRedirect())
    started = now(); tick = time.monotonic_ns()
    rec = {'path': path, 'started_utc': started}
    try:
        req = urllib.request.Request(BASE + path, headers={'Accept': 'application/json', 'User-Agent': 'paper-research-receipt/1.0'}, method='GET')
        with opener.open(req, timeout=15) as response:
            raw = response.read(2_000_001)
            received = now(); elapsed = time.monotonic_ns() - tick
            rec.update(received_utc=received, elapsed_ns=elapsed, http_status=response.status)
            if len(raw) > 2_000_000:
                rec['error'] = 'response_too_large'; return rec
            rec['sha256'] = hashlib.sha256(raw).hexdigest()
            rec['body_utf8'] = raw.decode('utf-8')
            if response.status != 200:
                rec['error'] = 'http_status'; return rec
            json.loads(rec['body_utf8'])
    except urllib.error.HTTPError as exc:
        rec.update(http_status=exc.code, error='HTTPError')
        try:
            raw = exc.read(2_000_001)
            if len(raw) > 2_000_000:
                rec['body_error'] = 'response_too_large'
            else:
                rec['sha256'] = hashlib.sha256(raw).hexdigest()
                try:
                    rec['body_utf8'] = raw.decode('utf-8')
                except UnicodeError:
                    rec['body_error'] = 'non_utf8'
        except (OSError, ValueError, TypeError) as err:
            rec['body_error'] = 'read_' + type(err).__name__
        finally:
            rec.update(received_utc=now(), elapsed_ns=time.monotonic_ns() - tick)
    except (urllib.error.URLError, OSError, ValueError, UnicodeError) as exc:
        rec.setdefault('received_utc', now())
        rec.setdefault('elapsed_ns', time.monotonic_ns() - tick)
        rec['error'] = type(exc).__name__
    return rec

def number(value):
    if isinstance(value, bool): raise ValueError('boolean level')
    try: result = Decimal(str(value))
    except InvalidOperation as exc: raise ValueError('invalid level') from exc
    if not result.is_finite(): raise ValueError('nonfinite level')
    return result

def best_ask(levels):
    if not isinstance(levels, list): raise ValueError('missing levels')
    best = None
    for pair in levels:
        if not isinstance(pair, list) or len(pair) != 2: raise ValueError('malformed level')
        price, size = map(number, pair)
        if not (Decimal(0) < price < Decimal(1)) or size <= 0: raise ValueError('invalid price or size')
        if best is None or price > best[0]: best = (price, size)
        elif price == best[0]: raise ValueError('duplicate price level')
    return None if best is None else {'ask_dollars': str(Decimal(1) - best[0]), 'size_contracts': str(best[1])}

def interpret(ticker, market, book):
    result = {'market_usable': False, 'yes_ask': None, 'no_ask': None, 'errors': []}
    if market.get('error') or book.get('error'):
        result['errors'].append('endpoint_failure'); return result
    try:
        m = json.loads(market['body_utf8'])['market']
        if m['ticker'] != ticker or not m.get('event_ticker') or not m.get('status'):
            raise ValueError('market identity missing or mismatched')
        result['event_ticker'] = m['event_ticker']; result['status'] = m['status']
        b = json.loads(book['body_utf8'])['orderbook_fp']
        result['yes_ask'] = best_ask(b['no_dollars'])
        result['no_ask'] = best_ask(b['yes_dollars'])
        if m['status'] != 'active': result['errors'].append('market_not_active')
        if result['yes_ask'] is None: result['errors'].append('no_yes_ask_depth')
        if result['no_ask'] is None: result['errors'].append('no_no_ask_depth')
        result['market_usable'] = not result['errors']
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        result['yes_ask'] = result['no_ask'] = None
        result['errors'].append('malformed_or_mismatched_response')
    return result

def capture(ticker, filename, opener=None):
    if not TICKER.fullmatch(ticker) or not NAME.fullmatch(filename): raise ValueError('invalid ticker or output filename')
    # Reserve output exclusively before fetching to prevent accidental overwrite.
    path = HERE / filename
    with path.open('x', encoding='utf-8') as out:
        market = fetch(ticker, opener)
        book = fetch(ticker + '/orderbook?depth=10', opener)
        record = {'ticker': ticker, 'market_request': market, 'book_request': book,
                  'interpretation': interpret(ticker, market, book),
                  'caveat': 'Different request times; displayed book is not a fill or proof of game identity.'}
        json.dump(record, out, indent=2, allow_nan=False); out.write('\n')
    return record

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('ticker'); ap.add_argument('output', help='new JSON filename in round 87 folder')
    args = ap.parse_args(); rec = capture(args.ticker, args.output)
    print(json.dumps({'ticker': args.ticker, 'interpretation': rec['interpretation']}))
