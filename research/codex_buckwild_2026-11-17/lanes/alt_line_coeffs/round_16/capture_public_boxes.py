#!/usr/bin/env python3
"""Collect observed-as-of public NBA scoreboards/boxscores for FUTURE features.

Never backdate: known_at is response completion time, not the game date. Does
not read quotes, derive probabilities, or access outcomes for scoring. Raw
responses are retained with hashes so future consumers can validate coverage.
"""
import argparse
import concurrent.futures
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import time
import urllib.error
import urllib.request

UTC = dt.timezone.utc
BASE = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
ROOT = pathlib.Path(__file__).resolve().parent / 'public_snapshot'


def fetch(kind, key):
    if kind == 'scoreboard':
        url = BASE + 'scoreboard?dates=' + key + '&limit=100'
    else:
        if not key.isdigit():
            raise ValueError('invalid event ID')
        url = BASE + 'summary?event=' + key
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                raw = response.read(4_000_001)
            known = dt.datetime.now(UTC).isoformat()
            if len(raw) > 4_000_000:
                raise ValueError('response exceeds limit')
            payload = json.loads(raw)
            record = {'url': url, 'known_at': known,
                      'sha256': hashlib.sha256(raw).hexdigest(), 'payload': payload}
            path = ROOT / kind / (key + '.json.gz')
            path.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive creation avoids silently changing any prior observation.
            with path.open('xb') as stream:
                with gzip.GzipFile(fileobj=stream, mode='wb', mtime=0) as out:
                    out.write(json.dumps(record, separators=(',', ':')).encode())
            return payload
        except FileExistsError:
            with gzip.open(path, 'rt') as stream:
                return json.load(stream)['payload']
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt == 2:
                print('FETCH_FAILED', kind, key, type(exc).__name__, flush=True)
                return None
            time.sleep(attempt + 1)
    return None


def dates(start, end):
    day = dt.date.fromisoformat(start)
    finish = dt.date.fromisoformat(end)
    while day <= finish:
        yield day.strftime('%Y%m%d')
        day += dt.timedelta(days=1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--range', action='append', nargs=2, required=True)
    args = p.parse_args()
    days = sorted({day for start, end in args.range for day in dates(start, end)})
    ids = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for data in pool.map(lambda day: fetch('scoreboard', day), days):
            if data is None:
                continue
            for event in data.get('events', []):
                status = event.get('status', {}).get('type', {})
                event_id = str(event.get('id', ''))
                if status.get('completed') is True and event_id.isdigit():
                    ids.add(event_id)
        print('scoreboard_days_requested', len(days), 'final_event_ids', len(ids), flush=True)
        n = sum(x is not None for x in pool.map(lambda event_id: fetch('summary', event_id), sorted(ids)))
    print('summary_responses_saved', n, 'event_ids_requested', len(ids), flush=True)

if __name__ == '__main__':
    main()
