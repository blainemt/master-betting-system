#!/usr/bin/env python3
"""Near-tip NHL published-lines capture → rebuild placeable board.

Polls RotoWire NHL lineups until tips pass. When any confirmed skater rows
appear, rebuilds placeable and records HC paper tickets. Empty snapshots expire
started games even while remaining skaters are projected.
Never places orders. Respects robots via recorder Client.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
import time
import traceback
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.pregame import pregame

WAVE = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28'
LOG = WAVE / 'neartip_capture.log'


LOCK_PATH = ROOT / 'data/nhl_neartip_capture.lock'
HTTP_STATE = {'last': {}, 'robots': {}}


@contextmanager
def instance_lock(path=LOCK_PATH):
    """Single poller across output directories, including legacy deployments."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            legacy = False
            for process in Path('/proc').glob('[0-9]*/cmdline'):
                if process.parent.name == str(os.getpid()):
                    continue
                try:
                    argv = process.read_bytes().split(b'\0')
                except OSError:
                    continue
                if (argv and b'python' in argv[0].split(b'/')[-1]
                        and any(a.endswith(b'/nhl_neartip_capture.py') or a == b'nhl_neartip_capture.py' for a in argv[1:2])):
                    legacy = True
                    break
            yield not legacy
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def poll_delay(minutes, interval=180):
    """>120m: 900s; (60,120]m: <=300s; (30,60]m: <=180s;
    (15,30]m: <=60s; <=15m: <=30s.

    Interval customizes those cadences; HTTP robots/backoff still apply.
    """
    # Wake at the next cadence boundary rather than sleeping across it.
    for boundary, cadence in ((120, max(interval, 900)),
                              (60, min(interval, 300)),
                              (30, min(interval, 180)),
                              (15, min(interval, 60))):
        if minutes > boundary:
            return min(cadence, max(1, (minutes - boundary) * 60))
    return min(interval, 30)


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}"
    print(line, flush=True)
    WAVE.mkdir(parents=True, exist_ok=True)
    with LOG.open('a') as f:
        f.write(line + '\n')


