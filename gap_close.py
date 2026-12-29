"""BUG-042: index-friendly pregame-close loader for gap_scan.close_details.

gap_scan.load() is built for the live scan: it pulls every soft/ref book, Kalshi ladders and
news, and its line_snapshot query omits `league`, so the (league, event_id, fetched_at) index
can't be used and each call full-scans line_snapshot (and news_event via first_seen_at<=cut).
close_details called it once per past event -> one full scan per event on the post-Dec 9 backlog.

The close only needs reference-book (REFS) quotes at the last pregame capture, so this reads
exactly those rows with index-usable predicates and returns the same index_refs() structure.
Read-only connections; no schema/index changes.
"""
import sqlite3
from datetime import timedelta
from pathlib import Path

import gap_scan as g
from models.harness import norm_name


def load_close_refs(event_id, start, master=None, snap=None, hours=18):
    as_of = g.utc(start) - timedelta(seconds=1)
    lookback, cut = (as_of - timedelta(hours=hours)).isoformat(), as_of.isoformat()
    master = master or str(g.data_dir() / 'master.db'); snap = snap or str(g.snapshot_path())
    refs = list(g.REFS); ph = ','.join('?' * len(refs))
    rows = []

    def add(r, book, origin):
        rows.append(dict(book=book, league=r['league'], event_id=str(r['event_id']), market=r['market'], player=r['player'] or None,
                         pnorm=norm_name(r['player'] or ''), selection=r['selection'], line=r['line'], price=r['price'],
                         ask=None, ask_size=None, fetched_at=r['fetched_at'], origin=origin, quote_id=r['id']))
    m = sqlite3.connect('file:' + master + '?mode=ro', uri=True, timeout=10); m.row_factory = sqlite3.Row
    try:
        ev = m.execute('SELECT league FROM events WHERE event_id=?', (event_id,)).fetchone()
        for r in m.execute(f'SELECT * FROM quotes WHERE event_id=? AND book IN ({ph}) AND fetched_at>? AND fetched_at<=? AND pregame=1',
                           [event_id] + refs + [lookback, cut]):
            add(r, r['book'], 'master.quotes')
    finally:
        m.close()
    if ev is not None and Path(snap).exists():
        s = sqlite3.connect('file:' + snap + '?mode=ro', uri=True, timeout=10); s.row_factory = sqlite3.Row
        try:
            for r in s.execute(f'SELECT * FROM line_snapshot WHERE league=? AND event_id=? AND fetched_at>? AND fetched_at<=? AND source IN ({ph}) AND price IS NOT NULL',
                               [ev['league'], event_id, lookback, cut] + refs):
                add(r, r['source'], 'snapshots.line_snapshot')
        finally:
            s.close()
    return g.index_refs(g._latest(rows))
