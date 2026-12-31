import importlib.util
import json
import logging
from datetime import datetime
from pathlib import Path

import pytest

DAEMON = Path(__file__).resolve().parents[1] / "research" / "daex_cloud" / "daex_247_daemon.py"
REFUSAL = "daex: {name} refused chat.messageSession: Reconnect this chat with an OpenCode Console key before sending."


def load_daemon():
    spec = importlib.util.spec_from_file_location("daex_247_daemon_under_test", DAEMON)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Harness:
    def __init__(self, tmp_path, monkeypatch, caplog):
        self.tmp = tmp_path
        self.mp = monkeypatch
        self.now = 1800000000.0
        self.calls = []
        self.refusing = {"owdxcbmeb7", "tilsgsykn9"}
        self.response = "refusal"
        self.state = None
        original = load_daemon()
        # Put refusing lanes first to verify rerouting later in the same cycle.
        self.lanes = original.LANES[3:] + original.LANES[:1]
        self.machines = {i: {"instanceId": i, "state": "asleep"} for _, i, _ in original.LANES}
        (tmp_path / "queue").mkdir()
        (tmp_path / "dispatched").mkdir()
        for n in range(6):
            (tmp_path / "queue" / f"spec-{n}.md").write_text(f"# Spec {n}\nResearch.\n")
        caplog.set_level(logging.INFO, logger="daex247")
        monkeypatch.delenv("DAEX_KEY_REFUSAL_COOLDOWN_SECONDS", raising=False)
        self.restart()

    def configure(self, d):
        mp = self.mp
        mp.setattr(d, "BASE", self.tmp)
        mp.setattr(d, "QUEUE", self.tmp / "queue")
        mp.setattr(d, "DISPATCHED", self.tmp / "dispatched")
        mp.setattr(d, "STATE", self.tmp / "daex_247_state.json")
        mp.setattr(d, "LOG", self.tmp / "daex_247_daemon.log")
        mp.setattr(d, "LANES", self.lanes)
        mp.setattr(d, "ensure_brain", lambda: True)
        mp.setattr(d, "prompt_for", lambda task, spec, include_fallback: task + "\n" + spec)
        mp.setattr(d.time, "time", lambda: self.now)
        mp.setattr(d, "cli", self.cli)

        def forbidden(*args, **kwargs):
            raise AssertionError("Tests must not run external commands")
        mp.setattr(d.subprocess, "run", forbidden)
        mp.setattr(d.subprocess, "Popen", forbidden)

    def restart(self):
        self.d = load_daemon()
        self.configure(self.d)
        if self.d.STATE.exists():
            self.state = json.loads(self.d.STATE.read_text())
        else:
            self.state = {"lanes": {}, "sequence": 0, "generated": 0}
            for _, instance, chat in self.d.LANES:
                self.state["lanes"][instance] = {"chat": chat, "current": None}
            self.d.save(self.state)

    def cli(self, *args, **kwargs):
        self.calls.append(args)
        by_chat = {chat: (name, instance) for name, instance, chat in self.d.LANES}
        if args[:2] == ("cloud", "list"):
            return 0, json.dumps({"machines": list(self.machines.values())}), ""
        if args[:2] == ("cloud", "wake"):
            self.machines[args[2]]["state"] = "running"
            return 0, "", ""
        if args[:2] == ("chat", "status"):
            return 0, json.dumps({"sessionId": args[2], "phase": "idle"}), ""
        if args[:2] == ("chat", "list"):
            return 0, "[]", ""
        if args[:2] == ("chat", "read"):
            return 0, "", ""
        if args[:2] == ("chat", "pending"):
            return 0, json.dumps({"requests": []}), ""
        if args[:2] == ("chat", "send"):
            name, instance = by_chat[args[2]]
            if instance in self.refusing:
                if self.response == "timeout":
                    return 124, "", "command timed out"
                message = REFUSAL.format(name=name)
                if self.response == "stdout":
                    return 1, message.upper(), ""
                return 1, "", message
            return 0, "", ""
        raise AssertionError(f"Unexpected CLI call: {args}")

    def cycle(self):
        for machine in self.machines.values():
            machine["state"] = "asleep"
        self.d.cycle(self.state)

    def lane(self, instance="owdxcbmeb7"):
        return self.state["lanes"][instance]

    def wakes(self, instance):
        return sum(c[:3] == ("cloud", "wake", instance) for c in self.calls)

    def sends(self, instance):
        chat = self.lane(instance)["chat"]
        return sum(c[:3] == ("chat", "send", chat) for c in self.calls)

    def cooldowns(self):
        return json.loads((self.tmp / "daex_247_key_cooldowns.json").read_text())


@pytest.fixture
def h(tmp_path, monkeypatch, caplog):
    return Harness(tmp_path, monkeypatch, caplog)


@pytest.mark.parametrize("response", ["refusal", "stdout"])
def test_refusal_cools_lane_and_reassigns_spec(h, caplog, response):
    h.response = response
    h.cycle()

    saved = h.cooldowns()
    assert set(saved) == {"owdxcbmeb7", "tilsgsykn9"}
    for instance in saved:
        assert saved[instance]["until"] == h.now + 4 * 3600
        assert h.lane(instance)["current"] is None
        assert h.wakes(instance) == 1
        assert h.sends(instance) == 1
        assert sum(f"{saved[instance]['name']} entering cooldown" in r.message for r in caplog.records) == 1

    healthy = h.lane("tisa1c3qka")["current"]
    assert healthy["file"] == "spec-0.md"
    assert healthy["status"] == "active"
    assert (h.tmp / "dispatched" / "spec-0.md").exists()
    assert not h.d.RESERVED


