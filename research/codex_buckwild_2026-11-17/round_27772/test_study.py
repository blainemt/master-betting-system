import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def test_prior_only_and_duplicate_exclusion():
    rows = [dict(player_id='p',game_id=f'g{i}',season=2024,week=i,season_type='REG',
                 position='LB',def_tackles_solo=i,def_tackle_assists=0) for i in range(1,8)]
    x, _ = s.prepare(pd.DataFrame(rows))
    assert x.loc[x.week.eq(6),'mu'].iloc[0] == 3
    rows[5]['def_tackles_solo'] = 100
    x, _ = s.prepare(pd.DataFrame(rows))
    assert x.loc[x.week.eq(6),'mu'].iloc[0] == 3
    rows.append(rows[5].copy())
    x, counts = s.prepare(pd.DataFrame(rows))
    assert counts['duplicate_game_rows_removed'] == 2
    assert 6 not in x.week.values


def test_probability_and_holm():
    a, b = s.probabilities([0.,4.],3)
    assert a[0] == b[0] == .001
    assert np.isfinite(a).all() and np.isfinite(b).all()
    assert np.allclose(s.holm([.01,.04,.03,.2]),[.04,.09,.09,.2])
