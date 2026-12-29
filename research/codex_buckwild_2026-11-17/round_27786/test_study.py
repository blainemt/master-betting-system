import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson

spec = importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def test_strictly_prior_and_duplicate_dates():
    rows = [{'gid':str(i), 'pid':'p', 'date':f'2025-01-{i+1:02d}', 'season':2024,
             'dnp':0, 'min':20, 'blk':i} for i in range(9)]
    x,_ = s.prepare(pd.DataFrame(rows))
    assert x.iloc[0].mu == 3
    assert x.iloc[1].mu == 3.5
    rows[7]['blk'] = 100
    changed,_ = s.prepare(pd.DataFrame(rows))
    assert changed.iloc[0].mu == x.iloc[0].mu
    rows.append({**rows[8], 'gid':'extra'})
    x,c = s.prepare(pd.DataFrame(rows))
    assert c['duplicate_player_date_rows_removed'] == 2
    assert len(x) == 1

def test_probability_and_holm():
    a,b = s.probabilities([0, 1], 1)
    assert a[0] == b[0] == 0
    assert np.isclose(a[1], poisson.sf(0,1))
    assert np.isclose(b[1], 1-(1+.15)**(-1/.15))
    assert np.allclose(s.holm([.01,.04,.03,.5]),[.04,.09,.09,.5])
