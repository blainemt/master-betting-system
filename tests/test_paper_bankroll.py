import contextlib
import sqlite3
from types import SimpleNamespace
import pytest
from paper_bankroll import simulate, decimal_price
import ui_paper_bankroll as ui


def test_accounting_and_reinvestment():
    ts = [dict(hit=True, decimal_payout=3, stake=10), dict(hit=False, american=-100, stake=10)]
    for strategy, active, bank in [('banking', 90, 20), ('partial', 100, 10), ('full', 110, 0)]:
        r = simulate(ts, strategy=strategy, stake_rule='supplied')
        assert r['ending']['p50'] == 110
        assert r['active']['p50'] == active
        assert r['banked']['p50'] == bank
        assert r['drawdown']['p50'] == pytest.approx(10 / 120)
    assert decimal_price(dict(american=150)) == 2.5
    assert decimal_price(dict(american=-200)) == 1.5


def test_seed_missing_ruin_and_target():
    ts = [dict(joint_prob=.4, decimal_payout=2)] * 20
    assert simulate(ts, synthetic=True) == simulate(ts, synthetic=True)
    r = simulate([dict(hit=None), dict(hit=False, decimal_payout=2)] * 3, fraction=1)
    assert r['excluded'] == 3
    assert r['ruin_probability'] == 1
    assert r['median_time_to_target'] is None
    assert r['ending']['p50'] == 0
    r = simulate([dict(hit=True, decimal_payout=2)] * 3, fraction=1, strategy='full')
    assert r['median_time_to_target'] == 1
    assert r['target_probability'] == 1


@pytest.mark.parametrize('kwargs', [{'start':float('nan')}, {'fraction':0}, {'floor':100}, {'paths':5001}, {'target_multiple':1}, {'strategy':'<script>'}])
def test_validation(kwargs):
    with pytest.raises(ValueError):
        simulate([dict(hit=True, decimal_payout=2)], **kwargs)


def test_page_offline_missing_and_escape():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    a = SimpleNamespace(db=lambda:contextlib.nullcontext(c), page=lambda title, body, active:body)
    body = ui.render(a, {'paths':['10']})
    assert 'SYNTHETIC' in body and 'No usable saved' in body
    body = ui.render(a, {'start':['"><script>alert(1)</script>']})
    assert '<script>' not in body and '&lt;script&gt;' in body
    c.execute('CREATE TABLE pick_log (id, shown_at, flags, player, venue_price, model_prob, result)')
    c.executemany('INSERT INTO pick_log VALUES (?, ?, ?, ?, ?, ?, ?)', [(1,'a','paper:test','<img>',100,.5,'win'), (2,'b','paper:test','pending',100,.5,None)])
    body = ui.render(a, {'mode':['saved']})
    assert '&lt;img&gt;' in body and '1 missing outcomes excluded' in body
    assert '1 paths' in body


def test_saved_clv_zero_is_present():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE pick_log (id, shown_at, flags, player, venue_price, model_prob, result, line_clv, prob_clv)')
    c.execute("INSERT INTO pick_log VALUES (1,'a','paper:test','Player',100,.5,'win',0,.02)")
    a = SimpleNamespace(db=lambda:contextlib.nullcontext(c), page=lambda title, body, active:body)
    body = ui.render(a, {'mode':['saved']})
    assert 'Line CLV: 0' in body and 'Probability CLV: 0.02' in body
    assert 'no closing-line' not in body
