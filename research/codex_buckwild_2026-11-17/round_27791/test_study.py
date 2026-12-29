import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_prior_only_pairing_and_duplicates():
    rows = []
    for week in range(1, 8):
        for p, team, opp in [('p1','A','B'),('p2','B','A')]:
            rows.append(dict(player_id=p,team=team,opponent_team=opp,season=2024,week=week,
                             game_id=f'g{week}',season_type='REG',position='P',pt_att=1 if week<6 else 9))
    x, counts = study.prepare(pd.DataFrame(rows))
    assert counts['games'] == 2
    assert x.iloc[0].prior_p_a == pytest.approx(6/7)
    assert x.iloc[1].prior_p_a == pytest.approx(6/8)
    doubled = pd.concat([pd.DataFrame(rows),pd.DataFrame([rows[10]])],ignore_index=True)
    y, counts = study.prepare(doubled)
    assert counts['duplicate_game_rows_removed'] == 2
    assert len(y) == 1


def test_copula_bounds_and_symmetry():
    p=np.array([0.,.1,.5,.9,1.]); q=p[::-1]
    a,b=study.probabilities(p,q)
    assert np.all(b >= a) and np.all(b <= np.minimum(p,q))
    assert np.allclose(study.probabilities(q,p)[1], b)
    with pytest.raises(ValueError): study.probabilities([1.1],[.5])
