"""Accept-time freshness gate. Pure/offline: fake rescan, quote and accept callables; no Kalshi calls."""
import pytest
from research.live_snipe import freshness as fr

NOW = 1_800_000_000.0


def leg(t, game, **kw):
    return dict(dict(ticker=t, game=game, ask=.80, p=.95, live=True, live_p=.95, mid=.90, kind='ml', who=t), **kw)


PLAN = dict(market='KXMVE-X', rfq='R1', yes_price=.70, legs=[leg('A', 'g1'), leg('B', 'g2')])


def rebuild(r):  # identity rebuild: fresh row already carries Model % fields
    return dict(r)


def rows(**over):
    out = [dict(l, scan_ts=NOW - 5, state='in', market_status='active') for l in PLAN['legs']]
    for r in out: r.update(over.get(r['ticker'], {}))
    return out


QUOTE = dict(status='open', rfq_id='R1', market_ticker='KXMVE-X', no_bid_dollars='0.30')


def run(rs=None, q=QUOTE, qt=NOW - 3, plan=PLAN):
    return fr.check(plan, rows() if rs is None else rs, q, qt, now=NOW, rebuild=rebuild)


def test_fresh_and_unchanged_passes():
    v = run()
    assert v['ok'], v['reasons']
    assert v['yes_price'] == pytest.approx(.70)


@pytest.mark.parametrize('over,needle', [
    (dict(A=dict(scan_ts=NOW - 61)), 'stale'),
    (dict(A=dict(scan_ts=None)), 'stale'),
    (dict(A=dict(ask=.83)), 'ask moved'),
    (dict(A=dict(ask=.77)), 'ask moved'),          # down-moves abort too
    (dict(A=dict(state='post')), 'no longer live'),
    (dict(B=dict(market_status='closed')), 'market closed'),
    (dict(A=dict(p=.88, live_p=.99)), '0.89'),      # our model wins over live blend
    (dict(A=dict(p=None, live_p=.99, mid=.99)), 'Model probability'),  # mid cannot fill model
    (dict(A=dict(est_stale=True)), 'not recomputed'),
])
def test_leg_failures_abort(over, needle):
    v = run(rows(**over))
    assert not v['ok'] and any(needle in r for r in v['reasons']), v['reasons']


def test_missing_leg_rescan_aborts():
    v = run(rows()[:1])
    assert not v['ok'] and any('no fresh rescan' in r for r in v['reasons'])


@pytest.mark.parametrize('q,qt,needle', [
    (None, NOW, 'No fresh quote'),
    (QUOTE, NOW - 61, 'Quote stale'),
    (QUOTE, None, 'Quote stale'),
    (dict(QUOTE, status='canceled'), NOW, 'status'),
    (dict(QUOTE, rfq_id='R2'), NOW, 'different RFQ'),
    (dict(QUOTE, market_ticker='Y'), NOW, 'different market'),
    (dict(QUOTE, no_bid_dollars='0.28'), NOW, 'Combo price moved'),   # yes .72 > .70*1.02
])
def test_quote_failures_abort(q, qt, needle):
    v = run(q=q, qt=qt)
    assert not v['ok'] and any(needle in r for r in v['reasons']), v['reasons']


def test_small_combo_improvement_ok():
    assert run(q=dict(QUOTE, no_bid_dollars='0.32'))['ok']


def test_guarded_accept_only_calls_accept_when_fresh():
    calls = []
    ok = fr.guarded_accept(PLAN, lambda t: rows(), lambda: (QUOTE, NOW - 1), lambda q: calls.append(q) or 'sent', clock=lambda: NOW, rebuild=rebuild)
    assert ok['accepted'] and calls == [QUOTE]
    calls.clear()
    bad = fr.guarded_accept(PLAN, lambda t: rows(A=dict(ask=.9)), lambda: (QUOTE, NOW - 1), lambda q: calls.append(q), clock=lambda: NOW, rebuild=rebuild)
    assert not bad['accepted'] and calls == []


def test_default_rebuild_reapplies_v2_game_line():
    # Real select_combo.to_leg path with a game-line row; a 5-point Q4 lead cannot support 0.89.
    r = dict(ticker='KXNBASPREAD-26OCT21PHXPOR-POR3', game='PHX@POR', kind='game_line', stat='KXNBASPREAD', strike=2.5,
             cur=5, rem_game=10.0, margin=5, period=4, ask=.70, bid=.66, est=.95, scan_ts=NOW, state='in', market_status='active')
    plan = dict(market='M', rfq='R', yes_price=.70, legs=[dict(r)])
    v = fr.check(plan, [r], dict(QUOTE, rfq_id='R', market_ticker='M'), NOW, now=NOW)
    assert not v['ok']
