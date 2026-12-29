"""Forward paper angle paper:nfl_alt_dist (PREREG_NFL_ALT_DIST.md, forward section).

At T-60m, from recorded KXNFLSPREAD/KXNFLTOTAL ladders <=120 s old: fit the ladder-implied location
under the frozen empirical residual shape (nflverse 2015-2025), and freeze every side whose fair
probability beats ask + exact one-contract fee by >= 5pp. Pregame only; no network.
"""
import json
from datetime import timedelta

TAG = 'paper:nfl_alt_dist'
_SHAPES = {}


def shapes():
    if not _SHAPES:
        import os
        from pathlib import Path
        from edge_lab.nfl_alt_dist import residuals, Shape
        data = Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parents[1] / 'data'))
        sp, tot = residuals(data, 2025)
        _SHAPES.update(SPREAD=Shape(sp), TOTAL=Shape(tot))
    return _SHAPES


def candidates(event, ladders, decision):
    from app import team_match
    from models.lab.kalshi_alt import fee
    from .schedule import utc
    latest = {}
    for l in sorted(ladders, key=lambda l: l['fetched_at'], reverse=True):
        if l['event_id'] != event['event_id'] or l['market'] not in ('SPREAD', 'TOTAL'):
            continue
        age = (decision - utc(l['fetched_at'])).total_seconds()
        if 0 <= age <= 120:
            latest.setdefault(l['ticker'], l)
    out = []
    for market in ('SPREAD', 'TOTAL'):
        rows = []
        for l in latest.values():
            if l['market'] != market or l['line'] is None:
                continue
            if market == 'SPREAD':
                team = l.get('team') or json.loads(l['raw_json'] or '{}').get('yes_sub_title', '').split(' wins by over ')[0]
                side = next((s for s in ('home', 'away') if team_match(team, event[s], event.get(s + '_abbr'))), None)
                if not side:
                    continue
                x, sign = -float(l['line']), (1 if side == 'home' else -1)
            else:
                x, sign = float(l['line']), 1
            rows.append((l, x, sign))
        sh = shapes()[market]
        pts = [(x, s, (l['yes_bid'] + l['yes_ask']) / 2) for l, x, s in rows if l['yes_bid'] is not None and l['yes_ask'] is not None and .15 <= (l['yes_bid'] + l['yes_ask']) / 2 <= .85]
        if len(pts) < 2:
            continue
        m = sh.fit_location(pts)
        for l, x, sign in rows:
            fy = sh.p(x, sign, m)
            for prefix, prob in (('yes', fy), ('no', 1 - fy)):
                ask = l[prefix + '_ask']; size = l[prefix + '_ask_size']
                if prefix == 'no' and size is None:
                    size = l['yes_bid_size']
                if ask is None or not 0 < ask < 1 or size is None or size < 1:
                    continue
                cost = ask + fee(ask); gap = prob - cost
                if gap < .05 - 1e-12:
                    continue
                if market == 'SPREAD':
                    team_side = 'home' if sign > 0 else 'away'
                    selection = team_side if prefix == 'yes' else {'home': 'away', 'away': 'home'}[team_side]
                    line = l['line'] if prefix == 'yes' else -l['line']
                else:
                    selection = 'over' if prefix == 'yes' else 'under'; line = l['line']
                out.append(dict(league='nfl', event_id=event['event_id'], start_utc=event['start_utc'], player='', market=market, selection=selection, line=line,
                                venue='Kalshi', venue_price=ask, venue_implied=cost, fair_prob=prob, p=prob, p_model=prob, p_market=None, abs_edge=gap, rel_edge=prob / cost - 1,
                                leg_key='nfl-alt-dist:' + l['ticker'] + ':' + prefix,
                                book_prices=[dict(ticker=l['ticker'], fetched_at=l['fetched_at'], ask=ask, size=size, location=m, shape_sd=sh.sd, fee=fee(ask))],
                                flags=[TAG, 'kalshi-ticker:' + l['ticker'], 'kalshi-side:' + prefix, f'location:{m:.2f}', 'shape:empirical nflverse 2015-2025', 'paper only'],
                                ranking_source=TAG, page='scheduler:nfl_alt_dist'))
    return out


def freeze_event(a, event, ladders, decision):
    import edge_log
    legs = candidates(event, ladders, decision)
    return edge_log.log_legs(a, legs) if legs else 0
