import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research/bugs'))
import check_nhl_incumbent_rollback as chk


def _file(tmp_path, inc_mean):
    d = {'players': {f'p{i}': {'markets': {'player_shots_on_goal': {
        'mean': 1.4, 'split_toi_repaired': True,
        'model_incumbent': {'mean': inc_mean, 'pmf': [1.0]}}}} for i in range(5)}}
    f = tmp_path / 'nhl.json'; f.write_text(json.dumps(d)); return f


def test_degenerate_incumbent_flagged(tmp_path, monkeypatch):
    monkeypatch.delenv('NHL_SPLIT_TOI_FALLBACK', raising=False)
    assert chk.main(['--file', str(_file(tmp_path, 0.14))]) == 2


def test_healthy_incumbent_ok(tmp_path, monkeypatch):
    monkeypatch.delenv('NHL_SPLIT_TOI_FALLBACK', raising=False)
    assert chk.main(['--file', str(_file(tmp_path, 1.2))]) == 0


def test_kill_switch_flagged(tmp_path, monkeypatch):
    monkeypatch.setenv('NHL_SPLIT_TOI_FALLBACK', '0')
    assert chk.main(['--file', str(_file(tmp_path, 1.2))]) == 2


def test_prepared_patch_applies():
    r = subprocess.run(['git', 'apply', '--check', 'research/bugs/nhl_incumbent_rollback_guard.patch'],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
