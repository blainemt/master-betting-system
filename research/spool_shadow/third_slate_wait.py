#!/usr/bin/env python3
"""One-shot Jan 1, 2027 forecast run completing the preregistered three shadow slates.

Start with DEEPSEEK_API_KEY in the environment. The key is inherited only in memory.
Does not place bets. Exits after the single slate.
"""
import fcntl
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "spool_shadow"
PT = ZoneInfo("America/Los_Angeles")
START = datetime(2027, 1, 1, 9, 45, tzinfo=PT)
DEADLINE = datetime(2027, 1, 1, 18, 0, tzinfo=PT)
SLATE = "2027-01-01"


def log(msg):
    print(datetime.now(PT).strftime("%Y-%m-%d %H:%M:%S %Z"), msg, flush=True)


def main():
    if not os.environ.get("DEEPSEEK_API_KEY"):
        log("ERROR: DEEPSEEK_API_KEY is not set")
        return 2
    with (OUT / ".third_slate.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("Another third-slate waiter is already running")
            return 1
        log(f"Waiting until {START.isoformat()} for slate {SLATE}")
        while datetime.now(PT) < START:
            time.sleep(min(60, max(1, (START - datetime.now(PT)).total_seconds())))
        if datetime.now(PT) >= DEADLINE:
            log("Missed the forecast window; no forecasts generated")
            return 1
        path = OUT / "forecasts" / f"{SLATE}.jsonl"
        for attempt in range(3):
            if path.exists() and path.stat().st_size:
                log(f"Slate {SLATE} already has forecasts")
                return 0
            r = subprocess.run(
                [sys.executable, str(OUT / "swarm_runner.py"), "--date", SLATE,
                 "--max-arm-a", "30", "--max-arm-b", "30"],
                cwd=ROOT, timeout=1800,
            )
            count = sum(1 for line in path.open() if line.strip()) if path.exists() else 0
            log(f"Attempt {attempt + 1}: exit={r.returncode}, forecasts={count}")
            if count:
                return 0
            if attempt < 2 and datetime.now(PT) < DEADLINE:
                time.sleep(900)
        return 1


if __name__ == "__main__":
    sys.exit(main())
