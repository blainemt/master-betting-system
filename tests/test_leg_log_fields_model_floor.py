"""Bugs Dec 9 2026: per-leg model_floor must be None on legs no model priced; ask_floor is its own field."""
import importlib.util
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'research/live_snipe/dec08_hp/leg_log_fields.py'


def load():
    spec = importlib.util.spec_from_file_location('leg_log_fields_t', P)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def leg(src, lg='nba'):
    return dict(src=src, pre=0.88, ask=0.86, bid=0.84, side='yes', lg=lg, sub='x')


def test_unset_env_no_model_floor(monkeypatch):
    monkeypatch.delenv('MODEL_FLOOR', raising=False); monkeypatch.delenv('ASK_FLOOR', raising=False)
    m = load()
    for src in ('model', 'market_fallback', 'live_ingame'):
        f = m.leg_fields(leg(src))
        assert f['model_floor'] is None
        assert f['ask_floor'] == 0.85


def test_env_floor_only_on_model_legs(monkeypatch):
    monkeypatch.setenv('MODEL_FLOOR', '0.80')
    m = load()
    assert m.leg_fields(leg('model'))['model_floor'] == 0.80
    assert m.leg_fields(leg('model_rerun_nba'))['model_floor_source'] == 'env'
    for src in ('market_fallback', 'live_ingame', ''):
        f = m.leg_fields(leg(src))
        assert f['model_floor'] is None and f['model_p'] is None
        assert f['model_floor_source'] == 'unpriced_leg'
        assert f['ask_floor'] == 0.85
