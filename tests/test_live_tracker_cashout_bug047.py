"""BUG-047: live tracker booked Kalshi cash-outs as losses once the market settled.

research/live_tracker/compute.py carries the Live Tracker bot's uncommitted work, so the fix is prepared as
research/bugs/live_tracker_cashout_bug047.patch (applies to the working-tree file). This test copies the current
compute.py to a temp dir, applies the patch there if it is not applied yet, and checks closed_row / cashout_settlement
offline with fixture API responses. Fixtures are the real Dec 15 settlement records and fills (read-only API)."""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'research/live_tracker/compute.py'
PATCH = ROOT / 'research/bugs/live_tracker_cashout_bug047.patch'

# ticker suffix -> (settlement record, fills, market result, expected pnl, expected stake all-in, expected contracts, proceeds)
CASHOUTS = {
    '352PKOKQD': (
        {'ticker': 'T-352PKOKQD', 'market_result': 'yes', 'yes_count_fp': '14.00', 'no_count_fp': '14.00', 'revenue_dollars': '0.0000',
         'yes_total_cost_dollars': '0.938000', 'no_total_cost_dollars': '1.736000', 'fee_cost': '0.167800', 'settled_time': '2026-12-16T07:05:00.436442Z'},
        [{'action': 'buy', 'side': 'yes', 'count_fp': '14.00', 'yes_price_dollars': '0.0670', 'fee_cost': '0.061300', 'order_id': 'b1'},
         {'action': 'sell', 'side': 'no', 'count_fp': '14.00', 'yes_price_dollars': '0.8760', 'fee_cost': '0.106500', 'order_id': 's1'}],
        11.16, 0.9993, 14.0, 12.1575),
    'EF3OT736F': (
        {'ticker': 'T-EF3OT736F', 'market_result': 'yes', 'yes_count_fp': '31.91', 'no_count_fp': '31.91', 'revenue_dollars': '0.0000',
         'yes_total_cost_dollars': '1.404040', 'no_total_cost_dollars': '11.710970', 'fee_cost': '0.612890', 'settled_time': '2026-12-16T07:04:00.774027Z'},
        [{'action': 'buy', 'side': 'yes', 'count_fp': '31.91', 'yes_price_dollars': '0.0440', 'fee_cost': '0.093960', 'order_id': 'b1'},
         {'action': 'sell', 'side': 'no', 'count_fp': '31.91', 'yes_price_dollars': '0.6330', 'fee_cost': '0.518930', 'order_id': 's1'}],
        18.18, 1.4980, 31.91, 19.6801),
    'W2OOXWOEE': (
        {'ticker': 'T-W2OOXWOEE', 'market_result': 'yes', 'yes_count_fp': '96.44', 'no_count_fp': '96.44', 'revenue_dollars': '0.0000',
         'yes_total_cost_dollars': '4.390710', 'no_total_cost_dollars': '58.346200', 'fee_cost': '1.906790', 'settled_time': '2026-12-16T07:17:55.79725Z'},
        [{'action': 'buy', 'side': 'yes', 'count_fp': '50.91', 'yes_price_dollars': '0.0460', 'fee_cost': '0.156440', 'order_id': 'b1'},
         {'action': 'buy', 'side': 'yes', 'count_fp': '45.53', 'yes_price_dollars': '0.0450', 'fee_cost': '0.137050', 'order_id': 'b2'},
         {'action': 'sell', 'side': 'no', 'count_fp': '96.44', 'yes_price_dollars': '0.3950', 'fee_cost': '1.613300', 'order_id': 's1'}],
        31.80, 4.6842, 96.44, 36.4805),
}
HELD_LOST = {'ticker': 'T-XBAD4OJFS', 'market_result': 'no', 'yes_count_fp': '32.25', 'no_count_fp': '0.00', 'revenue_dollars': '0.0000',
            'yes_total_cost_dollars': '0.935300', 'no_total_cost_dollars': '0.000000', 'fee_cost': '0.063600', 'settled_time': '2026-12-16T04:53:00Z'}
HELD_LOST_FILLS = [{'action': 'buy', 'side': 'yes', 'count_fp': '32.25', 'yes_price_dollars': '0.0290', 'fee_cost': '0.063600', 'order_id': 'b1'}]


def _load(tmp_path, patched):
    dst = tmp_path / ('patched' if patched else 'orig')
    dst.mkdir()
    f = dst / 'compute.py'
    shutil.copy2(SRC, f)
    if patched and 'def cashout_settlement' not in f.read_text():
        r = subprocess.run(['git', 'apply', str(PATCH)], cwd=dst, capture_output=True, text=True)
        # the patch paths are repo-relative; apply with -p stripping if needed
        if r.returncode != 0:
            txt = PATCH.read_text().replace('a/research/live_tracker/compute.py', 'a/compute.py').replace('b/research/live_tracker/compute.py', 'b/compute.py')
            (dst / 'p.patch').write_text(txt)
            r = subprocess.run(['git', 'apply', 'p.patch'], cwd=dst, capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
    sys.path.insert(0, str(ROOT / 'research/live_snipe'))
    spec = importlib.util.spec_from_file_location('lt_' + dst.name, f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.OUT = str(dst)
    return m


def _wire(m, settlement, fills, result):
    t = settlement['ticker']

    def kget(path, tries=3):
        if path.startswith('/trade-api/v2/markets/'):
            return {'market': {'result': result, 'status': 'finalized'}}
        if path.startswith('/trade-api/v2/portfolio/fills'):
            return {'fills': fills}
        return {}
    m.kget = kget
    m._SETT.clear()
    m._SETT['x'] = {t: settlement}
    return t


@pytest.mark.parametrize('key', sorted(CASHOUTS))
def test_cashout_after_settlement_is_sold_with_realized_pnl(tmp_path, key):
    m = _load(tmp_path, patched=True)
    st, fills, pnl, stake, ct, proceeds = CASHOUTS[key]
    t = _wire(m, st, fills, 'yes')
    row = m.closed_row(t, {'tag': 'U15_' + key}, '2026-12-15')
    assert row['status'] == 'sold'
    assert row['pnl'] == pytest.approx(pnl, abs=0.005)
    assert row['stake'] == pytest.approx(stake, abs=0.0001)
    assert row['contracts'] == pytest.approx(ct)
    assert row['revenue'] == pytest.approx(proceeds, abs=0.005)
    assert 'later settled YES' in row['closed_detail']


def test_held_to_expiry_loser_unchanged(tmp_path):
    a = _load(tmp_path, patched=False)
    b = _load(tmp_path, patched=True)
    out = []
    for m in (a, b):
        t = _wire(m, HELD_LOST, HELD_LOST_FILLS, 'no')
        out.append(m.closed_row(t, {'tag': 'U15_XBAD4OJFS'}, '2026-12-15'))
    for k in ('status', 'pnl', 'stake', 'contracts', 'revenue'):
        assert out[0][k] == out[1][k]
    assert out[1]['status'] == 'lost' and out[1]['pnl'] == pytest.approx(-1.00, abs=0.005)


def test_cashout_settlement_helper(tmp_path):
    m = _load(tmp_path, patched=True)
    assert m.cashout_settlement(HELD_LOST) is None
    off, pnl = m.cashout_settlement(CASHOUTS['W2OOXWOEE'][0])
    assert off == pytest.approx(96.44) and pnl == pytest.approx(31.7963, abs=1e-4)
