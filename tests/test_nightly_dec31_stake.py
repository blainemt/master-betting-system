from datetime import datetime, timezone

import pytest

from research.bankroll import stake_schedule as ss


@pytest.mark.parametrize("wins,expected", [
    (0, 5), (1, 5), (2, 5), (3, 10), (5, 10), (6, 25), (8, 25),
    (9, 50), (11, 50), (12, 100), (30, 100),
])
def test_dec31_steps(wins, expected):
    assert ss.stake(wins, datetime(2026, 12, 31, 0, 0, tzinfo=ss.PT)) == expected


def test_boundary_uses_pacific_time():
    assert ss.stake(0, datetime(2026, 12, 31, 7, 59, tzinfo=timezone.utc)) == 2.5
    assert ss.stake(0, datetime(2026, 12, 31, 8, 0, tzinfo=timezone.utc)) == 5.0
    assert ss.fallback_stake(datetime(2026, 12, 30, 23, 59, tzinfo=ss.PT)) == 2.5
    assert ss.fallback_stake(datetime(2026, 12, 31, 0, 0, tzinfo=ss.PT)) == 5.0


def test_cache_refreshes_at_midnight(tmp_path, monkeypatch):
    import subprocess
    p = tmp_path / "ledger.jsonl"
    p.write_text("")
    monkeypatch.setattr(ss, "DEFAULT_PATH", p)
    ss._cache.clear()
    calls = []
    day = ["2026-12-30"]
    monkeypatch.setattr(ss, "_today", lambda now=None: day[0])

    def run(*a, **kw):
        calls.append(1)
        value = 5.0 if day[0] >= "2026-12-31" else 2.5
        return subprocess.CompletedProcess(a, 0, stdout='{"stake_per_ticket": %s}' % value, stderr="")

    monkeypatch.setattr(ss.subprocess, "run", run)
    assert ss.default_stake() == 2.5
    day[0] = "2026-12-31"
    assert ss.default_stake() == 5.0
    assert ss.default_stake() == 5.0
    assert len(calls) == 2
    ss._cache.clear()


def test_default_paths_agree_on_fallback(tmp_path, monkeypatch):
    from research.live_snipe import fast_parlay_placer as fp
    from research.live_snipe import preplacement_gate as pg
    from scripts import place_combo as pc

    monkeypatch.setattr(ss, "DEFAULT_PATH", tmp_path / "missing")
    ss._cache.clear()
    expected = ss.fallback_stake()
    assert fp.default_ticket_stake() == expected
    assert pc.default_ticket_stake() == expected
    assert pg.scheduled_stake_cap() == expected
    assert fp.build_parser().parse_args(["--pool", "x"]).stake == expected

    def boom():
        raise RuntimeError("unavailable")

    monkeypatch.setattr(ss, "default_stake", boom)
    assert fp.default_ticket_stake() == expected
    assert pc.default_ticket_stake() == expected
    assert pg.scheduled_stake_cap() == expected
    ss._cache.clear()
