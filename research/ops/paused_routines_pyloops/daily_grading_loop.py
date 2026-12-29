#!/usr/bin/env python3
"""Zero-Grok daily grading loop (replaces the deterministic grading part of the paused
"Daily pick grading and model iteration" routine). Runs research/forward_tracker/grader.py once per
PT day at/after 10:00 AM PT (catch-up run done Dec 28 2026 07:39 AM PT). Paper grading only; no SQLite DBs.
Log rotated at 500 KB. Start under daily_grading_supervisor.sh."""
import fcntl, os, subprocess, time
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = "/workspace/master-betting"
D = os.path.join(ROOT, "research/ops/paused_routines_pyloops")
LOG = os.path.join(D, "daily_grading.log")
STATE = os.path.join(D, "daily_grading_state.txt")


def log(m):
    if os.path.exists(LOG) and os.path.getsize(LOG) > 500_000:
        os.replace(LOG, LOG + ".1")
    with open(LOG, "a") as f:
        f.write(f"{datetime.now(PT).strftime('%Y-%m-%d %H:%M:%S %Z')} {m}\n")


def mem_gib():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable:"):
            return int(l.split()[1]) / 1048576
    return 0


def main():
    lf = open(os.path.join(D, "daily_grading.lock"), "w")
    try:
        fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    open(os.path.join(D, "daily_grading.pid"), "w").write(str(os.getpid()))
    # catch-up already ran at 07:39 PT today
    if not os.path.exists(STATE):
        open(STATE, "w").write(datetime.now(PT).strftime("%Y-%m-%d"))
    log(f"loop start pid={os.getpid()}")
    while True:
        try:
            now = datetime.now(PT)
            today = now.strftime("%Y-%m-%d")
            last = open(STATE).read().strip() if os.path.exists(STATE) else ""
            if now.hour >= 10 and last != today:
                if mem_gib() < 3.2:
                    log(f"skip: MemAvailable {mem_gib():.2f} GiB < 3.2")
                else:
                    t0 = time.time()
                    p = subprocess.run(["nice", "-n", "15", "timeout", "1800", "python3", "research/forward_tracker/grader.py", "--tag", today],
                                       cwd=ROOT, capture_output=True, text=True)
                    log(f"grader --tag {today} rc={p.returncode} {int(time.time()-t0)}s" + ("" if p.returncode == 0 else " err=" + p.stderr[-300:]))
                    if p.returncode == 0:
                        open(STATE, "w").write(today)
        except Exception as e:
            log(f"ERROR {e!r}")
        time.sleep(120)


if __name__ == "__main__":
    main()
