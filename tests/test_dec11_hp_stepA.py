"""Dec 11 2026 Bet Placer Step A tests for research/live_snipe/dec11_hp (bp_guard + pp4 wiring). No network."""
import os, sys, json, subprocess, tempfile
import pytest
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'research', 'live_snipe', 'dec11_hp')
sys.path.insert(0, HERE)
import bp_guard


class MockKQ:
    def __init__(self, fills=None, orders=None): self.fills = fills or []; self.orders = orders or []; self.calls = []
    def req(self, m, path, body=None):
        self.calls.append((m, path))
        if '/portfolio/fills' in path: return 200, {'fills': self.fills}
        if '/portfolio/orders' in path: return 200, {'orders': self.orders}
        return 404, {}


MVE = 'KXMVECROSSCATEGORY-TEST-1'


def test_gate_string_uses_actual_target():
    g = bp_guard.gate_string(20, 40, 20)
    assert 'target 20x' in g and '500x' not in g and '1000x' not in g and 'EV gate' in g


def test_spend_guard_fresh_ticker_ok():
    d = bp_guard.check_spend(MockKQ(), '/trade-api/v2', MVE, 1.05, 'accept')
    assert d['spent'] == 0


def test_second_order_same_ticker_refused():
    k = MockKQ(fills=[dict(market_ticker=MVE, count_fp='20.0', yes_price_dollars='0.05', fee_cost='0.04')])
    with pytest.raises(bp_guard.GuardRefused):
        bp_guard.check_spend(k, '/trade-api/v2', MVE, None, 'rfq_create')
    with pytest.raises(bp_guard.GuardRefused):
        bp_guard.check_spend(k, '/trade-api/v2', MVE, 1.02, 'accept')


def test_resting_order_counts_as_spend():
    k = MockKQ(orders=[dict(ticker=MVE, status='resting', remaining_count_fp='10', yes_price_dollars='0.10')])
    with pytest.raises(bp_guard.GuardRefused):
        bp_guard.check_spend(k, '/trade-api/v2', MVE, 1.02, 'accept')


def test_allin_band():
    for a in (0.99, 1.11, 3.0):
        with pytest.raises(bp_guard.GuardRefused):
            bp_guard.check_spend(MockKQ(), '/trade-api/v2', MVE, a, 'accept')


def test_lock_second_acquire_fails(tmp_path):
    l1 = bp_guard.TickerLock(MVE, str(tmp_path)); l1.acquire('a')
    with pytest.raises(bp_guard.GuardRefused):
        bp_guard.TickerLock(MVE, str(tmp_path)).acquire('b')


def test_leg_screen():
    assert bp_guard.leg_screen(dict(ask=0.90, bid=0.65, pre=0.92)) == 'spread_or_lowp'
    assert bp_guard.leg_screen(dict(ask=0.90, bid=0.88, pre=0.45)) == 'spread_or_lowp'
    assert bp_guard.leg_screen(dict(ask=0.90, bid=0.88, pre=None)) == 'spread_or_lowp'
    assert bp_guard.leg_screen(dict(ask=0.90, bid=0.88, pre=0.92)) == ''


def test_fill_floor_and_shop_rules():
    assert not bp_guard.fill_ok(0.49) and bp_guard.fill_ok(0.50)
    assert not bp_guard.shop_ok(35, 25, 5, 0.95, 120)      # >30 legs: needs >= 30 s
    assert not bp_guard.shop_ok(35, 40, 1, 0.95, 120)      # >30 legs: needs >= 2 quotes
    assert bp_guard.shop_ok(35, 40, 2, 0.90, 120)
    assert not bp_guard.shop_ok(15, 25, 3, 0.70, 120)      # keep requoting toward 0.85
    assert bp_guard.shop_ok(15, 121, 3, 0.70, 120)


def test_pp4_dry_writes_realized_floor(tmp_path):
    """pp4 DRY with MODEL_FLOOR unset on a synthetic pool (no live games -> nothing selected is fine; floor check on fake legs via finalize)."""
    from leg_log_fields import finalize_ticket_floor
    rec = dict(model_floor=None, legs=[dict(model_p=0.91, model_source='model'), dict(model_p=0.88, model_source='model')])
    os.environ.pop('MODEL_FLOOR', None)
    finalize_ticket_floor(rec)
    assert rec['model_floor'] == 0.88 and rec['model_floor_source'] == 'realized_min'


def test_pp4_source_wiring():
    s = open(os.path.join(HERE, 'pp4.py')).read()
    assert '500x/1000x' not in s and 'bp_guard.gate_string(TGT' in s
    assert s.index("check_spend(kq,P,mt,None,'rfq_create')") < s.index("'/communications/rfqs',dict(market_ticker=mt")
    assert s.index("check_spend(kq,P,mt,chosen['allin'],'accept')") < s.index("/accept\",{'accepted_side':'no'}")
    assert 'finalize_ticket_floor(rec)' in s and 'no_contracts_fp=_x.get' in s and 'initial_count_fp' in s
