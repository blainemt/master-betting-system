#!/usr/bin/env python3
"""Advisory R140 discovery-date custody check; inspect path names only.

Does not capture, reserve, schedule, read contents, or prevent races.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
FIRST = dt.date(2026, 12, 2)
LAST = dt.date(2026, 12, 14)


def scan(day, lane=LANE, walk=os.walk):
    if not FIRST <= day <= LAST:
        raise ValueError('R140 continuation check only supports Dec 2–14 discovery dates')
    lane = Path(lane)
    stamp = day.isoformat()
    target = 'r140_' + stamp
    original = lane / 'round_140'
    original_names = {'capture_' + stamp + '.json.gz', 'cohort_' + stamp + '.json'}
    conflicts = set()

    def fail(error):
        raise error

    for root, dirs, files in walk(lane, topdown=True, onerror=fail, followlinks=False):
        root = Path(root)
        dirs[:] = [name for name in dirs if 'holdout' not in name.lower() and 'sealed' not in name.lower()]
        for name in dirs + files:
            if name == target:
                conflicts.add(str(root / name))
        if root == original:
            for name in dirs + files:
                if name in original_names:
                    conflicts.add(str(root / name))
        dirs[:] = [name for name in dirs if name != target]
    return {'date_pt': stamp, 'conflicts': sorted(conflicts), 'clear': not conflicts,
            'limitations': 'Advisory only; no lock; other names or locations may contain duplicates.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('day', type=dt.date.fromisoformat)
    args = p.parse_args()
    try:
        if not LANE.is_dir():
            raise OSError('lane directory is missing or inaccessible')
        result = scan(args.day)
    except (ValueError, OSError) as exc:
        p.exit(2, str(exc) + '\n')
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['clear'] else 1)


if __name__ == '__main__':
    main()
