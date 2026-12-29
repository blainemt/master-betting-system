import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def fixture():
    return pd.DataFrame([dict(player_id=f'p{p}', game_id=f'g{w}', team='A', opponent_team='B',
                              season=2024, week=w, season_type='REG', fumbles_total=int(p == 0 and w == 9))
                         for w in range(1, 11) for p in range(10)])


def test_strictly_prior():
    data = fixture()
    x, _ = study.prepare(data)
    assert x.loc[x.week == 9, 'mu'].iloc[0] == 0
    assert x.loc[x.week == 10, 'mu'].iloc[0] == 1/9
    data.loc[data.week == 9, 'fumbles_total'] = 1
    y, _ = study.prepare(data)
    assert y.loc[y.week == 9, 'mu'].iloc[0] == 0


def test_missing_and_duplicate_records():
    data = fixture()
    data.loc[(data.week == 9) & (data.player_id == 'p0'), 'fumbles_total'] = np.nan
    data = pd.concat([data, data[(data.week == 10) & (data.player_id == 'p1')]])
    x, exclusions = study.prepare(data)
    assert not x.week.isin([9, 10]).any()
    assert exclusions['invalid_rows'] == 1
    assert exclusions['duplicate_player_game'] == 2


def test_probabilities():
    for threshold in (2, 3):
        a, b = study.forecasts(np.array([0, 1, 2]), threshold)
        assert a[0] == b[0] == 0
        assert ((a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)).all()
