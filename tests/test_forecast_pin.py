"""Pinned forecast files are served instead of the canonical date path."""
import json
from models.v2 import forecast_pin, runtime


def test_resolve_uses_pin_when_file_exists(tmp_path):
    pinned = tmp_path / 'nba_2026-11-10.fresh.json'
    pinned.write_text('{}')
    default = tmp_path / 'nba_2026-11-10.json'
    default.write_text('{}')
    pins = tmp_path / 'pins.json'
    pins.write_text(json.dumps({'nba:2026-11-10': pinned.name}))
    assert forecast_pin.resolve('nba', '2026-11-10', str(default), pin_path=str(pins)) == str(pinned)


def test_resolve_falls_back_when_pin_missing(tmp_path):
    default = tmp_path / 'nba_2026-11-10.json'
    default.write_text('{}')
    pins = tmp_path / 'pins.json'
    pins.write_text(json.dumps({'nba:2026-11-10': 'does-not-exist.json'}))
    assert forecast_pin.resolve('nba', '2026-11-10', str(default), pin_path=str(pins)) == str(default)


def test_nov10_runtime_pin_points_at_fresh_file():
    pins = forecast_pin.load()
    assert pins.get('nba:2026-11-10') == 'nba_2026-11-10.fresh_20261110T0755PT.json'
    loaded = runtime._load('nba', '2026-11-10')
    assert loaded is not None
    assert loaded.get('generated', '').startswith('2026-11-10T15:53:53')
