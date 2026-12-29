import importlib.util
from pathlib import Path

import pytest

from models.serve_cap import cap_served_p, serve_p_or_none


def test_bounds_and_idempotence():
    for raw, expected in [(0., .01), (1., .99), (.5, .5)]:
        assert cap_served_p(raw) == expected
        assert cap_served_p(cap_served_p(raw)) == expected


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_non_finite_rejected(value):
    with pytest.raises(ValueError):
        cap_served_p(value)


def test_paper_builder_out_pmf():
    path = Path(__file__).resolve().parents[1] / 'data/paper_trial_2026-11-06_to_2026-12-05/_build_day1.py'
    spec = importlib.util.spec_from_file_location('paper_builder_cap_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw_no = 1 - module.pmf_yes([1.0], 0.5)
    assert raw_no == 1.0
    assert serve_p_or_none(raw_no) is None
    assert module.pmf_yes([float('nan')], .5) is None
