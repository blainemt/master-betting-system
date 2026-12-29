import sqlite3
import pandas as pd
import pytest
import alt50 as a
from engine import parlay_rules as pr


def raw():
    rows = [dict(pid='7', date=f'2026-04-0{i}', opportunity=30, starter=1) for i in range(1, 6)]
    rows += [dict(pid='7', date='2026-10-25', opportunity=30, starter=0)]  # future row must be ignored
    rows += [dict(pid='8', date=f'2026-04-0{i}', opportunity=12 if i else 0, starter=int(i == 1)) for i in range(1, 6)]
    return pd.DataFrame(rows)


def conn():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
    c.execute("INSERT INTO events VALUES('1','nba','2026-10-21T02:00:00+00:00','A','B','LAL','GSW')")  # Oct 20 7 PM PT
    return c


def test_starter_rate_uses_only_earlier_games():
    assert pr.starter_rate('7', '2026-10-21', raw()) == 1.0
    assert pr.starter_rate('8', '2026-10-21', raw()) == pytest.approx(.2)
    assert pr.starter_rate('9', '2026-10-21', raw()) is None
    assert pr.starter_rate(None, '2026-10-21', raw()) is None


def test_back_to_back_previous_pt_day():
    c = conn()
    assert pr.back_to_back(c, 'GSW', '2026-10-21') is True
    assert pr.back_to_back(c, 'PHX', '2026-10-21') is False
    assert pr.back_to_back(c, 'GSW', '2026-10-23') is False
    assert pr.back_to_back(None, 'GSW', '2026-10-21') is None


def test_core_status():
    row = dict(league='nba', player='X', start_utc='2026-10-22T02:00:00+00:00')
    got = pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='7', team='PHX'), raw=raw())
    assert got == dict(starter_rate=1.0, pregame_starter=None, in_lineup=None, b2b=False, core=True)
    assert pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='7', team='GSW'), raw=raw())['core'] is False
    assert pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='8', team='PHX'), raw=raw())['core'] is False
    assert pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='99', team='PHX'), raw=raw())['core'] is None
    assert pr.core_status(dict(league='nhl', player='X'), None)['core'] is None


def test_quote_estimate_matches_measured_markup():
    e = pr.quote_estimate([.5] * 14)
    assert e['est_markup'] == pytest.approx(pr.FITTED_MARKUP)
    assert e['est_payout_multiple'] == pytest.approx(1 / (.5 ** 14 * pr.FITTED_MARKUP * 1.07))
    assert pr.quote_estimate([])['est_quote'] is None


def test_parlay_defaults_to_core_legs():
    core = dict(hit_prob=.9, yes_ask=80, core=True, game="a")
    unknown = dict(hit_prob=.9, yes_ask=80, game="b")
    bench = dict(hit_prob=.9, yes_ask=80, core=False, game="b")
    assert a.parlay([core, unknown])['model'] == pytest.approx(.81)
    with pytest.raises(ValueError, match='back-to-back'):
        a.parlay([core, bench])
    assert a.parlay([core, bench], core_only=False, research_override_rules=True)['price'] == pytest.approx(.64)


def test_pregame_lineup_overrides_stale_starts(monkeypatch):
    from engine import blowout
    row = dict(league='nba', player='X', event_id='1', start_utc='2026-10-22T02:00:00+00:00')
    monkeypatch.setattr(blowout, 'pregame_role', lambda r, p: False)
    assert pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='7', team='PHX'), raw=raw())['core'] is False
    monkeypatch.setattr(blowout, 'pregame_role', lambda r, p: True)
    assert pr.core_status(row, conn(), '2026-10-21', meta=dict(athlete_id='8', team='PHX'), raw=raw())['core'] is True


def test_confirmed_lineup_marks_missing_player_bench():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE lineup_snapshot(league,event_id,team,player,starter,fetched_at,status)')
    for n in 'ABCDE':
        c.execute("INSERT INTO lineup_snapshot VALUES('nba','1','LA Clippers',?,1,'2026-10-22T02:16:00+00:00','confirmed')", (n,))
    row = dict(event_id='1', start_utc='2026-10-22T02:30:00+00:00', shown_at='2026-10-22T02:20:00+00:00', home='LA Clippers', home_abbr='LAC', away='Sacramento Kings', away_abbr='SAC')
    assert pr.confirmed_lineup_role(row, 'A', 'LAC', c) is True
    assert pr.confirmed_lineup_role(row, 'Brook Lopez', 'LAC', c) is False
    assert pr.confirmed_lineup_role(row, 'X', 'SAC', c) is None
    assert pr.confirmed_lineup_role(dict(row, shown_at='2026-10-22T02:10:00+00:00'), 'Brook Lopez', 'LAC', c) is None


def leg(**kw):
    return dict(dict(p=.95, ask=.8, kind='ml', game='a', starter=True, in_lineup=True), **kw)


@pytest.mark.parametrize('kw', [dict(p=.8899), dict(ask=.9001), dict(p=float('nan')), dict(ask=0), dict(p=None), dict(ask=float('inf'))])
def test_hard_thresholds(kw):
    assert not pr.admit(leg(**kw))[0]


def test_inclusive_thresholds_and_live_estimate():
    assert pr.admit(leg(p=.89, ask=.90))[0]
    assert pr.admit(leg(live=True, live_p=.88))[0]
    assert pr.admit(leg(live=True, blended_p=.88))[0]


def test_live_mid_does_not_gate_model_confidence():
    assert pr.admit(leg(live=True, live_p=.92, mid=.86))[0]
    assert pr.admit(leg(live=True, live_p=.95, mid=.80))[0]
    assert pr.admit(leg(live=True, live_p=.95))[0]
    assert pr.admit(leg(p=.92))[0]  # pregame legs unaffected


