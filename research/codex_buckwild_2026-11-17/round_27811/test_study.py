import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.stats import nbinom

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_independent_convolution_equal_margins_and_zero_shock():
    base, shared = study.probabilities(np.array([4., 0.]), np.array([4., 0.]))
    k = 1/.15
    assert np.isclose(base[0], nbinom.sf(9, 2*k, k/(k+4)))
    assert np.isclose(shared[0], nbinom.sf(9, k, k/(k+8)))
    assert abs(base[1]) < 1e-12 and shared[1] == 0
    assert 0 <= base[0] <= 1 and 0 <= shared[0] <= 1


def test_pairs_and_bootstrap():
    rows = pd.DataFrame({'game':[1,1,2,2], 'season':[2024]*4, 'team':[1,2,1,2],
                         'mu':[4.,5.,3.,4.], 'runs':[4,6,1,3]})
    z = study.pair(rows)
    assert z.total.tolist() == [10,4]
    result = study.calculate(z, draws=100)
    assert result['hit_rate'] == .5 and len(result['scores']) == 2
    assert all(0 <= score['holm_p'] <= 1 for score in result['scores'])
    with pytest.raises(ValueError):
        study.pair(rows.iloc[:3])
    with pytest.raises(ValueError):
        study.probabilities(np.array([-1.]), np.array([1.]))
