"""Prospective native inventory, before parsing/selection. No outcomes or models.

Each page body is zlib-compressed JSONL (one native YES/NO side per line).
Only a terminal, reconciled manifest can attest to the *requested series*.
This is an input to the round-21 decision contract, not a completed decision
record or a claim of full venue coverage. Missing final manifests fail closed.
"""
import hashlib
import json
import math
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path

from .storage import insert

VERSION = 'kalshi-native-inventory-v1'
MAX_PAGES = 100
ADAPTER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def quantity(market, key, *, price=False):
    """Keep missing/invalid/zero depth distinct; never infer an executable side."""
    suffix = '_dollars' if price else '_fp'
    value = market.get(key + suffix)
    scale = 1 if value is not None or not price else 100
    if value is None:
        value = market.get(key)
    if value is None:
        return None, 'missing'
    try:
        if isinstance(value, bool):
            raise ValueError('boolean quantity')
        value = float(value) / scale
        if not math.isfinite(value) or value < 0 or (price and value > 1):
            raise ValueError('invalid quantity')
        return value, None
    except (TypeError, ValueError, OverflowError):
        return None, 'invalid'


class OfferInventory:
    def __init__(self, src, league, series, market_family):
        self.src = src
        self.league = league
        self.series = series
        self.market_family = market_family
        self.batch_id = uuid.uuid4().hex
        self.started_at = now()
        self.page_count = self.market_count = self.side_count = 0
        self.unmatched = self.unavailable = 0
        self.contracts = set()
        self.request_cursors = set()
        self.expected_cursor = ''
        self.terminal = False
        self.issues = set()
        self.first_fetched_at = self.last_fetched_at = None
        self.snapshot_hash = hashlib.sha256()
        self._manifest('started', inventory_complete=False)
        src.c.commit()  # never hold a writer across the following HTTP request

    def _manifest(self, phase, **extra):
        payload = dict(
            schema_version=VERSION, adapter_sha256=ADAPTER_SHA256,
            stage='native_inventory_only', batch_id=self.batch_id,
            source='Kalshi ladders', league=self.league, series=self.series,
            scope=dict(endpoint='/trade-api/v2/events', series_ticker=self.series,
                       status='open', with_nested_markets=True, limit=200,
                       scope_is_full_venue=False, post_capture_today_filter=bool(getattr(self.src, 'today_only', False))),
            request_started_at=self.started_at, observed_at=now(),
            first_source_fetched_at=self.first_fetched_at, last_source_fetched_at=self.last_fetched_at,
            page_count=self.page_count, source_market_count=self.market_count,
            unique_native_contract_count=len(self.contracts), written_side_count=self.side_count,
            unmatched_market_count=self.unmatched, unmodeled_side_count=self.side_count,
            unavailable_side_count=self.unavailable, ordered_snapshot_ids_sha256=self.snapshot_hash.hexdigest(),
            issues=sorted(self.issues), candidate_universe_complete=False,
            decisions_complete=False, scoring_or_selection_performed=False, promotion=False,
            **extra)
        insert(self.src.c, 'kalshi_offer_capture', source='Kalshi ladders', league=self.league,
               series=self.series, batch_id=self.batch_id, phase=phase,
               payload_json=encoded(payload).decode(), fetched_at=payload['observed_at'], slot=self.src.slot)

    def page(self, data, url, request_cursor, requested_at, match_event):
        """Consume the unfiltered page. Persist before the normalized ladder loop."""
        receipt = self.src.last_receipt
        if receipt['url'] != url or receipt['source'] != 'Kalshi ladders':
            raise ValueError('inventory receipt mismatch')
        if request_cursor != self.expected_cursor or request_cursor in self.request_cursors:
            raise ValueError('inventory request cursor chain mismatch')
        response_cursor = data.get('cursor')
        if response_cursor is None:
            response_cursor = ''
        if not isinstance(response_cursor, str) or not isinstance(data.get('events'), list):
            raise ValueError('inventory malformed page')
        self.request_cursors.add(request_cursor)
        compressor = zlib.compressobj()
        chunks = []
        side_hash = hashlib.sha256()
        page_snapshot_hash = hashlib.sha256()
        snapshot_hash = self.snapshot_hash.copy()
        new_contracts, page_issues = set(), set()
        page_sides = page_markets = 0
        page_unmatched = page_unavailable = 0
        for event_index, native_event in enumerate(data['events']):
            if not isinstance(native_event, dict) or not isinstance(native_event.get('markets'), list):
                raise ValueError('inventory malformed nested markets')
            try:
                event = match_event(native_event)
                mapping = 'matched' if event else 'unmatched'
            except Exception:
                event, mapping = None, 'mapping_error'
            for market_index, market in enumerate(native_event['markets']):
                if not isinstance(market, dict):
                    raise ValueError('inventory malformed market')
                page_markets += 1
                page_unmatched += event is None
                ticker = market.get('ticker')
                native_event_id = market.get('event_ticker') or native_event.get('event_ticker')
                identity_ok = all(isinstance(v, str) and v for v in (ticker, native_event_id))
                if identity_ok:
                    key = (native_event_id, ticker)
                    if key in self.contracts or key in new_contracts:
                        page_issues.add('duplicate_native_contract')
                    new_contracts.add(key)
                else:
                    page_issues.add('missing_native_identity')
                # Whitelist contract terms; result/settlement/closing fields remain
                # solely in the existing raw archive, never in candidate records.
                terms = {k: market.get(k) for k in (
                    'title', 'subtitle', 'yes_sub_title', 'no_sub_title', 'market_type',
                    'strike_type', 'floor_strike', 'cap_strike', 'rules_primary', 'rules_secondary')}
                for side in ('yes', 'no'):
                    ask, ask_issue = quantity(market, side + '_ask', price=True)
                    size, size_issue = quantity(market, side + '_ask_size')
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
                    page_unavailable += unavailable
                    candidate_id = digest(['kalshi', native_event_id, ticker, side]) if identity_ok else None
                    snapshot_id = digest([candidate_id, self.batch_id, self.page_count,
                                          event_index, market_index, side, receipt['sha256'], receipt['fetched_at']])
                    record = dict(
                        schema_version=VERSION, stage='native_inventory_only', batch_id=self.batch_id,
                        candidate_id=candidate_id, snapshot_id=snapshot_id, venue='kalshi', sport=self.league,
                        native_contract_id=ticker, native_event_id=native_event_id, side=side,
                        market_family=self.market_family, native_terms=terms, market_status=market.get('status'),
                        event_id=event['event_id'] if event else None,
                        game_start_at=event.get('start_utc') if event else None, event_mapping_status=mapping,
                        source_position=[self.page_count, event_index, market_index],
                        observed_at=now(), decision_at=None,
                        offer=dict(native_offer_id=None, quote_snapshot_id=receipt['sha256'],
                                   source_fetched_at=receipt['fetched_at'], source_published_at=None,
                                   price=ask, price_unit='probability', displayed_size=size, executable=None),
                        lineage=dict(model_id=None, fit_id=None, calibrator_id=None, feature_snapshot_id=None),
                        selection=dict(status='unavailable' if unavailable else 'abstained', reason_codes=reasons,
                                       gate_trace=[]),
                        candidate_universe_complete=False)
                    line = encoded(record) + b'\n'
                    side_hash.update(line)
                    snapshot_line = (snapshot_id + '\n').encode()
                    page_snapshot_hash.update(snapshot_line)
                    snapshot_hash.update(snapshot_line)
                    chunks.append(compressor.compress(line))
                    page_sides += 1
        chunks.append(compressor.flush())
        metadata = dict(
            schema_version=VERSION, batch_id=self.batch_id, page_index=self.page_count,
            url=url, request_started_at=requested_at, observed_at=now(),
            request_cursor=request_cursor, response_cursor=response_cursor, receipt=receipt,
            source_event_count=len(data['events']), source_market_count=page_markets,
            written_side_count=page_sides, sides_jsonl_sha256=side_hash.hexdigest(),
            ordered_snapshot_ids_sha256=page_snapshot_hash.hexdigest(), encoding='zlib-jsonl')
        written = insert(self.src.c, 'kalshi_offer_page', source='Kalshi ladders', league=self.league,
               series=self.series, batch_id=self.batch_id, page_index=self.page_count, side_count=page_sides,
               payload_json=encoded(metadata).decode(), body=b''.join(chunks),
               fetched_at=receipt['fetched_at'], slot=self.src.slot)
        if written != 1:
            raise ValueError('inventory page not appended')
        self.src.c.commit()
        # Account only for the durable page, including when encoding/storage fails.
        self.snapshot_hash = snapshot_hash
        self.contracts.update(new_contracts)
        self.issues.update(page_issues)
        self.unmatched += page_unmatched
        self.unavailable += page_unavailable
        self.page_count += 1
        self.market_count += page_markets
        self.side_count += page_sides
        self.first_fetched_at = self.first_fetched_at or receipt['fetched_at']
        self.last_fetched_at = receipt['fetched_at']
        self.expected_cursor = response_cursor
        self.terminal = not response_cursor
        if response_cursor and response_cursor in self.request_cursors:
            self.issues.add('repeated_response_cursor')
            raise ValueError('inventory repeated response cursor')
        if response_cursor and self.page_count >= MAX_PAGES:
            self.issues.add('page_limit')
            raise ValueError('inventory page limit reached')

    def finish(self, error=None):
        stored_pages, stored_sides = self.src.c.execute(
            'SELECT count(*),coalesce(sum(side_count),0) FROM kalshi_offer_page WHERE batch_id=?',
            (self.batch_id,)).fetchone()
        reconciled = (stored_pages == self.page_count and stored_sides == self.side_count
                      and self.side_count == 2 * self.market_count)
        complete = bool(error is None and self.terminal and reconciled and not self.issues)
        self._manifest('finished', inventory_complete=complete, terminal_page_seen=self.terminal,
                       counts_reconciled=reconciled, stored_page_count=stored_pages,
                       stored_side_count=stored_sides, error_type=type(error).__name__ if error else None)
        self.src.c.commit()
