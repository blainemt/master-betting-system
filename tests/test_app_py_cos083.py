"""CoS-083(b) / QA-1356 / QA-0750: app.py pick-log grader gaps, slog lock drops, client-disconnect tracebacks.

app.py is the live :8787 server and is never edited here. These tests copy app.py into a
temporary directory, apply research/bugs/app_py_grader_lock_cos083.patch to the copy, and
load both the unpatched and patched copies as separate modules. All SQLite files are
tmp_path databases; master.db is never opened.
"""
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "research" / "bugs" / "app_py_grader_lock_cos083.patch"
BOX_CACHE = ROOT / "data" / "raw" / "grading" / "espn_nfl_401873140.json"
EVENT = {"event_id": "401873140", "league": "nfl", "completed": 1, "home_score": 13, "away_score": 17,
         "status": "Final", "home": "Philadelphia Eagles", "away": "Houston Texans"}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("cos083_app")
    data = tmp / "data"
    (data / "raw" / "grading").mkdir(parents=True)
    if BOX_CACHE.exists():
        shutil.copy(BOX_CACHE, data / "raw" / "grading" / BOX_CACHE.name)
    os.environ["SCHEDULER"] = "0"
    os.environ["MB_DATA_DIR"] = str(data)
    os.environ["MB_DB"] = str(data / "master.db")
    os.environ["MB_OPS_DIR"] = str(tmp / "ops")
    sys.path.insert(0, str(ROOT))
    base_dir = tmp / "base"
    base_dir.mkdir()
    patched_dir = tmp / "patched"
    patched_dir.mkdir()
    shutil.copy(ROOT / "app.py", base_dir / "app.py")
    shutil.copy(ROOT / "app.py", patched_dir / "app.py")
    already_applied = subprocess.run(
        ["git", "apply", "--check", "-R", str(PATCH)], cwd=ROOT, capture_output=True
    ).returncode == 0
    if already_applied:
        subprocess.run(["git", "apply", "-R", str(PATCH)], cwd=base_dir, check=True)
    else:
        subprocess.run(["git", "apply", str(PATCH)], cwd=patched_dir, check=True)
    mods = {"base": _load(base_dir / "app.py", "app_cos083_base"), "patched": _load(patched_dir / "app.py", "app_cos083_patched")}
    for name, mod in (("app_cos083_base", mods["base"]), ("app_cos083_patched", mods["patched"])):
        sys.modules[name] = mod  # do_GET resolves sys.modules[__name__]
    return mods


def _box():
    if not BOX_CACHE.exists():
        pytest.skip("cached HOU@PHI ESPN box not present")
    return json.loads(BOX_CACHE.read_text())


def _seed(mod):
    mod._box["401873140"] = _box()


def pick(market, selection, line, player=None, venue="Dabble"):
    return {"manual_result": None, "market": market, "selection": selection, "line": line,
            "player": player, "venue": venue}


def test_patch_applies_cleanly_to_live_app():
    r_fwd = subprocess.run(["git", "apply", "--check", str(PATCH)], cwd=ROOT, capture_output=True, text=True)
    r_rev = subprocess.run(["git", "apply", "--check", "-R", str(PATCH)], cwd=ROOT, capture_output=True, text=True)
    assert r_fwd.returncode == 0 or r_rev.returncode == 0, f"fwd: {r_fwd.stderr}\nrev: {r_rev.stderr}"


def test_hou_phi_score_markets_grade_in_both(apps):
    for mod in apps.values():
        assert mod.grade(pick("ML", "away", None, venue="Kalshi"), EVENT) == "win"      # HOU 17, PHI 13
        assert mod.grade(pick("SPREAD", "home", 3.5, venue="Kalshi"), EVENT) == "loss"
        assert mod.grade(pick("TOTAL", "over", 30.5, venue="Kalshi"), EVENT) == "loss"


