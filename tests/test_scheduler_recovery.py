import sqlite3
from unittest.mock import patch
import app


def test_scheduler_survives_tick_and_logger_database_locks(capsys):
    with patch.object(app, 'tick', side_effect=[sqlite3.OperationalError('database is locked'), None]) as tick, patch.object(app, 'slog', side_effect=sqlite3.OperationalError('database is locked')):
        app.scheduler_tick()
        app.scheduler_tick()
    assert tick.call_count == 2
    assert 'scheduler logging failed' in capsys.readouterr().err


def test_free_paper_hook_runs_before_other_tick_jobs_fail():
    with patch('pregame_freeze.freeze_early_season_spreads') as hook, patch.object(app, 'poll_news', side_effect=RuntimeError('later job')):
        with patch.object(app, 'slog'):
            app.scheduler_tick()
    hook.assert_called_once_with(app)
