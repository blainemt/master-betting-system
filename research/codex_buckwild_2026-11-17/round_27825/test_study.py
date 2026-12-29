import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

p = Path(__file__).with_name('study.py')
spec = importlib.util.spec_from_file_location('study', p)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def test_past_only():
    dates = pd.date_range('2023-01-01', periods=420, freq='D', tz='UTC')
    z = pd.DataFrame({'date': dates, 'season':dates.year, 'game_pk':np.arange(len(dates)),
                      'mu':np.tile([1.,2.,3.,4.],105), 'earnedRuns':np.tile([0,2,4,6],105)})
    pred, folds = s.predict_by_month(z, 2)
    assert len(pred) == 55
    assert all(pd.Timestamp(x['train_latest']) < pd.Timestamp(x['month']+'-01',tz='UTC') for x in folds)
    changed = z.copy()
    changed.loc[changed.date >= pd.Timestamp('2024-01-01',tz='UTC'), 'earnedRuns'] = 9
    altered, _ = s.predict_by_month(changed, 2)
    assert np.allclose(pred.loc[pred.month=='2024-01','candidate'], altered.loc[altered.month=='2024-01','candidate'])


def test_holm():
    assert np.allclose(s.holm([.01,.04,.03,.001]), [.03,.06,.06,.004])

if __name__ == '__main__':
    test_past_only()
    test_holm()
    print('2 synthetic tests passed')
