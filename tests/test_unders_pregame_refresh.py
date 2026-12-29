import sqlite3
from datetime import datetime, timezone

from scripts import unders_pregame_refresh as r


def test_capture_readiness_boundaries_and_dedupe():
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE events(event_id,league,start_utc)')
    c.execute('CREATE TABLE pick_log(event_id,player,market,line,start_utc,shown_at,flags,league,ranking_source,selection)')
    now = datetime(2026, 10, 29, 0, tzinfo=timezone.utc)
    for eid, start in [('soon', '2026-10-29T02:00:00+00:00'), ('late', '2026-10-29T07:00:00+00:00'), ('tipped', now.isoformat())]:
        c.execute('INSERT INTO events VALUES(?,?,?)', (eid, 'nba', start))
        for _ in range(2):
            c.execute('INSERT INTO pick_log VALUES(?,?,?,?,?,?,?,?,?,?)',
                      (eid, 'A', r.MARKETS[0], 4.5, start, '2026-10-28T23:00:00+00:00', '[]', 'nba', 'scheduled_pregame', 'under'))
    status = r.readiness(c, '2026-10-28', now)
    assert status['scheduled_pregame_qualifying_unders_still_pregame'] == 1  # late is next PT date
    assert [e['event_id'] for e in status['upcoming_nba_t6h']] == ['soon']
    assert status['upcoming_nba_t6h'][0]['capture_present']


def test_refresh_runs_offline_rebuild(monkeypatch):
    import unders_list
    now = datetime(2026, 10, 29, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(r, 'readiness', lambda c, date, at: dict(date=date))
    calls = []
    def rebuild(c, date):
        calls.append(date)
        return dict(rows=[], snapshot_id=1, readiness={}, empty_reason='Missing captures')
    monkeypatch.setattr(unders_list, 'rebuild', rebuild)
    assert r.refresh(None, now=now)['empty_reason'] == 'Missing captures'
    assert calls == ['2026-10-28']
