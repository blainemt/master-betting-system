"""Refresh recent results and full summaries; immutable raw receipts.

Default --through is today in America/Los_Angeles, never a frozen calendar date.
Scoreboard writes go through collect.scoreboard, which refuses to replace a
board that already has more STATUS_FINAL games.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json

from collect import ESPN, event_is_final, scoreboard, today_pt
from storage import DATA, fetch, save_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--from-day', default=None,
                   help='Inclusive start date YYYY-MM-DD (default: two days before today PT).')
    p.add_argument('--through', default=None,
                   help='Inclusive end date YYYY-MM-DD (default: today in America/Los_Angeles).')
    args = p.parse_args()
    today = today_pt()
    from datetime import date
    start = date.fromisoformat(args.from_day) if args.from_day else today - timedelta(days=2)
    through = date.fromisoformat(args.through) if args.through else today
    day, events = start, []
    while day <= through:
        # Always attempt a fresh board for the requested window; protect_finals
        # in scoreboard() will keep a stronger existing file.
        row = scoreboard(day.isoformat(), refresh=True)
        print('scoreboard', row['day'], 'events', row['events'], 'finals', row['finals'],
              'skipped_overwrite' if row['skipped_overwrite'] else 'wrote', flush=True)
        board = json.loads((DATA / f'scoreboard_{day:%Y%m%d}.json').read_text())
        for event in board.get('events', []):
            if event_is_final(event):
                events.append(event)
        day += timedelta(days=1)

    def get(e):
        game_id = e['id']
        data, receipt = fetch(f'{ESPN}summary?event={game_id}', f'summary_{game_id}', refresh=True)
        save_json(DATA / 'summaries' / f'{game_id}.json', data)
        return game_id, receipt['fetched_at']
    with ThreadPoolExecutor(max_workers=6) as pool:
        for game_id, stamp in pool.map(get, events):
            print(game_id, stamp, flush=True)


if __name__ == '__main__':
    main()
