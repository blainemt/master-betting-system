import sqlite3
from scripts.pregame_freeze_check import report


def test_report_read_only_and_offset_comparison(tmp_path):
    db = tmp_path / 'audit.db'
    with sqlite3.connect(db) as c:
        c.executescript('''CREATE TABLE events(event_id TEXT,start_utc TEXT,league TEXT);
        CREATE TABLE pregame_freeze_run(event_id TEXT,slot TEXT);
        CREATE TABLE pick_log(event_id TEXT,league TEXT,freeze_slot TEXT,shown_at TEXT,start_utc TEXT,
        result TEXT,model_prob REAL,venue_price REAL,ranking_source TEXT);
        INSERT INTO events VALUES('g','2026-10-22T01:00:00+00:00','nba');
        INSERT INTO pregame_freeze_run VALUES('g','T-2h');
        INSERT INTO pick_log VALUES('g','nba','T-2h','2026-10-21T17:00:00-07:00',
        '2026-10-22T01:00:00+00:00','win',.6,.5,'scheduled_pregame');''')
    before = db.read_bytes()
    text = report(db, '2026-10-21')
    assert 'nba | T-2h | 1 | 100.00% | 1 | 1 | 1' in text
    assert db.read_bytes() == before
