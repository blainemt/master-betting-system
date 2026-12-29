"""Read-only public ESPN retrieval. All evidence is kept in this run's directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
SUMMARY = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='


def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=25) as response:
                return json.load(response)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def fetch(event):
    path = ROOT / 'evidence' / (event + '.json.gz')
    if path.exists():
        with gzip.open(path, 'rt') as stream:
            data = json.load(stream)
    else:
        data = get(SUMMARY + event)
        with gzip.open(path, 'xt') as stream:
            json.dump(data, stream, separators=(',', ':'))
    raw = path.read_bytes()
    comp = data.get('header', {}).get('competitions', [{}])[0]
    return dict(event=event, url=SUMMARY+event, path=str(path.relative_to(ROOT)),
                sha256=hashlib.sha256(raw).hexdigest(), date=comp.get('date'),
                completed=comp.get('status', {}).get('type', {}).get('completed'),
                plays=len(data.get('plays', [])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--season', type=int, default=2026)
    args = parser.parse_args()
    (ROOT / 'evidence').mkdir(exist_ok=True)
    events = []
    for page in (1, 2):
        url = (f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/'
               f'seasons/{args.season}/types/2/events?limit=1000&page={page}')
        data = get(url)
        for item in data['items']:
            events.append(item['$ref'].split('/events/')[1].split('?')[0])
    # Nov 2 is a separate forensic holdout, never part of model fitting.
    board = get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261102')
    events += [e['id'] for e in board['events']]
    results, failures = [], []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch, e): e for e in sorted(set(events))}
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:
                failures.append(dict(event=futures[future], error=str(exc)))
            if (len(results)+len(failures)) % 100 == 0:
                print('retrieved', len(results), 'failed', len(failures), flush=True)
    manifest = dict(season=args.season, fetched_at=time.time(),
                    games=sorted(results, key=lambda r: (r['date'] or '', r['event'])),
                    failures=failures, nba_cdn_probe='403; used ESPN public PBP instead')
    (ROOT / 'history_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('DONE', len(results), 'failures', failures, flush=True)


if __name__ == '__main__':
    main()
