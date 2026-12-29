import numpy as np
import pandas as pd
from study import prepare, recent_mean, probabilities, holm


def test_prior_only_and_exact_deduplication():
    d = pd.DataFrame([{'player_id':'a', 'game_id':str(i), 'season':2024, 'week':i,
        'season_type':'REG', 'position':'CB', 'def_interceptions':i % 2,
        'def_pass_defended':i % 3} for i in range(1, 8)])
    x, counts = prepare(d)
    assert counts['eligible_player_games'] == 2
    assert x.iloc[0].mu_base == 3 / 5
    assert recent_mean(np.array([0.,0.,0.,0.,1.])) > .2
    before = x.iloc[0].mu_recent
    d.loc[d.week.eq(6), 'def_interceptions'] = 200
    assert prepare(d)[0].iloc[0].mu_recent == before
    d = pd.concat([d, d[d.week.eq(1)]], ignore_index=True)
    assert prepare(d)[1]['duplicate_game_rows_removed'] == 2


def test_probabilities_and_holm():
    assert probabilities([0], 1)[0] == .001
    assert probabilities([1], 1)[0] > probabilities([.1], 1)[0]
    assert np.allclose(holm([.01,.04]), [.02,.04])
