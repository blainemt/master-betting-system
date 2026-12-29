"""master.db event ingest window: today+tomorrow by default, 7 days for NFL."""
from datetime import date

import app


def test_default_horizon_is_one_day_except_nfl(monkeypatch):
    monkeypatch.delenv("EVENT_HORIZON_DAYS", raising=False)
    for key in list(app.os.environ):
        if key.startswith("EVENT_HORIZON_DAYS"):
            monkeypatch.delenv(key, raising=False)
    assert app.event_horizon_days("nba") == 1
    assert app.event_horizon_days("nhl") == 1
    assert app.event_horizon_days("mlb") == 1
    assert app.event_horizon_days("nfl") == 7


def test_scheduled_dates_cover_week_13_from_monday():
    today = date(2026, 11, 30)  # Monday after Week 12 MNF
    days = app.scheduled_dates(today, "nfl")
    assert days[0] == date(2026, 11, 30)
    assert date(2026, 12, 3) in days  # TNF KC @ LA
    assert date(2026, 12, 6) in days
    assert date(2026, 12, 7) in days  # MNF
    assert days[-1] == date(2026, 12, 7)
    nba = app.scheduled_dates(today, "nba")
    assert nba == [date(2026, 11, 30), date(2026, 12, 1)]


def test_horizon_env_overrides(monkeypatch):
    monkeypatch.setenv("EVENT_HORIZON_DAYS", "3")
    monkeypatch.delenv("EVENT_HORIZON_DAYS_NFL", raising=False)
    assert app.event_horizon_days("nba") == 3
    assert app.event_horizon_days("nfl") == 3
    monkeypatch.setenv("EVENT_HORIZON_DAYS_NFL", "10")
    assert app.event_horizon_days("nfl") == 10
    assert app.event_horizon_days("nba") == 3
