import math
from engine import alt_ladder as AL
from engine import availability as av

P = dict(blend={'nfl|game': [0.0, 0.0, 1.0]}, market_only={'nba|game': [0.3, 1.0]}, rho={'game-game': 0.2}, promoted=['nfl|game'])


def leg(game, ask, model=None, sport='nfl', market='SPREAD', sel='home', player=None):
    return dict(sport=sport, game=game, market=market, selection=sel, line=-3.5, ask=ask, model_p=model, player=player)


def test_cal_prob_blend_and_market_only():
    assert AL.cal_prob(0.9, 0.8, 'nfl', 'SPREAD', P) == AL.sg(AL.lg(0.8))
    assert AL.cal_prob(None, 0.8, 'nba', 'TOTAL', P) == AL.sg(0.3 + AL.lg(0.8))
    assert AL.cal_prob(0.9, 0.8, 'nhl', 'TOTAL', P) is None


def test_qualify_requires_75_and_beats_ask_plus_fee():
    rows = [leg('g1', 0.80, sport='nba', market='TOTAL'), leg('g2', 0.60, sport='nba', market='TOTAL'), leg('g3', 0.99, sport='nba', market='TOTAL')]
    q = AL.qualify(rows, P)
    assert [r['game'] for r in q] == ['g1']  # 0.60 -> cal 0.67 < .75; 0.99 = placeholder ask
    assert q[0]['cal_p'] >= 0.75 and q[0]['edge'] >= 0.01


def test_softest_rung_per_side_kept():
    rows = [leg('g1', 0.80, sport='nba', market='TOTAL', sel='over'), leg('g1', 0.85, sport='nba', market='TOTAL', sel='over')]
    q = AL.qualify(rows, P)
    assert len(q) == 1 and q[0]['ask'] == 0.80


def test_build_caps_and_no_longshots():
    legs = [dict(game=f'g{i // 3}', ask=0.8, cal_p=0.9, edge=0.08, family='game', sport='nba') for i in range(30)]
    t = AL.build(legs, P, max_tickets=2)
    assert t and all(4 <= len(x['legs']) <= 7 for x in t)
    for x in t:
        per = {}
        for l in x['legs']: per[l['game']] = per.get(l['game'], 0) + 1
        assert max(per.values()) <= 2
        assert all(l['cal_p'] >= 0.75 for l in x['legs'])
    assert not set(t[0]['games']) & set(t[1]['games'])


def test_build_returns_nothing_when_too_few_legs():
    legs = [dict(game=f'g{i}', ask=0.8, cal_p=0.9, edge=0.08, family='game', sport='nba') for i in range(3)]
    assert AL.build(legs, P) == []


def test_joint_uses_positive_rho_only():
    a = dict(game='g', cal_p=0.8, family='game'); b = dict(game='g', cal_p=0.8, family='game')
    assert AL.joint([a, b], P) > 0.64
    assert AL.joint([a, b], dict(rho={'game-game': -0.5})) == 0.8 * 0.8


def test_nba_adjust_direction():
    h, a = av.nba_adjust(110, 110, 30, 0, dict(a=-0.07, b=0.02))
    assert h < 110 and a > 110


PL = dict(P, leg_prob={'nba|prop': {'w': 0.13}, 'nhl|prop': {'w': 0.35}, 'nfl|game': {'w': 0.0}}, haircut=dict(a=1.0353, b=-0.329, cap=1.0))


def test_leg_prob_ask_anchored_blend_and_cap():
    assert math.isclose(AL.cal_prob(0.9, 0.8, 'nba', 'PROP:player_points', PL), 0.13 * 0.9 + 0.87 * 0.8)
    assert math.isclose(AL.cal_prob(0.9, 0.8, 'nhl', 'PROP:player_points', PL), 0.35 * 0.9 + 0.65 * 0.8)
    assert AL.cal_prob(0.99, 0.60, 'nba', 'PROP:player_points', PL) == 0.60      # >=0.95 model treated as missing -> ask
    assert AL.cal_prob(None, 0.7, 'nba', 'PROP:player_points', PL) == 0.7
    assert AL.cal_prob(float('nan'), 0.7, 'nba', 'PROP:player_points', PL) == 0.7
    assert AL.cal_prob(0.9, 0.8, 'nfl', 'SPREAD', PL) == 0.8                      # ask only
    assert AL.cal_prob(0.9, 0.8, 'nhl', 'TOTAL', PL) is None                      # unlisted cell keeps legacy path (no params -> None)


def test_haircut_falls_with_posted_and_is_capped():
    assert AL.haircut_ratio(10, PL) == 1.0
    assert 0.55 < AL.haircut_ratio(100, PL) < 0.7
    assert AL.haircut_ratio(1000, PL) < AL.haircut_ratio(100, PL) < 1.0
    assert AL.haircut_ratio(100, P) == AL.FILL                                    # no haircut block -> legacy flat fill


def test_build_uses_haircut_when_no_explicit_fill():
    legs = [dict(game=f'g{i}', ask=0.8, cal_p=0.99, edge=0.08, family='game', sport='nba') for i in range(7)]
    t = AL.build(legs, PL, max_tickets=1)[0]
    assert math.isclose(t['mult'], (1 / t['price']) * AL.haircut_ratio(1 / t['price'], PL))
    assert math.isclose(AL.build(legs, PL, max_tickets=1, fill=0.9)[0]['mult'], 0.9 / t['price'])
