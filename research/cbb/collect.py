"""Collect free ESPN-derived SportsDataverse releases and live ESPN scoreboards.

Run: python3 collect.py [--through YYYY-MM-DD]
Default --through is today in America/Los_Angeles, never a frozen calendar date.
Seasons use ending years. 2023 is a warm-up, 2024 development, 2025/26 holdouts.
A later fetch cannot replace a scoreboard that already has more STATUS_FINAL games.
No trading, recorder access, database mutation, or writes outside the CBB folders.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO
import json
from zoneinfo import ZoneInfo

import pandas as pd

from storage import DATA, fetch, now, save_json

RELEASE = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/'
KINDS = {
    'schedule': ('espn_mens_college_basketball_schedules', 'mbb_schedule'),
    'team_box': ('espn_mens_college_basketball_team_boxscores', 'team_box'),
    'player_box': ('espn_mens_college_basketball_player_boxscores', 'player_box'),
    'rosters': ('espn_mens_college_basketball_rosters', 'rosters'),
}
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/'
SCOREBOARD_START = '2026-11-01'
PACIFIC = ZoneInfo('America/Los_Angeles')


def today_pt():
    return datetime.now(PACIFIC).date()


def event_status_type(event):
    status = event.get('status') or {}
    if event.get('competitions'):
        status = event['competitions'][0].get('status') or status
    return status.get('type') or {}


def event_is_final(event):
    typ = event_status_type(event)
    return bool(typ.get('completed')) and str(typ.get('name') or '').startswith('STATUS_FINAL')


def count_finals(board):
    return sum(1 for event in (board or {}).get('events', []) if event_is_final(event))


def should_refresh_scoreboard(day, today=None, window_days=2):
    """Refresh only today, upcoming days, and a short lookback. Never refetch complete history."""
    today = today or today_pt()
    if isinstance(day, str):
        day = date.fromisoformat(day)
    return day >= today - timedelta(days=window_days)


def load_board(path):
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text())


def scoreboard(day, refresh=False):
    ds = day.replace('-', '')
    url = f'{ESPN}scoreboard?dates={ds}&groups=50&limit=1000'
    path = DATA / f'scoreboard_{ds}.json'
    existing = load_board(path)
    data, receipt = fetch(url, f'scoreboard_{ds}', refresh=refresh)
    incoming_finals = count_finals(data)
    existing_finals = count_finals(existing) if existing else 0
    skipped = False
    if existing is not None and existing_finals > incoming_finals:
        skipped = True
        data = existing
    else:
        save_json(path, data)
    return dict(day=day, events=len(data.get('events', [])), finals=count_finals(data),
                incoming_finals=incoming_finals, existing_finals=existing_finals,
                skipped_overwrite=skipped, source=receipt)


def release(kind, season, refresh=False):
    tag, stem = KINDS[kind]
    url = f'{RELEASE}{tag}/{stem}_{season}.parquet'
    raw, receipt = fetch(url, f'{kind}_{season}', binary=True, refresh=refresh)
    frame = pd.read_parquet(BytesIO(raw))
    path = DATA / f'{kind}_{season}.parquet'
    frame.to_parquet(path, index=False)
    return dict(kind=kind, season=season, rows=len(frame), columns=list(frame.columns),
                path=str(path.relative_to(DATA)), source=receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', default=None,
                        help='Inclusive end date YYYY-MM-DD (default: today in America/Los_Angeles).')
    parser.add_argument('--from-day', default=SCOREBOARD_START,
                        help='Inclusive start date for scoreboard collection.')
    parser.add_argument('--refresh-current', action='store_true',
                        help='Refresh current-season SportsDataverse releases and recent scoreboards only.')
    parser.add_argument('--current-only', action='store_true')
    parser.add_argument('--refresh-window-days', type=int, default=2,
                        help='With --refresh-current, only refetch scoreboards this many days back through --through.')
    args = parser.parse_args()
    through = date.fromisoformat(args.through) if args.through else today_pt()
    start = date.fromisoformat(args.from_day)
    jobs = [(k, s) for s in range(2023, 2028) for k in KINDS if k != 'rosters' or s >= 2025]
    releases = []
    if not args.current_only:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for row in pool.map(lambda job: release(*job, refresh=args.refresh_current and job[1] == 2027), jobs):
                releases.append(row)
                print(row['kind'], row['season'], row['rows'], flush=True)
    day = start
    boards = []
    today = today_pt()
    while day <= through:
        refresh = bool(args.refresh_current) and should_refresh_scoreboard(day, today, args.refresh_window_days)
        row = scoreboard(day.isoformat(), refresh)
        boards.append(row)
        print('scoreboard', row['day'], 'events', row['events'], 'finals', row['finals'],
              'skipped_overwrite' if row['skipped_overwrite'] else 'wrote', flush=True)
        day += timedelta(days=1)
    stamp = now().replace(':', '').replace('.', '')
    save_json(DATA / f'collection_{stamp}.json', dict(
        collected_at=now(), through=through.isoformat(), from_day=start.isoformat(),
        refresh_current=bool(args.refresh_current), refresh_window_days=args.refresh_window_days,
        releases=releases, scoreboards=boards))


if __name__ == '__main__':
    main()
