"""Bugs BUG-010 (Dec 9 2026): pp3/pp4 per-leg receipt fields carry cal_p + cal_source + cal_applied."""
import importlib.util
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'research/live_snipe/dec08_hp/leg_log_fields.py'


def load():
    spec = importlib.util.spec_from_file_location('leg_log_fields_cal_t', P)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def leg(src, lg='nba', pre=0.88):
    return dict(src=src, pre=pre, ask=0.86, bid=0.84, side='no', lg=lg, sub='x')


def test_cbb_model_leg_is_calibrated():
    f = load().leg_fields(leg('model', 'cbb', 0.957))
    assert f['cal_p'] == 0.957 and f['cal_source'] == 'cbb_reliability_regular' and f['cal_applied'] is True
    assert f['p_cal'] == 0.957  # existing field unchanged


def test_nba_rerun_model_leg_logs_raw_as_cal_p():
    f = load().leg_fields(leg('model_rerun_nba_2026-12-08_rerun.json', 'nba', 0.8924))
    assert f['p_cal'] is None  # existing field unchanged
    assert f['cal_p'] == 0.8924 and f['cal_source'] == 'raw' and f['cal_applied'] is False


def test_unpriced_legs_have_keys_but_no_value():
    m = load()
    for src in ('market_fallback', 'live_ingame'):
        f = m.leg_fields(leg(src, 'nba', None))
        assert 'cal_p' in f and f['cal_p'] is None
        assert f['cal_source'] == 'none' and f['cal_applied'] is False


def test_existing_fields_unchanged(monkeypatch):
    monkeypatch.setenv('MODEL_FLOOR', '0.80')
    m = load()
    f = m.leg_fields(leg('model', 'nba'))
    assert f['model_p'] == 0.88 and f['model_floor'] == 0.80 and f['side_ask'] == 0.86
    g = m.leg_fields(leg('market_fallback', 'nba', None))
    assert g['model_floor'] is None and g['model_floor_source'] == 'unpriced_leg'
