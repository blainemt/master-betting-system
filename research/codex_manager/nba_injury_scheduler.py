#!/usr/bin/env python3
"""Run NBA forecasts once per tip window; no daemon is started by installation."""
import argparse
import datetime as dt
import fcntl
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / 'research/codex_manager/logs'
STATE = LOGS / 'nba_injury_scheduler_state.json'
PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
# predict_daily runs at the cluster's latest tip minus this many minutes.
LEAD_MINUTES = 75


def parse_time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(UTC)


def schedule(day):
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=' + day.replace('-', '') + '&limit=100'
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.load(response)
    return [parse_time(e['date']) for e in payload.get('events', [])
            if e.get('season', {}).get('type') == 2]


def windows(tips):
    """Group tips no more than 20 minutes from the first; use the latest tip.

    At latest-tip minus 75 minutes, every game in the group is still pre-tip
    and its snapshot can be at most 75 minutes old at its own tip.
    """
    groups = []
    for tip in sorted(set(tips)):
        if not groups or tip - groups[-1][0] > dt.timedelta(minutes=20):
            groups.append([tip])
        else:
            groups[-1].append(tip)
    return groups


def archive(day):
    source = ROOT / 'data/predictions' / ('nba_' + day + '.json')
    if not source.exists():
        return
    try:
        payload = json.loads(source.read_text())
        stamp = parse_time(payload['fetched_at']).strftime('%H%M')
        directory = source.parent / 'archive'
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / ('nba_' + day + '_' + stamp + '.json')
        # Preserve previous archives even when several snapshots share a minute.
        index = 1
        while True:
            try:
                with target.open('xb') as output, source.open('rb') as original:
                    shutil.copyfileobj(original, output)
                break
            except FileExistsError:
                target = directory / ('nba_' + day + '_' + stamp + '_' + str(index) + '.json')
                index += 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logging.warning('Could not archive %s: %s', source, exc)


def save_state(state, path=STATE):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, indent=2) + '\n')
    tmp.replace(path)


def run_once(now, state, dry_run=False, state_path=STATE, clock=None):
    today = now.astimezone(PT).date()
    for offset in (0, 1):
        day = (today + dt.timedelta(days=offset)).isoformat()
        try:
            groups = windows(schedule(day))
        except Exception:
            logging.exception('Could not fetch schedule for %s', day)
            continue
        for group in groups:
            if clock is not None:
                now = clock()
            first, tip = group[0], group[-1]
            key = day + '/' + tip.isoformat()
            run_at = tip - dt.timedelta(minutes=LEAD_MINUTES)
            command = ['python3', 'models/v2/nba/predict_daily.py', '--date', day]
            status = ('done' if key in state else 'past tip' if now >= first else
                      'due' if now >= run_at else 'waiting')
            message = f"{day} tips {', '.join(t.isoformat() for t in group)} run_at={run_at.isoformat()} status={status} command={' '.join(command)}"
            if dry_run:
                print(message)
            else:
                logging.info(message)
            if status != 'due' or dry_run:
                continue
            archive(day)
            if clock is not None and clock() >= first:
                logging.warning('Window %s passed tip while preparing; skipped', key)
                continue
            try:
                subprocess.run(command, cwd=ROOT, check=True)
            except (OSError, subprocess.CalledProcessError):
                logging.exception('Prediction failed for %s; will retry before tip', key)
                continue
            state[key] = now.isoformat()
            save_state(state, state_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true', help='Print tip windows and commands once; do not run predictions')
    parser.add_argument('--interval', type=int, default=30, help='Polling interval in seconds')
    args = parser.parse_args()
    if args.interval < 1:
        parser.error('--interval must be positive')
    if args.dry_run:
        state = json.loads(STATE.read_text()) if STATE.exists() else {}
        run_once(dt.datetime.now(UTC), state, dry_run=True)
        return
    LOGS.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOGS / 'nba_injury_scheduler.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    with (LOGS / 'nba_injury_scheduler.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('NBA injury scheduler already running')
        pidfile = LOGS / 'nba_injury_scheduler.pid'
        pidfile.write_text(str(os.getpid()) + '\n')
        try:
            state = json.loads(STATE.read_text()) if STATE.exists() else {}
            while True:
                run_once(dt.datetime.now(UTC), state, clock=lambda: dt.datetime.now(UTC))
                time.sleep(args.interval)
        finally:
            pidfile.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
