from datetime import datetime, timezone

from recorder.schedule import background_deadline


def test_slow_news_deferred_across_nov3_t3_window():
    events = [dict(start_utc='2026-11-04T00:00:00+00:00')]
    assert background_deadline(events, '2026-11-03T23:55:39+00:00')
    assert background_deadline(events, '2026-11-03T23:58:00+00:00')
    assert background_deadline(events, '2026-11-04T00:00:00+00:00') is None


def test_background_can_run_between_slots():
    events = [dict(start_utc='2026-11-04T00:00:00+00:00')]
    assert background_deadline(events, '2026-11-03T22:30:00+00:00') is None
    assert background_deadline(events, '2026-11-03T22:56:00+00:00')


def test_forward_slates_use_pacific_standard_time():
    from scripts.fit_cal_blend import PT
    # Nov 4 07:30 UTC is Nov 3, not Nov 4 after DST ends.
    stamp = datetime(2026, 11, 4, 7, 30, tzinfo=timezone.utc)
    assert stamp.astimezone(PT).date().isoformat() == '2026-11-03'