def tonight_events(conn, now: datetime, day=None):
    # Strictly pregame; equality at tip is excluded.
    lo = now.isoformat()
    hi = (now + timedelta(hours=8)).isoformat()
    rows = conn.execute(
        "SELECT * FROM events WHERE league='nhl' AND start_utc>? AND start_utc<? ORDER BY start_utc",
        (lo, hi),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if not pregame(d, now):
            continue
        if day and datetime.fromisoformat(d['start_utc'].replace('Z', '+00:00')).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat() != day:
            continue
        d.setdefault('league', 'nhl')
        out.append(d)
    return out


def counts(conn, event_ids):
    if not event_ids:
        return []
    q = ','.join('?' * len(event_ids))
    return conn.execute(
        f"SELECT event_id,status,starter,count(*) n FROM lineup_snapshot "
        f"WHERE league='nhl' AND event_id IN ({q}) GROUP BY 1,2,3 ORDER BY 1,2,3",
        event_ids,
    ).fetchall()


def capture(events, now: datetime) -> int:
    from recorder.http import Client
    from recorder.sources import Sources
    from recorder.storage import connect

    c = connect()
    try:
        day = now.astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat()
        client = Client(backoff=c)
        # Preserve host spacing/robots across polls, but never cache lineup bodies.
        client.last = HTTP_STATE['last']
        client.robots = HTTP_STATE['robots']
        src = Sources(c, client, now, f'neartip-{day}')
        return int(src.nhl_published_lines(events) or 0)
    finally:
        c.close()


def rebuild(day: str) -> dict:
    from scripts.confident_picks_rebuild import rebuild as do_rebuild
    from recorder.storage import path
    db = ROOT / 'data/master.db'
    recorder = path()
    report = do_rebuild(day, db, recorder, write_placeable=True, output_dir=WAVE)
    return report


def evidence_key(conn, event_ids):
    """Ignore fetch times and slots when identifying lineup changes."""
    q = ','.join('?' * len(event_ids))
    rows = conn.execute(
        f"SELECT DISTINCT source,event_id,team,player,starter,status FROM lineup_snapshot "
        f"WHERE league='nhl' AND event_id IN ({q}) ORDER BY 1,2,3,4,5,6",
        event_ids,
    ).fetchall()
    return hashlib.sha256(json.dumps([list(r) for r in rows]).encode()).hexdigest()


def atomic_receipt(target, receipt):
    """Publish complete receipts without exposing partial JSON to readers."""
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as stream:
            name = stream.name
            json.dump(receipt, stream, indent=2)
            stream.write('\n')
        os.replace(name, target)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def handoff(day, key, confirmed_in, *, now=None, retry_seconds=180):
    """Serialize rebuilds; never let unchanged evidence suppress a rebuild."""
    now = now or datetime.now(timezone.utc)
    if retry_seconds <= 0:
        raise ValueError('retry_seconds must be positive')
    if confirmed_in <= 0:
        return dict(status='WAITING', admitted=0, paper_tickets=0)
    WAVE.mkdir(parents=True, exist_ok=True)
    target = WAVE / f'neartip_handoff_{day}.json'
    with (WAVE / f'neartip_handoff_{day}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            report = rebuild(day)
        except Exception as exc:
            # Replace stale success; unchanged evidence must retry next poll.
            atomic_receipt(target, dict(
                day=day, evidence_key=key, confirmed_in=confirmed_in,
                checked_at=now.isoformat(), status='ERROR',
                admitted=0, paper_tickets=0, paper=True, orders_placed=False,
                error=f'{type(exc).__name__}: {exc}'))
            raise
        admitted = len(report.get('admitted_legs') or [])
        ranked = len(report.get('ranked_legs') or [])
        receipt = dict(day=day, evidence_key=key, confirmed_in=confirmed_in,
                       checked_at=now.isoformat(),
                       generated_at=report.get('generated_at'),
                       status='READY' if ranked or admitted else 'EMPTY',
                       ranked_legs=ranked,
                       admitted=admitted, paper_tickets=len(report.get('paper_tickets') or []),
                       tickets_ready=any(t.get('n_legs') in (2, 3, 4)
                                         for t in report.get('paper_tickets') or []),
                       paper=True, orders_placed=False,
                       report=str(WAVE / f'confident_board_{day}.json'),
                       snapshot=report.get('snapshot'))
        atomic_receipt(target, receipt)
        with (WAVE / f'neartip_rebuilds_{day}.jsonl').open('a') as history:
            history.write(json.dumps(dict(receipt, tickets=report.get('paper_tickets') or [])) + '\n')
        return receipt


def main(argv=None):
    global WAVE, LOG
    ap = argparse.ArgumentParser()
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--interval', type=int, default=180, help='seconds between polls')
    ap.add_argument('--date', default=None, help='PT list date YYYY-MM-DD')
    ap.add_argument('--output-dir', type=Path, default=WAVE,
                    help='directory for capture log and handoff receipts')
    args = ap.parse_args(argv)
    WAVE = args.output_dir.resolve()
    LOG = WAVE / 'neartip_capture.log'
    WAVE.mkdir(parents=True, exist_ok=True)
    if args.date:
        date.fromisoformat(args.date)
    from zoneinfo import ZoneInfo
    from recorder.storage import path as recorder_path
    pt = ZoneInfo('America/Los_Angeles')

    if args.interval <= 0:
        ap.error('--interval must be positive')
    with instance_lock() as acquired:
        if not acquired:
            log('another neartip process is active; exiting without capture')
            return 0
        return run_loop(args, pt, recorder_path)


def run_loop(args, pt, recorder_path):
    events = []
    while True:
        now = datetime.now(timezone.utc)
        day = args.date or datetime.now(pt).date().isoformat()
        failed = False
        try:
            with sqlite3.connect(f"file:{(ROOT/'data/master.db').resolve()}?mode=ro", uri=True) as master:
                master.row_factory = sqlite3.Row
                events = tonight_events(master, now, day)
            if not events:
                rebuild(day)
                log('no upcoming NHL events in window; rebuilt and exiting')
                return 0
            ids = [e['event_id'] for e in events]
            log(f"poll events={[(e['away_abbr'],e['home_abbr'],e['start_utc']) for e in events]}")
            capture_error = None
            try:
                n = capture(events, now)
                log(f'capture inserted={n}')
            except Exception as e:
                log(f'capture error: {type(e).__name__}: {e}')
                failed = True
                capture_error = f'{type(e).__name__}: {e}'
                n = -1
            with sqlite3.connect(recorder_path().resolve().as_uri() + '?mode=ro', uri=True) as snap:
                c = counts(snap, ids)
                key = evidence_key(snap, ids)
            conf = sum(r[3] for r in c if r[1] == 'confirmed' and r[2] == 1)
            proj = sum(r[3] for r in c if r[1] == 'projected')
            log(f'lineup confirmed_in={conf} projected={proj} detail={c}')
            receipt = {
                'at': now.isoformat(), 'day': day, 'inserted': n,
                'confirmed_in': conf, 'projected': proj,
                'evidence_key': key, 'capture_error': capture_error,
                'events': events, 'orders_placed': False,
                'counts': [list(x) for x in c],
            }
            (WAVE / 'neartip_last.json').write_text(json.dumps(receipt, indent=2))
            if conf > 0:
                receipt = handoff(day, key, conf)
                log(f"handoff {receipt['status']} admitted={receipt['admitted']} "
                    f"ranked_legs={receipt['ranked_legs']} paper_tickets={receipt['paper_tickets']} (paper only; no orders)")
            else:
                # Expire stale snapshots while later games remain projected.
                report = rebuild(day)
                log(f"no confirmed skaters yet; rebuilt pregame board admitted={len(report.get('admitted_legs') or [])}")
        except Exception:
            failed = True
            log('loop error:\n' + traceback.format_exc())
        if args.once:
            return 1 if failed else 0
        # Stop after last tip + 10m
        if not events:
            time.sleep(args.interval)
            continue
        last_start = max(datetime.fromisoformat(e['start_utc'].replace('Z', '+00:00')) for e in events)
        if now > last_start + timedelta(minutes=10):
            log('past last tip; exiting')
            return 0
        # Continue through later games even after a READY rebuild.
        next_start = min(datetime.fromisoformat(e['start_utc'].replace('Z', '+00:00')) for e in events)
        mins = (next_start - datetime.now(timezone.utc)).total_seconds() / 60
        delay = poll_delay(mins, args.interval)
        log(f'sleep {delay}s (minutes_to_next_tip={mins:.1f})')
        time.sleep(delay)


if __name__ == '__main__':
    raise SystemExit(main() or 0)