def test_no_wake_during_cooldown_even_after_restart(h, caplog):
    h.cycle()
    h.restart()
    h.calls.clear()
    caplog.clear()

    for elapsed in (480, 960, 2 * 3600, 4 * 3600 - 1):
        h.now = 1800000000.0 + elapsed
        h.cycle()
        for spec in h.lanes[:2]:
            name, instance, _ = spec
            lane = h.lane(instance)
            h.d.dispatch(h.state, name, lane)
    # Healthy lanes continue to receive work; refusing lanes receive no calls.
    for _, instance, chat in h.lanes[:2]:
        assert h.wakes(instance) == 0
        assert not any(instance in c or chat in c for c in h.calls)
    assert h.sends("tisa1c3qka") > 0
    assert not any("cooldown" in r.message and "entering cooldown" in r.message for r in caplog.records)
    assert set(h.cooldowns()) == {"owdxcbmeb7", "tilsgsykn9"}


def test_lane_eligible_after_cooldown_and_recools_if_still_refused(h, caplog):
    h.cycle()
    h.restart()
    h.refusing.remove("owdxcbmeb7")
    h.calls.clear()
    caplog.clear()

    h.now += 4 * 3600
    h.cycle()

    assert h.wakes("owdxcbmeb7") == 1
    assert h.sends("owdxcbmeb7") == 1
    assert h.lane("owdxcbmeb7")["current"]["status"] == "active"
    assert "owdxcbmeb7" not in h.cooldowns()
    assert sum("lane4-32gb-claude leaving cooldown" in r.message for r in caplog.records) == 1

    assert h.wakes("tilsgsykn9") == 1
    assert h.cooldowns()["tilsgsykn9"]["until"] == h.now + 4 * 3600
    h.calls.clear()
    h.now += 480
    h.cycle()
    assert h.wakes("tilsgsykn9") == 0


def test_cooldown_duration_is_configurable(h, monkeypatch):
    monkeypatch.setenv("DAEX_KEY_REFUSAL_COOLDOWN_SECONDS", "60")
    h.cycle()
    assert h.cooldowns()["owdxcbmeb7"]["until"] == h.now + 60
    h.calls.clear()
    h.now += 59
    h.cycle()
    assert h.wakes("owdxcbmeb7") == 0
    h.refusing.clear()
    h.now += 1
    h.cycle()
    assert h.sends("owdxcbmeb7") == 1


@pytest.mark.parametrize("value", ["bad", "0", "-1", "nan", "inf"])
def test_invalid_cooldown_uses_default(h, monkeypatch, value):
    monkeypatch.setenv("DAEX_KEY_REFUSAL_COOLDOWN_SECONDS", value)
    assert h.d.key_cooldown_seconds() == 4 * 3600


def test_other_send_errors_remain_uncertain(h):
    h.lanes = h.lanes[:1]
    h.d.LANES = h.lanes
    h.response = "timeout"
    h.cycle()
    assert h.lane()["current"]["status"] == "uncertain"
    assert "spec-0.md" in h.d.RESERVED
    assert not (h.tmp / "daex_247_key_cooldowns.json").exists()


def test_restart_releases_spec_if_interrupted_after_saving_cooldown(h):
    h.cycle()
    # Simulate a crash after persisting the cooldown but before clearing main state.
    lane = h.lane()
    lane["current"] = {
        "task": h.cooldowns()["owdxcbmeb7"]["task"],
        "file": "spec-1.md",
        "title": "Spec 1",
        "sent_at": h.now,
        "status": "uncertain",
    }
    h.d.save(h.state)
    h.restart()
    h.calls.clear()
    h.cycle()
    assert h.lane()["current"] is None
    assert h.wakes("owdxcbmeb7") == 0
    assert "spec-1.md" not in h.d.RESERVED


def test_upgrade_recovers_previous_refusals_from_log(h):
    stamp = datetime.fromtimestamp(h.now - 120).strftime("%Y-%m-%d %H:%M:%S,%f")[:23]
    lines = []
    for n, (name, instance, _) in enumerate(h.lanes[:2]):
        task = f"old-task-{n}"
        h.lane(instance)["current"] = {
            "task": task, "file": f"spec-{n}.md", "title": f"Spec {n}",
            "sent_at": h.now - 120, "status": "uncertain",
        }
        lines.append(f"{stamp} ERROR {name} dispatch uncertain for {task} rc=1: on {name}\n"
                     + REFUSAL.format(name=name) + "\n")
    h.d.save(h.state)
    h.d.LOG.write_text(lines[1])
    h.d.LOG.with_name(h.d.LOG.name + ".1").write_text(lines[0])

    h.d.recover_key_refusals(h.state)
    assert set(h.cooldowns()) == {"owdxcbmeb7", "tilsgsykn9"}
    assert h.cooldowns()["owdxcbmeb7"]["until"] == h.now - 120 + 4 * 3600
    h.calls.clear()
    h.cycle()
    assert h.wakes("owdxcbmeb7") == 0
    assert h.wakes("tilsgsykn9") == 0
    assert h.lane("tisa1c3qka")["current"]["file"] == "spec-0.md"

    # A later restart must not recreate an expired cooldown from old logs.
    h.now += 4 * 3600
    h.refusing.clear()
    h.cycle()
    h.d.recover_key_refusals(h.state)
    assert h.cooldowns() == {}
