#!/usr/bin/env python3
"""Check frozen R137/R138 selected-player books offline; never access outcomes."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, re, unicodedata
from urllib.parse import parse_qs, urlsplit
from pathlib import Path

HERE = Path(__file__).resolve().parent

def normalized(s):
    return re.sub('[^a-z0-9]+', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())

def top(book, side):
    vals = [(float(p), float(q)) for p, q in book['orderbook_fp'][side + '_dollars']]
    if not vals or any(not (math.isfinite(p) and math.isfinite(q) and 0 < p < 1 and q > 0) for p, q in vals):
        raise ValueError('invalid levels')
    if vals != sorted(vals) or len({p for p, _ in vals}) != len(vals) or vals[-1][1] < 1:
        raise ValueError('unsorted, duplicate or shallow')
    return 1 - vals[-1][0], vals[-1][1]

def iso(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

def run(n, prefix):
    folder = HERE.parent / f'round_{n}'
    summary = json.loads((folder / (prefix + 'summary.json')).read_text())
    packed = (folder / (prefix + 'receipt.json.gz')).read_bytes()
    assert hashlib.sha256(packed).hexdigest() == summary['receipt_sha256']
    receipt = json.loads(gzip.decompress(packed))
    assert receipt['result']['settlement_read'] is False and summary['settlement_read'] is False
    assert receipt['result']['selections'] == summary['selections']
    events, books, requested = {}, {}, set()
    for read in receipt['reads']:
        url = read['url']
        assert ('/nba/scoreboard?' in url or '/events?' in url or '/markets/orderbooks?' in url), url
        raw = base64.b64decode(read['body'], validate=True)
        assert hashlib.sha256(raw).hexdigest() == read['sha256']
        obj = json.loads(raw)
        if 'series_ticker=KXNBAPTS' in url:
            for event in obj['events']:
                assert event['event_ticker'] not in events
                events[event['event_ticker']] = event
        if '/orderbooks?' in url:
            requested.update(parse_qs(urlsplit(url).query).get('tickers', []))
            for book in obj['orderbooks']:
                assert book['ticker'] not in books
                books[book['ticker']] = (book, read)
    counts = collections.Counter()
    discrepancies, missing_books = [], []
    for sel in summary['selections']:
        group = []
        for market in events[sel['event_ticker']]['markets']:
            sub = re.fullmatch(r'(.+?):\s*(\d+)\+', market.get('yes_sub_title') or '')
            if not sub or normalized(sub[1]) != normalized(sel['player']):
                continue
            token = re.fullmatch(re.escape(sel['event_ticker']) + r'-([A-Z0-9]+)-(\d+)', market['ticker'])
            if not token or int(token[2]) != int(sub[2]):
                counts['malformed_listings'] += 1
                continue
            counts['selected_player_listings'] += 1
            ticker = market['ticker']
            if ticker not in books:
                counts['listed_without_book'] += 1
                counts['unbooked_requested' if ticker in requested else 'unbooked_not_requested'] += 1
                try:
                    size = float(market.get('yes_ask_size_fp', market.get('yes_ask_size')))
                    if not math.isfinite(size): raise ValueError()
                    counts['unbooked_listing_yes_size_below_one' if size < 1 else 'unbooked_listing_yes_size_at_least_one'] += 1
                except (TypeError, ValueError):
                    counts['unbooked_listing_yes_size_unknown'] += 1
                missing_books.append(ticker)
                continue
            counts['listed_with_book'] += 1
            book, read = books[ticker]
            try:
                ya, ys = top(book, 'no')
                na, ns = top(book, 'yes')
                if not (0 < ya < 1 and 0 < na < 1 and ya + na >= 1-1e-9): raise ValueError('crossed')
            except (ValueError, TypeError, KeyError, OverflowError):
                counts['invalid_book'] += 1
                continue
            counts['valid_book'] += 1
            group.append((abs((ya + 1-na)/2-.5), ticker))
            if ticker == sel['ticker']:
                checks = {'yes_ask': ya, 'no_ask': na, 'yes_size': ys, 'no_size': ns, 'mid': (ya+1-na)/2}
                mismatch = [k for k,v in checks.items() if not math.isclose(float(sel[k]),v,abs_tol=1e-9)]
                if mismatch: discrepancies.append({'ticker': ticker, 'type': 'quote_fields', 'fields': mismatch})
                else: counts['selected_quote_fields_match'] += 1
                time_ok = (sel['quote_receipt']['start'] == read['start_utc'] and sel['quote_receipt']['end'] == read['end_utc'] and (iso(sel['tip']) - iso(read['end_utc'])).total_seconds() >= 95*60)
                if time_ok: counts['selected_receipt_and_pregame_time_match'] += 1
                else: discrepancies.append({'ticker': ticker, 'type': 'quote_time'})
        group.sort()
        if group and group[0][1] == sel['ticker']: counts['nearest_retained_match'] += 1
        else: discrepancies.append({'ticker': sel['ticker'], 'type': 'nearest', 'reconstructed': group[0][1] if group else None})
        if group and sum(abs(x[0]-group[0][0]) < 1e-12 for x in group) > 1: counts['nearest_mid_ties'] += 1
    counts.update(selected_players=len(summary['selections']), selected_games=len({x['event_id'] for x in summary['selections']}), unique_retained_books=len(books), response_count=len(receipt['reads']))
    return {'round': n, 'counts': dict(sorted(counts.items())), 'discrepancies': discrepancies, 'unbooked_tickers': sorted(missing_books), 'receipt_sha256': summary['receipt_sha256'], 'limits': 'Selected-player retained books only: no full eligible-player enumeration, no independent player identity or selection completeness; unbooked orderbook state unknown; response interval is not exchange time, displayed size is not execution.'}

results = [run(137, 'retry_'), run(138, '')]
(HERE/'pregame_audit.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print(json.dumps(results,sort_keys=True))
