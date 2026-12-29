import app
from unittest.mock import patch


def test_stale_repoll_window_covers_week_long_outage():
    assert app.STALE_REPOLL_DAYS >= 7


def test_feed_scheduler_survives_logger_lock():
    import sqlite3, feeds
    calls = []
    def boom(a): calls.append(1); raise sqlite3.OperationalError('database is locked')
    class Stop(Exception): pass
    def stop(_): raise Stop
    with patch.object(feeds, 'tick', side_effect=boom), patch.object(app, 'slog', side_effect=sqlite3.OperationalError('database is locked')), patch('feeds.time.sleep', side_effect=stop):
        try: feeds.scheduler_loop(app)
        except Stop: pass
    assert calls == [1]
