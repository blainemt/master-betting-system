import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_pair_formation_and_probability():
    frame = pd.DataFrame({'game_id':['a','a','a','b','b'], 'team':['X','X','Y','X','X'], 'season':[2024]*5, 'pfr_player_id':['a','b','c','a','b'], 'baseline':[.8,.5,.7,.5,.5], 'y':[1,1,0,1,0]})
    pairs = study.pairs(frame)
    assert len(pairs) == 2
    assert np.isclose(pairs.iloc[0].baseline, .4)
    assert np.isclose(pairs.iloc[0].candidate, .41)
    assert pairs.y.tolist() == [1,0]
    result = study.calculate(pairs, draws=100)
    assert result['n_games'] == 2
    assert all(0 <= score['holm_p'] <= 1 for score in result['scores'])


def test_duplicate_player_game_rejected():
    frame = pd.DataFrame({'game_id':['a','a'], 'team':['X','X'], 'season':[2024,2024], 'pfr_player_id':['a','a'], 'baseline':[.5,.5], 'y':[1,0]})
    with pytest.raises(ValueError):
        study.pairs(frame)
