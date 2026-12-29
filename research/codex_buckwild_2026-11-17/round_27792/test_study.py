import numpy as np
import pandas as pd
from study import prepare, recent_mean, probabilities, holm


def test_recency_and_prior_only():
    assert recent_mean(np.array([0., 0., 0., 0., 8.])) > 1.6
    d = pd.DataFrame([{'player_id':'a','game_id':str(i),'season':2024,'week':i,
                       'season_type':'REG','position':'LB','def_tackles_solo':i,
                       'def_tackle_assists':0} for i in range(1,8)])
    x, counts = prepare(d)
    assert counts['eligible_player_games'] == 2
    assert x.iloc[0].mu_base == 3
    before = x.iloc[0].mu_recent
    d.loc[d.week.eq(6), 'def_tackles_solo'] = 100
    assert prepare(d)[0].iloc[0].mu_recent == before


def test_probability_and_holm():
    assert probabilities([0], 3)[0] == .001
    assert probabilities([5], 3)[0] > probabilities([5], 6)[0]
    assert np.allclose(holm([.01, .04, .03, .8]), [.04, .09, .09, .8])
