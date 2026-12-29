"""BUG-042: commit 30294a0f9 (Nov 25) reverted the Nov 25 index fix in gap_scan.load, so every
gap_scan.close_details call for a past event full-scanned line_snapshot and raw_blob."""
import inspect
import sqlite3

import gap_scan


def test_load_looks_up_line_snapshot_by_league_and_event():
    src = inspect.getsource(gap_scan.load)
    assert 'league=? AND event_id=?' in src, 'line_snapshot lookup lost its league predicate (full scan)'
    assert 'FROM line_snapshot WHERE event_id IN' not in src


def test_underdog_blob_scanned_once_per_process():
    assert hasattr(gap_scan, '_fill_underdog_cache')
    src = inspect.getsource(gap_scan._clean_underdog)
    assert 'raw_blob WHERE source LIKE' not in src, 'per-stamp raw_blob scan is back'


def test_index_plan_uses_line_event_time():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE line_snapshot(league, event_id, fetched_at)')
    c.execute('CREATE INDEX line_event_time ON line_snapshot(league,event_id,fetched_at)')
    plan = ' '.join(r[3] for r in c.execute("EXPLAIN QUERY PLAN SELECT * FROM line_snapshot WHERE league=? AND event_id=?", ('nba', 'x')))
    assert 'line_event_time' in plan