def test_hou_phi_pass_tds_and_attempts_before_after(apps):
    base, patched = apps["base"], apps["patched"]
    _seed(base); _seed(patched)
    rows = [
        (pick("PROP:player_pass_tds", "under", 1.5, "C.J. Stroud"), "loss"),   # Stroud 2 TD
        (pick("PROP:player_pass_tds", "over", 0.5, "Tanner McKee"), "loss"),   # McKee 0 TD
        (pick("PROP:player_pass_attempts", "under", 32.5, "C.J. Stroud"), "win"),  # 16/28 -> 28
        (pick("PROP:player_pass_attempts", "over", 30.5, "Tanner McKee"), "loss"),  # 14/26 -> 26
        (pick("PROP:player_pass_attempts", "under", 32.5, "Tanner McKee"), "win"),
    ]
    for row, _ in rows:
        assert base.grade(row, EVENT) is None, "documents the pre-patch gap"
    for row, want in rows:
        assert patched.grade(row, EVENT) == want
    assert patched.box_stat(EVENT, "C.J. Stroud", "player_pass_attempts") == 28
    assert patched.box_stat(EVENT, "Tanner McKee", "player_pass_attempts") == 26
    assert patched.box_stat(EVENT, "Nobody Here", "player_pass_attempts") is None
    # Existing mappings unchanged.
    assert patched.box_stat(EVENT, "C.J. Stroud", "player_pass_yds") == base.box_stat(EVENT, "C.J. Stroud", "player_pass_yds") == 114


def test_unsupported_nfl_markets_stay_unresolved(apps):
    patched = apps["patched"]
    _seed(patched)
    # Wrong-sport / undefined NFL markets are not guessed.
    assert patched.grade(pick("PROP:player_assists", "under", 2.5, "Andrew Mukuba"), EVENT) is None
    assert patched.grade(pick("PROP:player_goals", "under", 1.5, "Jake Elliott"), EVENT) is None
    assert patched.grade(pick("PROP:player_points", "under", 6.5, "Dallas Goedert"), EVENT) is None
    # Absent player on a supported market stays unresolved (no inferred zero / DNP).
    assert patched.grade(pick("PROP:player_reception_yds", "over", 29.5, "Tank Dell"), EVENT) is None


def _make_db(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE sched_log(id INTEGER PRIMARY KEY, at TEXT, job TEXT, detail TEXT)")
    c.execute("PRAGMA journal_mode=WAL")
    c.commit(); c.close()


def test_slog_retries_when_lock_released(apps, tmp_path, monkeypatch):
    patched = apps["patched"]
    dbp = tmp_path / "slog.db"
    _make_db(dbp)
    monkeypatch.setattr(patched, "DB", str(dbp))
    monkeypatch.setattr(patched, "SLOG_LOCK_ATTEMPTS", 4)
    real_db = patched.db
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] <= 2:
            raise sqlite3.OperationalError("database is locked")
        return real_db()

    monkeypatch.setattr(patched, "db", flaky)
    monkeypatch.setattr(patched.time, "sleep", lambda s: None)
    assert patched.slog("pregame-tick", "completed pregame pass") is True
    assert calls["n"] == 3
    c = sqlite3.connect(dbp)
    assert c.execute("SELECT job, detail FROM sched_log").fetchall() == [("pregame-tick", "completed pregame pass")]
    c.close()


