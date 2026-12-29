#!/usr/bin/env python3
"""One CFB collect pass for the current Pacific window.

Does not touch live DBs, forever2, the recorder, stall_watchdog, or the :8787 app.
Writes only under data/raw/cfb (scoreboards, summaries, games.jsonl, players.jsonl).
Safe to re-run: immutable caches are skipped; board finals are applied so a
rebuild cannot drop already-merged final scores.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lookback-days', type=int, default=3)
    p.add_argument('--ahead-days', type=int, default=14)
    p.add_argument('--build-only', action='store_true')
    args = p.parse_args()
    script = ROOT / 'models' / 'v2' / 'cfb' / 'data.py'
    cmd = [sys.executable, '-u', str(script)]
    if args.build_only:
        cmd.append('--build-only')
    else:
        cmd.extend(['--window', '--lookback-days', str(args.lookback_days),
                    '--ahead-days', str(args.ahead_days)])
    print('+', ' '.join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


if __name__ == '__main__':
    main()
