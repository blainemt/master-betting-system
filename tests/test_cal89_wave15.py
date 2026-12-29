import pytest

from research.cal89.wave15_backtest import build, kind, samples, stats


def leg(i=0, **kw):
    return dict(dict(source='test', source_id=str(i), league='nba', date='2026-10-20',
                     timing='pregame', market='PROP:points', player=f'Player {i}',
                     event_id=f'g{i}', p=.95, ask=.82, starter=True, in_lineup=True, y=1), **kw)


def test_grade_coverage_and_common_denominator():
    a = stats([leg(), leg(1, y=0, p=.89, ask=.80), leg(2, y=None), leg(3, y=True)])
    assert (a['selected'], a['n'], a['hits'], a['ungraded']) == (4, 2, 1, 2)
    assert a['mean_model_p'] == pytest.approx(.92)
    assert a['mean_ask'] == pytest.approx(.81)
    assert a['mean_gap'] == pytest.approx(.11)
    assert a['wilson95'][0] < .5 < a['wilson95'][1]
    assert a['status'] == 'NOT-READY'
    assert stats([])['hit_rate'] is None


def test_market_sides_and_team_markets():
    assert kind(leg(selection='under', contract_side='no')) == 'prop_under'
    assert kind(leg(contract_side='no')) == 'prop_no'
    assert kind(leg()) == 'prop_yes'
    assert kind(leg(player=None, market='Spread')) == 'spread'
    report = build([leg(player=None, market='Spread', starter=None, in_lineup=None),
                    leg(1, in_lineup=None)])
    assert report['slices']['test/nba/pregame/spread']['admitted']['n'] == 1
    assert report['slices']['test/nba/pregame/prop_yes']['admitted']['n'] == 0
    assert report['slices']['test/nhl/live/prop_no']['admitted']['n'] == 0


def test_live_gate_and_latest_graded_holdout():
    report = build([leg(live=True, live_p=.95, mid=.80),
                    leg(1, date='2026-10-21', in_lineup=None),
                    leg(2, date='2026-10-28', y=None, in_lineup=None)])
    # Historical live audit uses our frozen model, not market mid as confidence.
    assert report['slices']['test/nba/live/prop_yes']['admitted']['n'] == 1
    assert report['latest_night_holdout']['test']['latest_graded_event_night'] == '2026-10-21'
    assert not report['latest_night_holdout']['test']['slices']


def test_sampling_enforces_caps_and_ignores_grades():
    rows = [leg(i) for i in range(5)]
    rows[1]['player'] = rows[0]['player']
    rows[2]['event_id'] = rows[3]['event_id'] = rows[4]['event_id'] = 'same'
    first, _, exhausted = samples(rows, 4)
    flipped, _, _ = samples([dict(r, y=0) for r in rows], 4)
    assert [[r['source_id'] for r in t] for t in first] == [[r['source_id'] for r in t] for t in flipped]
    assert first == []  # four requires either duplicate player or three in one game
    assert exhausted
    tickets, _, _ = samples(rows, 2)
    assert tickets
    assert all(len({r['player'] for r in t}) == 2 for t in tickets)
    assert samples(rows[:1], 2) == ([], 0, True)


def test_empty_ticket_cohorts_do_not_invent_zero_hit_rate():
    report = build([leg(in_lineup=None)])
    for a in report['tickets_by_cohort'].values():
        assert a['sampled'] == 0
        assert a['hit_rate'] is a['mean_product'] is None


def test_empirical_tickets_compare_same_graded_subset():
    report = build([leg(0, event_id='same'), leg(1, event_id='same', y=0), leg(2, y=None)])
    a = report['tickets_by_cohort']['test/pregame/2']
    assert a['sampled'] == 3
    assert a['n'] == 1 and a['hits'] == 0
    assert a['graded_mean_product'] == pytest.approx(.95**2)
    assert a['empirical_minus_product'] == pytest.approx(-.95**2)
    assert a['missing_correlation_pairs'] > 0
    assert stats([leg()])['wilson95'][1] <= 1
