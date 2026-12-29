"""Inventory integrity checks: in-memory SQLite and fake HTTP, no live services."""
import hashlib
import json
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from recorder.kalshi_alt import capture
from recorder.sources import Sources
from recorder.storage import connect

NOW = datetime(2026, 11, 6, 18, tzinfo=timezone.utc)
EVENT = dict(event_id='espn-game', start_utc='2026-11-06T23:00:00+00:00')


def market(ticker='PTS-ONE', **extra):
    return dict(ticker=ticker, status='active', yes_sub_title='Player: 10+',
                yes_ask_dollars='0.8000', no_ask=24, yes_ask_size_fp='2.5', **extra)


def page(markets, cursor='', native_event='NATIVE-GAME', **extra):
    return dict(events=[dict(event_ticker=native_event, markets=markets)], cursor=cursor, **extra)


class Transport:
    def __init__(self, pages):
        self.pages = pages
        self.urls = []
        self.fetched_at = {}

    def get(self, url):
        self.urls.append(url)
        item = self.pages[len(self.urls) - 1]
        if isinstance(item, BaseException):
            raise item
        self.fetched_at[url] = (NOW + timedelta(seconds=len(self.urls))).isoformat()
        return json.dumps(item).encode()


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr('recorder.kalshi_alt.match_event',
                        lambda ke, events: EVENT if ke['event_ticker'] == 'NATIVE-GAME' else None)
    c = connect(':memory:')
    yield c
    c.close()


def run(c, pages, *, at=NOW):
    transport = Transport(pages)
    src = Sources(c, transport, at, at.isoformat())
    src.today_only = True
    result = capture(src, 'nba', [EVENT], only_series=('KXNBAPTS',))
    return result, transport


def final(c):
    row = c.execute("SELECT payload_json FROM kalshi_offer_capture WHERE phase='finished' ORDER BY id DESC").fetchone()
    return json.loads(row[0])


def offers(c):
    result = []
    for row in c.execute('SELECT * FROM kalshi_offer_page ORDER BY id'):
        payload = zlib.decompress(row['body'])
        metadata = json.loads(row['payload_json'])
        assert hashlib.sha256(payload).hexdigest() == metadata['sides_jsonl_sha256']
        rows = [json.loads(line) for line in payload.splitlines()]
        assert len(rows) == row['side_count'] == metadata['written_side_count']
        snapshots = ''.join(r['snapshot_id'] + '\n' for r in rows).encode()
        assert hashlib.sha256(snapshots).hexdigest() == metadata['ordered_snapshot_ids_sha256']
        result.extend(rows)
    return result


