import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def test_recent_mean():
    a = np.array([0., 0., 0., 0., 4.])
    w = 2 ** (-np.arange(4, -1, -1)/4)
    assert np.isclose(s.recent_mean(a), np.dot(a, w)/sum(w))
    assert s.recent_mean(a) > a.mean()


def test_strict_history_and_duplicate_date():
    dates = pd.date_range('2023-12-25', periods=8)
    games = pd.DataFrame([{'game_pk': i+1, 'season': d.year, 'official_date': str(d.date()),
                           'game_type': 'R', 'status': 'Final'} for i,d in enumerate(dates)])
    pitchers = pd.DataFrame([{'game_pk': i+1, 'player_id': 9, 'is_starter': False,
                              'strikeOuts': i} for i in range(8)])
    z, _ = s.prepare(games, pitchers)
    row = z[z.game_pk == 8].iloc[0]
    assert row.mu == 3
    assert np.isclose(row.mu_recent, s.recent_mean(np.arange(7)))
    pitchers.loc[pitchers.game_pk == 8, 'strikeOuts'] = 99
    z2, _ = s.prepare(games, pitchers)
    assert z2[z2.game_pk == 8].iloc[0].mu_recent == row.mu_recent
    games.loc[games.game_pk == 7, 'official_date'] = games.loc[games.game_pk == 8, 'official_date'].iloc[0]
    games.loc[games.game_pk == 7, 'season'] = 2024
    z3, counts = s.prepare(games, pitchers)
    assert 8 not in z3.game_pk.to_list()
    assert counts['duplicate_pitcher_date_rows'] == 2


def test_probability_scores_and_holm():
    z = pd.DataFrame({'game_pk':[1,1,2,2], 'player_id':[1,2,3,4], 'season':[2024]*4,
                      'mu':[0.,1.,2.,3.], 'mu_recent':[0.,1.2,1.9,3.2], 'strikeOuts':[0,1,2,1]})
    result = s.calculate(z, draws=100)
    assert result['n_games'] == 2
    assert len(result['scores']) == 4
    assert all(np.isfinite(t['difference']) and 0 <= t['holm_p'] <= 1 for t in result['scores'])
