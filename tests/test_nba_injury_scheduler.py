import datetime as dt
import json
from pathlib import Path
import subprocess

from research.codex_manager import nba_injury_scheduler as scheduler

UTC = dt.timezone.utc


def t(hour, minute=0):
    return dt.datetime(2026, 12, 2, hour, minute, tzinfo=UTC)


def test_clusters_and_runs_every_window_once_with_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler, 'schedule', lambda day: [t(2), t(2, 20), t(4)] if day == '2026-12-01' else [])
    monkeypatch.setattr(scheduler, 'archive', lambda day: None)
    calls = []
    monkeypatch.setattr(scheduler.subprocess, 'run', lambda command, **kwargs: calls.append(command))
    path = tmp_path / 'state.json'
    state = {}
    scheduler.run_once(t(1, 5), state, state_path=path)
    assert len(calls) == 1
    scheduler.run_once(t(2, 45), json.loads(path.read_text()), state_path=path)
    assert len(calls) == 2
    scheduler.run_once(t(2, 46), json.loads(path.read_text()), state_path=path)
    assert len(calls) == 2
    assert len(scheduler.windows([t(2), t(2, 20), t(2, 40)])) == 2


def test_dry_run_and_past_tip_do_not_execute(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(scheduler, 'schedule', lambda day: [t(2)] if day == '2026-12-01' else [])
    monkeypatch.setattr(scheduler.subprocess, 'run', lambda *a, **kw: pytest_fail())
    monkeypatch.setattr(scheduler, 'archive', lambda day: pytest_fail())
    scheduler.run_once(t(1), {}, dry_run=True, state_path=tmp_path / 'state')
    assert 'status=due' in capsys.readouterr().out
    scheduler.run_once(t(2), {}, state_path=tmp_path / 'state')
    assert not (tmp_path / 'state').exists()


def pytest_fail():
    raise AssertionError('unexpected execution')


def test_failed_run_retries_and_does_not_mark_done(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler, 'schedule', lambda day: [t(2)] if day == '2026-12-01' else [])
    monkeypatch.setattr(scheduler, 'archive', lambda day: None)
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, 'predict')
    monkeypatch.setattr(scheduler.subprocess, 'run', fail)
    state = {}
    scheduler.run_once(t(1), state, state_path=tmp_path / 'state')
    assert state == {}


def test_archive_uses_fetched_time_and_preserves_collisions(tmp_path, monkeypatch):
    monkeypatch.setattr(scheduler, 'ROOT', tmp_path)
    predictions = tmp_path / 'data/predictions'
    predictions.mkdir(parents=True)
    source = predictions / 'nba_2026-12-01.json'
    source.write_text(json.dumps({'fetched_at': '2026-12-02T01:23:00Z', 'version': 1}))
    scheduler.archive('2026-12-01')
    source.write_text(json.dumps({'fetched_at': '2026-12-02T01:23:30Z', 'version': 2}))
    scheduler.archive('2026-12-01')
    assert json.loads((predictions / 'archive/nba_2026-12-01_0123.json').read_text())['version'] == 1
    assert json.loads((predictions / 'archive/nba_2026-12-01_0123_1.json').read_text())['version'] == 2
