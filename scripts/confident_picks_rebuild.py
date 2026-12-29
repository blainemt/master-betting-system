"""Offline lineup → placeable → HC paper report. Never refreshes quotes or orders."""
import argparse
from contextlib import ExitStack
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def read_db(path):
    """Do not create a missing cache or run application schema migrations."""
    conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def append_placeable(path, board):
    """Append a version only when rows or diagnostics change; never edit a freeze."""
    import daily_top50 as d
    payload = json.dumps(board['rows'], sort_keys=True, default=str)
    params = {k: v for k, v in board.items() if k not in ('rows', 'generated_at')}
    encoded = json.dumps(params, sort_keys=True, default=str)
    digest = hashlib.sha256((payload + encoded).encode()).hexdigest()
    # mode=rw prevents accidental creation of a mistyped database path.
    with sqlite3.connect(Path(path).resolve().as_uri() + '?mode=rw', uri=True) as conn:
        conn.execute('BEGIN IMMEDIATE')
        d.ensure(conn)
        last = conn.execute('SELECT id,version,content_sha FROM list_snapshots WHERE tag=? AND list_date=? ORDER BY version DESC LIMIT 1',
                            ('list:placeable', board['date'])).fetchone()
        if last and last[2] == digest:
            return dict(snapshot_id=last[0], version=last[1], created=False)
        version = last[1] + 1 if last else 1
        cur = conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                           ('list:placeable', board['date'], version, board['generated_at'], digest, len(board['rows']), payload, encoded))
        return dict(snapshot_id=cur.lastrowid, version=version, created=True)


def rebuild(day, db, recorder, *, output_dir=None, dry_run=False, write_placeable=False, pool_limit=24, now=None):
    """Stamp copies of frozen evidence, rebuild cached candidates, scan paper legs."""
    date.fromisoformat(day)
    if not isinstance(pool_limit, int) or not 2 <= pool_limit <= 30:
        raise ValueError('pool_limit must be 2–30')
    import hc_scanner as hc
    from engine import blowout, placeable
    from engine.pregame import pregame
    from engine import parlay_rules as rules
    now = now or datetime.now(timezone.utc)
    with ExitStack() as stack:
        master = read_db(db)
        stack.callback(master.close)
        # An empty in-memory recorder prevents validators falling back to another DB.
        capture = read_db(recorder) if Path(recorder).is_file() else sqlite3.connect(':memory:')
        stack.callback(capture.close)
        frozen, sources = hc.load_frozen(db, day)
        # Rebuild the previous placeable tag from its inputs, not its own output.
        frozen = [r for r in frozen if not r['hc_source']['tag'].startswith('list:placeable')]
        def stamp(row):
            # Reassess NHL participation now; retain original quote age and price.
            context = dict(row, lineup_asof=now.isoformat()) if row.get('league') == 'nhl' else row
            return blowout.freeze_lineup(context, capture)
        stamped = [stamp(r) for r in frozen]
        cached = placeable.build(master, capture, day, now=now)
        candidates = stamped + [stamp(r) for r in cached['candidate_rows']]
        eligible = [r for r in candidates if pregame(r, now)]
        board = placeable.select(eligible)
        board['ranked_legs'] = placeable.ranked_confident(eligible, now)
        board['ranking_policy'] = 'OUR model descending; confirmed pregame; no model89/ask90 gate'
        board['excluded']['Game started or pregame timing/status unverified'] = len(candidates) - len(eligible)
        board.update(tag='list:placeable', kind='placeable', date=day, generated_at=now.isoformat(),
                     rules=dict(source='read-only frozen lineup evidence + cached placeable rebuild; no live revalidation'))
        scan = hc.scan(board['rows'], pool_limit=pool_limit)
        admitted, seen = [], set()
        for row in board['rows']:
            r = hc.adapt(row)
            key = (str(r.get('game')), r.get('player'), r.get('market'), r.get('selection'), r.get('line'))
            if rules.admit(r)[0] and r.get('game') and not (r.get('degenerate') or r.get('model_degenerate')) and key not in seen:
                admitted.append(r)
                seen.add(key)
        report = dict(date=day, generated_at=now.isoformat(), paper=True, offline=True,
                      sources=sources, lineup=dict(considered=len(frozen), changed=sum(a != b for a, b in zip(frozen, stamped))),
                      ranked_legs=board['ranked_legs'], admitted_legs=admitted, paper_tickets=scan['combos'], hc=scan,
                      failure_counters=dict(placeable=board['excluded'], cached_model=cached['model_excluded'],
                                            cached_placeable=cached['excluded'], hc=scan['failures'], tickets=scan['ticket_failures']),
                      cached_counts=cached['counts'], placeable=board,
                      notice='Historical cached evidence; paper research only. Quotes are not live revalidated.')
    if write_placeable and not dry_run:
        report['snapshot'] = append_placeable(db, board)
    from engine.quote_freshness import ticket_freshness
    report['quote_freshness'] = ticket_freshness(report['paper_tickets'], now)
    for ticket, ages in zip(report['paper_tickets'], report['quote_freshness']['legs']):
        ticket['quote_freshness'] = ages
    report['readiness'] = dict(status=report['quote_freshness']['status'],
                               admitted=len(admitted), paper_tickets=len(scan['combos']),
                               paper=True, orders_placed=False,
                               notice='Offline paper availability; quotes require live revalidation.')
    if admitted and not dry_run and os.environ.get('MB_LIVE_SHADOW_LEDGER') == '1':
        # Optional independent ledger: a locked shadow database must not break rebuild.
        try:
            from research.live_snipe.shadow_ledger import append_rebuild, DEFAULT_LEDGER
            report['shadow_ledger'] = append_rebuild(
                report, os.environ.get('MB_LIVE_SHADOW_LEDGER_PATH', str(DEFAULT_LEDGER)))
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            report['shadow_ledger'] = dict(created=False, error=type(exc).__name__)
    if not dry_run:
        folder = Path(output_dir) if output_dir is not None else ROOT / 'research/cal89'
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f'confident_board_{day}.json'
        # Unique temporary names also support overlapping cron runs.
        name = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', dir=folder, prefix=target.name + '.', suffix='.tmp', delete=False) as stream:
                name = stream.name
                json.dump(report, stream, indent=2, default=str)
                stream.write('\n')
            os.replace(name, target)
        finally:
            if name and os.path.exists(name):
                os.unlink(name)
    if not dry_run:
        from scripts.dump_confident_tickets import dump_tickets, wave_dir
        dump_tickets(report, Path(output_dir) if output_dir is not None else wave_dir(day), now=now)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', default=datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat(), help='Slate YYYY-MM-DD (set explicitly in cron)')
    parser.add_argument('--db', default=os.environ.get('MB_DB', str(ROOT / 'data/master.db')))
    parser.add_argument('--recorder-db', help='Recorder cache; missing cache fails lineup evidence closed')
    parser.add_argument('--output-dir', default=str(ROOT / 'research/cal89'))
    parser.add_argument('--dry-run', action='store_true', help='Print report; write no report or snapshots')
    parser.add_argument('--write-placeable', action='store_true', help='Opt in to append-only list:placeable snapshots')
    parser.add_argument('--pool-limit', type=int, default=24)
    args = parser.parse_args(argv)
    if args.recorder_db is None:
        from recorder.storage import path
        args.recorder_db = path()
    result = rebuild(args.date, args.db, args.recorder_db, output_dir=args.output_dir,
                     dry_run=args.dry_run, write_placeable=args.write_placeable, pool_limit=args.pool_limit)
    print(json.dumps(result, default=str))


if __name__ == '__main__':
    main()
