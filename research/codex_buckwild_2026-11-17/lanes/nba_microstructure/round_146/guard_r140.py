#!/usr/bin/env python3
"""Opt-in coordination around the unmodified R140 continuation; no scheduler.

Only cooperating callers share this lock. Existing differently named captures,
external collectors and legacy launchers cannot be ruled out by this guard.
"""
import datetime as dt
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
FIRST, LAST = dt.date(2026, 12, 2), dt.date(2026, 12, 14)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guard(day, today, directory, lane, scan, run):
    if not FIRST <= day <= LAST or day != today:
        raise ValueError('current PT discovery date Dec 2–14 required')
    directory, lane = Path(directory), Path(lane)
    if not directory.is_dir() or not lane.is_dir():
        raise OSError('missing coordination or lane directory')
    stamp = day.isoformat()
    lockpath = directory / ('guard_lock_' + stamp)
    marker = directory / ('guard_attempt_' + stamp + '.json')
    # The file is persistent; unlinking would allow distinct lock inodes.
    lockfd = os.open(lockpath, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if marker.exists() or marker.is_symlink():
            raise FileExistsError('date already attempted; preserve for inspection')
        result = scan(day, lane=lane)
        if not result.get('clear') or result.get('conflicts'):
            raise FileExistsError('existing lane reservation or capture')
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as f:
            json.dump({'date_pt': stamp, 'status': 'attempted; inspect launcher output',
                       'note': 'retained even if continuation fails'}, f, sort_keys=True)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        return run(day, today, destination=directory)
    finally:
        os.close(lockfd)


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: guard_r140.py YYYY-MM-DD')
    day = dt.date.fromisoformat(sys.argv[1])
    today = dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()
    # Check before loading even the legacy launcher, which contains network code.
    if day != today or not FIRST <= day <= LAST:
        raise SystemExit('current PT discovery date Dec 2–14 required')
    scanner = load_module(LANE / 'round_143' / 'check_r140_duplicates.py', 'r140_scan')
    launcher = load_module(LANE / 'round_142' / 'continue_r140.py', 'r140_launcher')
    print(guard(day, today, HERE, LANE, scanner.scan, launcher.continue_date))


if __name__ == '__main__':
    main()
