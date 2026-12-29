"""Bounded, read-only verification of prospective native inventories.

Run with ``python3 -m recorder.kalshi_offer_audit --database ... --output ...``.
No capture, schema initialization, outcome scoring, or production writes occur.
Archive lookup is limited to recent raw row IDs, never a full raw-blob scan.
Missing evidence (including evidence outside that window) fails closed.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit
import zlib

VERSION = 'kalshi-native-inventory-v1'
MAX_BYTES = 16 * 1024 * 1024
MAX_METADATA_BYTES = 64 * 1024
EVIDENCE_ERRORS = (ValueError, TypeError, KeyError, AttributeError, IndexError,
                   RecursionError, zlib.error, OverflowError)
TERMS = ('title', 'subtitle', 'yes_sub_title', 'no_sub_title', 'market_type',
         'strike_type', 'floor_strike', 'cap_strike', 'rules_primary', 'rules_secondary')
FORBIDDEN = {'actual', 'result', 'y', 'graded_at', 'settlement_status',
             'settlement_value', 'closing_price', 'probabilities'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def unpack(body, limit=MAX_BYTES):
    """Reject oversized, truncated, concatenated, or trailing compressed input."""
    if len(body) > limit:
        raise ValueError('compressed_body_limit')
    decoder = zlib.decompressobj()
    value = decoder.decompress(body, limit + 1)
    if len(value) > limit or decoder.unconsumed_tail:
        raise ValueError('decompressed_body_limit')
    if not decoder.eof or decoder.unused_data:
        raise ValueError('invalid_zlib_envelope')
    return value


def number(market, key, price=False):
    # Deliberately independent of the capture adapter's conversion helper.
    value = market.get(key + ('_dollars' if price else '_fp'))
    native = value is None
    if native:
        value = market.get(key)
    if value is None:
        return None, 'missing'
    try:
        if isinstance(value, bool):
            raise ValueError()
        value = float(value) / (100 if native and price else 1)
        if not (0 <= value < float('inf')) or (price and value > 1):
            raise ValueError()
        return value, None
    except (TypeError, ValueError, OverflowError):
        return None, 'invalid'


def forbidden(value):
    if isinstance(value, dict):
        return bool(FORBIDDEN.intersection(value)) or any(forbidden(v) for v in value.values())
    if isinstance(value, list):
        return any(forbidden(v) for v in value)
    return False


def timestamp(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('timestamp_without_timezone')
    return parsed


def manifest_checks(rows, start, batch, batch_id, issues):
    """Bind the declared scope to the writer contract and storage envelope."""
    for name in ('schema_version', 'adapter_sha256', 'batch_id', 'league', 'series',
                 'scope', 'request_started_at'):
        if start.get(name) != batch.get(name):
            issues['manifest_' + name] += 1
    for row, record in zip(rows, (start, batch)):
        adapter = record.get('adapter_sha256')
        valid_hash = (isinstance(adapter, str) and len(adapter) == 64
                      and all(ch in '0123456789abcdef' for ch in adapter))
        if (record.get('schema_version') != VERSION or record.get('batch_id') != batch_id
                or record.get('stage') != 'native_inventory_only'
                or record.get('source') != 'Kalshi ladders' or not valid_hash):
            issues['manifest_identity'] += 1
        if (any(row[k] != record.get(k) for k in ('source', 'league', 'series', 'batch_id'))
                or row['fetched_at'] != record.get('observed_at')
                or row['slot'] != rows[0]['slot']):
            issues['manifest_storage_identity'] += 1
        if any(record.get(k) is not False for k in ('candidate_universe_complete', 'decisions_complete',
                                                   'scoring_or_selection_performed', 'promotion')):
            issues['manifest_overclaim'] += 1
        scope = record.get('scope')
        expected = dict(endpoint='/trade-api/v2/events', series_ticker=record.get('series'),
                        status='open', with_nested_markets=True, limit=200,
                        scope_is_full_venue=False)
        if (not isinstance(scope, dict) or set(scope) != set(expected) | {'post_capture_today_filter'}
                or any(scope.get(k) != v or type(scope.get(k)) is not type(v) for k, v in expected.items())
                or type(scope.get('post_capture_today_filter')) is not bool):
            issues['manifest_request_scope'] += 1
        if not isinstance(scope, dict) or scope.get('scope_is_full_venue') is not False:
            issues['full_venue_overclaim'] += 1
        if forbidden(record):
            issues['outcome_or_probability_in_manifest'] += 1
    if (rows[0]['id'] >= rows[1]['id'] or start.get('inventory_complete') is not False
            or not timestamp(start['request_started_at']) <= timestamp(start['observed_at'])
            <= timestamp(batch['observed_at'])):
        issues['manifest_time_or_phase'] += 1


def check_page(c, row, batch, raw_index, issues, totals, contracts, snapshots):
    """Read and release one page and one raw body at a time."""
    def check(condition, code):
        if not condition:
            issues[code] += 1

    meta = json.loads(row['payload_json'])
    check(meta['schema_version'] == VERSION, 'page_schema')
    check(meta['batch_id'] == row['batch_id'] == batch['batch_id'], 'page_batch')
    check(meta['page_index'] == row['page_index'], 'page_index')
    check(meta['encoding'] == 'zlib-jsonl', 'page_encoding')
    receipt = meta['receipt']
    check(receipt['source'] == row['source'] == 'Kalshi ladders', 'page_source')
    check(receipt['league'] == row['league'] == batch['league'], 'page_league')
    check(row['series'] == batch['series'], 'page_series')
    check(receipt['url'] == meta['url'], 'receipt_url')
    check(receipt['fetched_at'] == row['fetched_at'], 'receipt_timestamp')
    check(receipt['slot'] == row['slot'], 'receipt_slot')
    address = urlsplit(meta['url'])
    check(address.scheme == 'https' and address.netloc == 'api.elections.kalshi.com'
          and not address.fragment, 'request_origin')
    query = parse_qs(address.query, keep_blank_values=True)
    check(address.path == '/trade-api/v2/events', 'request_endpoint')
    check(query == dict(series_ticker=[batch['series']], status=['open'],
                        with_nested_markets=['true'], limit=['200'],
                        **({'cursor': [meta['request_cursor']]} if meta['request_cursor'] else {})),
          'request_scope')
    fetched = timestamp(receipt['fetched_at'])
    check(timestamp(batch['request_started_at']) <= timestamp(meta['request_started_at'])
          <= fetched <= timestamp(meta['observed_at']), 'page_time_order')
    check(timestamp(meta['observed_at']) <= timestamp(batch['observed_at']), 'finish_time_order')

    body = unpack(row['body'])
    check(sha(body) == meta['sides_jsonl_sha256'], 'side_body_hash')
    lines = body.splitlines(keepends=True)
    check(all(line.endswith(b'\n') for line in lines), 'side_jsonl_framing')
    check(len(lines) == meta['written_side_count'] == row['side_count'], 'page_side_count')
    records = [json.loads(line) for line in lines]
    ordered = b''.join((r['snapshot_id'] + '\n').encode() for r in records)
    check(sha(ordered) == meta['ordered_snapshot_ids_sha256'], 'page_snapshot_hash')
    snapshots.update(ordered)
    totals['pages'] += 1
    totals['sides'] += len(records)
    totals['compressed_side_bytes'] += len(row['body'])
    totals['expanded_side_bytes'] += len(body)

    key = tuple(receipt[k] for k in ('source', 'league', 'url', 'sha256', 'fetched_at', 'slot'))
    raw_ids = raw_index.get(key, [])
    check(len(raw_ids) == 1, 'raw_receipt_not_unique_in_window')
    if len(raw_ids) != 1:
        return meta
    raw_row = c.execute('SELECT body FROM raw_blob WHERE id=?', (raw_ids[0],)).fetchone()
    source = unpack(raw_row['body'])
    check(sha(source) == receipt['sha256'], 'raw_body_hash')
    data = json.loads(source)
    check((data.get('cursor') or '') == meta['response_cursor'], 'response_cursor')
    events = data['events']
    check(isinstance(events, list) and len(events) == meta['source_event_count'], 'source_event_count')
    expected = []
    for ei, event in enumerate(events):
        for mi, market in enumerate(event['markets']):
            expected.extend((ei, mi, event, market, side) for side in ('yes', 'no'))
    check(len(expected) == len(records), 'native_side_coverage')
    check(len(expected) == 2 * meta['source_market_count'], 'source_market_count')
    totals['markets'] += len(expected) // 2
    totals['raw_receipts_verified'] += 1
    for record, (ei, mi, event, market, side) in zip(records, expected):
        native_event = market.get('event_ticker') or event.get('event_ticker')
        ticker = market.get('ticker')
        identity_ok = all(isinstance(v, str) and v for v in (native_event, ticker))
        if identity_ok and side == 'yes':
            check((native_event, ticker) not in contracts, 'duplicate_native_contract')
            contracts.add((native_event, ticker))
        check(identity_ok, 'missing_native_identity')
        candidate = sha(canonical(['kalshi', native_event, ticker, side])) if identity_ok else None
        snapshot = sha(canonical([candidate, batch['batch_id'], row['page_index'], ei, mi,
                                  side, receipt['sha256'], receipt['fetched_at']]))
        check(record['candidate_id'] == candidate and record['snapshot_id'] == snapshot, 'side_identity')
        check(record['batch_id'] == batch['batch_id'] and record['venue'] == 'kalshi'
              and record['sport'] == batch['league'] and record['schema_version'] == VERSION
              and record['stage'] == 'native_inventory_only', 'record_scope')
        check((record['native_event_id'], record['native_contract_id'], record['side'])
              == (native_event, ticker, side), 'native_identity')
        check(record['source_position'] == [row['page_index'], ei, mi], 'source_position')
        check(record['native_terms'] == {k: market.get(k) for k in TERMS}, 'native_terms')
        check(record['market_status'] == market.get('status'), 'native_status')
        offer = record['offer']
        ask, ask_issue = number(market, side + '_ask', True)
        size, size_issue = number(market, side + '_ask_size')
        check((offer['price'], offer['displayed_size'], offer['price_unit']) == (ask, size, 'probability'),
              'native_price_or_size')
        check(offer['quote_snapshot_id'] == receipt['sha256']
              and offer['source_fetched_at'] == receipt['fetched_at'], 'offer_receipt')
        check(offer['executable'] is None and offer['source_published_at'] is None
              and offer['native_offer_id'] is None, 'invented_offer_evidence')
        check(fetched <= timestamp(record['observed_at']) <= timestamp(meta['observed_at']), 'record_time_order')
        check(not forbidden(record), 'outcome_or_probability_in_inventory')
        check(record['decision_at'] is None and record['candidate_universe_complete'] is False
              and record['lineage'] == dict(model_id=None, fit_id=None, calibrator_id=None,
                                            feature_snapshot_id=None), 'invented_model_evidence')
        mapping = record['event_mapping_status']
        check(mapping in ('matched', 'unmatched', 'mapping_error'), 'mapping_status')
        check((record['event_id'] is not None) == (mapping == 'matched'), 'mapping_consistency')
        if side == 'yes' and mapping != 'matched':
            totals['unmatched_markets'] += 1
        reasons = ['model_not_evaluated', 'contract_semantics_not_parsed']
        if mapping != 'matched':
            reasons.append('event_' + mapping)
        if not identity_ok:
            reasons.append('missing_native_identity')
        if ask_issue:
            reasons.append('ask_' + ask_issue)
        elif ask == 0:
            reasons.append('ask_zero')
        if size_issue:
            reasons.append('ask_size_' + size_issue)
        elif size == 0:
            reasons.append('ask_size_zero')
        active = market.get('status') in ('open', 'active')
        if not active:
            reasons.append('market_not_open')
        unavailable = not identity_ok or not active or ask is None or ask == 0 or size == 0 or size_issue == 'invalid'
        totals['unavailable_sides'] += unavailable
        check(record['selection'] == dict(status='unavailable' if unavailable else 'abstained',
                                          reason_codes=reasons, gate_trace=[]), 'selection_accounting')
    return meta


def audit_batch(c, batch_id, capture_high, page_high, raw_index):
    issues, totals = Counter(), Counter()
    # Metadata sizes first, at most three rows: an ambiguous batch is never
    # allowed to materialize an unbounded number of manifests or their bodies.
    headers = c.execute('SELECT id,phase,length(CAST(payload_json AS BLOB)) AS n '
                        'FROM kalshi_offer_capture WHERE batch_id=? AND id<=? ORDER BY id LIMIT 3',
                        (batch_id, capture_high)).fetchall()
    started = [r for r in headers if r['phase'] == 'started']
    finished = [r for r in headers if r['phase'] == 'finished']
    if len(started) != 1 or len(finished) != 1 or len(headers) != 2:
        return dict(batch_id=batch_id, status='incomplete_or_ambiguous_manifests',
                    manifest_ids=[r['id'] for r in headers], inventory_verified=False,
                    issues={'manifest_phase_count': 1}, observed_counts={})
    if any(r['n'] is None or r['n'] > MAX_METADATA_BYTES for r in headers):
        return dict(batch_id=batch_id, status='incomplete_or_unverified',
                    manifest_ids=[r['id'] for r in headers], inventory_verified=False,
                    issues={'manifest_metadata_limit': 1}, observed_counts={})
    rows = [c.execute('SELECT * FROM kalshi_offer_capture WHERE id=?', (r['id'],)).fetchone()
            for r in (started[0], finished[0])]
    start, batch = (json.loads(r['payload_json']) for r in rows)
    manifest_checks(rows, start, batch, batch_id, issues)
    contracts, snapshots, cursors = set(), hashlib.sha256(), set()
    expected_cursor, first_page, last_page = '', None, None
    # IDs and lengths only first: do not materialize all compressed page bodies.
    page_rows = c.execute('SELECT id,page_index,length(body) AS n,'
                         'length(CAST(payload_json AS BLOB)) AS metadata_bytes FROM kalshi_offer_page '
                         'WHERE batch_id=? AND id<=? ORDER BY page_index,id LIMIT 101', (batch_id, page_high)).fetchall()
    if len(page_rows) > 100:
        issues['page_limit'] += 1
    for index, small in enumerate(page_rows[:100]):
        if small['page_index'] != index:
            issues['page_sequence'] += 1
        if small['n'] is None or small['n'] > MAX_BYTES:
            issues['compressed_body_limit'] += 1
            continue
        if small['metadata_bytes'] is None or small['metadata_bytes'] > MAX_METADATA_BYTES:
            issues['page_metadata_limit'] += 1
            continue
        page = c.execute('SELECT * FROM kalshi_offer_page WHERE id=?', (small['id'],)).fetchone()
        if page['slot'] != rows[1]['slot']:
            issues['page_manifest_slot'] += 1
        try:
            meta = check_page(c, page, batch, raw_index, issues, totals, contracts, snapshots)
            if meta['request_cursor'] != expected_cursor or meta['request_cursor'] in cursors:
                issues['cursor_chain'] += 1
            cursors.add(meta['request_cursor'])
            expected_cursor = meta['response_cursor']
            if first_page is None:
                first_page = meta
            last_page = meta
        except EVIDENCE_ERRORS as error:
            issues['malformed_or_oversized_page:' + type(error).__name__] += 1
    checks = dict(page_count=totals['pages'], stored_page_count=totals['pages'],
                  source_market_count=totals['markets'], unique_native_contract_count=len(contracts),
                  written_side_count=totals['sides'], stored_side_count=totals['sides'],
                  unmodeled_side_count=totals['sides'], unmatched_market_count=totals['unmatched_markets'],
                  unavailable_side_count=totals['unavailable_sides'], ordered_snapshot_ids_sha256=snapshots.hexdigest())
    for name, value in checks.items():
        if batch.get(name) != value:
            issues['manifest_' + name] += 1
    if last_page is None or expected_cursor:
        issues['terminal_page_missing'] += 1
    elif (batch.get('first_source_fetched_at') != first_page['receipt']['fetched_at']
          or batch.get('last_source_fetched_at') != last_page['receipt']['fetched_at']):
        issues['manifest_fetch_window'] += 1
    claimed = batch.get('inventory_complete') is True
    eligible = (claimed and batch.get('terminal_page_seen') is True and batch.get('counts_reconciled') is True
                and batch.get('error_type') is None and batch.get('issues') == [])
    return dict(batch_id=batch_id, league=batch.get('league'), series=batch.get('series'),
                adapter_sha256=batch.get('adapter_sha256'), scope=batch.get('scope'),
                manifest_ids=[r['id'] for r in headers], page_ids=[r['id'] for r in page_rows],
                first_source_fetched_at=batch.get('first_source_fetched_at'),
                last_source_fetched_at=batch.get('last_source_fetched_at'),
                manifest_claims_inventory_complete=claimed, inventory_verified=bool(eligible and not issues),
                status='verified_requested_inventory' if eligible and not issues else 'incomplete_or_unverified',
                issues=dict(sorted(issues.items())), observed_counts=dict(totals))


def audit(database, *, batch_limit=24, raw_window=2000):
    if not 1 <= batch_limit <= 100 or not 1 <= raw_window <= 5000:
        raise ValueError('audit bounds: 1..100 batches; 1..5000 raw row IDs')
    database = Path(database).resolve()
    result = dict(schema_version='native-inventory-audit-v2', database=str(database),
                  observed_at=datetime.now(timezone.utc).isoformat(), read_only=True,
                  candidate_universe_complete=False, decisions_complete=False,
                  scoring_or_selection_performed=False, promotion=False,
                  batch_limit=batch_limit, raw_window=raw_window, batches=[])
    if not database.is_file():
        return dict(result, status='database_missing')
    c = None
    try:
        c = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=1, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA query_only=ON')
        c.execute('PRAGMA cache_size=-2048')
        # Prevent accidental whole-table work on an unexpected schema/query plan.
        c.set_progress_handler(lambda: 1, 2_000_000)
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = sorted({'kalshi_offer_capture', 'kalshi_offer_page', 'raw_blob'} - tables)
        if missing:
            return dict(result, status='inventory_schema_missing', missing_tables=missing)
        # Durable pages/receipts precede finished manifests; freeze capture first.
        highs = {name: c.execute('SELECT coalesce(max(id),0) FROM ' + table).fetchone()[0]
                 for name, table in [('capture', 'kalshi_offer_capture'), ('page', 'kalshi_offer_page'), ('raw', 'raw_blob')]}
        result['high_watermarks'] = highs
        result['raw_id_lower_exclusive'] = max(0, highs['raw'] - raw_window)
        raw_rows = c.execute('SELECT id,source,league,url,sha256,fetched_at,slot,length(body) AS n FROM raw_blob '
                             'WHERE id>? AND id<=? ORDER BY id',
                             (result['raw_id_lower_exclusive'], highs['raw'])).fetchall()
        raw_index = defaultdict(list)
        for row in raw_rows:
            if row['n'] is not None and row['n'] <= MAX_BYTES:
                raw_index[tuple(row[k] for k in ('source', 'league', 'url', 'sha256', 'fetched_at', 'slot'))].append(row['id'])
        ids = c.execute('SELECT batch_id FROM kalshi_offer_capture WHERE id<=? '
                        'ORDER BY id DESC LIMIT ?', (highs['capture'], batch_limit * 2)).fetchall()
        batches = list(dict.fromkeys(row['batch_id'] for row in ids))[:batch_limit]
        for batch_id in batches:
            try:
                batch = audit_batch(c, batch_id, highs['capture'], highs['page'], raw_index)
            except EVIDENCE_ERRORS as error:
                # Keep the candidate denominator's failed checkpoint visible;
                # a corrupt batch must not erase the healthy batches around it.
                batch = dict(batch_id=batch_id, status='malformed_batch', inventory_verified=False,
                             issues={'malformed_batch:' + type(error).__name__: 1}, observed_counts={})
            result['batches'].append(batch)
        result['status'] = 'bounded_audit_finished' if batches else 'no_inventory_batches'
        result['verified_batch_count'] = sum(b['inventory_verified'] for b in result['batches'])
        result['unverified_batch_count'] = len(batches) - result['verified_batch_count']
        result['raw_metadata_rows_read'] = len(raw_rows)
        return result
    except sqlite3.DatabaseError as error:
        return dict(result, status='database_read_failed', batches=[],
                    read_error=type(error).__name__, verified_batch_count=0, unverified_batch_count=0)
    finally:
        if c is not None:
            c.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--batch-limit', type=int, default=24)
    parser.add_argument('--raw-window', type=int, default=2000)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output.exists():
        parser.error('output already exists; choose a new evidence path')
    result = audit(args.database, batch_limit=args.batch_limit, raw_window=args.raw_window)
    result['audit_source_sha256'] = sha(Path(__file__).read_bytes())
    with output.open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(json.dumps({k: result[k] for k in ('status', 'verified_batch_count', 'unverified_batch_count') if k in result}))


if __name__ == '__main__':
    main()
