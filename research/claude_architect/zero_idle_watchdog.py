#!/usr/bin/env python3
"""Zero-Idle Compute Watchdog ($0 local Python daemon).
Checks every 60 seconds that:
  1. Parallel Claude Architect workers (worker-id 2..TARGET_MAX_WORKER) are running whenever queued CLA-* jobs exist.
     Target scaled Dec 26 2026 for Claude Ultra ($200/mo) + 2x holiday usage: workers 2..8 (7 parallel + drain loop = 8).
     RAM guard: a missing worker is (re)started only if MemAvailable - WORKER_EST_MIB >= RAM_BUFFER_MIB (2.5 GiB),
     so the pool grows automatically toward the target as memory frees and never pushes the box under the buffer.
  2. (GB-149) The Claude queue is auto-replenished via auto_replenish.py whenever claimable briefs drop below 16.
  3. The Odds API multi-season historical backfill daemon is running whenever budget remains and status != completed.
Logs concise status lines to zero_idle_watchdog.log. Never touches live DBs, never pushes git, never prints secrets.
"""
import datetime as dt, json, os, subprocess, time
from pathlib import Path

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "claude_architect"
QUEUE = BASE / "queue.json"
ODDS_MANIFEST = REPO / "data" / "odds_api_historical" / "manifest.json"
LOG = BASE / "zero_idle_watchdog.log"
PT = dt.timezone(dt.timedelta(hours=-8))

MIN_WORKER = 2
TARGET_MAX_WORKER = int(os.environ.get("CLAUDE_TARGET_MAX_WORKER", "8"))  # workers 2..8
RAM_BUFFER_MIB = float(os.environ.get("CLAUDE_RAM_BUFFER_MIB", "2560"))      # keep >= 2.5 GiB available
WORKER_EST_MIB = float(os.environ.get("CLAUDE_WORKER_EST_MIB", "300"))       # claude ~220 MiB RSS + python parent + growth
CHECK_EVERY_S = 60

def now_pt():
    return dt.datetime.now(PT).strftime("%Y-%m-%d %H:%M:%S PT")

def log(msg: str):
    with open(LOG, "a") as f:
        f.write(f"[{now_pt()}] {msg}\n")

def pgrep(pattern: str) -> bool:
    r = subprocess.run(["pgrep", "-f", pattern], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0

def mem_available_mib() -> float:
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024.0
    except Exception:
        pass
    return 0.0

def read_queue_counts():
    try:
        q = json.loads(QUEUE.read_text())
        items = q.get("items", [])
        queued = sum(1 for x in items if x.get("status") in ("queued", "rate_limited"))
        in_prog = sum(1 for x in items if x.get("status") in ("in_progress", "running"))
        return queued, in_prog
    except Exception as e:
        log(f"queue read error: {e}")
        return 0, 0

REPLENISH = BASE / "auto_replenish.py"

def replenish_queue() -> str:
    """GB-149: keep claimable briefs >= 16 (refill to 24) from brief_backlog.json, then generated
    follow-up waves from the discovery catalogs, so the 8 Claude workers never sit idle on an empty queue."""
    if not REPLENISH.exists():
        return "missing"
    try:
        r = subprocess.run(["python3", str(REPLENISH)], capture_output=True, text=True, timeout=120, cwd=str(REPO))
        out = (r.stdout or "").strip().splitlines()
        last = out[-1] if out else ""
        if "added=" in last:
            added = last.split("added=")[1].split()[0]
            return f"added={added}" if added != "0" else "ok"
        return "ok" if r.returncode == 0 else f"rc={r.returncode}"
    except Exception as e:
        return f"error:{e}"

def check_once():
    refill = replenish_queue()
    queued, in_prog = read_queue_counts()
    restarted, held = [], []
    running = [w for w in range(MIN_WORKER, TARGET_MAX_WORKER + 1)
               if pgrep(f"run_claude_parallel.py --worker-id {w}( |$)")]
    if queued > 0:
        for wid in range(MIN_WORKER, TARGET_MAX_WORKER + 1):
            if wid in running:
                continue
            avail = mem_available_mib()
            if avail - WORKER_EST_MIB < RAM_BUFFER_MIB:
                held.append(f"w{wid}(avail={avail:.0f}MiB)")
                continue
            wlog = BASE / f"worker{wid}.log"
            subprocess.Popen(
                ["setsid", "-f", "nice", "-n", "10", "ionice", "-c2", "-n7",
                 "python3", str(BASE / "run_claude_parallel.py"), "--worker-id", str(wid)],
                stdout=open(wlog, "a"), stderr=subprocess.STDOUT, cwd=str(REPO)
            )
            restarted.append(f"claude_w{wid}")
            running.append(wid)
            time.sleep(8)  # let the new worker's claude process allocate before judging RAM again

    odds_status = "unknown"
    try:
        if ODDS_MANIFEST.exists():
            m = json.loads(ODDS_MANIFEST.read_text())
            odds_status = m.get("status", "unknown")
    except Exception:
        pass
    if odds_status not in ("completed", "budget_reached", "floor_reached") and not pgrep("harvest_historical_odds.py"):
        hlog = REPO / "research" / "odds_api_backfill" / "harvest.log"
        subprocess.Popen(
            ["setsid", "-f", "nice", "-n", "10", "ionice", "-c2", "-n7",
             "python3", str(REPO / "research" / "odds_api_backfill" / "harvest_historical_odds.py"),
             "--phases", "1,2,3", "--max-spend", "2400000", "--floor", "1500000"],
            stdout=open(hlog, "a"), stderr=subprocess.STDOUT, cwd=str(REPO)
        )
        restarted.append("odds_api_backfill")

    drain = "up" if pgrep("run_claude_architect.py --once") or pgrep("while true; do python3 /workspace/master-betting/research/claude_architect/run_claude_architect.py") else "down"
    log(f"health ok | claude queued={queued} in_prog={in_prog} | parallel_workers={sorted(running)} target=2..{TARGET_MAX_WORKER}"
        f" drain={drain} | mem_avail={mem_available_mib():.0f}MiB | odds_status={odds_status}"
        f" | restarted={restarted or 'none'} | ram_held={held or 'none'} | replenish={refill}")

if __name__ == "__main__":
    log(f"Zero-Idle Compute Watchdog started (target parallel workers 2..{TARGET_MAX_WORKER}, RAM buffer {RAM_BUFFER_MIB:.0f} MiB)")
    while True:
        try:
            check_once()
        except Exception as e:
            log(f"check_once error: {e}")
        time.sleep(CHECK_EVERY_S)
