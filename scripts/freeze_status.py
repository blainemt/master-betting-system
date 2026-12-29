"""Offline readiness: read-only databases, no app import or network."""
from contextlib import closing
import argparse
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://api.elections.kalshi.com'


def report(date, data_dir=ROOT / 'data', now=None, *, timeout=5, master_path=None, snapshot_path=None):
    now = now or datetime.now(timezone.utc)
    folder = Path(data_dir)
    out = dict(date=date, predictions={lg: (folder / 'predictions' / f'{lg}_{date}.json').exists() for lg in ('nba', 'nhl', 'nfl')}, lists=[])
    for name in ('snapshots', 'master'):
        path = Path((snapshot_path if name == 'snapshots' else master_path) or folder / f'{name}.db')
        if not path.exists():
            out[name + '_error'] = 'database missing'
            continue
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=timeout)) as c:
                deadline = time.monotonic() + max(.15, timeout)
                c.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
                if name == 'snapshots':
                    at = c.execute('SELECT max(fetched_at) FROM kalshi_ladder_snapshot').fetchone()[0]
                    out['ladder_max_fetched_at'] = at
                    out['ladder_age_seconds'] = (now - datetime.fromisoformat(at)).total_seconds() if at else None
                    row = c.execute('SELECT blocked_until FROM http_backoff WHERE origin=?', (ORIGIN,)).fetchone()
                    until = row[0] if row else 0
                    out['backoff_active'] = until > now.timestamp()
                    out['backoff_until'] = datetime.fromtimestamp(until, timezone.utc).isoformat() if until else None
                else:
                    out['lists'] = [dict(zip(('tag', 'version', 'created_at', 'n'), r)) for r in c.execute('SELECT tag,version,created_at,n FROM list_snapshots s WHERE list_date=? AND version=(SELECT max(version) FROM list_snapshots WHERE tag=s.tag AND list_date=s.list_date) ORDER BY tag', (date,))]
        except sqlite3.OperationalError as exc:
            out[name + '_error'] = str(exc)
    if out.get('backoff_active'):
        out['reason'] = 'Kalshi HTTP backoff until ' + out['backoff_until']
    elif out.get('ladder_age_seconds') is None or out['ladder_age_seconds'] > 300:
        out['reason'] = 'No fresh Kalshi ladders (five-minute capture window). Run one bounded refresh, then rebuild.'
    else:
        out['reason'] = 'Recent ladder capture available; eligibility and model gates still apply.'
    out['next_action'] = f'python3 -m recorder.kalshi_refresh --budget 60 && SCHEDULER=0 python3 -m scripts.rebuild_freezes --date {date}'
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', default=datetime.now().date().isoformat())
    ap.add_argument('--data-dir', type=Path, default=Path(os.environ.get('MB_DATA_DIR', ROOT / 'data')))
    args = ap.parse_args()
    print(json.dumps(report(args.date, args.data_dir), indent=2))


if __name__ == '__main__':
    main()
