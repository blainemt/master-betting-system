import copy
import math

import pytest

from research.cal89.ticket_backtest import analyze, build, estimates


def leg(player, game='g', **extra):
    return dict(player=player, event_id=game, market='points', selection='under',
                p=.95, ask=.82, starter=True, in_lineup=True, **extra)


def test_dependence_and_fee_math():
    rows = [leg('a'), leg('b'), leg('c', 'other')]
    result = estimates(rows)
    assert result['joint_p']['independent'] == pytest.approx(.95**3)
    assert result['joint_p']['same_game_common_uniform'] == pytest.approx(.95**2)
    assert result['joint_p']['frechet_lower'] == pytest.approx(.85)
    assert result['joint_p']['frechet_upper'] == .95
    for name, p in result['joint_p'].items():
        assert result['ev_per_dollar'][name] == pytest.approx(p * result['payout_multiple'] - 1)


def test_outcomes_do_not_select_and_missing_grade_is_not_loss():
    rows = [leg('a', y=1), leg('b', y=1), leg('c', 'other', y=0)]
    original = copy.deepcopy(rows)
    first = analyze(rows)
    assert rows == original
    rows[0]['y'] = None
    second = analyze(rows)
    for a, b in zip(first['tickets'], second['tickets']):
        assert [r['player'] for r in a['legs']] == [r['player'] for r in b['legs']]
        if any(r['player'] == 'a' for r in b['legs']):
            assert b['observed_hit'] is None
            assert b['realized_return_per_dollar'] is None


def test_strict_role_and_structural_caps():
    rows = [leg('a'), leg('b'), leg('c')]
    assert {t['size'] for t in analyze(rows)['tickets']} == {2}
    rows[0]['starter'] = None
    rows[1]['in_lineup'] = None
    assert analyze(rows)['tickets'] == []
    assert analyze([leg('a'), leg('a')])['tickets'] == []


def test_cohorts_include_ungraded_nights_and_do_not_pool():
    rows = [dict(leg(p, y=1), source=s, timing='pregame', date='2026-10-21')
            for s in ('one', 'two') for p in ('a', 'b')]
    rows.append(dict(leg('c', y=None), source='one', timing='pregame', date='2026-10-22'))
    result = build(rows, [])
    assert result['cohorts']['one/pregame']['2']['nights'] == 2
    assert result['cohorts']['one/pregame']['2']['graded_tickets'] == 1
    assert result['cohorts']['two/pregame']['2']['nights'] == 1
