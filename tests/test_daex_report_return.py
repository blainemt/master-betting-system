import importlib.util
import json
import logging
from pathlib import Path
import socket
import sys
import time
import types

import pytest

ROOT = Path(__file__).resolve().parents[1]
TASK = "daex247_00042_test-research"
OLD = "daex247_00041_previous"
REPORT = "historical results can only KILL an idea or NOMINATE it for a forward paper test.\n\n# Report\nNo nomination.\n"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start(task=TASK):
    return {"type": "user_message", "text": f"New standalone research task {task}. This supersedes any unfinished previous assignment in this chat.\n"}


def final(report=REPORT, task=TASK):
    text = f"Done.\nBEGIN_DAEX_REPORT {task}\n{report}END_DAEX_REPORT {task}\n"
    mid = len(text) // 2
    return [
        {"type": "text", "text": text[:mid], "messageId": "m-" + task},
        {"type": "text", "text": text[mid:], "messageId": "m-" + task},
    ]


DONE = {"type": "done", "status": "completed"}


def success(task=TASK, report=REPORT):
    return [start(task), *final(report, task), dict(DONE)]


def read_report(text=REPORT, name="report.md", view=None, item="r1", task=TASK):
    args = {"path": f"/home/node/Projects/daex-cloud-bundles/.daex/worktrees/lane1/outputs/{task}/{name}"}
    if view is not None:
        args["view_range"] = view
    return [
        {"type": "tool_call", "tool": "Read", "args": args, "itemId": item},
        {"type": "tool_result", "tool": "Read", "result": text, "status": "completed", "itemId": item},
    ]


class Env:
    def __init__(self, tmp, monkeypatch):
        self.tmp = tmp
        self.d = load("daex_report_test_daemon", ROOT / "research/daex_cloud/daex_247_daemon.py")
        d = self.d
        self.spec = d.LANES[0]
        self.name, self.instance, self.chat = self.spec
        for attr, value in {
            "BASE": tmp, "QUEUE": tmp / "queue", "DISPATCHED": tmp / "dispatched",
            "STATE": tmp / "state.json", "LOG": tmp / "daemon.log", "LANES": [self.spec],
        }.items():
            monkeypatch.setattr(d, attr, value)
        d.QUEUE.mkdir()
        d.DISPATCHED.mkdir()
        self.events = success()
        self.calls = []
        self.error = None
        self.pages = None
        self.dispatched = []
        monkeypatch.setattr(d, "cli", self.cli)
        monkeypatch.setattr(d, "ensure_brain", lambda: True)
        monkeypatch.setattr(d, "replenish", lambda state: None)
        monkeypatch.setattr(d, "dispatch", lambda state, name, lane: self.dispatched.append(name))

        def forbidden(*args, **kwargs):
            raise AssertionError("Tests must not use network or external commands")

        monkeypatch.setattr(d.subprocess, "run", forbidden)
        monkeypatch.setattr(d.subprocess, "Popen", forbidden)
        monkeypatch.setattr(socket.socket, "connect", forbidden)
        monkeypatch.syspath_prepend(str(ROOT))
        self.telemetry = []
        hooks = types.ModuleType("research.telemetry.lane_hooks")
        hooks.emit_daex = lambda name, cur, elapsed, now: self.telemetry.append(dict(cur))
        monkeypatch.setitem(sys.modules, "research.telemetry.lane_hooks", hooks)
        self.lane = {"chat": self.chat, "current": {
            "task": TASK, "file": "spec.md", "sent_at": time.time() - 120, "status": "active"}}
        self.state = {"lanes": {self.instance: self.lane}}
        self.machine = {self.instance: {"instanceId": self.instance, "state": "running"}}

    def page(self, events, seq=1):
        rows = [{"sessionId": self.chat, "sequence": i + 1, "event": e} for i, e in enumerate(events)]
        return {"parts": [{"seq": seq, "text": "".join(json.dumps(e) + "\n" for e in rows)}]}

    def cli(self, *args, **kwargs):
        self.calls.append(args)
        if args == ("cloud", "list"):
            return 0, json.dumps({"machines": list(self.machine.values())}), ""
        if args == ("chat", "status", self.chat):
            return 1, json.dumps({"sessionId": self.chat, "phase": "idle"}), ""
        if args == ("chat", "list", "--machine", self.name):
            return 0, "[]", ""
        if args[:3] == ("cloud", "chats", "read"):
            if self.error:
                return self.error
            if self.pages is not None:
                page = dict(self.pages.pop(0))
            else:
                page = self.page(self.events)
            page["chat"] = {"chatId": self.chat}
            return 0, json.dumps(page), ""
        raise AssertionError(f"Unexpected CLI call: {args}")

    def finish(self):
        self.d.check_lane(self.state, self.spec, self.machine)
        return self.lane["last_task"]

    def report(self, task=TASK):
        return self.tmp / "outputs" / task / "report.md"


@pytest.fixture
def env(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="daex247")
    return Env(tmp_path, monkeypatch)


