"""Logging-only sportsbook main-line fields for Kalshi prop legs.

Adds main_line and dist_below_main from engine.book_floor.QuoteIndex's
book_nb_anchor. Does not blend, gate, price, or change selection. Missing
coverage stays None; nothing is invented.

Set MAIN_LINE_INDEX=0 to skip database I/O (tests / pick-identity dry runs).
Connections, when used, are read-only. Failures return an empty index or
null fields and never raise into the builder.
"""
from __future__ import annotations

import math
import os
import sqlite3

from engine.book_floor import QuoteIndex


def fields(book_nb_anchor, alt_k):
    """Return {main_line, dist_below_main} from an anchor dict and alt strike.

    main_line is book_nb_anchor['line'] as a float, or None if there is no
    usable anchor. dist_below_main is main_line - alt_k, or None if main_line
    or alt_k is missing/invalid.
    """
    main = None
    if book_nb_anchor and isinstance(book_nb_anchor, dict):
        raw = book_nb_anchor.get('line')
        if raw is not None:
            try:
                val = float(raw)
            except (TypeError, ValueError):
                val = None
            if val is not None and math.isfinite(val):
                main = val
    dist = None
    if main is not None and alt_k is not None:
        try:
            k = float(alt_k)
        except (TypeError, ValueError):
            k = None
        if k is not None and math.isfinite(k):
            dist = main - k
    return dict(main_line=main, dist_below_main=dist)


def fields_from_index(index, league, event_id, player, market, alt_k, start_utc, asof):
    """Look up book_nb_anchor and return logging fields. Never raises."""
    try:
        if index is None or event_id is None or player is None or start_utc is None or asof is None:
            return fields(None, alt_k)
        packed = index.fields(league, event_id, player, market, alt_k, start_utc, asof)
        return fields(packed.get('book_nb_anchor') if isinstance(packed, dict) else None, alt_k)
    except Exception:
        return fields(None, alt_k)


def for_pool_leg(c, index, games=None, asof=None):
    """Fields for a pool/build5 candidate. Copies already-logged values.

    If main_line and dist_below_main are already on the candidate (including
    explicit None), they are copied and no lookup runs. If book_nb_anchor is
    present, fields() is used. Otherwise QuoteIndex is queried. Never raises.
    """
    try:
        if 'main_line' in c and 'dist_below_main' in c:
            return dict(main_line=c.get('main_line'), dist_below_main=c.get('dist_below_main'))
        if 'book_nb_anchor' in c:
            return fields(c.get('book_nb_anchor'), c.get('k'))
        games = games or {}
        g = games.get(f"{c.get('lg')}:{c.get('game')}") or {}
        eid = g.get('eid') or c.get('event_id') or c.get('eid')
        start = c.get('tip') or g.get('tip')
        return fields_from_index(index, c.get('lg'), eid, c.get('player'), c.get('mk'), c.get('k'), start, asof)
    except Exception:
        return fields(None, c.get('k') if isinstance(c, dict) else None)


def load_index(event_ids, root=None):
    """Read-only QuoteIndex for the given event ids, or empty on skip/failure."""
    if os.environ.get('MAIN_LINE_INDEX') == '0':
        return QuoteIndex()
    ids = [str(x) for x in (event_ids or []) if x is not None and str(x)]
    if not ids:
        return QuoteIndex()
    if root is None:
        # research/live_snipe/dec03_hp and research/codex_manager/main_line_logging
        # are both three levels below the repo root.
        root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
    master = os.path.join(root, 'data', 'master.db')
    snaps = os.path.join(root, 'data', 'snapshots.db')
    cm = cs = None
    try:
        cm = _ro(master)
        cs = _ro(snaps)
        return QuoteIndex.from_connections(cm, cs, ids)
    except Exception:
        return QuoteIndex()
    finally:
        for conn in (cm, cs):
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def _ro(path):
    conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    return conn
