"""Independent audit: synthetic local receipts; never HTTP or a live database."""
import hashlib
import json
import sqlite3
from types import SimpleNamespace
import zlib

import pytest

from recorder.kalshi_offer_audit import audit, canonical, sha, unpack
from recorder.kalshi_offer_inventory import OfferInventory, now
from recorder.storage import connect, raw

URL = ('https://api.elections.kalshi.com/trade-api/v2/events?'
       'series_ticker=KXNBAPTS&status=open&with_nested_markets=true&limit=200')


@pytest.fixture
def saved(tmp_path):
    path = tmp_path / 'capture.db'
    c = connect(path)
    src = SimpleNamespace(c=c, slot='test-slot', today_only=True)
    inventory = OfferInventory(src, 'nba', 'KXNBAPTS', 'player_points')
    requested = now()
    data = dict(events=[dict(event_ticker='NATIVE-GAME', markets=[
        dict(ticker='KNOWN', status='active', yes_ask=81, no_ask_dollars='.24',
             yes_ask_size_fp='2.5', title='Player: 10+'),
        dict(ticker='UNPARSED', status='active', yes_ask_dollars='NaN', no_ask=None),
        dict(ticker='CLOSED', status='finalized', yes_ask=10, no_ask=90,
             result='yes', settlement_value=100),
    ]), dict(event_ticker='UNMATCHED', markets=[dict(ticker='OTHER', status='active',
                                                   yes_ask=76, no_ask=29)])])
    body = json.dumps(data).encode()
    fetched = now()
    raw(c, 'Kalshi ladders', 'nba', URL, body, fetched, src.slot)
    src.last_receipt = dict(source='Kalshi ladders', league='nba', url=URL,
                            sha256=sha(body), fetched_at=fetched, slot=src.slot)
    inventory.page(data, URL, '', requested,
                   lambda e: dict(event_id='game', start_utc='2026-11-07T23:00:00+00:00')
                   if e['event_ticker'] == 'NATIVE-GAME' else None)
    inventory.finish()
    yield path, c, src, inventory
    c.close()


def change(c, table, column, value, where='1=1'):
    # Corruption controls ONLY in the test-owned temporary DB. Production audit
    # never imports writable storage or removes append-only protection.
    c.execute('DROP TRIGGER immutable_' + table + '_UPDATE')
    c.execute(f'UPDATE {table} SET {column}=? WHERE {where}', (value,))


def mutate_manifest(c, edit):
    row = c.execute("SELECT payload_json FROM kalshi_offer_capture WHERE phase='finished'").fetchone()
    value = json.loads(row[0])
    edit(value)
    change(c, 'kalshi_offer_capture', 'payload_json', json.dumps(value), "phase='finished'")


def mutate_sides(c, edit):
    row = c.execute('SELECT body,payload_json FROM kalshi_offer_page').fetchone()
    rows = [json.loads(s) for s in zlib.decompress(row['body']).splitlines()]
    edit(rows)
    body = b''.join(canonical(r) + b'\n' for r in rows)
    meta = json.loads(row['payload_json'])
    meta['sides_jsonl_sha256'] = sha(body)
    change(c, 'kalshi_offer_page', 'body', zlib.compress(body))
    c.execute('UPDATE kalshi_offer_page SET payload_json=?', (json.dumps(meta),))


def test_verified_inventory_retains_rejected_native_sides(saved):
    path, c, _, _ = saved
    before = c.execute('SELECT sum(length(body)) FROM raw_blob').fetchone()[0]
    a = audit(path)
    assert a['verified_batch_count'] == 1
    b = a['batches'][0]
    assert b['issues'] == {} and b['inventory_verified']
    assert b['observed_counts']['sides'] == 8
    assert b['observed_counts']['markets'] == 4
    assert b['observed_counts']['unmatched_markets'] == 1
    assert b['observed_counts']['unavailable_sides'] == 4
    assert b['observed_counts']['raw_receipts_verified'] == 1
    assert c.execute('SELECT sum(length(body)) FROM raw_blob').fetchone()[0] == before
    assert not a['candidate_universe_complete'] and not a['decisions_complete'] and not a['promotion']


