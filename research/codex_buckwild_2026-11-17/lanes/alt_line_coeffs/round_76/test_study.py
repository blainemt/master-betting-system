import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_prior_only_and_duplicates():
    rows = [dict(player_id='a', game_id=f'g{w}', season=2024, week=w,
                 season_type='REG', position='QB', attempts=20, passing_yards=100+w) for w in range(1, 8)]
    x, counts = study.prepare(pd.DataFrame(rows))
    assert list(x.week) == [6, 7]
    assert x.iloc[0].prior_yards == 103
    changed = pd.DataFrame(rows)
    changed.loc[changed.week == 6, 'passing_yards'] = 9999
    assert study.prepare(changed)[0].iloc[0].prior_yards == 103
    duplicate = pd.concat([pd.DataFrame(rows), pd.DataFrame([rows[5]])], ignore_index=True)
    x, counts = study.prepare(duplicate)
    assert counts['duplicate_game_rows_removed'] == 2
    assert 6 not in x.week.values


def test_probability_and_holm():
    normal, candidate = study.probabilities(np.array([200.]), 250)
    assert 0 < normal[0] < 1 and 0 < candidate[0] < 1
    assert np.allclose(study.holm([.01, .04, .03, .2]), [.04, .09, .09, .2])


def test_guard_stops_before_opening_inputs(monkeypatch, tmp_path):
    monkeypatch.setattr(study, 'ROOT', tmp_path)
    monkeypatch.setattr(pd, 'read_csv', lambda *a, **k: pytest.fail('opened data without registration'))
    with pytest.raises(SystemExit, match='registration is absent'):
        study.main()
