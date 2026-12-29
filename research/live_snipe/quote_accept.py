"""Kalshi combo (MVE) RFQ quote-acceptance safety gate.

Bug fixed 2026-10-29: C5 accepted the FIRST open RFQ quote (yes 0.292 = 3.4x) because the old rule only
refused quotes > 3.5x worse than the posted-price parlay (ask product 0.1476 = 6.8x). New rule:
  1. collect quotes for at least MIN_COLLECT_S seconds (and keep collecting until MIN_QUOTES arrive or
     MAX_COLLECT_S passes) before any accept;
  2. consider only the best (lowest yes price) open quote;
  3. refuse unless its multiplier pays >= MIN_PAYOUT_RATIO (0.80) of the posted-price multiplier
     1/prod(ask), i.e. yes_price <= prod_ask / MIN_PAYOUT_RATIO.
Env overrides may only make the gate stricter (ratio can be raised, never lowered below 0.80).
"""
import os

FLOOR_RATIO = 0.80
MIN_PAYOUT_RATIO = max(FLOOR_RATIO, float(os.environ.get('KALSHI_MIN_PAYOUT_RATIO', FLOOR_RATIO)))
MIN_COLLECT_S = max(30.0, float(os.environ.get('KALSHI_QUOTE_MIN_COLLECT_S', 30)))
MAX_COLLECT_S = max(MIN_COLLECT_S, float(os.environ.get('KALSHI_QUOTE_MAX_COLLECT_S', 75)))
MIN_QUOTES = max(2, int(os.environ.get('KALSHI_QUOTE_MIN_QUOTES', 2)))


def posted_multiplier(prod_ask):
    return 1.0 / prod_ask if prod_ask and prod_ask > 0 else 0.0


def payout_ratio(yes_price, prod_ask):
    """Quote multiplier as a fraction of the posted-price parlay multiplier (1.0 = fair to posted)."""
    if not yes_price or yes_price <= 0 or not prod_ask or prod_ask <= 0:
        return 0.0
    return (1.0 / yes_price) / (1.0 / prod_ask)


def acceptable(yes_price, prod_ask, ratio=None):
    r = MIN_PAYOUT_RATIO if ratio is None else max(FLOOR_RATIO, ratio)
    return payout_ratio(yes_price, prod_ask) >= r - 1e-12


def ready(elapsed_s, n_quotes):
    """True once enough time has passed to pick a quote: >= MIN_COLLECT_S and (>= MIN_QUOTES or >= MAX_COLLECT_S)."""
    if elapsed_s < MIN_COLLECT_S:
        return False
    return n_quotes >= MIN_QUOTES or elapsed_s >= MAX_COLLECT_S


def yes_of(q):
    return 1 - float(q['no_bid_dollars'])


def choose(quotes, prod_ask, elapsed_s, extra_ok=None):
    """Return (quote|None, reason). quotes: open Kalshi RFQ quotes (dicts with no_bid_dollars).
    extra_ok(yes, prod_ask) is an optional bet-specific rule that must ALSO pass."""
    qs = [q for q in quotes if q.get('status', 'open') == 'open' and q.get('no_bid_dollars') is not None]
    if not ready(elapsed_s, len(qs)):
        return None, f'collecting ({len(qs)} quotes, {elapsed_s:.0f}s)'
    if not qs:
        return None, 'no quotes'
    best = min(qs, key=yes_of)
    y = yes_of(best)
    pr = payout_ratio(y, prod_ask)
    if not acceptable(y, prod_ask):
        return None, f'refuse: best quote {1/y:.1f}x = {pr:.0%} of posted {posted_multiplier(prod_ask):.1f}x (< {MIN_PAYOUT_RATIO:.0%})'
    if extra_ok is not None and not extra_ok(y, prod_ask):
        return None, 'refuse: bet-specific rule'
    return best, f'accept: {1/y:.1f}x = {pr:.0%} of posted {posted_multiplier(prod_ask):.1f}x'
