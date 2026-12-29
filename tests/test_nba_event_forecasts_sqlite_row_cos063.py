"""CoS-063: app.lock_forecasts (app.py:816) passes sqlite3.Row events through
models.registry.lock_set -> nba_event_forecasts.lock_set. player_for_event (line 32)
and participation_block (line 93) call event.get(), which sqlite3.Row lacks, so the
:8787 bulk tick raises AttributeError and skips end-of-tick jobs.

models/nba_event_forecasts.py is protected (never edited in place); the fix is the
prepared patch research/bugs/nba_event_forecasts_sqlite_row_cos063.patch, which is
applied here only to a temporary copy. Read-only: uses in-memory sqlite3 only.
"""
import importlib.util
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

import models  # noqa: F401  (package context for relative imports)
import models.nba_event_forecasts as live_nef

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'models' / 'nba_event_forecasts.py'
PATCH = ROOT / 'research' / 'bugs' / 'nba_event_forecasts_sqlite_row_cos063.patch'
START = '2026-12-24T03:00:00+00:00'
DIST = {'pmf': [0.05] * 20, 'mean': 8.0}


def _row():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE events(event_id TEXT, league TEXT, home_abbr TEXT, away_abbr TEXT, start_utc TEXT)")
    c.execute("INSERT INTO events VALUES('401800001','nba','LAL','BOS',?)", (START,))
    return c.execute("SELECT * FROM events").fetchone()


def _payload(day, tagged=False):
    p = {'league': 'nba', 'date': day, 'players': {
        'test player': {'athlete_id': '123', 'event_id': '401800001', 'team': 'LAL',
                        'display': 'Test Player', 'markets': {'player_points': dict(DIST)}}}}
    if tagged:
        p['participation_schema'] = 'nba_conditional_participation_v1'
    return p


def _load_module(path, name, monkeypatch):
    """Load a copy; runtime stubs go through monkeypatch so the shared
    models.v2.runtime module is restored afterwards (no leakage to other tests)."""
    spec = importlib.util.spec_from_file_location('models.' + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod.runtime, '_load', lambda lg, day: _payload(day))
    monkeypatch.setattr(mod.runtime, 'participation_review', lambda lg, day, n, m, payload=None: {
        'resolved': True, 'raw_identity': {'event_id': '401800001', 'team': 'LAL'}})
    return mod


def _calls(mod):
    day = mod.dates(_row())[0]
    return {
        'lock_set': lambda e: mod.lock_set(e, {}, {'player_points'}, {}),
        'lookup': lambda e: mod.lookup(e, 'player_points', 7.5, 'Test Player'),
        'player_for_event': lambda e: mod.player_for_event(_payload(day), e, day, 'test player'),
        'participation_block': lambda e: mod.participation_block(
            e, [(day, _payload(day, tagged=True))], 'Test Player', 'player_points'),
    }


def test_patch_applies_cleanly_to_current_tree():
    r = subprocess.run(['git', 'apply', '--check', str(PATCH)], cwd=ROOT,
                       capture_output=True, text=True)
    # Once Grok Bot applies the patch, reverse-check must pass instead.
    rev = subprocess.run(['git', 'apply', '--check', '-R', str(PATCH)], cwd=ROOT,
                         capture_output=True, text=True)
    assert r.returncode == 0 or rev.returncode == 0, r.stderr + rev.stderr


SRC_TEXT = SRC.read_text()
PATCHED_IN_TREE = 'def _event_dict(event):' in SRC_TEXT


def test_live_module_reproduces_or_is_fixed(monkeypatch):
    """Before apply: Row raises at line 32. After apply: Row works."""
    mod = live_nef
    monkeypatch.setattr(mod.runtime, '_load', lambda lg, day: _payload(day))
    row = _row()
    if PATCHED_IN_TREE:
        assert mod.lock_set(row, {}, {'player_points'}, {}) == mod.lock_set(dict(row), {}, {'player_points'}, {})
    else:
        with pytest.raises(AttributeError, match="'sqlite3.Row' object has no attribute 'get'"):
            mod.lock_set(row, {}, {'player_points'}, {})


@pytest.fixture
def patched(tmp_path, monkeypatch):
    copy = tmp_path / 'nba_event_forecasts.py'
    shutil.copy2(SRC, copy)
    if not PATCHED_IN_TREE:
        stage = tmp_path / 'stage'
        (stage / 'models').mkdir(parents=True)
        shutil.copy2(SRC, stage / 'models' / 'nba_event_forecasts.py')
        r = subprocess.run(['git', 'apply', str(PATCH)], cwd=stage, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        shutil.copy2(stage / 'models' / 'nba_event_forecasts.py', copy)
    before = SRC.read_bytes()
    mod = _load_module(copy, 'nef_cos063_patched', monkeypatch)
    yield mod
    assert SRC.read_bytes() == before, 'protected source must not change'


def test_patched_row_matches_dict_for_every_affected_function(patched):
    row = _row()
    for name, fn in _calls(patched).items():
        got_row = fn(row)
        got_dict = fn(dict(row))
        assert got_row == got_dict, name


def test_patched_results_are_the_expected_values(patched):
    row = _row()
    calls = _calls(patched)
    out = calls['lock_set'](row)
    assert len(out) == 1 and out[0]['player'] == 'Test Player' and out[0]['market'] == 'player_points'
    assert calls['lookup'](row)['status'] == 'matched'
    assert calls['player_for_event'](row)['athlete_id'] == '123'
    assert calls['participation_block'](row) is False


def test_patched_dict_behavior_unchanged(patched, monkeypatch):
    """Dict inputs give identical results before and after the patch."""
    orig = _load_module(SRC, 'nef_cos063_orig', monkeypatch)
    ev = dict(_row())
    a, b = _calls(orig), _calls(patched)
    for name in a:
        assert b[name](ev) == a[name](ev), name
