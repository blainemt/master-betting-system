from datetime import datetime, timedelta, timezone

import pytest

from engine.quote_freshness import quote_age, ticket_freshness
from scripts.dump_confident_tickets import dump_tickets

NOW = datetime(2026, 10, 28, 23, 25, tzinfo=timezone.utc)


@pytest.mark.parametrize('stamp,fresh', [
    ((NOW - timedelta(minutes=5)).isoformat(), True),
    ((NOW - timedelta(minutes=5, microseconds=1)).isoformat(), False),
    ((NOW + timedelta(seconds=1)).isoformat(), False),
    (None, False), ('bad', False), ('2026-10-28T23:25:00', False),
])
def test_capture_boundary(stamp, fresh):
    assert quote_age(dict(shown_at=stamp), NOW)['fresh'] is fresh


def test_every_leg_and_no_rebuild_timestamp_fallback():
    fresh = dict(shown_at=NOW.isoformat())
    stale = dict(shown_at=(NOW - timedelta(minutes=6)).isoformat())
    assert ticket_freshness([dict(legs=[fresh, fresh])], NOW)['status'] == 'READY'
    assert ticket_freshness([dict(legs=[fresh, stale])], NOW)['status'] == 'NOT-READY'
    assert ticket_freshness([dict(legs=[dict(generated_at=NOW.isoformat())])], NOW)['status'] == 'NOT-READY'
    assert ticket_freshness([{}], NOW)['status'] == 'NOT-READY'
    assert ticket_freshness([], NOW)['status'] == 'EMPTY'


def test_dump_expires_without_rebuilding(tmp_path):
    leg = dict(player='A', game='A', market='PROP:SOG', line=1.5,
               league='nhl', starter=True, in_lineup=True, p_model=.91, ask=.8,
               shown_at=NOW.isoformat(), start_utc=(NOW + timedelta(hours=1)).isoformat())
    report = dict(date='2026-10-28', paper_tickets=[dict(legs=[leg, dict(leg, player='B', game='B')])])
    assert 'Status: READY' in dump_tickets(report, tmp_path, now=NOW).read_text()
    expired = dump_tickets(report, tmp_path, now=NOW + timedelta(minutes=6)).read_text()
    assert 'Status: NOT-READY' in expired
    assert '6.00 min (stale quote)' in expired
