"""PREREG_ALT_DIST §3: venue-implied margin/total SD from de-vigged alt ladders vs our frozen engine."""
import json
import sqlite3
from collections import defaultdict
from statistics import median
from . import alt_dist as A

def dec(a): a = float(a); return 1 + (a / 100 if a > 0 else 100 / -a)

def book_ladders(ev):
    """-> {book: {'SPREAD': {x: p(home margin > x)}, 'TOTAL': {x: p(total > x)}, main_s, main_t}}"""
    out = {}
    for b in ev.get('bookmakers', []):
        d = dict(SPREAD={}, TOTAL={}, main_s=None, main_t=None)
        for m in b['markets']:
            kind = 'SPREAD' if 'spread' in m['key'] else 'TOTAL'
            oc = m['outcomes']
            if kind == 'SPREAD':
                home = {o['point']: o['price'] for o in oc if o['name'] == ev['home_team']}
                away = {o['point']: o['price'] for o in oc if o['name'] == ev['away_team']}
                for pt, ph in home.items():
                    if -pt in away:
                        qh, qa = 1 / dec(ph), 1 / dec(away[-pt]); x = -pt
                        if float(x).is_integer(): continue
                        d['SPREAD'][x] = qh / (qh + qa)
                        if m['key'] == 'spreads': d['main_s'] = -pt
            else:
                ov = {o['point']: o['price'] for o in oc if o['name'] == 'Over'}
                un = {o['point']: o['price'] for o in oc if o['name'] == 'Under'}
                for pt in ov:
                    if pt in un and not float(pt).is_integer():
                        qo, qu = 1 / dec(ov[pt]), 1 / dec(un[pt]); d['TOTAL'][pt] = qo / (qo + qu)
                        if m['key'] == 'totals': d['main_t'] = pt
                if m['key'] == 'totals' and d['main_t'] is None and ov: d['main_t'] = next(iter(ov))
            if m['key'] == 'spreads' and d['main_s'] is None and home: d['main_s'] = -next(iter(home))
        out[b['key']] = d
    return out

def kalshi_ladder(db, event_id):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    out = dict(SPREAD={}, TOTAL={})
    for market in ('SPREAD', 'TOTAL'):
        mx = c.execute("SELECT max(fetched_at) FROM quotes WHERE event_id=? AND book='Kalshi' AND market=?", (event_id, market)).fetchone()[0]
        for sel, line, ask, spr in c.execute("SELECT selection,line,ask,spread FROM quotes WHERE event_id=? AND book='Kalshi' AND market=? AND fetched_at=?", (event_id, market, mx)):
            if ask is None: continue
            mid = ask - (spr or 0) / 2
            if market == 'SPREAD' and sel == 'home': out['SPREAD'][-line] = mid           # home -6.5 -> P(m > 6.5)
            if market == 'TOTAL' and sel == 'over': out['TOTAL'][line] = mid
        out['fetched_at_' + market] = mx
    return out

def fit(ladder, market, anchor, asof):
    xs = sorted(ladder); ps = [ladder[x] for x in xs]
    v = A.implied_sd(xs, ps); ours = A.implied_sd(xs, [A.gt(market, anchor, x, asof) for x in xs]) if anchor is not None else None
    gaps = [(x, ladder[x], A.gt(market, anchor, x, asof)) for x in xs] if anchor is not None else []
    return dict(venue_fit=v, ours=ours, n=len(xs), gaps=gaps)

def flat(r):
    v, o = r.pop('venue_fit'), r.pop('ours')
    r['venue_mu'], r['venue_sd'] = (v[0], v[1]) if v else (None, None)
    r['ours_mu'], r['ours_sd'] = (o[0], o[1]) if o else (None, None)
    return r

def main(events, asof, kalshi=None):
    rows = []
    for ev in events:
        L = book_ladders(ev)
        ms = median([d['main_s'] for d in L.values() if d['main_s'] is not None] or [None]) if L else None
        mt = median([d['main_t'] for d in L.values() if d['main_t'] is not None] or [None]) if L else None
        for book, d in L.items():
            for market, anchor in (('SPREAD', ms), ('TOTAL', mt)):
                if len(d[market]) >= 4: rows.append(flat(dict(game=ev['away_team'] + ' @ ' + ev['home_team'], venue=book, market=market, anchor=anchor, **fit(d[market], market, anchor, asof))))
        for (eid, name), kl in (kalshi or {}).items():
            if name == ev['away_team'] + ' @ ' + ev['home_team']:
                for market, anchor in (('SPREAD', ms), ('TOTAL', mt)):
                    if len(kl[market]) >= 4: rows.append(flat(dict(game=name, venue='kalshi', market=market, anchor=anchor, **fit(kl[market], market, anchor, asof))))
    return rows

def summary(rows):
    """Median venue sigma and our engine's Normal-fit sigma on the same strikes, by venue and market."""
    agg = defaultdict(lambda: dict(v=[], o=[], gap=[]))
    for r in rows:
        k = (r['venue'], r['market'])
        if r['venue_sd'] is not None: agg[k]['v'].append(r['venue_sd'])
        if r['ours_sd'] is not None: agg[k]['o'].append(r['ours_sd'])
        agg[k]['gap'] += [o - v for _, v, o in r['gaps']]
    return {f'{k[0]}|{k[1]}': dict(games=len(a['v']), venue_sd=median(a['v']) if a['v'] else None, ours_sd_same_strikes=median(a['o']) if a['o'] else None,
                                   mean_abs_gap=sum(abs(g) for g in a['gap']) / len(a['gap']) if a['gap'] else None, max_gap=max(a['gap'], key=abs) if a['gap'] else None) for k, a in sorted(agg.items())}
