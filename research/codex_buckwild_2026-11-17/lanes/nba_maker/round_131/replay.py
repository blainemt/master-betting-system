#!/usr/bin/env python3
"""Offline synthetic research replay. No network, recorder access, orders or fills."""
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class Quote:
    ticker: str
    t: int
    seq: int
    yes: Optional[int] = None
    no: Optional[int] = None
    yes_size: Optional[int] = None
    no_size: Optional[int] = None
    status: str = 'open'

@dataclass(frozen=True)
class Decision:
    ticker: str
    side: str
    t: int
    tip: int
    rule: str


def valid_book(q):
    vals = (q.yes, q.no, q.yes_size, q.no_size)
    return (q.status == 'open' and all(type(x) is int for x in vals)
            and 0 <= q.yes <= 99 and 0 <= q.no <= 99
            and q.yes + q.no < 100 and q.yes_size > 0 and q.no_size > 0)


def replay(d, quotes, stress=0):
    def result(status, reason, **kw):
        return dict(status=status, reason=reason, **kw)
    if (not isinstance(d.ticker, str) or not d.ticker or d.side not in ('yes', 'no')
        or type(d.t) is not int or type(d.tip) is not int or type(stress) is not int
        or stress not in (0, 1) or d.rule not in ('mid', 'mid-1c', 'mid-2c', 'bid+1c')
        or d.tip - 60 <= d.t):
        return result('ineligible', 'invalid_decision')
    # Preserve source ordering. Do not silently sort or repair chronology.
    prior = []
    for i, q in enumerate(quotes):
        if not isinstance(q, Quote) or type(q.t) is not int or type(q.seq) is not int or q.ticker != d.ticker:
            return result('ineligible', 'invalid_identity_or_clock')
        if q.t > d.t:
            break
        if prior and (q.t <= prior[-1].t or q.seq != prior[-1].seq + 1):
            return result('ineligible', 'prior_chronology')
        prior.append(q)
    else:
        i = len(quotes)
    if not prior:
        return result('ineligible', 'no_initial_book')
    q = prior[-1]
    if d.t - q.t > 120:
        return result('ineligible', 'stale_initial_book')
    if not valid_book(q):
        return result('ineligible', 'invalid_initial_book')
    bid = q.yes if d.side == 'yes' else q.no
    ask = 100 - (q.no if d.side == 'yes' else q.yes)
    midpoint_twice = bid + ask
    price = {'mid': midpoint_twice // 2, 'mid-1c': midpoint_twice // 2 - 1,
             'mid-2c': midpoint_twice // 2 - 2, 'bid+1c': bid + 1}[d.rule] + stress
    details = dict(price_cents=price, bid_cents=bid, ask_cents=ask,
                   midpoint_cents=midpoint_twice / 2, stress_cents=stress)
    if not 1 <= price <= 99:
        return result('ineligible', 'price_out_of_range', **details)
    if d.rule == 'bid+1c' and 2 * price > midpoint_twice:
        return result('ineligible', 'bid_plus_one_above_mid', **details)
    if price >= ask:
        return result('ineligible', 'marketable', **details)
    prev = q
    expiry = d.tip - 60
    for nxt in quotes[i:]:
        if (not isinstance(nxt, Quote) or nxt.ticker != d.ticker
                or type(nxt.t) is not int or type(nxt.seq) is not int):
            return result('censored', 'invalid_identity_or_clock', **details)
        if nxt.t <= prev.t or nxt.seq != prev.seq + 1:
            return result('censored', 'sequence_or_time_gap', **details)
        if nxt.t - prev.t > 120:
            return result('censored', 'quote_gap', **details)
        if nxt.status != 'open':
            return result('censored', 'halt_or_unknown_status', **details)
        if not valid_book(nxt):
            return result('censored', 'invalid_subsequent_book', **details)
        # Post-expiry observations prove coverage, never a pre-expiry cross.
        if nxt.t >= expiry:
            return result('complete_non_crossing', 'covered_to_expiry', **details)
        next_ask = 100 - (nxt.no if d.side == 'yes' else nxt.yes)
        if next_ask < price:
            return result('crossing_only', 'strict_through', time_to_cross=nxt.t-d.t,
                          fill_lower=0, fill_upper=1, **details)
        prev = nxt
    return result('censored', 'missing_expiry_observation', **details)