def test_quick_finish_saves_streamed_report_and_marks_completed(env):
    last = env.finish()
    assert env.report().read_text() == REPORT
    assert last["status"] == "completed"
    assert last["report_path"] == str(env.report())
    assert env.lane["current"] is None
    assert env.lane.get("quick_finishes") == 0
    assert env.dispatched == [env.name]
    saved = json.loads(env.d.STATE.read_text())
    assert saved["lanes"][env.instance]["last_task"]["status"] == "completed"


def test_new_prompt_requests_complete_final_report(env):
    prompt = env.d.prompt_for(TASK, "# Test\nFocus: NBA.\n", False)
    assert f"DAEX REPORT RETURN {TASK}" in prompt
    assert f"\nBEGIN_DAEX_REPORT {TASK}\n" in prompt
    assert f"\nEND_DAEX_REPORT {TASK}\n" in prompt


def test_provider_failure_is_not_completed_and_logs_error(env, caplog):
    env.events = [
        *success(OLD, "old report\n"),
        start(),
        {"type": "error", "message": "Session was not created with authentication info or custom provider"},
        {"type": "done", "status": "failed"},
    ]
    last = env.finish()
    assert last["status"] == "missing_report"
    assert not env.report().exists()
    assert not env.report(OLD).exists()
    assert env.lane["cooldown_until"] > time.time()
    assert not env.dispatched
    assert not env.lane.get("pending_reports")
    errors = [r.message for r in caplog.records if r.levelno >= logging.ERROR]
    assert any("REPORT MISSING" in m and TASK in m and "authentication info" in m for m in errors)
    assert env.telemetry[-1]["status"] == "missing_report"


@pytest.mark.parametrize("tail", [
    [{"type": "text", "text": "Summary only.", "messageId": "x"}, DONE],
    [{"type": "text", "text": f"BEGIN_DAEX_REPORT {TASK}\npartial", "messageId": "x"}, DONE],
    [*final(task=OLD), DONE],
])
def test_missing_partial_or_wrong_task_report_is_refused(env, caplog, tail):
    env.events = [start(), *tail]
    last = env.finish()
    assert last["status"] == "missing_report"
    assert not env.report().exists()
    assert "REPORT MISSING" in caplog.text


def test_pagination_back_to_task_and_isolation_from_later_task(env):
    events = [*success(), *success("daex247_00043_next", "next report\n")]
    first = env.page(events[:3], 1)
    later = [{"sessionId": env.chat, "sequence": i + 4, "event": e} for i, e in enumerate(events[3:])]
    env.pages = [
        {"parts": [{"seq": 2, "text": "".join(json.dumps(e) + "\n" for e in later)}],
         "hasMore": True, "nextBefore": 2},
        {**first, "hasMore": True, "nextBefore": 1},
    ]
    assert env.finish()["status"] == "completed"
    assert env.report().read_text() == REPORT
    reads = [c for c in env.calls if c[:3] == ("cloud", "chats", "read")]
    assert reads == [
        ("cloud", "chats", "read", env.chat),
        ("cloud", "chats", "read", env.chat, "--before", "2"),
    ]


def test_recovers_legacy_generated_report_from_read_and_edits(env):
    path = f"outputs/{TASK}/report.md"
    patch = "diff --git a/report.md b/report.md\n--- a/report.md\n+++ b/report.md\n@@ -4,0 +5 @@\n+Added.\n"
    env.events = [
        start(),
        {"type": "command", "command": f"python3 outputs/{TASK}/analyze.py", "status": "running"},
        *read_report(),
        {"type": "file_change", "path": path, "kind": "modify", "diff": patch, "status": "completed"},
        {"type": "command", "command": f"git add -- {path} outputs/{TASK}/analyze.py", "status": "running"},
        *read_report("a,b\n1,2\n", name="variant_ledger.csv", item="r2"),
        DONE,
    ]
    assert env.finish()["status"] == "completed"
    assert env.report().read_text() == REPORT + "Added.\n"
    assert (env.report().parent / "variant_ledger.csv").read_text() == "a,b\n1,2\n"


def test_recovers_opencode_writes(env):
    path = f"outputs/{TASK}/report.md"
    env.events = [
        start(),
        {"type": "tool_call", "tool": "write", "args": {"path": path, "content": REPORT}, "itemId": "w"},
        {"type": "tool_result", "tool": "write", "status": "completed", "result": "ok", "itemId": "w"},
        {"type": "file_change", "path": path, "kind": "modify", "diff": f"OpenCode updated {path}",
         "status": "completed", "itemId": "notification"},
        DONE,
    ]
    assert env.finish()["status"] == "completed"
    assert env.report().read_text() == REPORT


@pytest.mark.parametrize("kind", ["bounded", "truncated", "stale"])
def test_legacy_incomplete_or_stale_content_is_not_saved(env, kind):
    path = f"outputs/{TASK}/report.md"
    if kind == "bounded":
        body = [*read_report("first line\n", view=[1, 90]), *read_report("third line\n", view=[3, 90], item="r2")]
    elif kind == "truncated":
        body = [{"type": "file_change", "path": path, "kind": "create", "status": "completed",
                 "diff": "diff --git a/x b/x\n@@ -1,0 +1,3 @@\n+first\n"}]
    else:
        body = [*read_report(), {"type": "command", "command": f"python3 outputs/{TASK}/analyze.py",
                                "status": "running"}]
    env.events = [start(), *body, DONE]
    assert env.finish()["status"] == "missing_report"
    assert not env.report().exists()


