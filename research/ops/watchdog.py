#!/usr/bin/env python3
"""Alert only: check completion heartbeats every minute. Never signal/restart."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ops_runtime import folder, write_json, error

COMPONENTS = ('scheduler', 'direct-feeds', 'recorder')


def check(ops=None, now=None, stale_seconds=600, disk_root=ROOT):
    ops = Path(ops or folder())
    now = now or datetime.now(timezone.utc)
    issues = []
    states = {}
    for name in COMPONENTS:
        p = ops / f'{name}.heartbeat.json'
        try:
            state = json.loads(p.read_text())
            states[name] = state
            # Completion is never refreshed by stage updates in a stuck tick.
            value = state.get('completed_at') or state['started_at']
            completed = datetime.fromisoformat(value)
            if completed.tzinfo is None:
                raise ValueError('heartbeat has no timezone')
            age = (now - completed).total_seconds()
            if age < -60:
                issues.append(f'{name}: heartbeat is in the future; check clock')
            elif age > stale_seconds:
                issues.append(f'{name}: no completed tick for {age:.0f}s; stage={state.get("stage")}')
            if state.get('status') == 'error':
                issues.append(f'{name}: last tick failed: {state.get("error")}')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append(f'{name}: missing/invalid heartbeat ({exc}); instrumentation may await restart')
    free = shutil.disk_usage(disk_root).free
    if free < 15_000_000_000:
        issues.append(f'Disk free space below 15 GB: {free / 1e9:.2f} GB')
    state = dict(checked_at=now.isoformat(), active=bool(issues), issues=issues,
                 threshold_seconds=stale_seconds, free_bytes=free, components=states,
                 action='alert only; no restart, signal, capture, freeze or order')
    write_json(ops / 'scheduler.alert.json', state)
    # Keep a status record after recovery, without deleting the previous alert.
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--loop', action='store_true')
    args = parser.parse_args()
    ops = folder()
    ops.mkdir(parents=True, exist_ok=True)
    with (ops / 'watchdog.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        write_json(ops / 'watchdog.pid.json', dict(pid=os.getpid(), started_at=datetime.now(timezone.utc).isoformat()))
        while True:
            try:
                result = check()
                print(json.dumps({k: v for k, v in result.items() if k != 'components'}), flush=True)
            except Exception as exc:
                error('watchdog', 'check', exc)
                if not args.loop:
                    return 2
            else:
                if not args.loop:
                    return 1 if result['active'] else 0
            time.sleep(60)


if __name__ == '__main__':
    raise SystemExit(main())
