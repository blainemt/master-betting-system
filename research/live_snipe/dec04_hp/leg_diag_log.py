"""Logging-only diagnostic fields for live Kalshi combo legs.

Persists book_nb, model_incumbent, model_source, ts_quote, and lead_h.
book_nb / model_incumbent / model_source reuse scripts/daily_plan.py list_a
(QuoteIndex.fields + book_floor.blended). The blend is never applied to
model_p and nothing here gates, prices, or changes selection. Missing
coverage stays None; nothing is invented.

Set MAIN_LINE_INDEX=0 to skip database I/O when a caller uses
main_line_log.load_index (this module does not open DBs itself).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

from engine import book_floor


def _finite_unit(value):
    if value is None:
        return None
    try:
        val = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or not 0 <= val <= 1:
        return None
    return val


def parse_dt(value):
    """Parse an ISO timestamp (or datetime) to an aware datetime; else None."""
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).strip().replace('Z', '+00:00'))
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def iso_with_offset(value):
    """Return an ISO-8601 string with a UTC offset, or None."""
    dt = parse_dt(value)
    if dt is None:
        return None
    return dt.isoformat(timespec='seconds')


def lead_hours(ts_quote, start_utc):
    """Hours from ts_quote to scheduled start; None if either is missing."""
    tq, st = parse_dt(ts_quote), parse_dt(start_utc)
    if tq is None or st is None:
        return None
    return (st - tq).total_seconds() / 3600.0


def quote_times(ts_quote, start_utc):
    """Return {ts_quote, lead_h} for a Kalshi ask timestamp and a tip."""
    ts = iso_with_offset(ts_quote)
    return dict(ts_quote=ts, lead_h=lead_hours(ts, start_utc))


def book_components(index, league, event_id, player, market, alt_k, start_utc, asof,
                    model_incumbent, slate_date):
    """book_nb, model_incumbent, model_source — same functions as daily_plan.

    book_nb is QuoteIndex.fields(...)['book_nb'] = P(X >= k) (over / YES scale),
    or None if there is no usable book line. model_incumbent is the caller's
    pre-blend model on that same scale (the live parlay path's analogue of
    daily_plan's p_floor). model_source is book_floor.blended(...)[1].
    The blended probability is discarded; model_p is not changed. Never raises.
    """
    book_nb = None
    try:
        if (index is not None and event_id is not None and player is not None
                and start_utc is not None and asof is not None):
            packed = index.fields(league, event_id, player, market, alt_k, start_utc, asof)
            if isinstance(packed, dict):
                book_nb = _finite_unit(packed.get('book_nb'))
    except Exception:
        book_nb = None
    inc = _finite_unit(model_incumbent)
    try:
        _, source = book_floor.blended(inc, book_nb, slate_date)
    except Exception:
        source = None
    return dict(book_nb=book_nb, model_incumbent=inc, model_source=source)


def for_pool_leg(c, index, games=None, asof=None, slate_date=None, default_ts_quote=None):
    """All five diagnostic fields for a pool/build5 candidate. Never raises.

    Copies already-logged values (including explicit None) when all five keys
    are present. Otherwise looks up book components and fills quote times.
    model_incumbent on the over / P(X>=k) scale is taken from an existing
    field, else from model_p when the bought side is YES (the live path does
    not apply a book blend, so model_p is the pre-blend incumbent on YES).
    NO legs without a stored YES incumbent leave model_incumbent as logged
    or None rather than inventing 1 - model_p.
    """
    try:
        keys = ('book_nb', 'model_incumbent', 'model_source', 'ts_quote', 'lead_h')
        if all(k in c for k in keys):
            return {k: c.get(k) for k in keys}
        games = games or {}
        g = games.get(f"{c.get('lg')}:{c.get('game')}") or {}
        eid = g.get('eid') or c.get('event_id') or c.get('eid')
        start = c.get('tip') or g.get('tip')
        if 'model_incumbent' in c:
            inc = c.get('model_incumbent')
        elif str(c.get('side') or '').lower() == 'yes':
            inc = c.get('model_p')
        else:
            inc = c.get('yes_model_p')
        book = book_components(
            index, c.get('lg'), eid, c.get('player'), c.get('mk'), c.get('k'),
            start, asof, inc, slate_date,
        )
        ts = c.get('ts_quote') or c.get('ask_refetched_pt') or default_ts_quote
        times = quote_times(ts, start)
        return dict(book, **times)
    except Exception:
        return dict(book_nb=None, model_incumbent=None, model_source=None,
                    ts_quote=None, lead_h=None)


def for_cbb_leg(c, default_ts_quote=None):
    """CBB game lines have no Book-NB; only quote time / lead are filled."""
    try:
        start = c.get('tip')
        ts = c.get('ts_quote') or c.get('ask_refetched_pt') or default_ts_quote
        return dict(book_nb=None, model_incumbent=None, model_source=None, **quote_times(ts, start))
    except Exception:
        return dict(book_nb=None, model_incumbent=None, model_source=None,
                    ts_quote=None, lead_h=None)
