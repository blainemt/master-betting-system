"""Enumerate public sports events and EVERY market rung, without price filters.

Only public GETs are implemented. No account credentials or execution imports.
An exhausted event cursor plus a per-event exhausted market cursor is recorded;
this is a time-stamped API snapshot, not a promise about future listings.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlencode
import requests

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import HERE, PT, event_day, now, sport_for, stamp, write

API = 'https://api.elections.kalshi.com/trade-api/v2'
SPORT_PATHS = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl',
               'cfb': 'football/college-football', 'cbb': 'basketball/mens-college-basketball',
               'wbb': 'basketball/womens-college-basketball'}


class PublicClient:
    def __init__(self):
        self.receipts = []
        self.lock = threading.Lock()

    def get(self, path, **params):
        url = API+path if path.startswith('/') else path
        if not url.startswith((API+'/', 'https://site.api.espn.com/')):
            raise ValueError('Unapproved public read endpoint')
        if url.startswith(API+'/'):
            endpoint=url[len(API):].split('?')[0]
            if endpoint not in ('/series','/events','/markets','/multivariate_event_collections/KXMVECROSSCATEGORY-R'):
                raise ValueError('Only public series/event/market/collection reads are implemented')
        for attempt in range(5):
            at = now()
            try:
                r = requests.get(url, params=params, timeout=45)
                with self.lock:
                    self.receipts.append(dict(method='GET', url=r.url, status=r.status_code, at=at))
                r.raise_for_status()
                return r.json(), at
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(min(8, 1+2*attempt))

    def pages(self, path, field, **params):
        cursor = ''; seen = set()
        while True:
            d, at = self.get(path, **dict(params, **({'cursor': cursor} if cursor else {})))
            yield d, at
            cursor = d.get('cursor') or ''
            if not cursor:
                break
            if cursor in seen:
                raise ValueError('Repeated pagination cursor; coverage is incomplete')
            seen.add(cursor)


def capture(days, out, workers=5):
    out = Path(out).resolve()
    if out.exists():
        raise ValueError('Use a new capture directory')
    out.mkdir(parents=True)
    client = PublicClient(); started = now(); failures = []
    series, _ = client.get('/series', category='Sports', include_product_metadata='true')
    smap = {s['ticker']: s for s in series['series']}
    write(out/'series.json.gz', series)
    col, at = client.get('/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    write(out/'collection.json.gz', dict(captured_at=at, payload=col))
    assoc = {e['ticker']: e for e in col['multivariate_contract']['associated_events']}
    start_ts = int(datetime.fromisoformat(min(days)).replace(tzinfo=PT).timestamp())
    events = {}; selected = {}; undated = {}; scanned = 0; pages = 0
    # No status filter: includes tonight's already-closed games. Metadata only;
    # exact event-scoped market pagination happens below.
    for d, at in client.pages('/events', 'events', limit=200, min_close_ts=start_ts,
                              with_milestones='true'):
        pages += 1
        milestone_days = {}
        for m in d.get('milestones', []):
            ts = stamp(m.get('start_date'))
            if ts:
                for e in m.get('related_event_tickers', [])+m.get('primary_event_tickers', []):
                    milestone_days[e] = ts.astimezone(PT).date().isoformat()
        for e in d['events']:
            scanned += 1
            if e.get('series_ticker') not in smap and e.get('category') != 'Sports':
                continue
            ticker = e['event_ticker']; day = milestone_days.get(ticker) or event_day(ticker)
            row = dict(e, _capture_utc=at, _slate_day=day)
            events[ticker] = row
            if day in days:
                selected[ticker] = row
            elif day is None:
                undated[ticker] = row
        if pages % 10 == 0:
            print(json.dumps(dict(event_pages=pages, scanned=scanned, sports=len(events), selected=len(selected))), flush=True)
    # The combo collection supplies an independent inventory cross-check, never
    # the sole discovery source. Date tokens can exist outside the series filter.
    for ticker, rules in assoc.items():
        if event_day(ticker) in days and ticker not in selected and (ticker.split('-')[0] in smap or ticker in events):
            selected[ticker] = dict(event_ticker=ticker, series_ticker=ticker.split('-')[0],
                                    _slate_day=event_day(ticker), _discovery='collection_crosscheck')
    write(out/'event_inventory.json.gz', dict(events=list(events.values()),
          selected=list(selected), undated=list(undated), scanned=scanned, pages=pages, exhausted=True))
    # Undated events cannot silently disappear (futures, tournaments, outrights).
    # Inspect their native occurrence dates too; retain an explicit unresolved list.
    jobs = {**undated, **selected}; markets = []; event_audit = []
    def pull(item):
        ticker, event = item; rows = []; npages = 0
        for d, at in client.pages('/markets', 'markets', event_ticker=ticker, limit=1000):
            npages += 1
            for m in d['markets']:
                if m['event_ticker'] != ticker:
                    raise ValueError('Event filter returned an unrelated market')
                md = event.get('_slate_day')
                if not md:
                    ts = stamp(m.get('occurrence_datetime')) or stamp(event.get('strike_date'))
                    md = ts.astimezone(PT).date().isoformat() if ts else None
                if ticker in selected or md in days:
                    rows.append(dict(m, _capture_utc=at, _slate_day=md,
                                     _sport=sport_for(ticker.split('-')[0], smap.get(ticker.split('-')[0])),
                                     _combo_rules=assoc.get(ticker), _event_metadata=event))
        return rows, dict(event=ticker, pages=npages, captured_markets=len(rows), exhausted=True,
                          undated=ticker in undated)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future = {pool.submit(pull, item): item[0] for item in jobs.items()}
        for f in as_completed(future):
            try:
                rows, audit = f.result(); markets.extend(rows); event_audit.append(audit)
            except Exception as ex:
                failures.append(dict(event=future[f], error=str(ex)))
            if len(event_audit) % 200 == 0:
                print('market events', len(event_audit), '/', len(jobs), 'markets', len(markets), flush=True)
    markets = list({m['ticker']: m for m in markets}.values())
    write(out/'markets.json.gz', sorted(markets, key=lambda m: m['ticker']))
    write(out/'event_audit.json.gz', event_audit)
    for day in sorted(days):
        for sport, path in SPORT_PATHS.items():
            try:
                url = f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard'
                payload, at = client.get(url, dates=day.replace('-', ''), limit=1000, groups=50 if sport in ('cbb', 'wbb') else '')
                write(out/f'espn_{sport}_{day}.json.gz', dict(captured_at=at, payload=payload))
            except Exception as ex:
                failures.append(dict(source=f'espn_{sport}_{day}', error=str(ex)))
    for sport in ('nba', 'nhl', 'nfl', 'cfb'):
        try:
            payload, at = client.get(f'https://site.api.espn.com/apis/site/v2/sports/{SPORT_PATHS[sport]}/injuries', limit=1000)
            write(out/f'injuries_{sport}.json.gz', dict(captured_at=at, payload=payload))
        except Exception as ex:
            failures.append(dict(source=f'injuries_{sport}', error=str(ex)))
    summary = dict(started=started, completed=now(), dates=sorted(days), sports_series=len(smap),
                   event_pages=pages, all_events_scanned=scanned, sports_events=len(events),
                   selected_events=len(selected), undated_events_inspected=len(undated), markets=len(markets),
                   by_day=dict(Counter(m['_slate_day'] for m in markets)),
                   by_sport=dict(Counter(m['_sport'] for m in markets)), failures=failures,
                   complete_for_identified_slate_events=not failures,
                   limitation='Undated events without native occurrence/strike dates cannot be assigned to a slate; full inventory retained.',
                   official_docs=['https://docs.kalshi.com/api-reference/events/get-events',
                                  'https://docs.kalshi.com/api-reference/market/get-series-list'])
    write(out/'receipts.json.gz', client.receipts); write(out/'summary.json', summary)
    print(json.dumps(summary, indent=2), flush=True)
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--dates', nargs='+', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--workers', type=int, default=5)
    a = ap.parse_args(); capture(set(a.dates), a.out, a.workers)