@pytest.mark.parametrize('field,value,issue', [
    ('side', 'no', 'native_identity'),
    ('source_position', [0, 0, 99], 'source_position'),
    ('candidate_id', 'forged', 'side_identity'),
    ('decision_at', '2026-11-06T00:00:00+00:00', 'invented_model_evidence'),
    ('result', 'yes', 'outcome_or_probability_in_inventory'),
])
def test_self_consistent_page_hash_cannot_hide_record_corruption(saved, field, value, issue):
    path, c, _, _ = saved
    mutate_sides(c, lambda r: r[0].update({field: value}))
    a = audit(path)
    assert not a['batches'][0]['inventory_verified']
    assert a['batches'][0]['issues'][issue]
    assert 'side_body_hash' not in a['batches'][0]['issues']


def test_self_consistent_page_hash_cannot_hide_changed_price(saved):
    path, c, _, _ = saved
    mutate_sides(c, lambda r: r[0]['offer'].update(price=.99))
    assert audit(path)['batches'][0]['issues']['native_price_or_size'] == 1


def test_side_missing_despite_rehashed_body(saved):
    path, c, _, _ = saved
    mutate_sides(c, lambda r: r.pop())
    b = audit(path)['batches'][0]
    assert not b['inventory_verified']
    assert b['issues']['native_side_coverage'] and b['issues']['manifest_written_side_count']


def test_corrupt_raw_body_detected(saved):
    path, c, _, _ = saved
    body = json.loads(zlib.decompress(c.execute('SELECT body FROM raw_blob').fetchone()[0]))
    body['events'][0]['markets'][0]['yes_ask'] = 30
    change(c, 'raw_blob', 'body', zlib.compress(json.dumps(body).encode()))
    issues = audit(path)['batches'][0]['issues']
    assert issues['raw_body_hash'] and issues['native_price_or_size']


@pytest.mark.parametrize('field,value,issue', [
    ('written_side_count', 99, 'manifest_written_side_count'),
    ('ordered_snapshot_ids_sha256', 'wrong', 'manifest_ordered_snapshot_ids_sha256'),
    ('candidate_universe_complete', True, 'manifest_overclaim'),
    ('promotion', True, 'manifest_overclaim'),
])
def test_manifest_self_claims_do_not_certify_capture(saved, field, value, issue):
    path, c, _, _ = saved
    mutate_manifest(c, lambda m: m.update({field: value}))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues'][issue]


def test_archive_window_miss_is_explicit_and_never_verified(saved):
    path, c, _, _ = saved
    for i in range(3):
        raw(c, 'other', 'nba', 'https://example.test/' + str(i), b'{}', now(), 'other')
    a = audit(path, raw_window=1)
    assert a['raw_metadata_rows_read'] == 1
    assert a['batches'][0]['issues']['raw_receipt_not_unique_in_window'] == 1
    assert not a['batches'][0]['inventory_verified']


def test_started_capture_is_retained_as_incomplete(saved):
    path, _, src, _ = saved
    unfinished = OfferInventory(src, 'nhl', 'KXNHLPTS', 'player_points')
    a = audit(path)
    assert a['verified_batch_count'] == 1 and a['unverified_batch_count'] == 1
    assert a['batches'][0]['batch_id'] == unfinished.batch_id
    assert a['batches'][0]['status'] == 'incomplete_or_ambiguous_manifests'


