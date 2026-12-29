"""Offline frozen PAPER report. Exit 0=rows, 2=usage, 3=missing, 4=empty, 5=invalid.

This reads saved evidence only; scheduling, discovery and quote refresh belong to
external routines. --dry-run is explicit documentation of this read-only mode.
"""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None, *, nfl=False):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date', default=datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat())
    p.add_argument('--db', type=Path, default=ROOT / 'data/master.db')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--tag', default='list:top100_all:nfl' if nfl else 'list:daily_top50')
    args = p.parse_args(argv)
    try:
        date.fromisoformat(args.date)
    except ValueError:
        p.error('--date must be YYYY-MM-DD')
    try:
        with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True, timeout=1) as c:
            c.execute('PRAGMA query_only=ON')
            row = c.execute('SELECT version,created_at,rows_json,params_json FROM list_snapshots WHERE tag=? AND list_date=? ORDER BY version DESC LIMIT 1', (args.tag, args.date)).fetchone()
        if row is None:
            print(json.dumps(dict(status='missing', date=args.date, tag=args.tag, reason='No freeze for requested date; no older slate substituted.')))
            return 3
        rows, params = json.loads(row[2]), json.loads(row[3] or '{}')
        if not isinstance(rows, list) or not isinstance(params, dict):
            raise ValueError('Invalid freeze shape')
        print(json.dumps(dict(status='rows' if rows else 'empty', paper=True, historical=True,
                             date=args.date, tag=args.tag, version=row[0], captured_at=row[1],
                             notice='Frozen research only; prices, injuries and availability are not reverified.',
                             rows=rows, evidence=params), default=str))
        return 0 if rows else 4
    except sqlite3.OperationalError as ex:
        print(json.dumps(dict(status='unavailable', reason=str(ex))))
        return 3
    except (sqlite3.Error, ValueError, TypeError) as ex:
        print(json.dumps(dict(status='invalid', reason=str(ex))))
        return 5


if __name__ == '__main__':
    raise SystemExit(main())
