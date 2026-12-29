"""Bugs Dec 9 2026: weekend slate must run NFL forecasts through scripts/nfl_predict_gated.py, never predict_daily directly."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('weekend_g', ROOT / 'scripts/weekend_football_slate.py')
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)


class R:
    returncode = 3; stdout = ''; stderr = 'ABORT'


def run_for(league, tmp_path):
    (tmp_path / f'models/v2/{league}').mkdir(parents=True)
    (tmp_path / f'models/v2/{league}/predict_daily.py').write_text('')
    (tmp_path / 'data/predictions').mkdir(parents=True)
    calls = []
    with patch.object(s, 'ROOT', tmp_path), patch.object(s.subprocess, 'run', lambda cmd, **k: calls.append(cmd) or R()):
        notes = []
        out = s.prediction(league, '2026-12-13', datetime.now(timezone.utc), notes)
    return calls, out, notes


def test_nfl_uses_gate(tmp_path):
    calls, out, notes = run_for('nfl', tmp_path)
    assert len(calls) == 1 and calls[0][1].endswith('scripts/nfl_predict_gated.py') and '--no-refresh' in calls[0]
    assert not out and any('abstain' in n for n in notes)  # gate abort => no prediction served


def test_cfb_unchanged(tmp_path):
    calls, _, _ = run_for('cfb', tmp_path)
    assert calls[0][1].endswith('models/v2/cfb/predict_daily.py')