def test_unfiltered_sides_and_receipt_hashes(db):
    # These six markets become only one normalized ladder row. All twelve
    # native sides must survive the inventory, with no invented model decision.
    malformed = dict(market('UNPARSED'), yes_sub_title='unsupported semantics')
    closed = dict(market('CLOSED'), status='finalized', result='yes', settlement_value=100)
    no_quote = dict(market('NO-QUOTE'), yes_sub_title='unsupported semantics',
                    yes_ask_dollars='NaN', no_ask=None)
    zero = dict(market('ZERO'), yes_sub_title='unsupported semantics', yes_ask_size_fp='0')
    first = page([market(), malformed, closed, no_quote, zero], cursor='next')
    second = page([market('UNMATCHED')], native_event='UNKNOWN-GAME')
    result, transport = run(db, [first, second])
    assert result == {'KXNBAPTS': 1}
    assert len(transport.urls) == 2
    rows = offers(db)
    assert len(rows) == 12
    assert {r['side'] for r in rows} == {'yes', 'no'}
    assert {r['native_contract_id'] for r in rows} == {
        'PTS-ONE', 'UNPARSED', 'CLOSED', 'NO-QUOTE', 'ZERO', 'UNMATCHED'}
    assert all(r['decision_at'] is None and r['lineage']['fit_id'] is None for r in rows)
    assert all(r['selection']['status'] != 'selected' for r in rows)
    assert all(r['offer']['executable'] is None for r in rows)
    selected = next(r for r in rows if r['native_contract_id'] == 'PTS-ONE' and r['side'] == 'yes')
    assert (selected['offer']['price'], selected['offer']['displayed_size']) == (.8, 2.5)
    unknown = [r for r in rows if r['native_contract_id'] == 'UNMATCHED']
    assert all(r['event_id'] is None and 'event_unmatched' in r['selection']['reason_codes'] for r in unknown)
    invalid = next(r for r in rows if r['native_contract_id'] == 'NO-QUOTE' and r['side'] == 'yes')
    assert invalid['offer']['price'] is None
    assert 'ask_invalid' in invalid['selection']['reason_codes']
    assert all(r['selection']['status'] == 'unavailable' for r in rows if r['native_contract_id'] == 'CLOSED')
    forbidden = {'result', 'actual', 'y', 'settlement_value', 'settlement_status', 'graded_at', 'closing_price'}

    def inspect(value):
        if isinstance(value, dict):
            assert not forbidden.intersection(value)
            for v in value.values():
                inspect(v)
        elif isinstance(value, list):
            for v in value:
                inspect(v)

    inspect(rows)
    manifest = final(db)
    assert manifest['inventory_complete'] and manifest['counts_reconciled']
    assert not manifest['candidate_universe_complete'] and not manifest['decisions_complete']
    assert (manifest['source_market_count'], manifest['written_side_count'], manifest['unmatched_market_count']) == (6, 12, 1)
    assert manifest['unique_native_contract_count'] == 6
    snapshots = ''.join(r['snapshot_id'] + '\n' for r in rows).encode()
    assert hashlib.sha256(snapshots).hexdigest() == manifest['ordered_snapshot_ids_sha256']
    for row in db.execute('SELECT payload_json FROM kalshi_offer_page ORDER BY id'):
        meta = json.loads(row[0])
        raw = db.execute('SELECT * FROM raw_blob WHERE url=?', (meta['url'],)).fetchone()
        assert meta['receipt']['sha256'] == raw['sha256'] == hashlib.sha256(zlib.decompress(raw['body'])).hexdigest()
        assert meta['receipt']['fetched_at'] == raw['fetched_at']
    assert parse_qs(urlsplit(transport.urls[1]).query)['cursor'] == ['next']


def test_stable_candidate_new_snapshot_and_append_only(db):
    run(db, [page([market()])])
    original = offers(db)
    run(db, [page([market()])], at=NOW + timedelta(minutes=6))
    rows = offers(db)
    assert [r['candidate_id'] for r in rows[2:]] == [r['candidate_id'] for r in original]
    assert set(r['snapshot_id'] for r in original).isdisjoint(r['snapshot_id'] for r in rows[2:])
    for table in ('kalshi_offer_capture', 'kalshi_offer_page'):
        for sql in (f'UPDATE {table} SET batch_id="changed"', f'DELETE FROM {table}'):
            with pytest.raises(sqlite3.IntegrityError, match='append only'):
                db.execute(sql)
    assert rows[:2] == original


@pytest.mark.parametrize('error', [HTTPError('https://example.test', 404, 'missing', None, None), RuntimeError('budget')])
def test_partial_http_or_budget_failure_keeps_incomplete_inventory(db, error):
    pages = [page([market()], cursor='next'), error]
    if isinstance(error, HTTPError):
        result, _ = run(db, pages)
        assert result == {'KXNBAPTS': 'unavailable HTTP 404'}
    else:
        with pytest.raises(RuntimeError, match='budget'):
            run(db, pages)
    assert len(offers(db)) == 2
    manifest = final(db)
    assert not manifest['inventory_complete'] and not manifest['terminal_page_seen']
    assert manifest['error_type'] == type(error).__name__