def test_two_pages_cursor_and_complete_empty_terminal(saved):
    path, _, src, _ = saved
    inventory = OfferInventory(src, 'nba', 'KXNBAPTS', 'player_points')
    for cursor, response in [('', 'next'), ('next', '')]:
        requested = now()
        url = URL + ('&cursor=next' if cursor else '')
        data = dict(events=[], cursor=response)
        body = json.dumps(data).encode()
        fetched = now()
        raw(src.c, 'Kalshi ladders', 'nba', url, body, fetched, src.slot)
        src.last_receipt = dict(source='Kalshi ladders', league='nba', url=url,
                                sha256=sha(body), fetched_at=fetched, slot=src.slot)
        inventory.page(data, url, cursor, requested, lambda e: None)
    inventory.finish()
    a = audit(path)
    assert a['verified_batch_count'] == 2
    assert a['batches'][0]['observed_counts']['sides'] == 0
    assert a['batches'][0]['observed_counts']['pages'] == 2


def test_missing_database_does_not_create_it(tmp_path):
    path = tmp_path / 'absent.db'
    assert audit(path)['status'] == 'database_missing'
    assert not path.exists()


def test_missing_schema_is_not_initialized(tmp_path):
    path = tmp_path / 'old.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE unrelated(id)')
    assert audit(path)['status'] == 'inventory_schema_missing'
    with sqlite3.connect(path) as c:
        assert c.execute('SELECT name FROM sqlite_master').fetchall() == [('unrelated',)]


@pytest.mark.parametrize('body,limit', [
    (zlib.compress(b'a' * 101), 100),
    (zlib.compress(b'abc')[:-1], 100),
    (zlib.compress(b'abc') + b'trailing', 100),
    (zlib.compress(b'abc') + zlib.compress(b'def'), 100),
])
def test_bounded_decompression_rejects_invalid_envelopes(body, limit):
    with pytest.raises(ValueError):
        unpack(body, limit)


def mutate_all_manifests(c, edit):
    rows = c.execute('SELECT id,payload_json FROM kalshi_offer_capture').fetchall()
    c.execute('DROP TRIGGER immutable_kalshi_offer_capture_UPDATE')
    for row in rows:
        value = json.loads(row['payload_json'])
        edit(value)
        c.execute('UPDATE kalshi_offer_capture SET payload_json=? WHERE id=?',
                  (json.dumps(value), row['id']))


@pytest.mark.parametrize('field,value', [
    ('endpoint', '/trade-api/v2/markets'),
    ('series_ticker', 'SOME-OTHER-SERIES'),
    ('status', 'closed'),
    ('with_nested_markets', False),
    ('limit', 999),
    ('post_capture_today_filter', 'true'),
])
def test_self_consistent_manifest_scope_must_match_native_request(saved, field, value):
    path, c, _, _ = saved
    mutate_all_manifests(c, lambda m: m['scope'].update({field: value}))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['manifest_request_scope']


@pytest.mark.parametrize('field,value', [
    ('stage', 'selected_policy'),
    ('source', 'different-source'),
    ('adapter_sha256', 'not-a-source-hash'),
])
def test_consistent_manifest_claims_still_need_valid_identity(saved, field, value):
    path, c, _, _ = saved
    mutate_all_manifests(c, lambda m: m.update({field: value}))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['manifest_identity']


@pytest.mark.parametrize('column,value', [
    ('source', 'different-source'), ('league', 'nhl'),
    ('series', 'OTHER'), ('fetched_at', 'invalid'), ('slot', 'other-slot'),
])
def test_manifest_storage_columns_are_bound_to_payload(saved, column, value):
    path, c, _, _ = saved
    change(c, 'kalshi_offer_capture', column, value, "phase='finished'")
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['manifest_storage_identity']


@pytest.mark.parametrize('url', [
    URL.replace('https:', 'http:'),
    URL.replace('api.elections.kalshi.com', 'other.example.test'),
    URL + '#unarchived-fragment',
    URL + '&extra=',
])
def test_receipt_and_page_agreement_cannot_hide_wrong_request_origin_or_query(saved, url):
    path, c, _, _ = saved
    meta = json.loads(c.execute('SELECT payload_json FROM kalshi_offer_page').fetchone()[0])
    meta['url'] = meta['receipt']['url'] = url
    change(c, 'raw_blob', 'url', url)
    change(c, 'kalshi_offer_page', 'payload_json', json.dumps(meta))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified']
    assert b['issues'].get('request_origin') or b['issues'].get('request_scope')


