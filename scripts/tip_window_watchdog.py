#!/usr/bin/env python3
"""Watch existing NHL capture; rebuild and verify paper tickets. Never orders."""
from __future__ import annotations

import argparse
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WAVE = ROOT / 'research/loop_runs/confident_picks_wave19_2026-10-28'
CAPTURE = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28/neartip_last.json'
TIP = datetime.fromisoformat('2026-10-28T16:30:00-07:00')


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as stream:
        stream.write(body)
        name = stream.name
    os.replace(name, path)


def evidence(capture, recorder, day):
    # Scope DB fallback to the slate even after capture drops tipped events.
    receipt = {}
    try:
        receipt = json.loads(capture.read_text())
    except (OSError, ValueError):
        pass
    with closing(sqlite3.connect((ROOT / 'data/master.db').resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT event_id FROM events WHERE league='nhl' AND date(start_utc,'-7 hours')=?", (day,))]
    count = 0
    if ids:
        with closing(sqlite3.connect(recorder.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
            count = conn.execute(
                "SELECT count(*) FROM lineup_snapshot WHERE league='nhl' AND status='confirmed' "
                "AND starter=1 AND event_id IN (" + ','.join('?' for _ in ids) + ')', ids).fetchone()[0]
    cached = int(receipt.get('confirmed_in', 0)) if receipt.get('day') == day else 0
    return dict(confirmed_in=max(count, cached), database_confirmed_in=count,
                capture_confirmed_in=cached, capture_at=receipt.get('at'), event_ids=ids)


def smoke(output):
    results = {}
    for route in ('status', 'placeable', 'hc'):
        target = output / f'{route}.html'
        proc = subprocess.run(['curl', '--silent', '--show-error', '--fail', '--max-time', '45',
                               '--output', str(target), '--write-out', '%{http_code}',
                               f'http://127.0.0.1:8787/{route}'], capture_output=True, text=True)
        results[route] = dict(http=proc.stdout, ok=proc.returncode == 0 and proc.stdout == '200',
                              error=proc.stderr)
    write(output / 'routes.json', json.dumps(results, indent=2) + '\n')
    return results


def confirmed_rebuild(args, now, state):
    """Same rebuild/render/check work, optionally in a short-lived interpreter."""
    from recorder.storage import path
    from scripts.confident_picks_rebuild import rebuild
    from scripts.dump_confident_tickets import dump_tickets
    report = rebuild(args.date, ROOT / 'data/master.db', path(),
                     output_dir=args.output_dir, write_placeable=True, now=now)
    rendered = dump_tickets(report, args.output_dir, now=now)
    routes = smoke(args.output_dir)
    header = '# Live rebuild verification\n\n' + json.dumps(state) + '\n\n'
    header += 'Route checks: ' + ', '.join(f"/{k}={v['http']} ({'PASS' if v['ok'] else 'FAIL'})" for k, v in routes.items()) + '\n\n'
    write(args.output_dir / 'LIVE_TICKETS.md', header + rendered.read_text())
    state.update(status='VERIFIED' if all(r['ok'] for r in routes.values()) else 'ROUTE_FAILURE',
                 paper_tickets=len(report.get('paper_tickets') or []), routes=routes)
    return state


def tick(args, now=None):
    from recorder.storage import path
    now = now or datetime.now(timezone.utc)
    state = dict(at=now.isoformat(), **evidence(args.capture, path(), args.date), orders_placed=False)
    if state['confirmed_in'] > 0:
        if getattr(args, 'isolate_rebuild', False):
            # Preserve this decision time/evidence. Imports and temporary model
            # frames die with the child, rather than accumulating in the loop.
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                '--date', args.date, '--output-dir', str(args.output_dir.resolve()),
                '--worker-state', json.dumps(state)], capture_output=True, text=True,
                check=True)
            state = json.loads(proc.stdout.strip().splitlines()[-1])
        else:
            state = confirmed_rebuild(args, now, state)
    elif now >= args.tip:
        state['status'] = 'EMPTY_AFTER_TIP'
        target = args.output_dir / 'EMPTY_AFTER_TIP.md'
        if not target.exists():
            write(target, '# Empty after PHI@WSH tip\n\n'
                  f'Tip: {args.tip.isoformat()} (4:30 PM PT). Checked: {now.isoformat()}.\n\n'
                  'confirmed_in=0 in the slate capture / lineup_snapshot check. No paper tickets released; no orders.\n\n'
                  + json.dumps(state, indent=2) + '\n')
    else:
        state['status'] = 'WAITING'
    write(args.output_dir / 'watchdog_last.json', json.dumps(state, indent=2) + '\n')
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, default=CAPTURE)
    parser.add_argument('--output-dir', type=Path, default=WAVE)
    parser.add_argument('--date', default='2026-10-28')
    parser.add_argument('--tip', type=datetime.fromisoformat, default=TIP)
    parser.add_argument('--interval', type=float, default=30)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--in-process-rebuild', action='store_false', dest='isolate_rebuild',
                        help='Keep rebuild imports in the parent (default: disposable worker)')
    parser.add_argument('--worker-state', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_state:
        state = json.loads(args.worker_state)
        print(json.dumps(confirmed_rebuild(args, datetime.fromisoformat(state['at']), state)), flush=True)
        return 0
    if args.interval <= 0 or args.tip.tzinfo is None:
        parser.error('positive interval and timezone-aware tip required')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / 'watchdog.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, 'watchdog already running\n')
        while True:
            try:
                print(json.dumps(tick(args)), flush=True)
            except Exception as exc:
                error = dict(at=datetime.now(timezone.utc).isoformat(), status='ERROR', error=str(exc), orders_placed=False)
                write(args.output_dir / 'watchdog_last.json', json.dumps(error, indent=2) + '\n')
                print(json.dumps(error), flush=True)
                if args.once:
                    return 1
            if args.once:
                return 0
            time.sleep(args.interval)


if __name__ == '__main__':
    raise SystemExit(main())
