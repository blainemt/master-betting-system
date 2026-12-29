import gzip
import importlib.util
import json
import math
from pathlib import Path

import pandas as pd
import pytest

from engine.alt_ladder import cal_prob
from models.serve_cap import serve_p_or_nan
from research.mass_search import build_data

ROOT = Path(__file__).resolve().parents[1]


def test_build_and_lpj_fallback(tmp_path, monkeypatch):
    day = tmp_path / '2026-11-20'
    day.mkdir()
    rows = []
    grades = []
    for i, raw in enumerate([1., 0., .5]):
        rows.append(dict(ticker=str(i), side='no', start_pt='2026-11-20T20:00:00-08:00', ask=.6,
                         model_p=.99 if i == 0 else .01 if i == 1 else raw, model_p_raw=raw,
                         model_p_capped=i < 2, league='NBA', market='points', direction='Less'))
        grades.append(dict(ticker=str(i), side='no', grade='win'))
    with gzip.open(day / 'candidates.json.gz', 'wt') as f:
        json.dump(dict(frozen_at_pt='2026-11-20T12:00:00-08:00', candidates_included=rows), f)
    with gzip.open(day / 'leg_grades_test.json.gz', 'wt') as f:
        json.dump(grades, f)
    monkeypatch.setattr(build_data, 'PT_DAYS', tmp_path)
    result = build_data.build_k({})
    assert result.model_p.isna().tolist() == [True, True, False]
    assert result.model_p_saturated.tolist() == [True, True, False]
    assert result.model_p_raw.tolist() == [1., 0., .5]
    path = tmp_path / 'legs.parquet'
    result.to_parquet(path)
    spec = importlib.util.spec_from_file_location('lpj_test', ROOT / 'research/large_parlay_joint_2026-12-01/lpj.py')
    lpj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lpj)
    monkeypatch.setattr(lpj, 'K_LEGS', str(path))
    assert lpj.load_u1().p2.tolist() == [.6, .6, .5]


@pytest.mark.parametrize('p', [0., .05, .95, 1.])
def test_saturation_boundaries(p):
    assert math.isnan(serve_p_or_nan(p))


def test_low_side_guard():
    assert cal_prob(.03, .6, 'nba', 'PROP:points', {'leg_prob': {'nba|prop': {'w': .5}}}) == .6


def test_runtime_pmf_and_event_forecast_missing(monkeypatch):
    from models.v2 import runtime
    from models import nba_event_forecasts
    payload = {'players': {'test player': {'display': 'Test Player', 'markets': {'points': {'pmf': [1.]}}}}}
    monkeypatch.setattr(runtime, '_load', lambda *a: payload)
    monkeypatch.setattr(runtime, 'participation_review', lambda *a, **k: None)
    assert runtime.p_over('nba', '2026-11-20', 'Test Player', 'points', .5) is None
    assert runtime.probabilities('nba', '2026-11-20', 'Test Player', 'points', .5)['saturated'] is True
    player = payload['players']['test player']
    assert nba_event_forecasts.probability(payload, '2026-11-20', player, 'points', .5, 'under') is None


def test_live_eligible_builder_skips_saturated():
    from scripts.alt_parlay_build import rows_from
    row = dict(ticker='T', sport='nba', event_id='E', market='points', kind='PROP', raw_p=1., price=.6)
    assert rows_from([row], []) == []
    row['raw_p'] = .5
    assert rows_from([row], [])[0]['model_p'] == .5
