#!/usr/bin/env python3
"""Offline pregame custody audit, no network or settlement access.

Reconstruct nearest-mid choice among retained, valid books for each frozen
selected player; separately count that player's listed rungs with no book.
This is not an independent reconstruction of all eligible players.
"""
import base64
import collections
import gzip
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / 'round_140'


def norm(s):
    return re.sub('[^a-z0-9]+', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())


def top(book, side):
    vals = [(float(p), float(q)) for p, q in book['orderbook_fp'][side + '_dollars']]
    if not vals or any(not (math.isfinite(p) and math.isfinite(q) and 0 < p < 1 and q > 0) for p, q in vals):
        raise ValueError('invalid levels')
    if vals != sorted(vals) or len(set(p for p, _ in vals)) != len(vals) or vals[-1][1] < 1:
        raise ValueError('invalid order or size')
    return 1 - vals[-1][0]


summary = json.loads((PREV / 'summary.json').read_text())
packed = (PREV / 'receipt.json.gz').read_bytes()
assert hashlib.sha256(packed).hexdigest() == summary['receipt_sha256']
receipt = json.loads(gzip.decompress(packed))
assert receipt['result']['settlement_read'] is False
events, books = {}, {}
for item in receipt['reads']:
    raw = base64.b64decode(item['body'], validate=True)
    assert hashlib.sha256(raw).hexdigest() == item['sha256']
    obj = json.loads(raw)
    if 'series_ticker=KXNBAPTS' in item['url']:
        events.update((e['event_ticker'], e) for e in obj['events'])
    if '/orderbooks?' in item['url']:
        for book in obj['orderbooks']:
            assert book['ticker'] not in books
            books[book['ticker']] = book

out = collections.Counter()
mismatches = []
unbooked = []
for selected in summary['selections']:
    group = []
    event = events[selected['event_ticker']]
    for market in event['markets']:
        sub = market.get('yes_sub_title') or ''
        subtitle = re.fullmatch(r'(.+?):\s*(\d+)\+', sub)
        if not subtitle or norm(subtitle[1]) != norm(selected['player']):
            continue
        ticker = market['ticker']
        pattern = re.escape(event['event_ticker']) + r'-([A-Z0-9]+)-(\d+)'
        token = re.fullmatch(pattern, ticker)
        if not token or int(token[2]) != int(subtitle[2]):
            out['malformed_player_listings'] += 1
            continue
        out['matching_player_listings'] += 1
        if ticker not in books:
            out['listed_without_book'] += 1
            try:
                size = float(market.get('yes_ask_size_fp', market.get('yes_ask_size')))
                bucket = 'listing_yes_size_below_one' if size < 1 else 'listing_yes_size_at_least_one'
            except (TypeError, ValueError):
                bucket = 'listing_yes_size_missing_or_invalid'
            out[bucket] += 1
            unbooked.append(ticker)
            continue
        out['listed_with_book'] += 1
        try:
            ya, na = top(books[ticker], 'no'), top(books[ticker], 'yes')
            if not (0 < ya < 1 and 0 < na < 1 and ya + na >= 1 - 1e-9):
                raise ValueError('crossed book')
        except (ValueError, TypeError, KeyError, OverflowError):
            out['book_invalid'] += 1
            continue
        out['book_valid'] += 1
        group.append((abs((ya + 1 - na) / 2 - .5), ticker))
    group.sort()
    if not group or group[0][1] != selected['ticker']:
        mismatches.append({'selected': selected['ticker'], 'reconstructed': group[0][1] if group else None})
    else:
        out['selected_matches_retained_books'] += 1
    if group and sum(abs(x[0] - group[0][0]) < 1e-12 for x in group) > 1:
        out['players_with_nearest_mid_ties'] += 1

out.update(selected_players=len(summary['selections']), selected_games=len({x['event_id'] for x in summary['selections']}), total_unique_retained_books=len(books), response_count=len(receipt['reads']))
result = {'counts': dict(sorted(out.items())), 'mismatches': mismatches, 'unbooked_tickers': sorted(unbooked), 'receipt_sha256': summary['receipt_sha256'], 'limitations': 'Only selected-player listed rungs are checked; no proof of full candidate or source completeness, independent identity, booking consistency, execution, future finality, or settlement. Unbooked rungs have unknown orderbook state.'}
(HERE / 'r140_selection_audit.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, sort_keys=True))
