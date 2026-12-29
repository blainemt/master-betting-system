#!/usr/bin/env python3
"""Restartable due-job runner for research/codex_manager/grader_queue.json.

No bets. Does not touch forever2, watchdogs, recorder, or :8787.
Does not launch Codex. Sleeps until the next fire time (max 15 minutes).
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

UTC = dt.timezone.utc
HERE = Path("/workspace/master-betting/research/codex_manager")
QUEUE = HERE / "grader_queue.json"
LOG = HERE / "logs" / "grader_scheduler.log"
PID = HERE / "logs" / "grader_scheduler.pid"
LOCK = HERE / "logs" / "grader_scheduler.lock"
MAX_SLEEP = 15 * 60


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{dt.datetime.now(UTC).isoformat()} {msg}\n"
    with LOG.open("a") as f:
        f.write(line)
        f.flush()


def parse_ts(s: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return t.astimezone(UTC)


def load_queue() -> dict:
    return json.loads(QUEUE.read_text())


def save_queue(obj: dict) -> None:
    tmp = QUEUE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=False) + "\n")
    tmp.replace(QUEUE)


def due(job: dict, now: dt.datetime) -> bool:
    if parse_ts(job["fire_after"]) > now:
        return False
    if job.get("status") == "queued":
        return True
    if job.get("repeat") == "daily" and job.get("status") in ("queued", "done", "ran"):
        until = job.get("repeat_until")
        if until and now > parse_ts(until):
            return False
        last = job.get("last_run")
        if not last:
            return True
        # fire again if last_run is from a previous UTC date at/after the daily time
        last_t = parse_ts(last)
        return last_t.date() < now.date() and now >= parse_ts(job["fire_after"]).replace(year=now.year, month=now.month, day=now.day)
    return False


def run_job(job: dict) -> int:
    log(f"START {job['id']} cmd={job['cmd']}")
    try:
        proc = subprocess.run(
            job["cmd"],
            cwd="/workspace/master-betting",
            capture_output=True,
            text=True,
            timeout=7200,
        )
        (HERE / "logs" / f"{job['id']}.stdout").write_text(proc.stdout or "")
        (HERE / "logs" / f"{job['id']}.stderr").write_text(proc.stderr or "")
        log(f"END {job['id']} rc={proc.returncode}")
        return proc.returncode
    except Exception as e:
        log(f"ERROR {job['id']} {e!r}")
        (HERE / "logs" / f"{job['id']}.stderr").write_text(repr(e) + "\n")
        return 99


def next_wake(jobs: list, now: dt.datetime) -> float:
    times = []
    for job in jobs:
        fa = parse_ts(job["fire_after"])
        if job.get("status") == "queued" and fa > now:
            times.append((fa - now).total_seconds())
        elif job.get("repeat") == "daily":
            until = job.get("repeat_until")
            if until and now > parse_ts(until):
                continue
            # next 14:00 UTC today or tomorrow if this job already ran today
            target = now.replace(hour=fa.hour, minute=fa.minute, second=fa.second, microsecond=0)
            last = job.get("last_run")
            if last and parse_ts(last).date() == now.date():
                target = target + dt.timedelta(days=1)
            if target <= now:
                target = target + dt.timedelta(days=1)
            times.append((target - now).total_seconds())
    if not times:
        return MAX_SLEEP
    return min(MAX_SLEEP, max(5.0, min(times)))


def loop() -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    PID.write_text(str(os.getpid()) + "\n")
    log(f"scheduler start pid={os.getpid()}")
    while True:
        now = dt.datetime.now(UTC)
        q = load_queue()
        for job in q["jobs"]:
            if not due(job, now):
                continue
            rc = run_job(job)
            job["last_run"] = now.isoformat()
            job["last_status"] = f"rc={rc}"
            if job.get("repeat") == "daily":
                job["status"] = "ran"
                until = job.get("repeat_until")
                if until and now >= parse_ts(until):
                    job["status"] = "done"
            else:
                job["status"] = "done" if rc == 0 else "failed"
            save_queue(q)
        sleep_s = next_wake(q["jobs"], dt.datetime.now(UTC))
        time.sleep(sleep_s)


def main() -> int:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock_f = LOCK.open("w")
    try:
        fcntl.flock(lock_f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another grader_scheduler holds the lock; exiting", file=sys.stderr)
        return 0
    lock_f.write(str(os.getpid()) + "\n")
    lock_f.flush()
    loop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
