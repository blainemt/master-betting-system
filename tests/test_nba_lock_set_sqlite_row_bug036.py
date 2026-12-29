"""BUG-036 regression: app.lock_forecasts passes sqlite3.Row events into
models.nba_event_forecasts.lock_set, which calls event.get() and raises
AttributeError. That aborts the whole bulk tick (Nov 23 - Dec 10 2026).
Prepared fix (protected, not applied): research/issues_bot/sched_tick_fix/nba_event_forecasts_row_get.patch
"""
import sqlite3
import pytest

import models.nba_event_forecasts as nef

START = '2026-12-11T03:00:00+00:00'


def _row():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE events(event_id TEXT, league TEXT, home_abbr TEXT, away_abbr TEXT, start_utc TEXT)")
    c.execute("INSERT INTO events VALUES('401999999','nba','DAL','POR',?)", (START,))
    return c.execute("SELECT * FROM events").fetchone()


def _payload(day):
    return {'league': 'nba', 'date': day, 'players': {
        'test player': {'athlete_id': '123', 'event_id': '401999999', 'team': 'DAL',
                        'display': 'Test Player', 'markets': {}}}}


@pytest.fixture
def stub_load(monkeypatch):
    monkeypatch.setattr(nef.runtime, '_load', lambda lg, day: _payload(day))
    monkeypatch.setattr(nef, 'participation_block', lambda *a, **k: False)


def test_dict_event_never_raises(stub_load):
    assert nef.lock_set(dict(_row()), {}, {'player_points'}, {}) == []


def test_sqlite_row_event_like_app_lock_forecasts(stub_load):
    row = _row()
    try:
        out = nef.lock_set(row, {}, {'player_points'}, {})
    except AttributeError as ex:
        assert "'sqlite3.Row' object has no attribute 'get'" in str(ex)
        pytest.xfail('BUG-036 patch not applied yet: lock_set(sqlite3.Row) raises; app tick aborts')
    assert out == []
