import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_prior_only_and_exclusion():
    rows = [{'player':1, 'game':i, 'date':pd.Timestamp(f'2024-01-{i:02}'), 'season':20232024, 'shots':i} for i in range(1,14)]
    frame = pd.DataFrame(rows)
    out = m.prepare(frame, {12})
    assert out.game.tolist() == [11,13]
    assert out.loc[out.game.eq(11), 'mu'].iloc[0] == 58/11
    frame.loc[frame.game.eq(11), 'shots'] = 999
    assert m.prepare(frame, set()).loc[lambda x:x.game.eq(11), 'mu'].iloc[0] == 58/11
    frame.loc[frame.game.eq(12), 'date'] = frame.loc[frame.game.eq(11), 'date'].iloc[0]
    with pytest.raises(ValueError):
        m.prepare(frame, set())


def test_probabilities_cluster_and_holm():
    z = pd.DataFrame({'player':[1,2,1,2], 'game':[1,1,2,2], 'season':[20232024]*4, 'shots':[0,2,4,5], 'mu':[1.,2.,3.,4.]})
    result = m.calculate(z, draws=100)
    assert result['games'] == 2 and len(result['scores']) == 4
    assert all(np.isfinite(v['difference']) and 0 <= v['holm_p'] <= 1 for v in result['scores'])
    z.loc[0, 'mu'] = np.nan
    with pytest.raises(ValueError):
        m.calculate(z, draws=10)
