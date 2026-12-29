import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def test_prior_only_and_duplicate_week_exclusion():
    rows = [dict(player_id='p', game_id=f'g{i}', season=2024, week=i,
                 season_type='REG', position='P', pt_att=i) for i in range(1, 8)]
    x, _ = s.prepare(pd.DataFrame(rows))
    assert list(x.week) == [6, 7]
    assert list(x.mu) == [3, 3.5]
    rows[6]['pt_att'] = 999
    x2, _ = s.prepare(pd.DataFrame(rows))
    assert x2.loc[x2.week == 7, 'mu'].iloc[0] == 3.5
    rows.append(dict(rows[5], game_id='duplicate'))
    x3, counts = s.prepare(pd.DataFrame(rows))
    assert counts['duplicate_week_rows_removed'] == 2
    assert 6 not in set(x3.week)


def test_zero_mean_distribution_and_holm():
    a, b = s.probabilities(np.array([0., 4.]), 3)
    assert a[0] == b[0] == .001
    assert np.all((a >= 0) & (a <= 1)) and np.all((b >= 0) & (b <= 1))
    np.testing.assert_allclose(s.holm([.01, .03, .04]), [.03, .06, .06])
