"""Freeze the preregistered NFL alternate-line paper angle (§4)."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

from nfl_factors import alt_dist
from models.lab.kalshi_alt import fee

TAG = 'paper:nfl_alt_dist'


def _utc(value):
    dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _implied(price):
    if price is None or float(price) == 0:
        return None
    price = float(price)
    return 100 / (price + 100) if price > 0 else -price / (100 - price)


def _paired(rows):
    """Pairwise no-vig probabilities keyed by book, market, side and line."""
    prices = {(r['book'], r['market'], r['selection'], r['line']): _implied(r['price'])
              for r in rows if r['book'].lower() != 'kalshi'}
    out = {}
    opposite = dict(home='away', away='home', over='under', under='over')
    for key, p in prices.items():
        book, market, side, line = key
        other = prices.get((book, market, opposite[side], -line if market == 'SPREAD' else line))
        if p is not None and other is not None:
            out[key] = p / (p + other)
    return out


def _anchor(rows, market, paired):
    side = 'home' if market == 'SPREAD' else 'over'
    mains = {}
    for (book, m, s, line), p in paired.items():
        if m == market and s == side:
            candidate = (abs(p - .5), line)
            if book not in mains or candidate < mains[book]:
                mains[book] = candidate
    if mains:
        return median(-v[1] if market == 'SPREAD' else v[1] for v in mains.values()), 'anchor:books'
    points = sorted((-r['line'] if market == 'SPREAD' else r['line'], r['ask'] - r['spread'] / 2)
                    for r in rows if r['market'] == market and r['selection'] == side
                    and r['book'].lower() == 'kalshi' and r['ask'] is not None and r['spread'] is not None)
    for x, p in points:
        if p == .5:
            return x, 'anchor:kalshi'
    for (x0, p0), (x1, p1) in zip(points, points[1:]):
        if (p0 - .5) * (p1 - .5) < 0:
            return x0 + (.5 - p0) * (x1 - x0) / (p1 - p0), 'anchor:kalshi'
    return None, None


def freeze(a, now=None, dry=False):
    now = _utc(now) if now is not None else datetime.now(timezone.utc)
    legs = []
    with a.db() as c:
        cursor = c.execute("SELECT event_id,start_utc FROM events WHERE league='nfl' AND NOT EXISTS "
                           "(SELECT 1 FROM pick_log p WHERE p.event_id=events.event_id AND p.flags LIKE ?)",
                           ('%' + TAG + '%',))
        events = [tuple(r) for r in cursor]
        for event_id, start in events:
            if not now + timedelta(minutes=5) < _utc(start) <= now + timedelta(minutes=90):
                continue
            cursor = c.execute("SELECT * FROM quotes WHERE event_id=? AND league='nfl' AND pregame=1 "
                               "AND market IN ('SPREAD','TOTAL')", (event_id,))
            names = [d[0] for d in cursor.description]
            fresh = []
            latest = {}
            for raw in cursor:
                r = dict(zip(names, raw))
                stamp = _utc(r['fetched_at'])
                if not now - timedelta(minutes=20) <= stamp <= now or r['line'] is None:
                    continue
                if r['selection'] not in (('home', 'away') if r['market'] == 'SPREAD' else ('over', 'under')):
                    continue
                r['line'] = float(r['line'])
                key = (r['book'], r['market'])
                latest[key] = max(latest.get(key, stamp), stamp)
                fresh.append((stamp, r))
            rows = [r for stamp, r in fresh if stamp == latest[r['book'], r['market']]]
            paired = _paired(rows)
            for market in ('SPREAD', 'TOTAL'):
                anchor, flag = _anchor(rows, market, paired)
                if anchor is None:
                    continue
                offers = defaultdict(list)
                for r in rows:
                    if r['market'] == market and not r['line'].is_integer():
                        venue = 'Kalshi' if r['book'].lower() == 'kalshi' else 'books-median'
                        offers[venue, r['selection'], r['line']].append(r)
                for (venue, selection, line), refs in offers.items():
                    if venue == 'Kalshi':
                        r = refs[0]
                        ask = r['ask']
                        if ask is None or not 0 < ask < 1:
                            continue
                        cost, price = ask + fee(ask), ask
                        p_market = ask - r['spread'] / 2 if r['spread'] is not None else None
                    else:
                        probs = [p for r in refs if (p := _implied(r['price'])) is not None]
                        if not probs:
                            continue
                        cost = median(probs)
                        price = 100 * (1 - cost) / cost if cost <= .5 else -100 * cost / (1 - cost)
                        nv = [paired[k] for r in refs
                              if (k := (r['book'], market, selection, line)) in paired]
                        p_market = median(nv) if nv else None
                    if not .05 <= cost <= .95:
                        continue
                    p = alt_dist.prob(market, selection, line, anchor, asof=now.date().isoformat())
                    if p - cost < .05 - 1e-12:
                        continue
                    strike = (-line if selection == 'home' else line) if market == 'SPREAD' else line
                    legs.append(dict(league='nfl', event_id=event_id, start_utc=start, player='',
                                     market=market, selection=selection, line=line, venue=venue,
                                     venue_price=price, venue_implied=cost, p=p, p_model=p,
                                     p_market=p_market, abs_edge=p-cost,
                                     leg_key=f'nfl:{event_id}:{market}:{selection}:{line}:nfl_alt_dist',
                                     book_prices=refs, flags=[TAG, 'paper only',
                                     f'engine:{alt_dist.ENGINE[market]}-v1', flag,
                                     'dist:%.1f' % abs(strike-anchor)],
                                     ranking_source=TAG, page='scheduler:nfl_alt_dist'))
    if dry:
        return legs
    import edge_log
    return edge_log.log_legs(a, legs)


if __name__ == '__main__':
    import argparse
    import logging
    import os
    import time

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--loop', action='store_true')
    parser.add_argument('--dry', action='store_true')
    args = parser.parse_args()
    os.environ.setdefault('MB_DATA_DIR', '/workspace/master-betting/data')
    os.environ['SCHEDULER'] = '0'
    import app as a

    while True:
        try:
            result = freeze(a, dry=args.dry)
            print(len(result) if args.dry else result, flush=True)
        except Exception:
            logging.exception('NFL alternate-line paper freeze failed')
            if not args.loop:
                raise
        if not args.loop:
            break
        time.sleep(300)
