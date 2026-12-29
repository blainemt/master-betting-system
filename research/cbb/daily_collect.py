#!/usr/bin/env python3
"""One CBB collect+prepare pass for the current Pacific window.

Does not touch live DBs, forever2, the recorder, stall_watchdog, or the :8787 app.
Writes only under data/cbb and this folder's logs. Safe to re-run: scoreboard
protection will not replace a board that already has more finals.
"""
import argparse
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from collect import today_pt


def run(args):
    print('+', ' '.join(args), flush=True)
    subprocess.run(args, cwd=str(HERE), check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lookback-days', type=int, default=2)
    p.add_argument('--ahead-days', type=int, default=1)
    p.add_argument('--skip-releases', action='store_true')
    p.add_argument('--skip-summaries', action='store_true')
    p.add_argument('--skip-odds', action='store_true')
    p.add_argument('--skip-prepare', action='store_true')
    args = p.parse_args()
    today = today_pt()
    start = today - timedelta(days=args.lookback_days)
    through = today + timedelta(days=args.ahead_days)
    if args.skip_releases:
        run([sys.executable, 'collect.py', '--current-only', '--refresh-current',
             '--from-day', start.isoformat(), '--through', through.isoformat(),
             '--refresh-window-days', str(args.lookback_days)])
    else:
        run([sys.executable, 'collect.py', '--refresh-current',
             '--from-day', start.isoformat(), '--through', through.isoformat(),
             '--refresh-window-days', str(args.lookback_days)])
    if not args.skip_summaries:
        run([sys.executable, 'collect_current.py',
             '--from-day', start.isoformat(), '--through', today.isoformat()])
    if not args.skip_prepare:
        run([sys.executable, 'prepare.py'])
    if not args.skip_odds:
        run([sys.executable, 'collect_odds.py', '--seasons', '2027'])


if __name__ == '__main__':
    main()
