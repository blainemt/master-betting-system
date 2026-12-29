"""Countdown clock and saved lineup evidence stay distinct."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import ui_status


def test_tip_countdown_with_projected_only_receipt(tmp_path):
    folder = tmp_path / 'research/loop_runs/confident_picks_wave18_2026-10-28'
    folder.mkdir(parents=True)
    (folder / 'neartip_last.json').write_text(json.dumps({
        'day': '2026-10-28', 'at': '2026-10-28T23:00:00+00:00',
        'confirmed_in': 0, 'projected': 580}))
    with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'query', return_value=[]):
        body = ui_status.nhl_waiting_evidence(SimpleNamespace(DB='unused'), '2026-10-28',
                                              datetime(2026, 10, 28, 23, 10, tzinfo=timezone.utc))
    for text in ('PHI@WSH', '4:30 PM PT', '20 minutes to tip', 'confirmed_in 0',
                 'projected 580', 'receipt age: 10 minutes', 'not unique players'):
        assert text in body


def test_no_receipt_is_unknown_and_past_tip_is_explicit(tmp_path):
    with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'query', return_value=[]):
        body = ui_status.nhl_waiting_evidence(SimpleNamespace(DB='unused'), '2026-10-28',
                                              datetime(2026, 10, 29, 0, 0, tzinfo=timezone.utc))
    assert '30 minutes since tip' in body
    assert 'confirmed_in unknown' in body
    assert 'projected unknown' in body
    assert 'No confirmation claimed' in body


def test_pacific_date_after_utc_midnight(tmp_path):
    rows = [('TOR', 'SEA', '2026-10-29T02:00:00Z'),
            ('NEXT', 'DAY', '2026-10-29T08:00:00Z')]
    with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'query', return_value=rows):
        body = ui_status.nhl_waiting_evidence(SimpleNamespace(DB='unused'), '2026-10-28',
                                            datetime(2026, 10, 28, 18, 40, tzinfo=ui_status.PT))
    assert 'TOR @ SEA: 07:00 PM PT (20 minutes to tip)' in body
    assert 'NEXT @ DAY' not in body


def test_countdown_across_dst_and_partial_past_minute():
    tip = datetime(2026, 11, 1, 1, 30, tzinfo=ui_status.PT, fold=1)
    now = datetime(2026, 11, 1, 1, 10, tzinfo=ui_status.PT, fold=0)
    assert ui_status.tip_countdown(tip, now) == '80 minutes to tip'
    assert ui_status.tip_countdown(tip, tip.replace(second=59)) == '0 minutes since tip'
    assert ui_status.tip_countdown(tip, tip) == '0 minutes to tip'


def test_watchdog_liveness_uses_lifetime_lock(tmp_path):
    import fcntl
    lock = tmp_path / 'research/loop_runs/confident_picks_wave19_2026-10-28/watchdog.lock'
    lock.parent.mkdir(parents=True)
    with lock.open('w') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'query', return_value=[]):
            body = ui_status.nhl_waiting_evidence(SimpleNamespace(DB='unused'), '2026-10-29')
    assert 'Tip watchdog (confident_picks_wave19_2026-10-28): running (lifetime lock held)' in body


def test_tip_boundary_marks_started_and_future_is_only_timing(tmp_path):
    app = SimpleNamespace(DB='unused')
    with patch.object(ui_status, 'ROOT', tmp_path), patch.object(ui_status, 'query', return_value=[
            ('PHI', 'WSH', '2026-10-28T23:30:00+00:00'),
            ('CGY', 'EDM', '2026-10-29T00:30:00+00:00')]):
        body = ui_status.nhl_waiting_evidence(app, '2026-10-28',
                                            datetime(2026, 10, 28, 23, 30, tzinfo=timezone.utc))
    assert 'PHI@WSH · 4:30 PM PT · 0 minutes to tip · STARTED · excluded' in body
    assert 'CGY @ EDM: 05:30 PM PT (60 minutes to tip) · PREGAME · timing gate only' in body
