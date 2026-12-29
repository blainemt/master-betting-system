import numpy as np
import pandas as pd
import pytest
from engine.venue import (kalshi_cost, kalshi_break_even, kalshi_ev,
                          dabble_leg_break_even, sportsbook_break_even, parlay_payout)
from engine.sim import simulate, nearest_psd, alt_ladder, marginal_probability
from engine.parlay import construct_ticket, size_portfolio
from engine.feature_store import FeatureStore, audit_frame


def test_venue():
    assert kalshi_cost(.5) == .52
    assert kalshi_break_even(.5) == .52
    assert kalshi_ev(.52, .5) == 0
    assert kalshi_ev(.5, .5) == pytest.approx(.5/.52-1)
    assert sportsbook_break_even(-110) == pytest.approx(110/210)
    assert sportsbook_break_even(150) == .4
    assert parlay_payout([2, 3]) == 6
    assert dabble_leg_break_even(2, 2) == .5
    assert dabble_leg_break_even(1.84, 2.21) is None
    assert dabble_leg_break_even(2, None) is None
    assert dabble_leg_break_even(1.95, 2.05) == pytest.approx(.5125)


def test_marginals_and_independence():
    legs = [dict(mu=6, r=3, line=4.5),
            dict(mu=55, sigma=15, dist='normal', line=60, side='under')]
    result = simulate(legs, n=100000, seed=42, correlations={})
    expected = np.array([marginal_probability(l) for l in legs])
    assert np.all(abs(result['marginal_simulated']-expected) < 5*result['marginal_se'])
    product = expected.prod()
    assert abs(result['p_all']-product) < 5*np.sqrt(product*(1-product)/100000)
    assert result['p_k'].sum() == pytest.approx(1)
    assert result['hits'].shape == (100000, 2)
    assert result['missing_correlations']


def test_psd_and_ladder():
    repaired = nearest_psd([[1, .9, .9], [.9, 1, -.9], [.9, -.9, 1]])
    assert np.linalg.eigvalsh(repaired).min() >= -1e-12
    assert np.allclose(np.diag(repaired), 1)
    ladder = alt_ladder(dict(mu=6, r=3), [0.5, 1.5, 3.5, 5.5, 10.5])
    assert np.all(np.diff(list(ladder.values())) <= 0)


def test_coherent_players_and_team():
    a = dict(game='g', pid='p', stat='points', team='a', sport='nba', mu=6, r=3, line=2.5)
    legs = [a, dict(a, line=6.5)]
    result = simulate(legs, n=1000, seed=3, team_totals=[
        dict(name='a', players=[0], residual=dict(mu=2, r=3))])
    assert np.array_equal(result['values'][:, 0], result['values'][:, 1])
    assert np.all(result['hits'][:, 1] <= result['hits'][:, 0])
    assert np.all(result['team_totals']['a'] >= result['values'][:, 0])


def candidates(p=.8, decimal=1.5):
    return [dict(game=str(i), pid=str(i), stat='points', sport='nba',
                 p=p, sd=.01, decimal=decimal) for i in range(16)]


def test_negative_ev_no_bet():
    result = construct_ticket(candidates(.4, 1.5), 1000, n=10000)
    assert result['status'] == 'no bet'
    assert result['stake'] == 0


def test_positive_ticket_and_caps():
    result = construct_ticket(candidates(), 1000, n=30000, seed=2, correlations={})
    assert result['status'] == 'bet'
    assert len(result['legs']) == 10
    assert 0 < result['stake'] <= 10
    assert result['expected_value_dollars'] > 0
    assert result['stressed_ev_dollars'] <= result['expected_value_dollars']
    assert result['p_lose_all'] == pytest.approx(1-result['p_win'])
    capped = construct_ticket(candidates(), 1000, day_exposure=29, n=10000, correlations={})
    assert capped['stake'] <= 1.000001


def test_joint_kelly_shared_losses():
    wins = np.array([[True, True]]*60 + [[False, False]]*40)
    result = size_portfolio(wins, [2, 2], 1000, day_exposure=25)
    assert result['stakes'].sum() <= 5.000001
    assert result['p_lose_all'] == .4
    assert result['expected_log_growth'] > 0


def test_feature_store(tmp_path):
    frame = pd.DataFrame(dict(date=['2025-01-03', '2025-01-04'],
                              asof=['2025-01-02', None],
                              team_asof=['2025-01-02', None],
                              available=['2025-01-03', '2025-01-03'],
                              o_ewma3=[3, 4], actual=[100, 200]))
    frame.to_pickle(tmp_path/'nba_points_predictions.pkl')
    store = FeatureStore('nba', 'points', tmp_path)
    with pytest.raises(ValueError, match='unavailable'):
        store.register_feature('leak', lambda d: 1, 'available')
    with pytest.raises(ValueError):
        store.register_feature('missing', lambda d: 1, None)
    result = store.asof('2025-01-04')
    assert len(result) == 1
    assert 'actual' not in result
    assert store.audit()['predictions']['violations'] == 0
    assert store.audit()['predictions']['coverage'] == .5
    frame.loc[0, 'asof'] = '2025-01-03'
    with pytest.raises(AssertionError):
        audit_frame(frame)
