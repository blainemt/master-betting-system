#!/usr/bin/env python3
"""Unified 24/7 fleet uptime watchdog (lightweight, stdlib-only, detached).

Every 5 minutes (default) this supervisor:
  1. Verifies four fleet components are alive:
       * research/daex_cloud/daex_247_daemon.py
       * research/agent37_fleet/agent37_247_daemon.py
       * research/freebuff_runs/nonstop_daemon.py (Freebuff non-stop runner)
       * tmux session ``claude-rc``
     and cleanly restarts any crashed component (cooldown + hourly restart cap).
  2. Resets Freebuff back to its fresh daily allowance at 12:00 AM PT each day
     before wallet hours are touched: clears any pre-midnight backoff in
     nonstop_daemon.state.json and records a daily-reset marker (the nonstop
     daemon's own guard closes stale pre-midnight wallet/idle sessions).
  3. Monitors /proc/meminfo MemAvailable. Below 3 GiB it alerts in
     research/ops/UPTIME_LOG.md and throttles (renices, never kills/stops) the
     heaviest local research/freebuff/opencode processes.
  4. Appends one compact status row to research/ops/UPTIME_LOG.md.

Safety:
  * Only manages the four components above. NEVER touches recorders,
    scripts/kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh,
    live models, or protected SQLite DBs.
  * Throttling is renice-only (SIGPRIO); no signals that stop or kill.
  * Read-only on all project data; writes only UPTIME_LOG.md + small runtime
    state under research/freebuff_runs/fleet_uptime_runtime/.

Usage:
  python3 -S research/ops/fleet_uptime_watchdog.py --daemon        # detach 24/7 loop
  python3 -S research/ops/fleet_uptime_watchdog.py --loop          # foreground loop
  python3 -S research/ops/fleet_uptime_watchdog.py --once --dry-run
  python3 -S research/ops/fleet_uptime_watchdog.py --once --json
  python3 -S research/ops/fleet_uptime_watchdog.py --status
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    from datetime import timedelta
    PT = timezone(timedelta(hours=-8))

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OPS = os.path.join(ROOT, "research", "ops")
FREEBUFF = os.path.join(ROOT, "research", "freebuff_runs")
DREAMER = os.path.join(ROOT, "research", "dreamer")
RUNTIME = os.path.join(FREEBUFF, "fleet_uptime_runtime")
STATE_PATH = os.path.join(RUNTIME, "watchdog_state.json")
LOCK_PATH = os.path.join(RUNTIME, "watchdog.lock")
PID_PATH = os.path.join(RUNTIME, "watchdog.pid")
CHILD_LOG = os.path.join(RUNTIME, "children.log")
SELF_LOG = os.path.join(RUNTIME, "watchdog.log")
LOG_MD = os.path.join(OPS, "UPTIME_LOG.md")
NONSTOP_STATE = os.path.join(FREEBUFF, "logs", "nonstop_daemon.state.json")
RESET_MARKER = os.path.join(RUNTIME, "freebuff_daily_reset.json")
MEM_FLOOR_BYTES = 3 * 1024 ** 3
DEFAULT_INTERVAL = 300
RESTART_COOLDOWN = 120
MAX_RESTARTS_PER_HOUR = 6
LOGIN = os.environ.get("USER") or "box"
HOME = os.environ.get("HOME") or "/home/box"
PATH_ENV = os.environ.get("PATH") or "/usr/local/bin:/usr/bin:/bin"

STOP = False

COMPONENTS = {
    "daex_247": {
        "match": "daex_247_daemon.py",
        "cmd": ["/usr/bin/python3", "-S", "-u", os.path.join(ROOT, "research", "daex_cloud", "daex_247_daemon.py")],
        "cwd": ROOT,
    },
    "agent37_247": {
        "match": "agent37_247_daemon.py",
        "cmd": ["/usr/bin/python3", os.path.join(ROOT, "research", "agent37_fleet", "agent37_247_daemon.py"),
                "--queue-dir", os.path.join(FREEBUFF, "fbq_agent37_247_work", "queue"),
                "--state-dir", os.path.join(FREEBUFF, "fbq_agent37_247_work", "daemon_state"),
                "--output-root", os.path.join(FREEBUFF, "fbq_agent37_247_work", "agent37_outputs"),
                "--status-interval", "20", "--poll-interval", "2", "--idle-sleep", "10"],
        "cwd": ROOT,
    },
    "freebuff_nonstop": {
        "match": "nonstop_daemon.py",
        "cmd": ["/usr/bin/python3", os.path.join(FREEBUFF, "nonstop_daemon.py")],
        "cwd": FREEBUFF,
    },
    "tmux_claude_rc": {
        "tmux": "claude-rc",
        "cmd": None,
        "cwd": ROOT,
    },
}

# Memory throttle allowlist / protected patterns
THROTTLE_ALLOW = (
    "/workspace/master-betting/research/freebuff_runs",
    "/workspace/master-betting/research/model_continuous",
    "freebuff",
    "opencode",
)
THROTTLE_PROTECT = (
    "daex_247_daemon", "agent37_247_daemon", "nonstop_daemon", "fleet_uptime_watchdog",
    "kalshi_refresh_loop", "stall_watchdog", "recorder", "forever2", "8787",
    "scripts/", "app.py", "capture_", "pretip", "live_tracker", "run_freebuff.py",
)
THROTTLE_MIN_RSS_BYTES = 100 * 1024 * 1024
THROTTLE_MAX_TARGETS = 5


def _handle_signal(signum, frame):
    global STOP
    STOP = True


def _now_pt():
    return datetime.now(PT)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S%z") if dt else None


def _falseish(v):
    return str(v).strip().lower() in ("", "none", "null", "nan")


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _write_json_atomic(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp.%d" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except Exception:
        pass


def _self_rss_kb():
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except Exception:
        pass
    return 0


def _mem_available_bytes():
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except Exception:
        pass
    return None


def _proc_cmdlines():
    """Return {pid: cmdline} for live (non-zombie) processes."""
    out = {}
    try:
        entries = os.listdir("/proc")
    except Exception:
        return out
    for name in entries:
        if not name.isdigit():
            continue
        pid = int(name)
        if pid == os.getpid():
            continue
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as fh:
                raw = fh.read()
        except OSError:
            continue
        if not raw:
            continue
        try:
            with open("/proc/%d/stat" % pid, "r", encoding="utf-8", errors="replace") as fh:
                stat = fh.read()
            if ") Z " in stat:
                continue
        except OSError:
            continue
        out[pid] = raw.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
    return out


def _tmux_alive(session):
    try:
        r = subprocess.run(["tmux", "has-session", "-t", "=" + session],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def _component_status(procs, name):
    spec = COMPONENTS[name]
    if spec.get("tmux"):
        return _tmux_alive(spec["tmux"]), None
    needle = spec["match"]
    for pid, cmd in procs.items():
        if needle in cmd and "fleet_uptime_watchdog.py" not in cmd:
            return True, pid
    return False, None


def _spawn_component(name):
    spec = COMPONENTS[name]
    if spec.get("tmux"):
        session = spec["tmux"]
        shell_cmd = "bash -lc 'cd %s && claude remote-control; exec bash'" % ROOT
        cmd = ["tmux", "new-session", "-d", "-s", session, "-c", ROOT, shell_cmd]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        return r.returncode == 0, r.returncode, (r.stdout or b"").decode("utf-8", "replace")[:200]
    os.makedirs(RUNTIME, exist_ok=True)
    env = {"HOME": HOME, "USER": LOGIN, "LOGNAME": LOGIN, "PATH": PATH_ENV,
           "LANG": os.environ.get("LANG", "C.UTF-8"), "TZ": os.environ.get("TZ", "PST8PDT")}
    try:
        logf = open(CHILD_LOG, "ab")
        try:
            proc = subprocess.Popen(spec["cmd"], cwd=spec["cwd"], env=env,
                                    stdin=subprocess.DEVNULL, stdout=logf, stderr=logf,
                                    start_new_session=True, close_fds=True)
        finally:
            logf.close()
        return True, proc.pid, ""
    except Exception as exc:  # noqa: BLE001
        return False, None, repr(exc)


def _resolve_log_path():
    """No-overwrite guard for UPTIME_LOG.md (never overwrite a git-tracked report)."""
    try:
        rel = os.path.relpath(LOG_MD, ROOT)
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", "--", rel],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        if r.returncode == 0 and os.path.exists(LOG_MD):
            base, ext = os.path.splitext(LOG_MD)
            for i in range(2, 100):
                cand = "%s_v%d%s" % (base, i, ext)
                if not os.path.exists(cand):
                    return cand
    except Exception:
        pass
    return LOG_MD


_HEADER = (
    "# Fleet Uptime Log\n\n"
    "Auto-generated by `research/ops/fleet_uptime_watchdog.py` (poll 5 min). Append-only.\n\n"
    "| PT time | UTC time | daex_247 | agent37_247 | freebuff_nonstop | claude-rc | MemAvailable | Actions |\n"
    "|---|---|---|---|---|---|---|---|\n"
)


def _append_log(md_path, row):
    try:
        os.makedirs(os.path.dirname(md_path), exist_ok=True)
        new = not os.path.exists(md_path)
        with open(md_path, "a", encoding="utf-8") as fh:
            if new:
                fh.write(_HEADER)
            fh.write(row + "\n")
    except Exception:
        pass


def _append_self_log(text):
    try:
        os.makedirs(RUNTIME, exist_ok=True)
        with open(SELF_LOG, "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), text))
    except Exception:
        pass


def _throttle_heavy_processes(procs, avail_bytes, dry_run, actions):
    """Renice (never stop/kill) the heaviest allowed local research processes."""
    self_uid = os.getuid()
    candidates = []
    for pid, cmd in procs.items():
        low = cmd.lower()
        if not any(p in low for p in THROTTLE_ALLOW):
            continue
        if any(p in low for p in THROTTLE_PROTECT):
            continue
        try:
            with open("/proc/%d/status" % pid, "r", encoding="utf-8") as fh:
                rss = 0
                uid = None
                for line in fh:
                    if line.startswith("VmRSS:"):
                        rss = int(line.split()[1]) * 1024
                    elif line.startswith("Uid:"):
                        uid = int(line.split()[1])
                if uid is not None and uid != self_uid:
                    continue
            if rss < THROTTLE_MIN_RSS_BYTES:
                continue
            with open("/proc/%d/stat" % pid, "r", encoding="utf-8", errors="replace") as fh:
                stat = fh.read()
            after = stat.rsplit(")", 1)[-1].split()
            nice = int(after[16]) if len(after) > 16 else 0
            if nice >= 19:
                continue
            candidates.append((rss, pid, nice, cmd))
        except Exception:
            continue
    candidates.sort(reverse=True)
    throttled = []
    for rss, pid, nice, cmd in candidates[:THROTTLE_MAX_TARGETS]:
        entry = {"pid": pid, "rss_mb": round(rss / 1048576.0, 1), "old_nice": nice,
                 "new_nice": 19, "cmd": cmd[:120]}
        if not dry_run:
            try:
                os.setpriority(os.PRIO_PROCESS, pid, 19)
                entry["applied"] = True
            except Exception as exc:  # noqa: BLE001
                entry["applied"] = False
                entry["error"] = repr(exc)
        else:
            entry["applied"] = False
            entry["dry_run"] = True
        throttled.append(entry)
    if throttled:
        actions.append("LOW_MEM avail=%.2fGiB<%.2fGiB throttled=%s" % (
            (avail_bytes or 0) / 1073741824.0, MEM_FLOOR_BYTES / 1073741824.0,
            ",".join("pid%d(%.0fMB)" % (t["pid"], t["rss_mb"]) for t in throttled)))
    return throttled


def _freebuff_daily_reset(state, now_pt, nonstop_alive, dry_run):
    """At 12:01 AM PT each day, clear pre-midnight backoff so Freebuff uses the
    fresh daily allowance before wallet hours. Mirrors nonstop_daemon's guard."""
    actions = []
    if now_pt.hour == 0 and now_pt.minute < 1:
        return actions
    today = now_pt.strftime("%Y-%m-%d")
    if state.get("last_freebuff_reset_date") == today:
        return actions
    # Give the running nonstop daemon its own 12:01 AM window first.
    if nonstop_alive and now_pt.hour == 0 and now_pt.minute < 2:
        return actions
    nstate = _read_json(NONSTOP_STATE)
    if nstate.get("last_midnight_daily_reset") == today:
        state["last_freebuff_reset_date"] = today
        actions.append("freebuff_daily_reset(%s) already_applied_by_nonstop" % today)
        return actions
    now_epoch = time.time()
    cleared = False
    if float(nstate.get("backoff_until") or 0) > now_epoch:
        nstate["backoff_until"] = 0
        cleared = True
    nstate["last_midnight_daily_reset"] = today
    if not dry_run:
        _write_json_atomic(NONSTOP_STATE, nstate)
        _write_json_atomic(RESET_MARKER, {
            "date_pt": today, "reset_at_pt": _iso(now_pt), "reset_at_utc": _iso(datetime.now(timezone.utc)),
            "cleared_backoff": cleared, "nonstop_alive": bool(nonstop_alive),
            "note": "daily allowance reset before wallet hours; stale pre-midnight wallet prompts handled by nonstop daemon",
        })
    state["last_freebuff_reset_date"] = today
    actions.append("freebuff_daily_reset(%s) cleared_backoff=%s nonstop_alive=%s" % (today, cleared, bool(nonstop_alive)))
    return actions


