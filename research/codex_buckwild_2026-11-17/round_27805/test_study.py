import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_pairing_and_outcomes():
    rows = [dict(game_id='g',team='A',opponent='B',season=2024,week=1,mu=1.,fumbles=1),
            dict(game_id='g',team='B',opponent='A',season=2024,week=1,mu=2.,fumbles=0),
            dict(game_id='h',team='A',opponent='B',season=2024,week=2,mu=1.,fumbles=1)]
    pairs, rejected = study.pair_games(pd.DataFrame(rows))
    assert len(pairs) == 1 and rejected == 1
    assert pairs.iloc[0].hit_a == 1 and pairs.iloc[0].hit_b == 0
    rows[1]['opponent'] = 'C'
    assert study.pair_games(pd.DataFrame(rows))[1] == 2


def test_joint_probability_boundaries_and_formula():
    p, q, base, candidate = study.probabilities([0,1,2], [2,1,3])
    assert candidate[0] == base[0] == 0
    assert np.all(candidate >= base)
    assert np.all(candidate <= np.minimum(p,q))
    assert np.allclose(candidate, base*(1+.5*(1-p)*(1-q)))


def test_holm():
    assert np.allclose(study.holm([.04,.01]), [.04,.02])
