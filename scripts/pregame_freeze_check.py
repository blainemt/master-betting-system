"""Read-only pregame audit. Legacy rows have unknown slots; never infer them from run totals."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import sqlite3
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
ROOT = Path(__file__).resolve().parents[1]


def report(db, date):
    day = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT)
    lo, hi = [d.astimezone(timezone.utc).isoformat() for d in (day, day + timedelta(days=1))]
    with sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True, timeout=10) as c:
        cols = {r[1] for r in c.execute('PRAGMA table_info(pick_log)')}
        slot = "coalesce(p.freeze_slot,'legacy/unknown')" if 'freeze_slot' in cols else "'legacy/unknown'"
        rows = c.execute(f"""SELECT p.league,{slot},count(*),
            sum(julianday(p.shown_at)<julianday(p.start_utc)),sum(p.result IS NOT NULL),
            sum(p.model_prob IS NOT NULL),sum(p.venue_price IS NOT NULL)
            FROM pick_log p LEFT JOIN events e USING(event_id)
            WHERE p.ranking_source='scheduled_pregame'
            AND julianday(coalesce(p.start_utc,e.start_utc))>=julianday(?)
            AND julianday(coalesce(p.start_utc,e.start_utc))<julianday(?)
            GROUP BY 1,2 ORDER BY 1,2""", (lo, hi)).fetchall()
        have_runs = c.execute("SELECT 1 FROM sqlite_master WHERE name='pregame_freeze_run'").fetchone()
        runs = c.execute("""SELECT e.league,r.slot,count(*) FROM pregame_freeze_run r JOIN events e USING(event_id)
            WHERE julianday(e.start_utc)>=julianday(?) AND julianday(e.start_utc)<julianday(?)
            GROUP BY 1,2 ORDER BY 1,2""", (lo, hi)).fetchall() if have_runs else []
    lines = [f'Pregame freeze check · {date} PT',
             'league | slot | frozen rows | verified pregame % | graded | model present | price present']
    for league, slot, n, pre, graded, model, price in rows:
        lines.append(f'{league} | {slot} | {n} | {100*(pre or 0)/n:.2f}% | {graded} | {model} | {price}')
    if not rows:
        lines.append('No frozen rows (NBA/NFL/NHL absent leagues have zero rows).')
    lines.append('Run events by league/slot (not row counts): ' + '; '.join(f'{lg}/{slot}={n}' for lg, slot, n in runs))
    lines.append('Capture = pick_log.shown_at; verification requires stored start_utc. Legacy slots remain unknown; run.frozen counts overlap and are not additive.')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', default=datetime.now(PT).date().isoformat())
    ap.add_argument('--db', default=os.environ.get('MB_DB', str(ROOT / 'data/master.db')))
    args = ap.parse_args()
    print(report(args.db, args.date))


if __name__ == '__main__':
    main()
