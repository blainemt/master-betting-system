"""NBA-leg ticket windows must not target a time before the first fresh scheduler run_at."""
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo("America/Los_Angeles")


def load_planner():
    name = "slate_planner_under_test"
    if name in importlib.import_module("sys").modules:
        # Always load a fresh copy so patches in this file and source edits apply.
        pass
    import sys
    # Drop a previously exec'd copy if present.
    sys.modules.pop(name, None)
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "slate_planner.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def dec4_games():
    base = datetime(2026, 12, 4, tzinfo=PT)
    def g(league, hour, minute, away, home):
        return dict(league=league, start=base.replace(hour=hour, minute=minute, second=0, microsecond=0),
                    away=away, home=home, status="pre", state="pre", event_id="")
    return [
        g("NCAAB", 13, 0, "JVCU", "PV"),
        g("NCAAB", 15, 0, "BRWN", "BRY"),
        g("NCAAB", 15, 0, "COLU", "NHVN"),
        g("NCAAB", 15, 0, "GRAM", "TNST"),
        g("NCAAB", 15, 30, "MSM", "NIA"),
        g("NBA", 16, 0, "PHI", "ATL"),
        g("NHL", 16, 0, "SJ", "NYI"),
        g("NBA", 18, 30, "SA", "DAL"),
    ]


def test_no_hardcoded_245_hard_deadline_string():
    text = (ROOT / "scripts" / "slate_planner.py").read_text()
    assert "before the 2:45 PM hard deadline" not in text
    assert "2:45 PM hard deadline" not in text


def test_dec4_nba_cell_targets_not_before_first_fresh_run_at(monkeypatch):
    """On 2026-12-04 inputs, no NBA-cell target time may come before the first fresh run_at."""
    sp = load_planner()
    games = dec4_games()
    monkeypatch.setattr(sp, "nba_forecast_status", lambda date, hard=None: (True, None, "STALE"))

    first = sp.slate_first_tip(games, "2026-12-04")
    assert (first.hour, first.minute) == (13, 0)

    ncaab_hard = first - timedelta(minutes=sp.BUFFER_MIN)
    assert (ncaab_hard.hour, ncaab_hard.minute) == (12, 45)

    pro = sp.pro_only_floor(games, "2026-12-04")
    assert pro is not None
    assert (pro.hour, pro.minute) == (15, 45)

    # run_at comes from the scheduler's LEAD_MINUTES, not a clock literal in the planner.
    lead = sp.scheduler_lead_minutes()
    phi_tip = datetime(2026, 12, 4, 16, 0, tzinfo=PT)
    expected_open = phi_tip - timedelta(minutes=lead)
    assert (expected_open.hour, expected_open.minute) == (14, 45)  # 2:45 PM PT with LEAD_MINUTES=75

    open_at = sp.nba_window_open("2026-12-04", games, stale=True)
    assert open_at == expected_open

    wins = sp.nba_scheduler_windows("2026-12-04", [g for g in games if g["league"] == "NBA"])
    assert [(w["run_at"], w["place_until"]) for w in wins] == [
        (datetime(2026, 12, 4, 14, 45, tzinfo=PT), datetime(2026, 12, 4, 15, 45, tzinfo=PT)),
        (datetime(2026, 12, 4, 17, 15, tzinfo=PT), datetime(2026, 12, 4, 18, 15, tzinfo=PT)),
    ]

    plan, hard = sp.ticket_plan(first, "2026-12-04", build_open=open_at, hard=pro)
    assert hard == pro
    assert plan, "NBA-leg plan must be non-empty"
    for name, tgt, soft in plan:
        assert tgt >= open_at, f"{name} target {tgt} is before first fresh run_at {open_at}"
        assert tgt <= hard, f"{name} target {tgt} is after the pro-only floor {hard}"
        assert soft <= hard

    # Morning NCAAB-inclusive plan is unchanged and is not used for NBA cells.
    morning, morning_hard = sp.ticket_plan(first, "2026-12-04")
    assert morning_hard == ncaab_hard
    assert (morning[0][1].hour, morning[0][1].minute) == (10, 15)


def test_fresh_forecast_opens_nba_window_now(monkeypatch):
    sp = load_planner()
    games = dec4_games()
    monkeypatch.setattr(sp, "nba_forecast_status", lambda date, hard=None: (False, "now", "FRESH"))
    now = datetime(2026, 12, 4, 10, 20, tzinfo=PT)
    open_at = sp.nba_window_open("2026-12-04", games, now=now, stale=False)
    assert open_at == now
    assert sp.nba_waiting_label("2026-12-04", games=games, now=now, stale=False) is None


def test_waiting_label_uses_first_run_at(monkeypatch):
    sp = load_planner()
    games = dec4_games()
    monkeypatch.setattr(sp, "nba_forecast_status", lambda date, hard=None: (True, None, "STALE"))
    now = datetime(2026, 12, 4, 10, 20, tzinfo=PT)
    assert sp.nba_waiting_label("2026-12-04", games=games, now=now, stale=True) == "WAITING until 2:45 PM PT"
    after = datetime(2026, 12, 4, 15, 0, tzinfo=PT)
    # run_at has passed but the file is still stale: not WAITING (that's a real miss/block).
    assert sp.nba_waiting_label("2026-12-04", games=games, now=after, stale=True) is None