@pytest.mark.parametrize('payload', ['{broken-json', '[]', 'null', '{"scope": []}'])
def test_bad_manifest_is_explicit_without_discarding_healthy_batches(saved, payload):
    path, c, src, inventory = saved
    change(c, 'kalshi_offer_capture', 'payload_json', payload, "phase='finished'")
    healthy = OfferInventory(src, 'nba', 'KXNBAPTS', 'player_points')
    requested = now()
    body = b'{"events": []}'
    fetched = now()
    raw(c, 'Kalshi ladders', 'nba', URL, body, fetched, src.slot)
    src.last_receipt = dict(source='Kalshi ladders', league='nba', url=URL,
                            sha256=sha(body), fetched_at=fetched, slot=src.slot)
    healthy.page(json.loads(body), URL, '', requested, lambda e: None)
    healthy.finish()
    a = audit(path)
    by_id = {b['batch_id']: b for b in a['batches']}
    assert by_id[healthy.batch_id]['inventory_verified']
    assert not by_id[inventory.batch_id]['inventory_verified']
    assert by_id[inventory.batch_id]['issues']
    assert a['verified_batch_count'] == a['unverified_batch_count'] == 1


def test_oversized_manifest_never_gets_parsed(saved):
    path, c, _, _ = saved
    change(c, 'kalshi_offer_capture', 'payload_json', ' ' * (64 * 1024 + 1), "phase='finished'")
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['manifest_metadata_limit']


def test_incompatible_schema_returns_read_failure_without_initializing(tmp_path):
    path = tmp_path / 'wrong-schema.db'
    with sqlite3.connect(path) as c:
        for name in ('raw_blob', 'kalshi_offer_capture', 'kalshi_offer_page'):
            c.execute('CREATE TABLE ' + name + '(wrong_column)')
    a = audit(path)
    assert a['status'] == 'database_read_failed'
    assert not a['batches'] and not a['promotion']


def test_unreadable_database_returns_failure_not_a_partial_inventory(saved, monkeypatch):
    path, _, _, _ = saved
    def refuse(*args, **kwargs):
        raise sqlite3.OperationalError('test-only open refusal')
    monkeypatch.setattr('recorder.kalshi_offer_audit.sqlite3.connect', refuse)
    a = audit(path)
    assert a['status'] == 'database_read_failed'
    assert a['read_error'] == 'OperationalError'
    assert not a['batches'] and a['verified_batch_count'] == 0


@pytest.mark.parametrize('table,issue', [
    ('kalshi_offer_capture', 'manifest_metadata_limit'),
    ('kalshi_offer_page', 'page_metadata_limit'),
])
def test_metadata_limit_counts_encoded_bytes_not_unicode_characters(saved, table, issue):
    path, c, _, _ = saved
    # 40,000 characters but 80,000 UTF-8 bytes; the parser must never see it.
    change(c, table, 'payload_json', '\u00e9' * 40000)
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues'][issue]


def test_consistent_page_and_receipt_slots_cannot_change_manifest_slot(saved):
    path, c, _, _ = saved
    meta = json.loads(c.execute('SELECT payload_json FROM kalshi_offer_page').fetchone()[0])
    meta['receipt']['slot'] = 'wrong-slot'
    change(c, 'raw_blob', 'slot', 'wrong-slot')
    change(c, 'kalshi_offer_page', 'slot', 'wrong-slot')
    c.execute('UPDATE kalshi_offer_page SET payload_json=?', (json.dumps(meta),))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['page_manifest_slot']


def test_started_manifest_cannot_claim_a_finished_inventory(saved):
    path, c, _, _ = saved
    mutate_all_manifests(c, lambda m: m.update(inventory_complete=True))
    b = audit(path)['batches'][0]
    assert not b['inventory_verified'] and b['issues']['manifest_time_or_phase']
