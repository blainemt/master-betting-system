import copy, os, sys, math
sys.path.insert(0, '/workspace/master-betting')
from research.cbb import market_anchor as M


def _leg(game, mkt, X, side, bet, yb, ya, p_cal, model_p, **kw):
    d = dict(game=game, mkt=mkt, X=X, side=side, bet_side=bet, yes_bid=yb, yes_ask=ya, p_cal=p_cal, model_p=model_p)
    d.update(kw); return d


def _ladder():
    # total ladder crossing .5 near 140.5 ; book total 142.5 attached
    C = []
    for X, mid in [(120.5, .93), (130.5, .80), (140.5, .52), (150.5, .22), (160.5, .06)]:
        C.append(_leg('g1', 'TOTAL', X, 'over', 'yes', mid - .01, mid + .01, .988, .97, book_total=142.5, book_home_spread=-9.5))
    return C


def test_implied_line_from_ladder():
    L = M.implied_lines(_ladder())
    assert abs(L['g1']['total'] - 140.9) < 0.6 and L['g1']['src_total'] == 'kalshi_implied'


def test_only_lowers_and_flags(monkeypatch):
    monkeypatch.delenv(M.ENV, raising=False)
    C = _ladder(); pre = [c['p_cal'] for c in C]
    st = M.apply(C)
    assert st['anchored'] == 5
    for c, p0 in zip(C, pre):
        assert c['p_cal'] <= p0 + 1e-12
        assert c['p_cal_preanchor'] == p0
    # deep over rung 120.5: p_cal .988 must drop to roughly P(T>120 | mean~141, sd 16.5) ~ .90
    assert 0.85 < C[0]['p_cal'] < 0.95


def test_kill_switch(monkeypatch):
    monkeypatch.setenv(M.ENV, '0')
    C = _ladder(); C0 = copy.deepcopy(C)
    st = M.apply(C)
    assert st['enabled'] is False and C == C0


def test_no_line_leaves_untouched(monkeypatch):
    monkeypatch.delenv(M.ENV, raising=False)
    C = [_leg('g2', 'TOTAL', 130.5, 'over', 'yes', .8, .82, .9, .9)]
    st = M.apply(C)
    assert st['no_line'] == 1 and C[0]['p_cal'] == .9 and 'p_mkt_anchor' not in C[0]


def test_no_side_and_spread_orientation(monkeypatch):
    monkeypatch.delenv(M.ENV, raising=False)
    # book home spread -9.5 => home expected margin +9.5 ; spread has w=0 so p depends on line only
    py_home = M.anchored_side_p('SPREAD', 20.5, 'home', 'yes', line_home_margin=9.5, model_p=.9)
    py_away = M.anchored_side_p('SPREAD', 5.5, 'away', 'yes', line_home_margin=9.5, model_p=.9)
    assert py_home < 0.25 and py_away < 0.12
    # NO side is the complement
    pn = M.anchored_side_p('SPREAD', 20.5, 'home', 'no', line_home_margin=9.5, model_p=.1)
    assert abs(pn - (1 - py_home)) < 1e-9
    # total over/under complement
    po = M.anchored_side_p('TOTAL', 121.5, 'over', 'yes', line_total=142.5, model_p=.97)
    pu = M.anchored_side_p('TOTAL', 121.5, 'over', 'no', line_total=142.5, model_p=.03)
    assert abs(po + pu - 1) < 1e-9 and 0.85 < po < 0.95
