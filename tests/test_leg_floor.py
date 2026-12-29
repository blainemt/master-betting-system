import math
import pytest
from engine.leg_floor import check_slip, prefer_game_lines, leg_floor


def test_clippers_moneyline_and_alternatives():
    dog = dict(game='LAC@X', market='moneyline', team='LAC', model=.30)
    favorite = dict(game='LAC@X', market='moneyline', model=.70)
    alt = dict(game='LAC@X', market='alt_spread', model=.83)
    assert check_slip([dog], 'DK Predictions')[0]['reason'] == 'below_leg_floor'
    assert prefer_game_lines([dog, favorite, alt], 'DK') == [alt]
    assert prefer_game_lines([dog], 'kalshi') == []
    assert check_slip([dog], 'DK', allow_longshot=True) == []


@pytest.mark.parametrize('p', [None, math.nan, math.inf, -.1, 1.1, True, 60])
def test_invalid_model_fails_closed(p):
    assert check_slip([{'model': p}], 'kalshi')
    assert check_slip([{'model': p}], 'kalshi', True)


def test_boundary_sides_and_aliases():
    for platform in ['DK', 'DraftKings Predictions', 'Kalshi', 'PrizePicks']:
        for side in ['More', 'Less']:
            assert not check_slip([dict(model=.60, side=side)], platform)
            assert check_slip([dict(model=.599, side=side)], platform)
    assert check_slip([dict(ask=.95, est=.95)], 'DK')
    assert check_slip([], 'DK')
    with pytest.raises(ValueError):
        check_slip([], 'typo')


def test_dabble_function_used(monkeypatch):
    import dabble_payouts
    calls = []
    def be(**kw):
        calls.append(kw)
        return .72
    monkeypatch.setattr(dabble_payouts, 'leg_break_even', be)
    assert check_slip([dict(model=.70, multiplier=.7, entry_mode='hedge')]*16, 'Dabble')
    assert calls[0] == dict(n=16, mode='hedge', multiplier=.7)
    monkeypatch.setattr(dabble_payouts, 'leg_break_even', lambda **kw: None)
    assert check_slip([dict(model=.99)], 'Dabble')


def test_prizepicks_own_floor():
    assert leg_floor(dict(per_leg_break_even=.8), 'PrizePicks') == .8
    assert check_slip([dict(model=.75, per_leg_break_even=.8)], 'pp')


def test_kill_switch(monkeypatch):
    monkeypatch.setenv('LEG_FLOOR_GUARD', '0')
    assert check_slip([dict(model=.3)], 'DK') == []
    monkeypatch.setenv('LEG_FLOOR_GUARD', '1')
    assert check_slip([dict(model=.3)], 'DK')
