"""Read-only accessor for recorded Kalshi alt ladders (snapshots.db.kalshi_ladder_snapshot).

For consumers (gap scanner, Top 100 lists, MODEL_V2 venue layer). No network access.

    from models.lab.kalshi_ladders import latest, break_even
    rows = latest(snap_conn, ['401909834'], as_of='2026-10-21T22:00:00+00:00')

Each row is one strike side: dict(event_id, ticker, series, market, player, line, side, ask,
ask_size, break_even, fetched_at, age_s, start_utc, team). The meaning of `side` and `line`:
- props (market 'PROP:*'): YES = 'over', i.e. stat >= threshold; line = floor_strike (x.5).
  NO = 'under' at the same line.
- TOTAL: YES = 'over' line; NO = 'under' line.
- SPREAD: YES = `team` wins by more than line (team-relative). NO = the other side (team does
  not cover). `team` comes from yes_sub_title; mapping it to home/away is the caller's job.
break_even uses the exact Kalshi taker fee for one contract, ceil(7*p*(1-p)) cents, which matches
Addendum A. Rows with no ask, an ask outside (0,1), or a known ask size < 1 are dropped. When the
NO size is missing it is recovered from the YES bid size, which is valid for a binary book.
"""
import json
from datetime import datetime, timezone

from models.lab.kalshi_alt import fee


def break_even(ask):
    return ask + fee(ask)


def _utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(timezone.utc)


def latest(conn, event_ids, as_of=None, max_age_s=900, markets=None):
    """Latest snapshot per ticker at or before as_of, no older than max_age_s."""
    if not event_ids:
        return []
    as_of = _utc(as_of) if isinstance(as_of, str) else (as_of or datetime.now(timezone.utc))
    ph = ','.join('?' * len(event_ids))
    q = (f'SELECT * FROM kalshi_ladder_snapshot WHERE event_id IN ({ph}) AND fetched_at<=? '
         'ORDER BY fetched_at DESC')
    seen, out = set(), []
    cur = conn.execute(q, list(event_ids) + [as_of.isoformat()])
    cols = [d[0] for d in cur.description]
    for row in cur:
        r = dict(zip(cols, row))
        if r['ticker'] in seen:
            continue
        seen.add(r['ticker'])
        age = (as_of - _utc(r['fetched_at'])).total_seconds()
        if age > max_age_s or r['market'] == 'COMBO' or (markets and r['market'] not in markets):
            continue
        team = None
        if r['market'] == 'SPREAD':
            sub = json.loads(r['raw_json'] or '{}').get('yes_sub_title', '')
            team = sub.split(' wins by over ')[0] or None
        yes_side, no_side = ('cover', 'not_cover') if r['market'] == 'SPREAD' else ('over', 'under')
        for prefix, side in (('yes', yes_side), ('no', no_side)):
            ask = r[prefix + '_ask']
            size = r[prefix + '_ask_size']
            if prefix == 'no' and size is None:
                size = r['yes_bid_size']
            if ask is None or not 0 < ask < 1 or (size is not None and size < 1):
                continue
            out.append(dict(event_id=r['event_id'], ticker=r['ticker'], series=r['series'], market=r['market'],
                            player=r['player'], line=r['line'], side=side, ask=ask, ask_size=size,
                            break_even=break_even(ask), fetched_at=r['fetched_at'], age_s=age,
                            start_utc=r['start_utc'], team=team))
    return out
