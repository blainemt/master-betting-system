#!/usr/bin/env python3
"""Paper forecast scheduler: ESPN schedule GETs only; never scores games."""
import argparse
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUNNER = ROOT / 'research/codex_manager/builds/2026-12-04_ncaab_wf/daily_paper_forecast.py'
spec = importlib.util.spec_from_file_location('frozen_runner', RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
OUT = HERE / 'daily_forward_forecasts.jsonl'
SCHEDULE = HERE / 'schedule.parquet'


def capture(slate):
    # Read the shared schedule's schedule columns only; overlay fresh free ESPN
    # scoreboards, the normal collector's public source. Never save scores.
    cols = runner.SCHEDULE_COLUMNS
    frame = pd.read_parquet(ROOT / 'data/cbb/games.parquet', columns=cols)
    frame['start_utc'] = pd.to_datetime(frame.start_utc, utc=True)
    rows = []
    for day in (slate, slate + dt.timedelta(days=1)):
        url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=' + day.strftime('%Y%m%d') + '&groups=50&limit=1000'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 paper research'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            board = json.load(resp)
        for event in board.get('events', []):
            c = event['competitions'][0]
            typ = c.get('status', event.get('status', {})).get('type', {})
            if typ.get('state') != 'pre' or typ.get('name') in ('STATUS_CANCELED', 'STATUS_POSTPONED'):
                continue
            teams = {x['homeAway']: x['team'] for x in c['competitors']}
            rows.append(dict(game_id=int(event['id']), season=int(event['season']['year']), start_utc=pd.Timestamp(event['date']), neutral=bool(c.get('neutralSite')), home_id=int(teams['home']['id']), away_id=int(teams['away']['id']), home_display=teams['home']['displayName'], away_display=teams['away']['displayName']))
    if not rows:
        raise RuntimeError('ESPN returned no upcoming games; refusing stale schedule')
    fresh = pd.DataFrame(rows).drop_duplicates('game_id', keep='last')
    # For the target slate trust the current scoreboard, including removals;
    # retain other slates only for the runner's schema.
    frame = frame[frame.start_utc.dt.tz_convert(PT).dt.date != slate]
    frame = pd.concat([frame[~frame.game_id.isin(fresh.game_id)], fresh], ignore_index=True)
    frame.to_parquet(SCHEDULE, index=False)
    now = dt.datetime.now(UTC)
    added = runner.run(slate, SCHEDULE, OUT, now)
    selected = fresh[pd.to_datetime(fresh.start_utc, utc=True).dt.tz_convert(PT).dt.date == slate]
    future = selected[pd.to_datetime(selected.start_utc, utc=True) > now]
    first = pd.to_datetime(future.start_utc, utc=True).min() if len(future) else None
    print(json.dumps({'at_utc': now.isoformat(), 'slate_pt': str(slate), 'fresh_slate_games': len(selected), 'future_games': len(future), 'added_including_original_frozen': added, 'first_future_tip_utc': first.isoformat() if first is not None else None}), flush=True)
    return first.to_pydatetime() if first is not None else None


def loop():
    # One process owns the pid lock. In-memory phase state deliberately causes
    # a safe retry after a restart; the frozen runner deduplicates under lock.
    import fcntl
    with (HERE / 'paper_loop.pid').open('a+') as pid:
        fcntl.flock(pid, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pid.seek(0); pid.truncate(); pid.write(str(os.getpid()) + '\n'); pid.flush()
        daily = None
        second = None
        first = None
        retry = dt.datetime.min.replace(tzinfo=UTC)
        while True:
            now = dt.datetime.now(UTC); local = now.astimezone(PT); day = local.date()
            if daily != day:
                first = None; second = None
            after_midnight = local.time() >= dt.time(0, 5)
            due = (daily != day and after_midnight) or (daily == day and second != day and first is not None and now >= first - dt.timedelta(hours=3))
            if due and now >= retry:
                try:
                    new_first = capture(day)
                    if daily != day:
                        daily = day; first = new_first
                    else:
                        second = day
                    retry = now
                except Exception as exc:
                    print(f'{now.isoformat()} capture failed; retry in 10 minutes: {exc}', file=sys.stderr, flush=True)
                    retry = now + dt.timedelta(minutes=10)
            time.sleep(30)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--slate', type=dt.date.fromisoformat); p.add_argument('--loop', action='store_true'); args = p.parse_args()
    if args.loop == bool(args.slate): p.error('choose --loop or --slate YYYY-MM-DD')
    loop() if args.loop else capture(args.slate)
