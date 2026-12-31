#!/usr/bin/env python3
"""GB-221 item 6: ladder construction that turns leg accuracy into payout.

For the 250x / 500x / 1000x tiers, keep adding qualifying legs (same 85% floor, same Kalshi
compatibility rules: one line per player-stat / market unit, per-event limits, no logical conflicts)
until the ticket's POSTED multiple reaches what the posted->filled curve says is needed for the
tier's FILLED target (250x filled needs ~523x posted, 500x ~1094x). The 1000x tier takes every
qualifying compatible leg (the curve does not reach a filled 1000x at any realistic posted multiple,
so more qualifying legs is the only lever). Legs are added in the live rank order (0.85-0.92 band and
largest model edge first), so added legs are the same quality as the legs already on the ticket.

Pure function module: no network, no orders. Used by the replay and by the shadow builder."""
import math

TIERS_BIG = (250.0, 500.0, 1000.0)
# Posted needed for a filled target, from the ARXIV-1 isotonic curve (fill_curve.py refit: 534 / 1097).
POSTED_NEEDED = {250.0: 523.2, 500.0: 1094.1, 1000.0: None}


def _ask(l):
    try:
        return float(l.get('side_ask'))
    except (TypeError, ValueError):
        return None


def posted(legs):
    p = 1.0
    for l in legs:
        a = _ask(l)
        if a and 0 < a < 1:
            p /= a
    return p


def key(l):
    return (str(l.get('ticker') or l.get('market_ticker')), str(l.get('side') or 'yes').lower())


def extend(base, pool, target_posted, compatible, rank, size_max=None):
    """Add qualifying legs from pool to base until posted >= target_posted (None = add all)."""
    sel = [dict(l) for l in base or []]
    have = {key(l) for l in sel}
    cands = sorted([l for l in pool if key(l) not in have], key=rank)
    for l in cands:
        if target_posted is not None and posted(sel) >= target_posted:
            break
        if size_max and len(sel) >= size_max:
            break
        if compatible(sel, l):
            sel.append(dict(l))
    return sel


def build_more_legs(current_rungs, qualifying, compatible, rank, size_max=None, posted_needed=None):
    """current_rungs: {tier: legs} as the live builder produced them. qualifying: legs passing the
    live 85% floor and every live gate. Returns {tier: legs} with 250x+ tiers extended."""
    need = dict(POSTED_NEEDED)
    if posted_needed:
        need.update(posted_needed)
    out = {}
    for t, legs in current_rungs.items():
        tf = float(t)
        if tf in TIERS_BIG:
            out[t] = extend(legs, qualifying, need.get(tf), compatible, rank, size_max)
        else:
            out[t] = [dict(l) for l in legs]
    return out
