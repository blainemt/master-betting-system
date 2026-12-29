#!/usr/bin/env python3
"""Synthetic-only paper queue certificate; no exchange connection or order placement."""
from dataclasses import dataclass
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_131'))
from replay import Quote, Decision, replay

REQUIRED = ('complete_unified_stream', 'fifo_and_hidden_bound', 'arrival_ordering',
            'unique_trade_ids', 'priority_at_arrival')

@dataclass(frozen=True)
class Event:
    ticker: str
    epoch: str
    seq: int
    t: int
    kind: str  # heartbeat, quote, trade, halt
    trade_id: str = ''
    side: str = ''
    aggressor: str = ''
    price: int = 0
    qty: int = 0


@dataclass(frozen=True)
class QueueBound:
    ticker: str
    side: str
    price: int
    arrival: int
    stress: int
    quantity: int
    evidence_id: str


def certify(decision, initial, events, queue_bound, epoch, attestations, stress=0):
    """All attestations are *assumptions*; result does not authenticate any feed."""
    def out(status, reason, **extra):
        return {'status': status, 'reason': reason, **extra}
    if not isinstance(decision, Decision) or not isinstance(initial, Quote):
        return out('ineligible', 'bad_placement')
    # Require a quote at actual arrival, after which the hypothetical order joins.
    if initial.t != decision.t:
        return out('ineligible', 'arrival_not_synchronized')
    p = replay(decision, [initial], stress)
    if p['status'] != 'censored' or p['reason'] != 'missing_expiry_observation':
        return out('ineligible', 'invalid_or_marketable_placement')
    price = p['price_cents']
    if (not isinstance(queue_bound, QueueBound) or queue_bound.ticker != decision.ticker
            or queue_bound.side != decision.side or queue_bound.price != price
            or queue_bound.arrival != decision.t or type(queue_bound.stress) is not int
            or queue_bound.stress != stress or type(queue_bound.quantity) is not int
            or queue_bound.quantity < 0 or not isinstance(queue_bound.evidence_id, str)
            or not queue_bound.evidence_id or not isinstance(epoch, str)
            or not epoch or not isinstance(attestations, dict)
            or any(attestations.get(k) is not True for k in REQUIRED)):
        return out('ineligible', 'missing_queue_or_assumptions')
    expiry = decision.tip - 60
    seq, last_t, executed = initial.seq, decision.t, 0
    ids = set()
    for e in events:
        if not isinstance(e, Event) or e.ticker != decision.ticker or e.epoch != epoch:
            return out('censored', 'identity_or_epoch', executed=executed)
        if (type(e.seq) is not int or type(e.t) is not int or e.seq != seq + 1
                or e.t <= last_t):
            return out('censored', 'sequence_or_time', executed=executed)
        if e.t - last_t > 120:
            return out('censored', 'coverage_gap', executed=executed)
        if e.kind not in ('heartbeat', 'quote', 'trade', 'halt'):
            return out('censored', 'unknown_event', executed=executed)
        if e.kind == 'halt':
            return out('censored', 'halt', executed=executed)
        if e.kind == 'trade':
            if (not isinstance(e.trade_id, str) or not e.trade_id or e.trade_id in ids
                    or e.side not in ('yes', 'no') or e.aggressor not in ('buy', 'sell')
                    or type(e.price) is not int or not 1 <= e.price <= 99
                    or type(e.qty) is not int or e.qty <= 0):
                return out('censored', 'invalid_or_duplicate_trade', executed=executed)
            ids.add(e.trade_id)
        if e.t >= expiry:
            return out('complete_unfilled', 'covered_to_expiry', executed=executed,
                       price_cents=price)
        if (e.kind == 'trade' and e.side == decision.side and e.aggressor == 'sell'
                and e.price == price):
            executed += e.qty
            if executed > queue_bound.quantity:
                return out('conditional_fill', 'queue_bound_exceeded', executed=executed,
                           price_cents=price, time_to_fill=e.t-decision.t)
        seq, last_t = e.seq, e.t
    return out('censored', 'missing_expiry_observation', executed=executed)
