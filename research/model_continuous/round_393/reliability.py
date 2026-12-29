"""Synthetic/offline clock reliability arithmetic. Eligibility is caller's duty."""
import math
from numbers import Real


def _integer(v, name, minimum=0):
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')
    return v


def _prob(v, name):
    if isinstance(v, bool) or not isinstance(v, Real) or not math.isfinite(v) or not 0 <= v <= 1:
        raise ValueError(f'{name} must be a finite probability')
    return float(v)


def reliability(rows):
    """Return overlapping period, Q4 last-six and Fox cells by sport/market.

    Each input is one snapshot. A supplied ask must be paired to the same
    snapshot; missing asks are counted, never imputed. This function does not
    establish timestamps, selection, deduplication, or point-in-time custody.
    """
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError('rows must be a nonempty list or tuple')
    groups = {}
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError('each row must be a dictionary')
        sport, market, game = r.get('sport'), r.get('market'), r.get('game')
        if sport not in ('NBA', 'NFL') or not isinstance(market, str) or not market.strip() or not isinstance(game, str) or not game.strip():
            raise ValueError('invalid sport, market or game')
        period = _integer(r.get('period'), 'period', 1)
        seconds = _integer(r.get('seconds'), 'seconds')
        current = _integer(r.get('current'), 'current')
        y = _integer(r.get('y'), 'y')
        if y not in (0, 1):
            raise ValueError('y must be 0 or 1')
        if sport == 'NFL' and period > 4:
            raise ValueError('NFL overtime is unsupported')
        max_seconds = 300 if period > 4 else (720 if sport == 'NBA' else 900)
        if seconds > max_seconds:
            raise ValueError('clock exceeds period length')
        clock, ignore = _prob(r.get('clock'), 'clock'), _prob(r.get('ignore'), 'ignore')
        ask = _prob(r['ask'], 'ask') if 'ask' in r else None
        cells = [f'Q{period}' if period <= 4 else 'OT']
        if period == 4 and seconds <= 360:
            cells.append('Q4_last_6')
        if current == 0 and ignore >= .8:
            cells.append('fox')
        for cell in cells:
            groups.setdefault((sport, market, cell), []).append((game, clock, ignore, y, ask))
    result = []
    for (sport, market, cell), items in sorted(groups.items()):
        n = len(items)
        asks = [x[4] for x in items if x[4] is not None]
        result.append(dict(sport=sport, market=market, cell=cell, n=n,
                           n_games=len({x[0] for x in items}),
                           mean_clock=math.fsum(x[1] for x in items) / n,
                           mean_ignore=math.fsum(x[2] for x in items) / n,
                           hit_rate=math.fsum(x[3] for x in items) / n,
                           n_ask=len(asks), mean_ask=math.fsum(asks) / len(asks) if asks else None))
    return result