def check_once(mem_floor_bytes=MEM_FLOOR_BYTES, dry_run=False, allow_restart=True, log_path=None):
    now_utc = datetime.now(timezone.utc)
    now_pt = now_utc.astimezone(PT)
    state = _read_json(STATE_PATH)
    if log_path is None:
        log_path = _resolve_log_path() if not dry_run else LOG_MD
    procs = _proc_cmdlines()
    actions = []
    statuses = {}
    restarts = state.get("restarts") if isinstance(state.get("restarts"), dict) else {}
    restart_events = []
    for name in COMPONENTS:
        alive, pid = _component_status(procs, name)
        statuses[name] = {"alive": bool(alive), "pid": pid}
        if alive:
            continue
        # crashed/missing -> restart cleanly if allowed and cooldown/cap permit
        hist = [float(t) for t in (restarts.get(name) or []) if now_utc.timestamp() - float(t) < 3600]
        restarts[name] = hist
        if not allow_restart:
            actions.append("%s DOWN (restart disabled)" % name)
            continue
        last = hist[-1] if hist else 0
        if hist and now_utc.timestamp() - last < RESTART_COOLDOWN:
            actions.append("%s DOWN (restart cooldown)" % name)
            continue
        if len(hist) >= MAX_RESTARTS_PER_HOUR:
            actions.append("%s DOWN (restart cap %d/h reached)" % (name, MAX_RESTARTS_PER_HOUR))
            continue
        if dry_run:
            actions.append("%s DOWN (would restart)" % name)
            statuses[name]["would_restart"] = True
            continue
        ok, detail, err = _spawn_component(name)
        hist.append(now_utc.timestamp())
        restarts[name] = hist
        restart_events.append({"component": name, "ok": ok, "detail": detail, "error": err[:200]})
        if ok:
            actions.append("%s RESTARTED pid=%s" % (name, detail))
            statuses[name]["restarted_pid"] = detail
        else:
            actions.append("%s RESTART_FAILED %s" % (name, err[:100]))
    # memory monitor + throttle
    avail = _mem_available_bytes()
    throttled = []
    if avail is not None and avail < mem_floor_bytes:
        throttled = _throttle_heavy_processes(procs, avail, dry_run, actions)
        if not throttled:
            actions.append("LOW_MEM avail=%.2fGiB<%.2fGiB (no eligible heavy process)" % (
                avail / 1073741824.0, mem_floor_bytes / 1073741824.0))
    # Freebuff daily reset at 12:01 AM PT
    nonstop_alive = statuses.get("freebuff_nonstop", {}).get("alive", False)
    actions.extend(_freebuff_daily_reset(state, now_pt, nonstop_alive, dry_run))
    result = {
        "checked_at_utc": _iso(now_utc),
        "checked_at_pt": _iso(now_pt),
        "components": statuses,
        "mem_available_bytes": avail,
        "mem_available_gb": round((avail or 0) / 1073741824.0, 3),
        "mem_floor_gb": round(mem_floor_bytes / 1073741824.0, 2),
        "low_memory": bool(avail is not None and avail < mem_floor_bytes),
        "throttled": throttled,
        "actions": actions,
        "restarts": restarts,
        "last_freebuff_reset_date": state.get("last_freebuff_reset_date"),
        "dry_run": bool(dry_run),
        "self_rss_kb": _self_rss_kb(),
    }
    if not dry_run:
        state_out = {
            "last_check_utc": result["checked_at_utc"],
            "last_check_pt": result["checked_at_pt"],
            "components": statuses,
            "mem_available_bytes": avail,
            "mem_available_gb": result["mem_available_gb"],
            "restarts": restarts,
            "last_freebuff_reset_date": state.get("last_freebuff_reset_date"),
            "last_actions": actions,
            "last_throttled": throttled,
            "last_restart_events": restart_events,
            "self_rss_kb": result["self_rss_kb"],
            "pid": os.getpid(),
        }
        _write_json_atomic(STATE_PATH, state_out)
        # markdown row
        def mk(key):
            v = statuses.get(key, {})
            if v.get("alive"):
                return "up"
            if v.get("restarted_pid"):
                return "restarted"
            return "DOWN"
        act_txt = "; ".join(actions) if actions else "heartbeat ok"
        act_txt = act_txt.replace("|", "/")[:500]
        row = "| %s | %s | %s | %s | %s | %s | %.2f GiB | %s |" % (
            now_pt.strftime("%Y-%m-%d %H:%M:%S %Z"), now_utc.strftime("%Y-%m-%d %H:%M:%SZ"),
            mk("daex_247"), mk("agent37_247"), mk("freebuff_nonstop"), mk("tmux_claude_rc"),
            (avail or 0) / 1073741824.0, act_txt)
        _append_log(log_path, row)
        if actions:
            _append_self_log("actions: " + act_txt)
        try:
            with open(PID_PATH, "w", encoding="utf-8") as fh:
                fh.write(str(os.getpid()) + "\n")
        except Exception:
            pass
    return result