def test_confirmed_props_and_fouls():
    prop = leg(kind='prop', player='X', starter=True, in_lineup=True)
    assert pr.admit(prop)[0]
    for kw in (dict(starter=False), dict(in_lineup=None), dict(b2b=True), dict(fouls=4), dict(projected_blowout=True)):
        assert not pr.admit(dict(prop, **kw))[0]
    assert pr.admit(dict(prop, b2b=None, fouls=3))[0]


@pytest.mark.parametrize('margin,period,rejected', [(15,3,True), (-15,'2H',True), (20,1,True), (19,1,False), (14,4,False)])
def test_live_blowout(margin, period, rejected):
    prop = leg(kind='prop', starter=True, in_lineup=True, live=True, mid=.9, margin=margin, period=period)
    assert pr.admit(prop)[0] is not rejected
    assert pr.admit(dict(prop, kind='spread', minutes_dependent=True))[0] is not rejected


def test_total_anchor():
    assert not pr.admit(leg(kind='total', pace_extrapolated=True))[0]
    assert pr.admit(leg(kind='total', mid=.8))[0]
    assert pr.admit(leg(kind='total', mid=.85))[0]
    assert pr.admit(leg(kind='total', pace_extrapolated=True, total_anchor=.9))[0]


def test_selector_caps_and_order():
    rows = [leg(player='X'), leg(player=' x '), leg(player='Y'), leg(player='Z'), leg(game='b', p=.99, ask=.86)]
    got = pr.select(rows, markup=1)
    assert got['legs'][0] is rows[-1]
    assert got['n_legs'] == 3
    assert len(got['rejected']) == 2
    assert got['joint_p'] == pytest.approx(.99*.95**2)
    assert got['joint_price'] == pytest.approx(.86*.8**2)


def test_infeasible_never_relaxes():
    rows = [leg(game=str(i), p=.89, ask=.9) for i in range(30)]
    got = pr.select(rows, target_payout=100)
    assert not got['feasible'] and got['n_legs'] == 0
    assert 'not relaxed' in got['message']
    assert pr.select([], target_payout=100)['legs_needed_for_target'] is None
    rows = [leg(game=str(i), p=.9, ask=.8) for i in range(30)]
    got = pr.select(rows, target_payout=2000, markup=1)
    assert not got['feasible']
    assert got['joint_p'] >= pr.MIN_JOINT_P
    assert got['legs_needed_for_target'] > got['n_legs']


def test_target_and_table_math():
    got = pr.select([leg(game=str(i)) for i in range(10)], target_payout=20, stake=10, markup=1)
    assert got['feasible'] and got['n_legs'] == 4
    assert got['legs_needed_for_target'] == 4
    assert pr.legs_needed(2, ask_leg=.8, markup=1) == 4
    assert len(pr.payout_table()) == 15
    assert pr.payout_table()[0]['price'] == pytest.approx(.9*pr.FITTED_MARKUP)


def test_user_paths_enforce():
    import app_picks
    import picks
    rows = [dict(book='Kalshi', p_model=.88, p=.99, ask=.8, event_id='a')]
    assert not app_picks.valid(rows)
    assert picks.parlay_decimal(rows)['decimal'] is None
    with pytest.raises(ValueError, match='0.89'):
        a.parlay([dict(hit_prob=.88, yes_ask=80, game='a')])


def test_unconfirmed_role_and_stale_blowout_flag():
    assert not pr.admit(leg(kind='prop', starter=True, in_lineup=None, pregame_starter=True))[0]
    assert not pr.admit(leg(kind='prop', league='nba', blowout_spread=15, blowout_high=False))[0]


def test_lab_default_and_explicit_research_override():
    from parlay_lab.tickets import select_tickets
    pool = pd.DataFrame([dict(platt=.8, p=.8, ask=.8, sport='nba', pid=str(i),
                              market='points', game=str(i), kind='MAIN') for i in range(3)])
    assert select_tickets(pool, 2, 'C1') == []
    assert select_tickets(pool, 2, 'C1', research_override_rules=True)


def test_combo_reasons_joint_and_ev_floors():
    # 21 legs at p=.90 -> joint .109 passes; 22 -> .098 fails the 10% floor.
    ok = [leg(p=.90, ask=.80, game=f'g{i}') for i in range(21)]
    assert pr.combo_reasons(ok) == []
    assert any('Joint probability' in r for r in pr.combo_reasons(ok + [leg(p=.90, ask=.80, game='gx')]))
    # Every leg passes admit, but the estimated quote makes the ticket -EV: p=.89 at ask=.90 with 1.10x markup.
    neg = [leg(p=.89, ask=.90, game='a'), leg(p=.89, ask=.90, game='b')]
    assert any('EV' in r for r in pr.combo_reasons(neg))
    assert not any('EV' in r for r in pr.combo_reasons(neg, complete=False))


def test_user_paths_enforce_combo_floors():
    import app_picks
    import picks
    neg = [dict(book='Kalshi', p_model=.89, ask=.90, event_id=g, kind='ml') for g in ('a', 'b')]
    assert not app_picks.valid(neg, complete=True)
    assert picks.parlay_decimal(neg)['decimal'] is None
    with pytest.raises(ValueError, match='EV'):
        a.parlay([dict(hit_prob=.89, yes_ask=90, game=g) for g in ('a', 'b')])


def test_model_ask_gap_guard():
    assert pr.admit(leg(p=.95, ask=.80))[0]
    ok, reasons = pr.admit(leg(p=.95, ask=.55))
    assert not ok and any('market disagreement' in r for r in reasons)
