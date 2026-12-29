"""Append snapshot-local void annotations without changing historical lists or grades."""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import daily_top50 as d
import top_lists as t


def void_rows(c, date):
    d.ensure(c)
    counts = Counter()
    snapshots = c.execute("SELECT * FROM list_snapshots WHERE list_date=? AND (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%')", (date,)).fetchall()
    for s in snapshots:
        counts.setdefault(s['tag'], 0)
        for i, row in enumerate(json.loads(s['rows_json'])):
            if row.get('venue') != 'Dabble': continue
            _, reason = t.dabble_quote(c, row, datetime.now(timezone.utc), check_age=False)
            if not reason: continue
            cur = c.execute('INSERT OR IGNORE INTO list_row_voids(snapshot_id,tag,list_date,version,row_key,reason,voided_at) VALUES(?,?,?,?,?,?,?)',
                            (s['id'], s['tag'], date, s['version'], d.row_key(row, i), reason, datetime.now(timezone.utc).isoformat()))
            counts[s['tag']] += cur.rowcount
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', required=True)
    args = ap.parse_args()
    import app
    with app.db() as c:
        counts = void_rows(c, args.date)
    for tag, n in sorted(counts.items()): print(f'{tag}: {n} voids appended')


if __name__ == '__main__': main()