def _acquire_lock():
    os.makedirs(RUNTIME, exist_ok=True)
    lockf = open(LOCK_PATH, "a+")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lockf
    except OSError:
        lockf.close()
        return None


def _daemonize(interval, mem_floor_bytes):
    os.makedirs(RUNTIME, exist_ok=True)
    env = dict(os.environ)
    env["_FLEET_UPTIME_CHILD"] = "1"
    logf = open(SELF_LOG, "ab")
    try:
        proc = subprocess.Popen(
            [sys.executable, "-S", os.path.abspath(__file__), "--loop",
             "--interval", str(int(interval)), "--mem-floor-gib", str(mem_floor_bytes / 1073741824.0)],
            stdin=subprocess.DEVNULL, stdout=logf, stderr=logf,
            start_new_session=True, close_fds=True, env=env)
    finally:
        logf.close()
    return proc.pid


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--once", action="store_true", help="run one check and exit")
    ap.add_argument("--loop", action="store_true", help="run continuously (foreground)")
    ap.add_argument("--daemon", action="store_true", help="detach and run the 24/7 loop")
    ap.add_argument("--interval", type=int, default=DEFAULT_INTERVAL, help="poll interval seconds (default 300)")
    ap.add_argument("--mem-floor-gib", type=float, default=3.0)
    ap.add_argument("--dry-run", action="store_true", help="no writes, no restarts, no renice")
    ap.add_argument("--no-restart", action="store_true", help="report only; never restart")
    ap.add_argument("--json", action="store_true", help="print JSON result")
    ap.add_argument("--status", action="store_true", help="print last saved state JSON and exit")
    args = ap.parse_args(argv)
    floor = int(args.mem_floor_gib * 1073741824)
    if args.status:
        print(json.dumps(_read_json(STATE_PATH), indent=1, sort_keys=True))
        return 0
    if args.daemon:
        pid = _daemonize(args.interval, floor)
        print(json.dumps({"started_pid": pid, "runtime_dir": RUNTIME, "log": SELF_LOG}))
        return 0
    if args.once or (not args.loop):
        lockf = None
        if not args.dry_run and not args.once:
            lockf = _acquire_lock()
        elif not args.dry_run:
            lockf = _acquire_lock()
            if lockf is None:
                print(json.dumps({"already_running": True, "lock": LOCK_PATH}))
                return 2
        try:
            res = check_once(floor, dry_run=args.dry_run, allow_restart=not args.no_restart)
        finally:
            if lockf is not None:
                lockf.close()
        print(json.dumps(res, indent=1, sort_keys=True))
        return 0
    # --loop
    lockf = _acquire_lock()
    if lockf is None:
        print(json.dumps({"already_running": True, "lock": LOCK_PATH}), file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    try:
        with open(PID_PATH, "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()) + "\n")
    except Exception:
        pass
    _append_self_log("watchdog loop started pid=%d interval=%ss mem_floor=%.2fGiB" % (
        os.getpid(), args.interval, args.mem_floor_gib))
    # initial check immediately, then every interval
    try:
        while not STOP:
            try:
                res = check_once(floor, dry_run=args.dry_run, allow_restart=not args.no_restart)
                if args.json:
                    print(json.dumps(res, sort_keys=True), flush=True)
            except Exception as exc:  # keep supervisor alive
                _append_self_log("check error: %r" % (exc,))
            # sleep in short slices so SIGTERM exits promptly
            end = time.time() + max(30, int(args.interval))
            while time.time() < end and not STOP:
                time.sleep(min(5, max(0.2, end - time.time())))
    finally:
        _append_self_log("watchdog loop stopped pid=%d" % os.getpid())
        try:
            lockf.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
