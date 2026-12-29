#!/usr/bin/env python3
"""Private consistent research copies; never use immutable=1 on a live database.

python3 research/ops/readers.py data/master.db /path/to/NEW-private-master.db
Then use `with immutable_copy(path) as c:` for long offline scans.
For short live reads use `with sqlite_support.readonly(path) as c:`.
"""
import argparse
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sqlite_support import ClosingConnection, readonly


def immutable_copy(path):
    path = Path(path).resolve(strict=True)
    # Require the private-copy receipt produced below. Refuse known live paths,
    # open journals and WALs; immutable ignores committed live WAL content.
    if (path.is_relative_to(ROOT / 'data') or not Path(str(path) + '.research-copy.json').is_file()
            or any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-journal'))):
        raise ValueError('immutable=1 requires a closed, private research copy')
    c = sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True,
                        factory=ClosingConnection, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c


def snapshot(source, destination, timeout=300):
    source, destination = Path(source).resolve(strict=True), Path(destination).absolute()
    if destination.resolve().is_relative_to(ROOT / 'data') or source == destination:
        raise ValueError('Destination must be a new private research path outside data/')
    destination.parent.mkdir(parents=True, exist_ok=True)
    # No existing file is removed or overwritten, including on failure.
    with destination.open('xb'):
        pass
    started = time.monotonic()
    def progress(status, remaining, total):
        if time.monotonic() - started > timeout:
            raise TimeoutError('Research backup exceeded time budget; incomplete copy retained')
    with readonly(source) as src:
        dest = sqlite3.connect(destination)
        try:
            src.backup(dest, pages=256, progress=progress, sleep=.05)
            # The copy must be self-contained before immutable opens.
            dest.execute('PRAGMA journal_mode=DELETE')
            if dest.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Research copy failed quick_check')
        finally:
            dest.close()
    from ops_runtime import write_json
    write_json(Path(str(destination) + '.research-copy.json'),
               dict(source=str(source), destination=str(destination), created_at_unix=time.time(),
                    bytes=destination.stat().st_size, quick_check='ok'))
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(snapshot(args.source, args.destination))


if __name__ == '__main__':
    main()
