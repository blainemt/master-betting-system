from datetime import datetime, timezone
import sqlite3

import pytest
from engine.pregame import pregame
from scripts.nhl_neartip_capture import tonight_events

NOW = datetime(2026, 10, 29, 0, 6, tzinfo=timezone.utc)


@pytest.mark.parametrize('start,status,expected', [
    ('2026-10-28T23:30:00Z', 'scheduled', False),
    ('2026-10-29T00:06:00Z', 'scheduled', False),
    ('2026-10-29T00:30:00Z', 'scheduled', True),
    ('2026-10-29T01:00:00Z', 'in_progress', False),
    ('2026-10-29T02:00:00Z', 'final', False),
    ('2026-10-29T02:00:00', 'scheduled', False),
    (None, 'scheduled', False), ('garbage', '', False),
])
def test_pregame_boundary(start, status, expected):
    assert pregame(dict(start_utc=start, status=status), NOW) is expected


def test_capture_excludes_phi_wsh_and_live_future_event():
    with sqlite3.connect(':memory:') as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('CREATE TABLE events(event_id,league,start_utc,status)')
        conn.executemany('INSERT INTO events VALUES(?,?,?,?)', [
            ('PHI@WSH', 'nhl', '2026-10-28T23:30:00+00:00', 'scheduled'),
            ('CGY@EDM', 'nhl', '2026-10-29T00:30:00+00:00', 'scheduled'),
            ('NJ@COL', 'nhl', '2026-10-29T01:00:00+00:00', 'scheduled'),
            ('TOR@SEA', 'nhl', '2026-10-29T02:00:00+00:00', 'scheduled'),
            ('early-live', 'nhl', '2026-10-29T02:00:00+00:00', 'in_progress'),
        ])
        assert [r['event_id'] for r in tonight_events(conn, NOW, '2026-10-28')] == ['CGY@EDM', 'NJ@COL', 'TOR@SEA']


@pytest.mark.parametrize('flag', ['live', 'in_progress', 'completed'])
def test_live_flags_override_future_tip(flag):
    assert not pregame(dict(start_utc='2026-10-29T02:00:00Z', **{flag: True}), NOW)