def test_slog_real_lock_holder_then_release(apps, tmp_path, monkeypatch):
    patched = apps["patched"]
    dbp = tmp_path / "slog2.db"
    _make_db(dbp)
    monkeypatch.setattr(patched, "DB", str(dbp))
    ready = threading.Event()
    release = threading.Event()

    def hold():
        holder = sqlite3.connect(dbp, timeout=0.1, isolation_level=None)
        holder.execute("BEGIN IMMEDIATE")
        holder.execute("INSERT INTO sched_log(at,job,detail) VALUES('x','holder','h')")
        ready.set()
        release.wait(5)
        holder.execute("COMMIT")
        holder.close()

    t = threading.Thread(target=hold)
    t.start()
    assert ready.wait(5)
    release.set()  # writer commits shortly after slog starts waiting
    # Shrink the per-connection busy wait so the first attempt fails fast.
    real_connect = sqlite3.connect

    def short_db():
        from sqlite_support import ClosingConnection
        c = real_connect(str(dbp), timeout=0.05, factory=ClosingConnection)
        c.row_factory = sqlite3.Row
        return c

    monkeypatch.setattr(patched, "db", short_db)
    try:
        assert patched.slog("tick", "completed bulk tick 1") is True
    finally:
        release.set()
        t.join()
    c = sqlite3.connect(dbp)
    jobs = [r[0] for r in c.execute("SELECT job FROM sched_log ORDER BY id")]
    c.close()
    assert jobs == ["holder", "tick"]


def test_slog_gives_up_without_raising(apps, tmp_path, monkeypatch):
    for name in ("base", "patched"):
        mod = apps[name]
        logged = []
        monkeypatch.setattr(mod, "ops_error", lambda *a: logged.append(a))

        def locked():
            raise sqlite3.OperationalError("database is locked")

        monkeypatch.setattr(mod, "db", locked)
        monkeypatch.setattr(mod.time, "sleep", lambda s: None)
        assert mod.slog("pregame-tick", "completed pregame pass") is False
        assert logged and "sched_log:pregame-tick" in logged[0][1]


class _BrokenWriter:
    def __init__(self, exc):
        self.exc = exc

    def write(self, b):
        raise self.exc


def _handler(mod, exc):
    h = mod.H.__new__(mod.H)
    h.wfile = _BrokenWriter(exc)
    h.close_connection = False
    h.send_response = lambda code: None
    h.send_header = lambda k, v: None
    h.end_headers = lambda: None
    return h


class _Headers(dict):
    def get(self, k, default=None):
        return dict.get(self, k, default)


def _get_handler(mod, path, exc):
    import io
    h = mod.H.__new__(mod.H)
    h.wfile = _BrokenWriter(exc)
    h.rfile = io.BytesIO(b"")
    h.close_connection = False
    h.path = path
    h.headers = _Headers()
    h.request_version = "HTTP/1.1"
    h.command = "GET"
    h.send_response = lambda code: None
    h.send_header = lambda k, v: None
    h.end_headers = lambda: None
    return h


class _DisconnectOnHome(Exception):
    pass


def test_do_GET_client_disconnect_before_patch_escapes(apps, monkeypatch):
    """Documents the QA-0750 traceback: a disconnect while rendering escapes do_GET and the 500 send fails too."""
    base = apps["base"]
    import ui_home

    def boom(*a, **k):
        raise BrokenPipeError(32, "Broken pipe")

    monkeypatch.setattr(ui_home, "render", boom)
    h = _get_handler(base, "/", BrokenPipeError(32, "Broken pipe"))
    with pytest.raises(BrokenPipeError):
        h.do_GET()


def test_do_GET_client_disconnect_after_patch_is_quiet(apps, monkeypatch, capsys):
    patched = apps["patched"]
    import ui_home

    def boom(*a, **k):
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(ui_home, "render", boom)
    h = _get_handler(patched, "/", BrokenPipeError(32, "Broken pipe"))
    assert h.do_GET() is None
    assert h.close_connection is True
    assert "Traceback" not in capsys.readouterr().err


class _OkWriter:
    def __init__(self):
        self.data = b""

    def write(self, b):
        self.data += b


def test_do_GET_real_errors_still_500(apps, monkeypatch):
    patched = apps["patched"]
    import ui_home

    def boom(*a, **k):
        raise ValueError("render failed")

    monkeypatch.setattr(ui_home, "render", boom)
    h = _get_handler(patched, "/", BrokenPipeError())
    h.wfile = _OkWriter()
    h.do_GET()
    assert b"render failed" in h.wfile.data


