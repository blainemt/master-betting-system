import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_strictly_prior_and_same_day_duplicate():
    games = pd.DataFrame([{'game_pk':i, 'season':2024, 'official_date':f'2024-04-{min(i,7):02}', 'game_type':'R', 'status':'Final'} for i in range(1,9)])
    bats = pd.DataFrame([{'game_pk':i, 'player_id':1, 'starter':1, 'plateAppearances':4, 'baseOnBalls': 0 if i < 6 else 4} for i in range(1,9)])
    data, counts = study.prepare(games,bats)
    assert len(data) == 1
    assert data.iloc[0].baseline_mu == 0
    assert data.iloc[0].strikeouts == 4
    assert counts['duplicate_batter_date_rows_removed'] == 2


def test_scores_and_adjustment():
    z = pd.DataFrame({'game':[1,1,2,2,3,3], 'player':[1,2,1,2,1,2], 'season':[2025]*6, 'strikeouts':[0,1,2,0,1,0], 'baseline_mu':[0,.1,.4,1,2,3]})
    result = study.calculate(z, draws=100)
    assert result['n_games'] == 3 and len(result['scores']) == 4
    assert all(np.isfinite(r['candidate']) and 0 <= r['holm_p'] <= 1 for r in result['scores'])
    assert np.allclose(study.holm([.01,.04,.03]), [.03,.06,.06])
    with pytest.raises(ValueError):
        study.calculate(z.iloc[0:1])
