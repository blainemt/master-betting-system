"""Offline audit of the 38 reviewed rows; default opens SQLite read-only.

--quarantine only appends flags to still-pending wrong-market rows. Never grades.
"""
from contextlib import closing
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.real_voids import cached_box, nfl_pending_decision

AUDIT = ROOT / 'research/grading/NFL_PENDING_2026-10-23.md'
FLAGS = ['wrong_sport_market', 'quarantine:wrong_sport_market']


def report(db, quarantine=False):
    ids = [int(x) for x in re.findall(r'^\| (\d+) \|', AUDIT.read_text(), re.M)]
    uri = Path(db).resolve().as_uri() + ('?mode=rw' if quarantine else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True, timeout=5 if quarantine else .025)) as conn, conn:
        conn.row_factory = sqlite3.Row
        output = []
        for ident in ids:
            raw = conn.execute('SELECT * FROM pick_log WHERE id=?', (ident,)).fetchone()
            if raw is None:
                output.append(dict(id=ident, classification='missing_row', result=None))
                continue
            row = dict(raw)
            event = conn.execute('SELECT * FROM events WHERE event_id=?', (row['event_id'],)).fetchone()
            if row['league'] != 'nfl' or str(row['event_id']) != '401873010':
                raise ValueError(f'Audit identity mismatch: {ident}')
            event = dict(event) if event else {}
            decision = nfl_pending_decision(row, event, cached_box(None, event) if event else None)
            pending = row['result'] in (None, '', 'pending')
            if not pending:
                decision['result'] = None
            if quarantine and pending and decision['classification'] == 'wrong_sport_market':
                flags = json.loads(row['flags'] or '[]')
                if not isinstance(flags, list):
                    raise ValueError(f'Invalid flags: {ident}')
                flags = list(dict.fromkeys(flags + FLAGS))
                conn.execute("UPDATE pick_log SET flags=? WHERE id=? AND (result IS NULL OR result='' OR result='pending')",
                             (json.dumps(flags), ident))
            output.append(dict(id=ident, player=row['player'], market=row['market'],
                               stored_result=row['result'], **decision))
        return dict(mode='quarantine_flags_only' if quarantine else 'read_only',
                    counts=dict(Counter(r['classification'] for r in output)),
                    proposed_grades=sum(r.get('result') is not None for r in output), rows=output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT / 'data/master.db')
    parser.add_argument('--quarantine', action='store_true')
    args = parser.parse_args()
    print(json.dumps(report(args.db, args.quarantine), indent=2))
