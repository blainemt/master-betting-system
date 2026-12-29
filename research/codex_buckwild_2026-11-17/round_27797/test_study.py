import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def test_prior_only_and_duplicate_dates():
    rows = [{'game_id':i, 'season':2024 if i<8 else 2025, 'game_date':f'2024-01-{i:02d}',
             'athlete_id':1, 'minutes':float(i), 'did_not_play':False} for i in range(1, 10)]
    x, _ = s.prepare(pd.DataFrame(rows))
    assert list(x.game_id) == [8, 9]
    assert np.isclose(x.iloc[0].raw_mean, 4)
    assert np.isclose(x.iloc[1].raw_mean, 4.5)
    rows.append({**rows[-1], 'game_id':20})
    x, _ = s.prepare(pd.DataFrame(rows))
    assert list(x.game_id) == [8]


def test_probability_and_holm():
    x = pd.DataFrame({'raw_mean':[20.], 'raw_sd':[4.], 'z_mean':[float(s.logit_minutes(20))], 'z_sd':[.2]})
    a,b = s.probabilities(x, 20)
    assert np.allclose(a, .5) and np.allclose(b, .5)
    assert np.allclose(s.holm([.01,.04,.03,.2]), [.04,.09,.09,.2])