def test_existing_different_local_report_is_not_overwritten(env, caplog):
    env.report().parent.mkdir(parents=True)
    env.report().write_text("manually harvested\n")
    assert env.finish()["status"] == "missing_report"
    assert env.report().read_text() == "manually harvested\n"
    assert "not overwriting" in caplog.text


def test_delayed_transcript_is_retried_without_waking(env):
    env.events = [start()]
    assert env.finish()["status"] == "missing_report"
    env.events = success()
    env.calls.clear()
    env.d.reports().retry_pending(env.d._VIEW, env.state)
    assert env.lane["last_task"]["status"] == "completed"
    assert env.report().read_text() == REPORT
    assert not env.lane.get("pending_reports")
    assert env.calls == [("cloud", "chats", "read", env.chat)]


def test_timeout_retries_are_bounded(env, caplog):
    env.error = (124, "", "command timed out")
    assert env.finish()["status"] == "missing_report"
    for _ in range(5):
        env.d.reports().retry_pending(env.d._VIEW, env.state)
    assert env.lane["last_task"]["harvest"]["attempts"] == 3
    assert env.lane["last_task"]["status"] == "missing_report"
    assert not env.lane.get("pending_reports")
    assert "command timed out" in caplog.text


def test_key_cooldown_prevents_report_reads(env):
    env.lane["current"] = None
    env.lane["last_task"] = {"task": TASK, "file": "spec.md", "status": "active"}
    env.d.save_key_cooldowns({env.instance: {
        "name": env.name, "since": time.time(), "until": time.time() + 3600, "task": TASK}})
    before = env.d.key_cooldown_path().read_text()
    env.d.cycle(env.state)
    assert not any(c[:3] == ("cloud", "chats", "read") for c in env.calls)
    assert env.d.key_cooldown_path().read_text() == before


def test_upgrade_checks_previous_last_task_once(env, caplog):
    env.lane["current"] = None
    env.lane["last_task"] = {"task": TASK, "file": "spec.md", "status": "active"}
    env.lane["cooldown_until"] = time.time() + 3600
    env.d.cycle(env.state)
    env.d.cycle(env.state)
    assert env.report().read_text() == REPORT
    assert sum(c[:3] == ("cloud", "chats", "read") for c in env.calls) == 1


@pytest.fixture
def duet(tmp_path, monkeypatch):
    module = load("duet_dispatch_test", ROOT / "research/ops/duet_dispatch.py")
    monkeypatch.setattr(module, "BASE", tmp_path / "duet")

    def forbidden(*args, **kwargs):
        raise AssertionError("Duet local inbox must not use network or external commands")

    monkeypatch.setattr(module.d.subprocess, "run", forbidden)
    monkeypatch.setattr(module.d.subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    return module


def test_duet_local_dispatch_claim_and_collect(duet, tmp_path, caplog):
    brief = tmp_path / "brief.md"
    brief.write_text("# NBA brief\nFocus: NBA.\nResearch only.\n")
    dry = duet.dispatch(brief, dry_run=True)
    assert dry["status"] == "dry_run"
    assert not duet.BASE.exists()

    sent = duet.dispatch(brief)
    task = sent["id"]
    assert sent["status"] == "queued_local"
    assert sent["delivered_to_duet"] is False
    assert brief.exists()
    assert "# NBA brief" in Path(sent["path"]).read_text()
    assert duet.dispatch(brief)["status"] == "duplicate"

    assert duet.main(["send-direct", task]) == 2
    assert duet.main(["claim", task]) == 0
    assert duet.listing()["dispatched"] == [task]
    assert duet.main(["collect", task]) == 1
    assert "DUET REPORT MISSING" in caplog.text
    assert duet.listing()["dispatched"] == [task]

    returned = Path(sent["return_path"])
    returned.parent.mkdir(parents=True)
    returned.write_text(REPORT)
    assert duet.main(["collect", task]) == 0
    assert (duet.BASE / "outputs" / task / "report.md").read_text() == REPORT
    assert duet.listing() == {"queue": [], "dispatched": [], "completed": [task]}
    assert duet.collect(task)["status"] == "completed"
    returned.write_text("changed\n")
    assert duet.main(["collect", task]) == 1
    assert (duet.BASE / "outputs" / task / "report.md").read_text() == REPORT


def test_duet_rejects_invalid_inputs(duet, tmp_path):
    empty = tmp_path / "empty.md"
    empty.write_text("")
    with pytest.raises(ValueError):
        duet.dispatch(empty)
    db = tmp_path / "master.db"
    db.write_text("not a database")
    with pytest.raises(ValueError):
        duet.dispatch(db)
    with pytest.raises(ValueError):
        duet.claim("../outside")
