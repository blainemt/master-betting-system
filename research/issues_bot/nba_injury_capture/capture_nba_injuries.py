#!/usr/bin/env python3
"""Standalone NBA injury snapshot capture (Issues Bot, Dec 9 2026).

Out-of-process safety net for data/raw/nba_v2/injuries/. Normally the dated audit file
<data-day>.json and the per-tip-window <data-day>_T<HHMM>.json snapshots are written by
models/v2/nba/data.py:fetch_injuries_fresh, which only runs inside
models/v2/nba/predict_daily.py, launched by research/codex_manager/nba_injury_scheduler.py
at latest-tip minus 75 minutes. That path writes nothing on days with no NBA games and
nothing if predict_daily fails before the injury fetch.

This script calls that same fetch_injuries_fresh (imported, not copied), so file naming,
freshness rules and exclusive audit creation stay identical. It never overwrites an
existing snapshot: fetch_injuries_fresh refuses to replace an existing _T file, and the
dated audit file is created exclusively.

Data day: the scheduler passes the PT slate date to predict_daily --date, which passes it to
fetch_injuries_fresh, so files are keyed by the PT slate date (e.g. 2026-12-08_T1453.json was
fetched 2:53 PM PT on Dec 8 for the Dec 8 slate). This script uses the same key.

Usage: capture_nba_injuries.py [--slate YYYY-MM-DD] [--dry-run]
"""
import argparse
import datetime as dt
import fcntl
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'models/v2/nba'))
import data  # noqa: E402

PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
LOG = ROOT / 'logs/nba_injury_capture.log'
LOCK = Path('/tmp/issues-nba-injury-capture.lock')


def log(msg):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{dt.datetime.now(PT).strftime('%Y-%m-%d %H:%M:%S')} PT {msg}"
    with LOG.open('a') as f:
        f.write(line + '\n')
    print(line)


def slate_events(slate):
    """Regular-season events for PT slate date; live fetch (never cached to disk)."""
    import urllib.request
    url = data.BASE + 'scoreboard?dates=' + slate.replace('-', '') + '&limit=100'
    req = urllib.request.Request(url, headers={'User-Agent': 'nba-prop-research/2.0'})
    with urllib.request.urlopen(req, timeout=35) as r:
        return data.regular_events(json.load(r))


def capture(slate, now, dry_run=False):
    day = slate
    directory = data.RAW / 'injuries'
    try:
        events = slate_events(slate)
    except Exception as exc:
        log(f'slate={slate} ERROR scoreboard fetch failed: {exc!r}')
        return 1
    synthetic = not events
    if synthetic:
        # No NBA games on this PT slate: still keep a dated audit snapshot. Give the
        # freshness check a tip 1h ahead so it applies the 90-minute near-tip rule.
        events = [{'date': (now + dt.timedelta(hours=1)).isoformat()}]
    before = set(p.name for p in directory.glob(day + '*.json')) if directory.exists() else set()
    dated = directory / (day + '.json')
    dated_existed = dated.exists()
    if dry_run:
        log(f'slate={slate} data_day={day} dry-run games={0 if synthetic else len(events)} existing={sorted(before)}')
        return 0
    try:
        _, source, fetched = data.fetch_injuries_fresh(day, events, now)
    except Exception as exc:
        log(f'slate={slate} data_day={day} ERROR fetch_injuries_fresh: {exc!r}')
        return 1
    after = set(p.name for p in directory.glob(day + '*.json'))
    new = sorted(after - before)
    log(f'slate={slate} data_day={day} games={0 if synthetic else len(events)}'
        f'{" (no games; synthetic tip)" if synthetic else ""} source={source} fetched={fetched}'
        f' new_files={new} dated_audit={"existed" if dated_existed else ("created" if dated.exists() else "missing")}')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--slate', help='PT slate date (default: today and tomorrow PT, like the scheduler)')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    now = dt.datetime.now(UTC)
    today = now.astimezone(PT).date()
    slates = [args.slate] if args.slate else [today.isoformat(), (today + dt.timedelta(days=1)).isoformat()]
    with LOCK.open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log('another capture holds the lock; exit')
            return 0
        rc = 0
        for slate in slates:
            rc |= capture(slate, now, args.dry_run)
        return rc

if __name__ == '__main__':
    sys.exit(main())
