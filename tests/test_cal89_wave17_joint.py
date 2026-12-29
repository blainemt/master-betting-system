import math

from research.cal89.wave17_joint_backtest import build


def leg(i, **kw):
    return dict(dict(source='test', source_id=str(i), date='2026-10-21', timing='live',
                     live=True, league='nba', market='Spread', game=f'g{i}',
                     p=.95, ask=.85, y=1), **kw)


def test_joint_products_losses_and_unknowns_use_same_graded_sample():
    rows = [leg(1), leg(2, y=0), leg(3, y=None)]
    result = build(rows)['tickets_by_cohort']['test/live/2']
    assert result['selected'] == 3 and result['n'] == 1
    assert result['hits'] == 0
    assert math.isclose(result['mean_product_model_p'], .95**2)
    assert math.isclose(result['empirical_minus_product'], -.95**2)


def test_nights_and_sources_are_never_combined():
    result = build([leg(1), leg(2, date='2026-10-22'), leg(3, source='other')])
    assert all(v['selected'] == 0 for v in result['tickets_by_cohort'].values())


def test_game_and_player_caps_and_model_precedence():
    rows = [leg(i, game='same') for i in range(4)]
    result = build(rows)['tickets_by_cohort']
    assert result['test/live/2']['n'] == 6
    assert result['test/live/3']['n'] == 0
    props = [leg(i, player='Player', starter=True, in_lineup=True) for i in range(2)]
    assert build(props)['tickets_by_cohort']['test/live/2']['selected'] == 0
    rows = [leg(1, p_model=.88, mid=.99), leg(2)]
    assert build(rows)['tickets_by_cohort']['test/live/2']['selected'] == 0


def test_outcomes_do_not_change_ticket_selection_and_no_nba_softening():
    rows = [leg(1), leg(2), leg(3, player='Bench', starter=False, in_lineup=True)]
    first = build(rows)['tickets_by_cohort']['test/live/2']
    second = build([dict(r, y=0) for r in rows])['tickets_by_cohort']['test/live/2']
    assert first['selected'] == second['selected'] == 1
    assert first['hits'] == 1 and second['hits'] == 0