def test_repeated_cursor_stops_without_a_third_request(db):
    with pytest.raises(ValueError, match='repeated response cursor'):
        run(db, [page([market()], cursor='next'), page([market('TWO')], cursor='next')])
    manifest = final(db)
    assert manifest['page_count'] == 2 and not manifest['inventory_complete']
    assert 'repeated_response_cursor' in manifest['issues']
    assert len(offers(db)) == 4


def test_duplicate_and_missing_native_ids_never_claim_complete(db):
    run(db, [page([market()], cursor='next'), page([market(), dict(market('MISSING'), ticker=None)])])
    manifest = final(db)
    assert manifest['terminal_page_seen'] and manifest['counts_reconciled']
    assert not manifest['inventory_complete']
    assert manifest['issues'] == ['duplicate_native_contract', 'missing_native_identity']
    rows = offers(db)
    assert len(rows) == 6 and len({r['snapshot_id'] for r in rows}) == 6
    assert all(r['candidate_id'] is None for r in rows if r['native_contract_id'] is None)


@pytest.mark.parametrize('payload', [{}, {'events': [{}]}, {'events': None}, {'events': [], 'cursor': 0}])
def test_malformed_source_is_not_a_complete_empty_inventory(db, payload):
    with pytest.raises(ValueError, match='inventory malformed'):
        run(db, [payload])
    assert db.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 1
    assert not final(db)['inventory_complete']


def test_partial_malformed_page_does_not_inflate_durable_counts(db):
    payload = page([market()])
    payload['events'].append({})
    with pytest.raises(ValueError, match='malformed nested markets'):
        run(db, [payload])
    manifest = final(db)
    assert not manifest['inventory_complete']
    assert manifest['page_count'] == manifest['written_side_count'] == manifest['unique_native_contract_count'] == 0
    assert manifest['ordered_snapshot_ids_sha256'] == hashlib.sha256(b'').hexdigest()
    assert offers(db) == []


def test_page_limit_preserves_pages_without_claiming_terminal(db, monkeypatch):
    monkeypatch.setattr('recorder.kalshi_offer_inventory.MAX_PAGES', 2)
    with pytest.raises(ValueError, match='page limit'):
        run(db, [page([market()], cursor='next'), page([market('TWO')], cursor='last')])
    manifest = final(db)
    assert manifest['page_count'] == 2 and not manifest['inventory_complete']
    assert not manifest['terminal_page_seen'] and manifest['issues'] == ['page_limit']


def test_mapping_failure_retains_native_identity(db, monkeypatch):
    def broken_mapping(ke, events):
        raise ValueError('mapping failed')
    monkeypatch.setattr('recorder.kalshi_alt.match_event', broken_mapping)
    with pytest.raises(ValueError, match='mapping failed'):
        run(db, [page([market()])])
    rows = offers(db)
    assert len(rows) == 2 and all(r['candidate_id'] for r in rows)
    assert all(r['event_mapping_status'] == 'mapping_error' for r in rows)
    assert final(db)['error_type'] == 'ValueError'
    assert not final(db)['inventory_complete']


def test_empty_terminal_page_is_complete_only_for_requested_series(db):
    run(db, [dict(events=[])])
    manifest = final(db)
    assert manifest['inventory_complete'] and manifest['written_side_count'] == 0
    assert manifest['scope']['series_ticker'] == 'KXNBAPTS'
    assert not manifest['scope']['scope_is_full_venue']
    assert not manifest['candidate_universe_complete']


def test_interrupted_capture_has_no_finished_manifest(db):
    with pytest.raises(KeyboardInterrupt):
        run(db, [page([market()], cursor='next'), KeyboardInterrupt()])
    assert db.execute("SELECT phase FROM kalshi_offer_capture").fetchall()[0][0] == 'started'
    assert db.execute("SELECT count(*) FROM kalshi_offer_capture WHERE phase='finished'").fetchone()[0] == 0
    assert len(offers(db)) == 2
