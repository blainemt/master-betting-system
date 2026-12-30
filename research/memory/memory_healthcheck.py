#!/usr/bin/env python3
"""Health check for the Blaine memory service on 127.0.0.1:8798 (Hybrid v5/v6).

Run every 5 minutes by cron. Calls GET /health with a short timeout. On failure:
  - makes sure the run_memory_service.sh restart loop is alive (starts it if not),
  - if the loop is alive but the service is hung, kills only the memory_service.py child so the loop restarts it,
  - waits for /health to recover,
  - appends every failure and restart to research/memory/memory_service_incidents.jsonl,
  - if the restart fails, or there are more than 3 restarts in the last hour, writes research/memory/ISSUES_ALERT.flag
    (no dedicated Issues-bot intake file exists in the repo; research/issues/box_health_local.jsonl is a health log).
Never touches :8787, :8799, forever2.sh, the recorder, stall_watchdog, or any protected DB.
"""
import json, os, signal, subprocess, sys, time, urllib.request
from datetime import datetime

REPO = "/workspace/master-betting"
MEM = os.path.join(REPO, "research/memory")
URL = os.environ.get("BLAINE_MEMORY_HEALTH_URL", "http://127.0.0.1:8798/health")
LOOP = os.path.join(MEM, "run_memory_service.sh")
PIDFILE = "/var/tmp/memory_bench/memory_service_loop.pid"
INCIDENTS = os.path.join(MEM, "memory_service_incidents.jsonl")
FLAG = os.path.join(MEM, "ISSUES_ALERT.flag")
LOCK = "/var/tmp/memory_bench/memory_healthcheck.lock"
TIMEOUT = 5.0
RECOVER_WAIT = 300.0  # cold start loads the embedding model; took ~165 s under heavy box load on Dec 30


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def health():
    try:
        with urllib.request.urlopen(URL, timeout=TIMEOUT) as r:
            body = json.loads(r.read().decode())
            return r.status == 200 and body.get("status") == "ok", body
    except Exception as e:
        return False, {"error": f"{type(e).__name__}: {e}"}


def log(event, **kw):
    row = {"ts": now(), "event": event, **kw}
    with open(INCIDENTS, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def loop_pid():
    try:
        pid = int(open(PIDFILE).read().strip())
        cmd = open(f"/proc/{pid}/cmdline", "rb").read().decode(errors="replace")
        if "run_memory_service.sh" in cmd:
            return pid
    except Exception:
        pass
    # fallback: scan /proc for the loop
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                cmd = open(f"/proc/{p}/cmdline", "rb").read().decode(errors="replace")
            except Exception:
                continue
            if "run_memory_service.sh" in cmd and "bash" in cmd:
                return int(p)
    return None


def service_pids():
    out = []
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                cmd = open(f"/proc/{p}/cmdline", "rb").read().decode(errors="replace")
            except Exception:
                continue
            if "research/memory/memory_service.py" in cmd and "python" in cmd:
                out.append(int(p))
    return out


def start_loop():
    subprocess.Popen(["setsid", "nohup", "bash", LOOP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, cwd=MEM, start_new_session=True)


def restarts_last_hour():
    n = 0
    cutoff = time.time() - 3600
    try:
        for line in open(INCIDENTS):
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("event") in ("restart_ok", "restart_failed"):
                try:
                    if datetime.fromisoformat(row["ts"]).timestamp() >= cutoff:
                        n += 1
                except Exception:
                    pass
    except FileNotFoundError:
        pass
    return n


def alert_issues(reason, detail):
    with open(FLAG, "a") as f:
        f.write(json.dumps({"ts": now(), "to": "Issues", "source": "memory_healthcheck", "service": URL,
                            "reason": reason, "detail": detail}, ensure_ascii=False) + "\n")


def main():
    import fcntl
    lf = open(LOCK, "w")
    try:
        fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another health check is running; skip")
        return 0
    ok, body = health()
    if ok:
        if "--verbose" in sys.argv:
            print("ok", json.dumps(body))
        return 0
    lp = loop_pid()
    sp = service_pids()
    log("health_fail", detail=body, loop_pid=lp, service_pids=sp)
    action = []
    if lp is None:
        start_loop()
        action.append("started_loop")
        time.sleep(3)
        if service_pids() == [] and loop_pid() is None:
            action.append("loop_start_failed")
    elif sp:
        # loop alive but service not answering: hung -> kill only memory_service.py; loop restarts it in 2s
        for p in sp:
            try:
                os.kill(p, signal.SIGKILL)
                action.append(f"killed_hung_service_{p}")
            except Exception as e:
                action.append(f"kill_failed_{p}:{e}")
    else:
        action.append("loop_alive_service_restarting")
    t0 = time.time()
    recovered = False
    while time.time() - t0 < RECOVER_WAIT:
        time.sleep(3)
        ok2, body2 = health()
        if ok2:
            recovered = True
            break
    if recovered:
        log("restart_ok", action=action, recover_sec=round(time.time() - t0, 1), health=body2)
    else:
        log("restart_failed", action=action, waited_sec=RECOVER_WAIT, detail=body2)
        alert_issues("memory service restart failed", {"action": action, "health": body2})
    n = restarts_last_hour()
    if n > 3:
        log("restart_storm", restarts_last_hour=n)
        alert_issues("more than 3 memory service restarts in the last hour", {"restarts_last_hour": n})
    print(json.dumps({"recovered": recovered, "action": action, "restarts_last_hour": n}))
    return 0 if recovered else 1


if __name__ == "__main__":
    sys.exit(main())
