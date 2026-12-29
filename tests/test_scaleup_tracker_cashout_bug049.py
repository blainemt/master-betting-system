"""BUG-049: risk scaleup_tracker counted Kalshi cash-outs as $0 revenue misses (revenue_dollars is 0 once sold positions settle)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('scaleup_tracker', ROOT / 'research/risk/scaleup_tracker.py')
ST = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ST)

SETT = [
    {'ticker': 'KXMVE-A-W2OOXWOEE', 'market_result': 'yes', 'yes_count_fp': '96.44', 'no_count_fp': '96.44', 'revenue_dollars': '0.0000',
     'yes_total_cost_dollars': '4.390710', 'no_total_cost_dollars': '58.346200', 'fee_cost': '1.906790', 'settled_time': '2026-12-16T07:17:55Z'},
    {'ticker': 'KXMVE-B-LOSER', 'market_result': 'no', 'yes_count_fp': '32.25', 'no_count_fp': '0.00', 'revenue_dollars': '0.0000',
     'yes_total_cost_dollars': '0.935300', 'no_total_cost_dollars': '0.000000', 'fee_cost': '0.063600', 'settled_time': '2026-12-16T04:53:00Z'},
    {'ticker': 'KXMVE-C-SOLDLOSER', 'market_result': 'no', 'yes_count_fp': '639.53', 'no_count_fp': '639.53', 'revenue_dollars': '0.0000',
     'yes_total_cost_dollars': '10.232480', 'no_total_cost_dollars': '628.018460', 'fee_cost': '1.496160', 'settled_time': '2026-11-29T00:12:36Z'},
]
FILLS = [
    {'market_ticker': 'KXMVE-A-W2OOXWOEE', 'action': 'buy', 'side': 'yes', 'count_fp': '50.91', 'yes_price_dollars': '0.0460', 'fee_cost': '0.156440', 'ts': 1797000000},
    {'market_ticker': 'KXMVE-A-W2OOXWOEE', 'action': 'buy', 'side': 'yes', 'count_fp': '45.53', 'yes_price_dollars': '0.0450', 'fee_cost': '0.137050', 'ts': 1797000001},
    {'market_ticker': 'KXMVE-A-W2OOXWOEE', 'action': 'sell', 'side': 'no', 'count_fp': '96.44', 'yes_price_dollars': '0.3950', 'fee_cost': '1.613300', 'ts': 1797020000},
    {'market_ticker': 'KXMVE-B-LOSER', 'action': 'buy', 'side': 'yes', 'count_fp': '32.25', 'yes_price_dollars': '0.0290', 'fee_cost': '0.063600', 'ts': 1797000100},
    {'market_ticker': 'KXMVE-C-SOLDLOSER', 'action': 'buy', 'side': 'yes', 'count_fp': '639.53', 'yes_price_dollars': '0.0160', 'fee_cost': '0.704820', 'ts': 1797000200},
]


@pytest.fixture
def live(tmp_path, monkeypatch):
    (tmp_path / 'fills.json').write_text(json.dumps(FILLS))
    (tmp_path / 'settlements.json').write_text(json.dumps(SETT))
    (tmp_path / 'balance.json').write_text(json.dumps({'balance_dollars': '78.13'}))
    monkeypatch.setattr(ST, 'LIVE', str(tmp_path))
    return tmp_path


def _by_ticker(tickets):
    return {t['ticker']: t for t in tickets}


def test_cashed_out_yes_settled_ticket_counts_proceeds_and_hit(live):
    tickets, _, _, _ = ST.build('2026-01-01', True, True)
    t = _by_ticker(tickets)['KXMVE-A-W2OOXWOEE']
    assert t['sold_early'] is True
    assert t['revenue'] == pytest.approx(36.4805, abs=0.001)   # 96.44 * 0.395 - 1.6133
    assert t['revenue'] - t['allin'] == pytest.approx(31.7963, abs=0.001)
    assert t['hit'] is True


def test_cashed_out_ticket_that_settled_no_is_not_a_hit_but_keeps_sale_pnl(live):
    tickets, _, _, _ = ST.build('2026-01-01', True, True)
    t = _by_ticker(tickets)['KXMVE-C-SOLDLOSER']
    assert t['sold_early'] is True and t['hit'] is False
    assert t['revenue'] - t['allin'] == pytest.approx(-0.2171, abs=0.001)   # ledger close row 121: pnl -0.2171


def test_held_loser_unchanged(live):
    tickets, _, _, _ = ST.build('2026-01-01', True, True)
    t = _by_ticker(tickets)['KXMVE-B-LOSER']
    assert t['sold_early'] is False and t['hit'] is False and t['revenue'] == 0.0
