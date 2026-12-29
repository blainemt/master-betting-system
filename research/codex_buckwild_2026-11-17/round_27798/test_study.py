import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)

def test_trend_uses_strictly_prior_games_and_correct_weights():
    vals = [10,10,10,10,20,20,20,50]
    rows = [dict(game_id=i+1, season=2025, game_date=f'2025-01-{i+1:02}', athlete_id=1,
                 minutes=v, did_not_play=False) for i,v in enumerate(vals)]
    result, _ = study.prepare(pd.DataFrame(rows))
    last = result.iloc[-1]
    assert last.raw_mean == 100/7
    assert last.trend_mean == 100/7+5
    changed = pd.DataFrame(rows)
    changed.loc[7, 'minutes'] = 59
    modified, _ = study.prepare(changed)
    assert modified.iloc[-1].trend_mean == last.trend_mean
    a, b = study.probabilities(result, 20)
    assert np.isfinite(a).all() and np.isfinite(b).all() and b[-1] > a[-1]

def test_holm_and_game_bootstrap():
    assert np.allclose(study.holm([.01,.03,.04,.2]), [.04,.09,.09,.2])
    rows = [dict(game_id=i//2, athlete_id=i, season=2025, minutes=15+i,
                 raw_mean=20., raw_sd=5., trend_mean=21.) for i in range(8)]
    result = study.calculate(pd.DataFrame(rows), draws=40)
    assert result['games'] == 4 and len(result['metrics']) == 4
    assert all(0 <= q['holm_p'] <= 1 for q in result['metrics'])
