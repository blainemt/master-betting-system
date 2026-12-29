#!/usr/bin/env python3
"""One post-preregistration, public-GET-only, pregame discovery receipt."""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

H = Path(__file__).resolve().parent

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def get(url):
    out = {'url': url, 'start_utc': now()}
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'paper-research/1.0', 'Accept': 'application/json'})
        with urllib.request.urlopen(request, timeout=12) as response:
            body = response.read(5000001)
            out['status'] = response.status
        if len(body) > 5000000:
            raise ValueError('response exceeds 5 MB')
        out['body_sha256'] = hashlib.sha256(body).hexdigest()
        out['body'] = json.loads(body)
    except Exception as exc:
        out['error'] = type(exc).__name__ + ': ' + str(exc)[:200]
    out['end_utc'] = now()
    return out

def main():
    path = H / 'capture_dec01.json.gz'
    if path.exists():
        raise SystemExit('refusing to overwrite capture')
    records = [get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261201&limit=1000')]
    errors = []
    if 'error' in records[0] or not isinstance(records[0].get('body', {}).get('events'), list):
        errors.append('schedule request failed or invalid')
    cursor, seen, finished = '', set(), False
    for _ in range(10):
        query = {'series_ticker': 'KXNBAGAME', 'status': 'open', 'with_nested_markets': 'true', 'limit': 200}
        if cursor:
            query['cursor'] = cursor
        record = get('https://api.elections.kalshi.com/trade-api/v2/events?' + urllib.parse.urlencode(query))
        records.append(record)
        if 'error' in record or not isinstance(record.get('body', {}).get('events'), list):
            errors.append('market request failed or invalid')
            break
        cursor = record['body'].get('cursor') or ''
        if not cursor:
            finished = True
            break
        if cursor in seen:
            errors.append('repeated cursor')
            break
        seen.add(cursor)
    if not finished:
        errors.append('pagination incomplete')
    obj = {'completed_utc': now(), 'errors': errors, 'reads': records,
           'prereg_sha256': hashlib.sha256((H / 'PREREG.md').read_bytes()).hexdigest()}
    raw = json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()
    with path.open('xb') as file:
        with gzip.GzipFile(fileobj=file, mode='wb', mtime=0) as compressed:
            compressed.write(raw)
    print(json.dumps({'completed_utc': obj['completed_utc'], 'reads': len(records), 'errors': errors,
                      'size_bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}))

if __name__ == '__main__':
    main()
