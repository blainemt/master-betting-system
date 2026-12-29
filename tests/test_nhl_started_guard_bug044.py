"""BUG-044: NHL predictions must not overwrite the canonical pregame file after puck drop."""
from datetime import datetime, timezone
import subprocess
from pathlib import Path

from models.v2.nhl.started_guard import destination

SB = {'events': [{'date': '2026-12-12T00:00Z'}, {'date': '2026-12-12T03:00Z'}]}  # 4:00 PM PT first puck


def test_before_puck_writes_canonical(tmp_path):
    p = tmp_path / 'nhl_2026-12-11.json'; p.write_text('{}')
    assert destination(p, SB, datetime(2026, 12, 11, 18, 53, tzinfo=timezone.utc)) == p


def test_after_puck_with_existing_file_goes_to_sidecar(tmp_path):
    p = tmp_path / 'nhl_2026-12-11.json'; p.write_text('{}')
    out = destination(p, SB, datetime(2026, 12, 12, 3, 8, tzinfo=timezone.utc))  # Dec 11 7:08 PM PT
    assert out != p and out.name == 'nhl_2026-12-11_after_puck_1908.json'


def test_missing_canonical_still_written(tmp_path):
    p = tmp_path / 'nhl_2026-12-11.json'
    assert destination(p, SB, datetime(2026, 12, 12, 3, 8, tzinfo=timezone.utc)) == p


def test_patch_still_applies():
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run(['git', 'apply', '--check', 'research/bugs/nhl_predict_started_guard_bug044.patch'], cwd=root)
    assert r.returncode == 0 or 'started_guard' in (root / 'models/v2/nhl/predict_daily.py').read_text()
