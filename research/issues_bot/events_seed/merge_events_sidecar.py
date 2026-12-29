"""Merge an events sidecar (built by seed_events_sidecar.py) into master.db `events`.

DRY RUN BY DEFAULT: master.db is opened read-only and the planned inserts are printed.
--apply performs the insert, and only once :8787 is back (it is a write to protected master.db).

Rules:
  * INSERT OR IGNORE on event_id: a row the app already wrote (possibly refreshed with live
    status/scores) is never overwritten by the older sidecar snapshot.
  * Only the 15 `events` columns are copied; the sidecar's seed_sources table stays in the sidecar.
  * Sidecar rows whose start time has already passed are still inserted (the app's own stale-day
    re-poll in refresh() picks up finals for up to STALE_REPOLL_DAYS), but they are listed.

Usage:
  python3 merge_events_sidecar.py research/issues_bot/events_seed/events_seed_2026-12-10.sqlite
  python3 merge_events_sidecar.py research/issues_bot/events_seed/events_seed_2026-12-10.sqlite --apply
"""
import argparse, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MASTER = ROOT / 'data' / 'master.db'
COLS = ['event_id', 'league', 'start_utc', 'home', 'away', 'status', 'completed', 'home_score',
        'away_score', 'updated_at', 'home_abbr', 'away_abbr', 'home_logo', 'away_logo', 'state']


def schema(c):
    return c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='events'").fetchone()[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sidecar')
    ap.add_argument('--apply', action='store_true', help='write to master.db (only after :8787 is back)')
    a = ap.parse_args()
    side = sqlite3.connect(Path(a.sidecar).resolve().as_uri() + '?mode=ro', uri=True)
    rows = side.execute(f"SELECT {','.join(COLS)} FROM events ORDER BY league, start_utc").fetchall()
    side_schema = schema(side)
    side.close()

    if a.apply:
        sys.path.insert(0, str(ROOT))
        from sqlite_support import writable  # same bounded-wait connection helper the app uses
        m = writable(MASTER)
    else:
        m = sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        if schema(m) != side_schema:
            sys.exit('schema mismatch between sidecar and master.db events; stop and review')
        ids = [r[0] for r in rows]
        have = {r[0] for r in m.execute(f"SELECT event_id FROM events WHERE event_id IN ({','.join('?' * len(ids))})", ids)} if ids else set()
        now = datetime.now(timezone.utc)
        todo = [r for r in rows if r[0] not in have]
        for r in rows:
            tag = 'SKIP (already in master.db)' if r[0] in have else 'INSERT'
            past = ' [started]' if datetime.fromisoformat(r[2]) <= now else ''
            print(f'{tag:28s} {r[1]:4s} {r[0]} {r[2]} {r[11]} @ {r[10]}{past}')
        print(f'sidecar rows={len(rows)} already_in_master={len(rows) - len(todo)} to_insert={len(todo)}')
        if a.apply and todo:
            with m:
                m.executemany(f"INSERT OR IGNORE INTO events({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})", todo)
            left = m.execute(f"SELECT count(*) FROM events WHERE event_id IN ({','.join('?' * len(ids))})", ids).fetchone()[0]
            print(f'applied; sidecar ids now present in master.db: {left}/{len(ids)}')
        elif not a.apply:
            print('dry run: nothing written to master.db')
    finally:
        m.close()


if __name__ == '__main__':
    main()
