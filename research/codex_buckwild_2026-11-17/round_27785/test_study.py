import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('r27785', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_earlier_only_and_fitted_output():
    # Changing evaluation outcomes cannot change that same week's predictions.
    train = pd.DataFrame({'player_id':[f'p{i}' for i in range(120)],
        'game_id':[f'g{i//2}' for i in range(120)], 'season':2023, 'week':1,
        'receptions':np.arange(120)%6, 'mu':1.0+(np.arange(120)%8)/2})
    test = pd.DataFrame({'player_id':['x','y'], 'game_id':['future','future'],
        'season':2024, 'week':1, 'receptions':[0,4], 'mu':[2.,3.]})
    data = pd.concat([train,test], ignore_index=True)
    first, omitted = study.forecast(data, 3)
    data.loc[data.season.eq(2024),'receptions'] = [9,0]
    second, _ = study.forecast(data, 3)
    assert not omitted
    np.testing.assert_allclose(first[['raw','cal']], second[['raw','cal']])
    assert first.train_rows.tolist() == [120,120]
    assert first[['raw','cal']].ge(0).all().all() and first[['raw','cal']].le(1).all().all()


def test_prior_rolling_and_multiplicity():
    d = pd.DataFrame({'player_id':['p']*7,'game_id':[f'g{i}' for i in range(7)],
      'season':[2023]*7, 'week':list(range(1,8)), 'season_type':['REG']*7,
      'position':['WR']*7, 'receptions':[1,2,3,4,5,99,1]})
    x,_=study.prepare(d)
    assert x.iloc[0].mu == 3
    assert x.iloc[1].mu == 19
    np.testing.assert_allclose(study.holm([.01,.04,.03]), [.03,.06,.06])
