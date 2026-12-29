#!/usr/bin/env python3
"""Run unchanged R140 capture/study on a fresh discovery date, here only.

No scheduler or orders. A failure consumes the date; never retry-select.
"""
import datetime as dt
import hashlib
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140'
PINS = {
    'PREREG.md': '784d83d478a6c776fef5c913b56c7070656b1f054a42b2583c12d2b0deaf90cc',
    'capture.py': '44d025edc60ba691465f978be49ba4878d38590674c33973e976718d74e7031c',
    'study.py': '2e6226510f8c61463a45ee9d1cff59543a5d37f311ba34eafe02658bfd48db78',
}


def check_bytes(directory):
    contents = {}
    for name, digest in PINS.items():
        b = (directory / name).read_bytes()
        if hashlib.sha256(b).hexdigest() != digest:
            raise ValueError('frozen source hash mismatch: ' + name)
        contents[name] = b
    return contents


def continue_date(day, today, source=SOURCE, destination=HERE, run=subprocess.run):
    if not dt.date(2026, 12, 2) <= day <= dt.date(2026, 12, 14) or day != today:
        raise ValueError('must be the current PT discovery date Dec 2–14')
    suffix = day.isoformat()
    # Other collections outside these locations cannot be detected here.
    if (source / ('capture_' + suffix + '.json.gz')).exists() or (source / ('cohort_' + suffix + '.json')).exists():
        raise FileExistsError('date already present in R140')
    originals = check_bytes(source)
    target = destination / ('r140_' + suffix)
    target.mkdir()  # Atomic reservation; leave failures for inspection.
    for name, b in originals.items():
        with (target / name).open('xb') as f:
            f.write(b)
    check_bytes(target)
    run([sys.executable, str(target / 'capture.py'), suffix], check=True)
    check_bytes(target)
    run([sys.executable, str(target / 'study.py'), suffix], check=True)
    return target


def main():
    if len(sys.argv) != 2:
        raise SystemExit('usage: continue_r140.py YYYY-MM-DD (current PT date only)')
    day = dt.date.fromisoformat(sys.argv[1])
    today = dt.datetime.now(ZoneInfo('America/Los_Angeles')).date()
    print(continue_date(day, today))


if __name__ == '__main__':
    main()
