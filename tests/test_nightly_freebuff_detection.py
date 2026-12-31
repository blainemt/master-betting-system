import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load():
    spec = importlib.util.spec_from_file_location("nightly_fleet_supervisor", ROOT / "research/ops/fleet_supervisor.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def entry(fs):
    _, daemons, _, _ = fs.load_manifest()
    return dict(next(x for x in daemons if x["name"] == "freebuff_nonstop_daemon"))


def test_freebuff_relative_launch_detected(tmp_path, monkeypatch):
    fs = load()
    d = entry(fs)
    assert d["pidfile"] == "research/freebuff_runs/logs/nonstop_daemon.pid"
    script = tmp_path / "nonstop_daemon.py"
    script.write_text("import time; time.sleep(30)")
    proc = subprocess.Popen([sys.executable, "nonstop_daemon.py"], cwd=tmp_path)
    try:
        # Use a directory whose registered path matches the process cwd.
        monkeypatch.setattr(fs.os, "readlink", lambda p: str(ROOT / "research/freebuff_runs"))
        pf = tmp_path / "pid"
        pf.write_text(str(proc.pid))
        d["pidfile"] = str(pf)
        monkeypatch.setattr(fs, "proc_table", lambda refresh=False: [(proc.pid, sys.executable + " nonstop_daemon.py")])
        assert fs.find_pids(d) == [proc.pid]
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_freebuff_full_path_detected(monkeypatch):
    fs = load()
    d = entry(fs)
    monkeypatch.setattr(fs, "proc_table", lambda refresh=False: [(12345, "python3 /workspace/master-betting/research/freebuff_runs/nonstop_daemon.py")])
    assert fs.find_pids(d) == [12345]
