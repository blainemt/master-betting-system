import json
import os
import time
from pathlib import Path

from research.ops import system_heartbeat as hb


def _queue(tmp_path, queued, completed_recent=True):
    items = [{"id": "Q%d" % i, "status": "queued"} for i in range(queued)]
    items += [{"id": "R%d" % i, "status": "in_progress"} for i in range(3)]
    base = tmp_path / "research" / "claude_architect"
    (base / "reports").mkdir(parents=True)
    (base / "queue.json").write_text(json.dumps({"items": items, "updated_pt": "x"}))
    rp = base / "reports" / "cla-001.md"
    rp.write_text("report")
    if not completed_recent:
        old = time.time() - 10 * 3600
        os.utime(rp, (old, old))
    (base / "zero_idle_watchdog.log").write_text("[now] health ok\n")
    return base


def test_claude_throughput_and_depth(tmp_path, monkeypatch):
    _queue(tmp_path, queued=20)
    monkeypatch.setattr(hb, "REPO", tmp_path)
    monkeypatch.setattr(hb, "CLAUDE", tmp_path / "research" / "claude_architect")
    monkeypatch.setattr(hb, "pgrep", lambda p: [1])
    r = hb.check_claude()
    assert r["claimable"] == 20 and r["in_progress"] == 3
    assert r["checks"]["queue_depth"] == "ok"
    assert r["checks"]["throughput"] == "ok"
    assert r["reports_written_last_60m"] == 1


def test_claude_low_queue_warns(tmp_path, monkeypatch):
    _queue(tmp_path, queued=5)
    monkeypatch.setattr(hb, "REPO", tmp_path)
    monkeypatch.setattr(hb, "CLAUDE", tmp_path / "research" / "claude_architect")
    monkeypatch.setattr(hb, "pgrep", lambda p: [1])
    r = hb.check_claude()
    assert r["checks"]["queue_depth"] == "warn"


def test_claude_stale_reports(tmp_path, monkeypatch):
    _queue(tmp_path, queued=20, completed_recent=False)
    monkeypatch.setattr(hb, "REPO", tmp_path)
    monkeypatch.setattr(hb, "CLAUDE", tmp_path / "research" / "claude_architect")
    monkeypatch.setattr(hb, "pgrep", lambda p: [1])
    r = hb.check_claude()
    assert r["checks"]["throughput"] == "stale"


def test_prewarm_freshness(tmp_path, monkeypatch):
    d = tmp_path / "data" / "prewarm_pool"
    d.mkdir(parents=True)
    (d / "latest_pool.json").write_text(json.dumps({"pool_legs": 10, "structured_prob_legs": 9}))
    for r in (100, 250, 500, 1000):
        (d / ("rung_%dX.json" % r)).write_text("{}")
    monkeypatch.setattr(hb, "PREWARM", d / "latest_pool.json")
    assert hb.check_prewarm()["status"] == "ok"
    old = time.time() - 3600
    os.utime(d / "latest_pool.json", (old, old))
    assert hb.check_prewarm()["status"] == "stale"
    monkeypatch.setattr(hb, "PREWARM", d / "missing.json")
    assert hb.check_prewarm()["status"] == "down"


def test_paid_feeds(tmp_path, monkeypatch):
    paid = tmp_path / "data" / "_guardian_paid_feeds"
    for s in ("pff", "kenpom"):
        (paid / s).mkdir(parents=True)
        (paid / s / "a.csv").write_text("x")
    monkeypatch.setattr(hb, "REPO", tmp_path)
    monkeypatch.setattr(hb, "PAID", paid)
    r = hb.check_feeds()
    assert r["paid_feeds_fresh"] == "2/2"


def test_heal_triggers_replenish_only_when_low(monkeypatch):
    calls = []

    class R:
        returncode = 0
        stdout = "refill added=8"
        stderr = ""

    monkeypatch.setattr(hb.subprocess, "run", lambda *a, **k: calls.append(a[0]) or R())
    rep = {"claude": {"claimable": 20}, "prewarm_pool": {"status": "ok", "age_min": 1}}
    assert hb.heal(rep) == [] and calls == []
    rep = {"claude": {"claimable": 10}, "prewarm_pool": {"status": "ok", "age_min": 1}}
    acts = hb.heal(rep)
    assert acts[0]["action"] == "auto_replenish" and "auto_replenish.py" in calls[0][1]
