"""Offline tests for Action Inbox Row 4 v2 RFQ quote logger (Doc 06)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import prewarm_pool as pp
from research.live_snipe.preplacement_check import kalshi_taker_fee
from scripts import place_combo as pc

W1_PARAMS = {'leg_prob': {'nba|prop': {'w': 1.0, 'model_cap': 1.0}}}
FRESH = datetime(2026, 12, 1, 16, 0, 0, tzinfo=timezone.utc)
TIP = '2026-12-02T00:00:00+00:00'
LEG_FETCH_TS = '2026-12-01T15:59:30+00:00'


class MockClient:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.responses:
            return self.responses.pop(0)
        return 200, {}


def _legs(*, include_game_key=True, drop_second_game_key=False, same_game=False, include_quote_ts=True):
    legs = []
    for i in (1, 2):
        gk = 'BOSNYK' if (same_game or i == 1) else 'LALGSW'
        ev = 'KXNBAREBPROT-26DEC01BOSNYK' if (same_game or i == 1) else 'KXNBAREBPROT-26DEC01LALGSW'
        row = {
            'ticker': f'{ev}-P{i}-10',
            'event': ev,
            'event_ticker': ev,
            'side': 'yes',
            'sport': 'nba',
            'market': 'PROP:player_points',
            'model_p': 0.95,
            'ask': 0.80,
            'side_ask': 0.80,
            'yes_ask': 0.80,
            'yes_bid': 0.78,
            'no_ask': 0.22,
            'no_bid': 0.20,
            'model_floor': 0.80,
            'start_time': TIP,
            'tip': TIP,
            'team': 'BOS' if i == 1 else 'LAL',
            'protected': True,
        }
        if include_game_key and not (drop_second_game_key and i == 2):
            row['game_key'] = gk
        if include_quote_ts:
            row['quote_ts'] = LEG_FETCH_TS
        legs.append(row)
    return legs


def _quote(rfq_id, yes_price, contracts, *, age_s=10, status='open', creator='maker-secret-1', qid='q1'):
    created = (FRESH - timedelta(seconds=age_s)).strftime('%Y-%m-%dT%H:%M:%SZ')
    return {
        'id': qid,
        'rfq_id': rfq_id,
        'status': status,
        'creator_id': creator,
        'no_bid_dollars': 1.0 - yes_price,
        'no_contracts_fp': contracts,
        'created_ts': created,
    }


def _receipt_row(legs, **extra):
    row = {
        'event': 'combo_fill', 'ticket_id': 'T1', 'slate_date': '2026-12-01',
        'tag': 'DOC06_TEST', 'model_floor': 0.80, 'target_multiple': 2, 'tags': ['test'],
        'cal_joint': 0.9025, 'posted_mult': 1.5625, 'fill_to_fair': 0.95,
        'chosen_quote': {'created_ts': '2026-12-01T15:59:50Z', 'no_contracts_fp': '8.0'},
        'fills': [{'created_time': '2026-12-01T15:59:51Z'}],
        'order': {'initial_count_fp': '8.0'}, 'order_id': 'ord-1',
        'allin': 5.0, 'stake': 5.0, 'all_in': 5.0, 'contracts': 8.0,
        'legs': list(legs),
    }
    row.update(extra)
    return row


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding='utf-8').splitlines() if ln.strip()]


def test_chosen_quote_identical_to_unpatched_and_post_break_is_not_evaluated(tmp_path, monkeypatch):
    """Keep break: first passing quote wins; later passing quote is logged as not_evaluated."""
    log_path = tmp_path / 'rfq_quotes_log.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    legs = _legs()
    posted = 1.0 / (0.80 * 0.80)
    # Sorted ascending by yes_price inside _select_open_quotes:
    # 1) q_stale (0.60, stale -> declined_gate)
    # 2) q_pass_1 (0.64, fresh -> CHOSEN, loop breaks here)
    # 3) q_pass_2 (0.66, fresh -> NEVER REACHED -> must be not_evaluated, NOT chosen or declined!)
    # 4) q_foreign (wrong rfq_id -> filtered pre-eval -> not_evaluated)
    quotes = [
        _quote('rfq-1', 0.66, 8.0, age_s=5, creator='maker-pass-2', qid='q_pass_2'),
        _quote('rfq-1', 0.60, 8.0, age_s=120, creator='maker-stale', qid='q_stale'),
        _quote('rfq-1', 0.64, 8.0, age_s=10, creator='maker-pass-1', qid='q_pass_1'),
        _quote('rfq-OTHER', 0.50, 8.0, age_s=5, creator='maker-foreign', qid='q_foreign'),
    ]
    # Compare against unpatched place_combo from /workspace/master-betting via isolated import.
    import importlib.util
    spec = importlib.util.spec_from_file_location('orig_place_combo', '/workspace/master-betting/scripts/place_combo.py')
    orig_pc = importlib.util.module_from_spec(spec)
    sys.modules['orig_place_combo'] = orig_pc
    spec.loader.exec_module(orig_pc)
    common = dict(
        ticket_id='T_CMP', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-1', quotes=quotes, now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        ledger_path=tmp_path / 'refusals.jsonl',
    )
    res_before = orig_pc.place_combo(legs, **common)
    res_after = pc.place_combo(legs, **common)

    assert res_after.quote['id'] == res_before.quote['id'] == 'q_pass_1'
    assert res_after.decision == res_before.decision == 'dry_run_accept'
    assert res_after.allowed == res_before.allowed is True
    assert res_after.yes_price == res_before.yes_price
    assert res_after.contracts == res_before.contracts
    assert res_after.all_in == res_before.all_in
    assert res_after.quote_ev == res_before.quote_ev
    assert res_after.reasons == res_before.reasons

    rows = _read_jsonl(log_path)
    by_id = {r['quote_id']: r for r in rows}
    assert set(by_id.keys()) == {'q_stale', 'q_pass_1', 'q_pass_2', 'q_foreign'}
    assert by_id['q_stale']['decision'] == 'declined_gate'
    assert by_id['q_stale']['evaluated'] is True
    assert by_id['q_stale']['gate_allowed'] is False
    assert by_id['q_pass_1']['decision'] == 'dry_run_would_accept'
    assert by_id['q_pass_1']['evaluated'] is True
    assert by_id['q_pass_1']['gate_allowed'] is True
    assert by_id['q_pass_2']['decision'] == 'not_evaluated'
    assert by_id['q_pass_2']['evaluated'] is False
    assert by_id['q_pass_2']['gate_allowed'] is None
    assert by_id['q_pass_2']['not_evaluated_reason'] == 'loop_stopped_at_earlier_passing_quote'
    assert by_id['q_foreign']['decision'] == 'not_evaluated'
    assert by_id['q_foreign']['evaluated'] is False
    assert by_id['q_foreign']['not_evaluated_reason'] == 'filtered_foreign_rfq'
    # Opaque maker_hash only — raw creator_id must never appear.
    raw_text = log_path.read_text(encoding='utf-8')
    for secret in ('maker-pass-1', 'maker-pass-2', 'maker-stale', 'maker-foreign'):
        assert secret not in raw_text
    assert by_id['q_pass_1']['maker_hash'] and len(by_id['q_pass_1']['maker_hash']) == 12
    # Exact fee and scheduled_start populated.
    expected_fee = round(kalshi_taker_fee(0.64, 8.0), 6)
    assert by_id['q_pass_1']['fee'] == expected_fee
    assert by_id['q_pass_1']['fee_source'] == 'kalshi_taker_fee'
    assert by_id['q_pass_1']['legs'][0]['scheduled_start'] == TIP
    assert by_id['q_pass_1']['one_leg_per_game'] is True
    # Leg age measured against EACH quote's own created_ts (NOT one shared eval time).
    # LEG_FETCH_TS = 15:59:30; q_pass_1 created 15:59:50 (+20s); q_pass_2 created 15:59:55 (+25s).
    assert by_id['q_pass_1']['legs'][0]['leg_age_s'] == 20.0
    assert by_id['q_pass_1']['legs'][0]['leg_age_ref'] == 'quote_created_ts'
    assert by_id['q_pass_2']['legs'][0]['leg_age_s'] == 25.0
    assert by_id['q_stale']['legs'][0]['leg_age_s'] == -90.0  # leg fetched AFTER stale quote
    assert by_id['q_pass_1']['quote_first_seen_ts'] == FRESH.isoformat()


def test_all_declined_request_is_logged(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_all_declined.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    legs = _legs()
    posted = 1.0 / (0.80 * 0.80)
    quotes = [
        _quote('rfq-dec', 0.64, 8.0, age_s=150, creator='m1', qid='qd1'),
        _quote('rfq-dec', 0.90, 8.0, age_s=10, creator='m2', qid='qd2'),
    ]
    res = pc.place_combo(
        legs, ticket_id='T_ALL_DEC', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-dec', quotes=quotes, now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        ledger_path=tmp_path / 'refusals.jsonl',
    )
    assert res.allowed is False and res.placed is False
    rows = _read_jsonl(log_path)
    assert len(rows) == 2
    assert all(r['rfq_outcome'] == 'all_declined' for r in rows)
    assert all(r['decision'] == 'declined_gate' for r in rows)
    assert {r['quote_id'] for r in rows} == {'qd1', 'qd2'}
    assert all(r['fee'] is not None for r in rows)


def test_no_open_quotes_empty_and_filtered_only_are_logged(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_none.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    legs = _legs()
    posted = 1.0 / (0.80 * 0.80)
    res1 = pc.place_combo(
        legs, ticket_id='T_EMPTY', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-empty', quotes=[], now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        ledger_path=tmp_path / 'r1.jsonl',
    )
    assert 'no_open_quotes' in res1.reasons
    res2 = pc.place_combo(
        legs, ticket_id='T_FILT', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-filt',
        quotes=[_quote('rfq-WRONG', 0.64, 8.0, qid='qf1')], now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        ledger_path=tmp_path / 'r2.jsonl',
    )
    assert 'no_open_quotes' in res2.reasons
    rows = _read_jsonl(log_path)
    empty_rows = [r for r in rows if r['rfq_id'] == 'rfq-empty']
    assert len(empty_rows) == 1 and empty_rows[0]['decision'] == 'no_open_quotes'
    assert empty_rows[0]['n_raw_quotes'] == 0 and empty_rows[0]['n_candidates'] == 0
    filt_rows = [r for r in rows if r['rfq_id'] == 'rfq-filt']
    assert len(filt_rows) == 2
    by_dec = {r['decision']: r for r in filt_rows}
    assert by_dec['not_evaluated']['not_evaluated_reason'] == 'filtered_foreign_rfq'
    assert by_dec['no_open_quotes']['n_raw_quotes'] == 1


def test_live_accept_and_accept_failed_logged_after_decision(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_live.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    legs = _legs()
    posted = 1.0 / (0.80 * 0.80)
    combos_p = tmp_path / 'combos.jsonl'
    c_ok = MockClient([(204, None)])
    res_ok = pc.place_combo(
        legs, ticket_id='T_OK', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-ok', market_ticker='MKT-OK',
        quotes=[_quote('rfq-ok', 0.64, 8.0, qid='qok')],
        client=c_ok, live=True, now=FRESH, alt_ladder_params=W1_PARAMS,
        preplacement_gate=False, cash_before=100.0, max_stake=10.0, stake=5.0, forecast_out={}, fresh_out=[], forecast_fetched_at='2026-12-01T23:00:00+00:00', combo_row=_receipt_row(legs, ticker='MKT-OK'),
        combos_path=combos_p, ledger_path=tmp_path / 'r1.jsonl',
    )
    assert res_ok.placed is True and res_ok.decision == 'accepted', (res_ok.reasons, res_ok.notes)

    c_fail = MockClient([(500, {'error': 'boom'})])
    res_fail = pc.place_combo(
        legs, ticket_id='T_FAIL', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-fail', market_ticker='MKT-FAIL',
        quotes=[_quote('rfq-fail', 0.64, 8.0, qid='qfail')],
        client=c_fail, live=True, now=FRESH, alt_ladder_params=W1_PARAMS,
        preplacement_gate=False, cash_before=100.0, max_stake=10.0, stake=5.0, forecast_out={}, fresh_out=[], forecast_fetched_at='2026-12-01T23:00:00+00:00', combo_row=_receipt_row(legs, ticker='MKT-FAIL'),
        combos_path=combos_p, ledger_path=tmp_path / 'r2.jsonl',
    )
    assert res_fail.placed is False and 'accept_failed' in res_fail.reasons
    rows = {r['rfq_id']: r for r in _read_jsonl(log_path)}
    assert rows['rfq-ok']['decision'] == 'accepted' and rows['rfq-ok']['accept_http_status'] == 204
    assert rows['rfq-fail']['decision'] == 'accept_failed' and rows['rfq-fail']['accept_http_status'] == 500


def test_logging_errors_in_row_build_and_io_never_block_order(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_err.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    legs = _legs()
    posted = 1.0 / (0.80 * 0.80)

    def boom_hash(_x):
        raise RuntimeError('row_build_exploded')

    monkeypatch.setattr(pc, '_maker_hash', boom_hash)
    res = pc.place_combo(
        legs, ticket_id='T_HASH_ERR', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-h', market_ticker='MKT-H',
        quotes=[_quote('rfq-h', 0.64, 8.0, qid='qh')],
        client=MockClient([(204, None)]), live=True, now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        cash_before=100.0, max_stake=10.0, stake=5.0, forecast_out={}, fresh_out=[], forecast_fetched_at='2026-12-01T23:00:00+00:00', combo_row=_receipt_row(legs, ticker='MKT-H'),
        combos_path=tmp_path / 'combos_h.jsonl',
        ledger_path=tmp_path / 'r1.jsonl',
    )
    assert res.placed is True and res.decision == 'accepted', (res.reasons, res.notes)
    assert any('rfq_quote_log failed:' in n and 'row_build_exploded' in n for n in res.notes)

    monkeypatch.undo()
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    def boom_write(*a, **kw):
        raise OSError('disk_full')
    monkeypatch.setattr(pc, '_append_rfq_quote_event', boom_write)
    res2 = pc.place_combo(
        legs, ticket_id='T_IO_ERR', placer='test_doc06', posted_mult=posted,
        our_rfq_id='rfq-io', market_ticker='MKT-IO',
        quotes=[_quote('rfq-io', 0.64, 8.0, qid='qio')],
        client=MockClient([(204, None)]), live=True, now=FRESH,
        alt_ladder_params=W1_PARAMS, preplacement_gate=False,
        cash_before=100.0, max_stake=10.0, stake=5.0, forecast_out={}, fresh_out=[], forecast_fetched_at='2026-12-01T23:00:00+00:00', combo_row=_receipt_row(legs, ticker='MKT-IO'),
        combos_path=tmp_path / 'combos_io.jsonl',
        ledger_path=tmp_path / 'r2.jsonl',
    )
    assert res2.placed is True and res2.decision == 'accepted', (res2.reasons, res2.notes)
    assert any('rfq_quote_log failed:' in n and 'disk_full' in n for n in res2.notes)


def test_unexpected_exception_is_logged_once_and_reraised(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_exc.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    def explode(*a, **kw):
        raise ValueError('eval_crash')
    monkeypatch.setattr(pc, 'evaluate_quote', explode)
    with pytest.raises(ValueError, match='eval_crash'):
        pc.place_combo(
            _legs(), ticket_id='T_EXC', placer='test_doc06',
            posted_mult=1.0 / (0.80 * 0.80),
            our_rfq_id='rfq-exc',
            quotes=[_quote('rfq-exc', 0.64, 8.0, qid='qe')],
            now=FRESH, alt_ladder_params=W1_PARAMS, preplacement_gate=False,
            ledger_path=tmp_path / 'r.jsonl',
        )
    rows = _read_jsonl(log_path)
    assert len(rows) == 1
    assert rows[0]['rfq_outcome'] == 'error'
    assert 'eval_crash' in (rows[0]['error'] or '')


def test_one_leg_per_game_blank_when_game_key_missing(tmp_path, monkeypatch):
    log_path = tmp_path / 'rfq_gk.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    posted = 1.0 / (0.80 * 0.80)
    for rid, lkwargs, expected in (
        ('rfq-gk-true', dict(include_game_key=True, same_game=False), True),
        ('rfq-gk-false', dict(include_game_key=True, same_game=True), False),
        ('rfq-gk-none', dict(include_game_key=True, drop_second_game_key=True), None),
    ):
        pc.place_combo(
            _legs(**lkwargs), ticket_id=rid, placer='test_doc06', posted_mult=posted,
            our_rfq_id=rid, quotes=[_quote(rid, 0.64, 8.0, qid='q-' + rid)],
            now=FRESH, alt_ladder_params=W1_PARAMS, preplacement_gate=False,
            ledger_path=tmp_path / (rid + '.jsonl'),
        )
    rows = {r['rfq_id']: r for r in _read_jsonl(log_path)}
    assert rows['rfq-gk-true']['one_leg_per_game'] is True
    assert rows['rfq-gk-false']['one_leg_per_game'] is False
    assert rows['rfq-gk-none']['one_leg_per_game'] is None


def test_fetch_timestamps_in_fast_parlay_placer_and_prewarm_pool():
    mkt = {
        'ticker': 'KXNBAPTSPROT-26DEC26BOSNYK-P1-10',
        'event_ticker': 'KXNBAPTSPROT-26DEC26BOSNYK',
        'status': 'open',
        'yes_ask_dollars': '0.90', 'yes_bid_dollars': '0.88',
        'no_ask_dollars': '0.12', 'no_bid_dollars': '0.10',
        'floor_strike': 9.5,
        'occurrence_datetime': '2026-12-27T01:00:00Z',
        'rules_secondary': 'designated as protected',
        'yes_sub_title': 'Player One: 10+ points',
    }
    def fake_fpp(method, path, body=None):
        assert method == 'GET'
        return 200, {'market': mkt}
    got, errs = fp.fetch_markets(fp.Transport(fake_fpp, allow_writes=False), [mkt['ticker']], workers=1)
    assert not errs
    leg = fp.refresh_leg({'ticker': mkt['ticker'], 'side': 'yes'}, got[mkt['ticker']])
    assert leg['quote_ts'] is not None
    assert leg['leg_quote_ts'] == leg['quote_ts']
    assert leg['fetched_at_utc'] == leg['quote_ts']
    assert leg['start_utc'] == '2026-12-27T01:00:00Z'

    def fake_pp(method, path, body=None):
        assert method == 'GET'
        return 200, {'markets': [mkt], 'cursor': ''}
    ms = pp.fetch_series_markets(fake_pp, 'KXNBAPTSPROT')
    assert len(ms) == 1
    bleg = pp.base_leg(ms[0], 'yes', 'prop', 'nba', datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc))
    assert bleg['quote_ts'] is not None
    assert bleg['leg_quote_ts'] == bleg['quote_ts']
    assert bleg['fetched_at_utc'] == bleg['quote_ts']
    assert bleg['start_utc'] == '2026-12-27T01:00:00+00:00'


def test_receipt_schema_refusal_is_logged(tmp_path, monkeypatch):
    from types import SimpleNamespace
    log_path = tmp_path / 'rfq_rs.jsonl'
    monkeypatch.setattr(pc, 'RFQ_QUOTES_LOG_JSONL', log_path)
    calls_n = {'n': 0}
    def _receipt_second_fail(*a, **kw):
        calls_n['n'] += 1
        if calls_n['n'] == 1:
            return SimpleNamespace(allowed=True, reasons=[])
        return SimpleNamespace(allowed=False, reasons=['missing_x'])
    monkeypatch.setattr(pc, '_ppg_receipt', _receipt_second_fail)
    ok_gate = SimpleNamespace(allowed=True, reasons=[], warnings=[], metrics={}, to_dict=lambda: {})
    monkeypatch.setattr(pc, '_ppg_pregame', lambda *a, **kw: ok_gate)
    monkeypatch.setattr(pc, '_ppg_oos_tier', lambda *a, **kw: ok_gate)
    monkeypatch.setattr(pc, '_ppg_rfq', lambda *a, **kw: ok_gate)
    legs = _legs()
    client = MockClient([(204, None)])
    res = pc.place_combo(
        legs, ticket_id='T_RS', placer='test_doc06', posted_mult=1.0 / (0.80 * 0.80),
        our_rfq_id='rfq-rs', market_ticker='MKT-RS',
        quotes=[_quote('rfq-rs', 0.64, 8.0, qid='qrs')],
        client=client, live=True, now=FRESH, alt_ladder_params=W1_PARAMS,
        preplacement_gate=True, receipt_schema_gate=True,
        cash_before=100.0, max_stake=10.0, stake=5.0, blaine_request_id='req-rs',
        forecast_out={}, fresh_out=[], forecast_fetched_at='2026-12-01T23:00:00+00:00',
        combo_row=_receipt_row(legs, ticker='MKT-RS'), combos_path=tmp_path / 'combos_rs.jsonl',
        ledger_path=tmp_path / 'r_rs.jsonl',
    )
    assert res.placed is False, (res.reasons, res.notes)
    assert any('receipt' in r for r in res.reasons), (res.reasons, res.notes)
    assert not any(m == 'PUT' for m, _, _ in client.calls)
    rows = _read_jsonl(log_path)
    assert len(rows) == 1
    assert rows[0]['rfq_outcome'] == 'declined_receipt_schema'
    assert rows[0]['decision'] == 'declined_receipt_schema'
