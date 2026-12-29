#!/usr/bin/env python3
"""Market-level edge scan: last pregame Kalshi ladder quote vs settled result, by league/market/side/ask band.
Paper only. Reads snapshots.db read-only; fetches settlement results from Kalshi's PUBLIC market endpoint
(no auth, no orders). Writes small JSON/MD outputs in this folder. Deletes nothing.
Usage: ladder_calib.py LEAGUE [LEAGUE...]
"""
import sqlite3, json, sys, time, math, urllib.request, collections, os, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
DB = '/workspace/master-betting/data/snapshots.db'
CACHE = os.path.join(HERE, 'settle_cache.json')
FEE_K = 0.07
leagues = sys.argv[1:] or ['nfl']

def save_cache(c):
    tmp = CACHE + '.tmp%d' % os.getpid(); json.dump(c, open(tmp, 'w')); os.replace(tmp, CACHE)

def load_cache():
    try: return json.load(open(CACHE))
    except Exception: return {}

def fetch_event(ev):
    out = {}; cursor = ''
    for _ in range(10):
        url = f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={ev}&limit=1000' + (f'&cursor={cursor}' if cursor else '')
        with urllib.request.urlopen(url, timeout=30) as r: d = json.load(r)
        for m in d.get('markets', []): out[m['ticker']] = [m.get('result') or '', m.get('status') or '']
        cursor = d.get('cursor') or ''
        if not cursor: break
    return out

def main():
    s = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    cache = load_cache()
    rows = []
    for lg in leagues:
        q = """select k.ticker,k.kalshi_event,k.market,k.player,k.line,k.start_utc,k.yes_ask,k.no_ask,k.yes_ask_size,k.no_ask_size,k.fetched_at,k.event_id
               from kalshi_ladder_snapshot k join (
                 select ticker t, max(fetched_at) f from kalshi_ladder_snapshot
                 where league=? and start_utc is not null and fetched_at < start_utc group by ticker) m
               on k.ticker=m.t and k.fetched_at=m.f where k.league=?"""
        for r in s.execute(q, (lg, lg)):
            rows.append((lg,) + r)
    print('pregame last quotes', len(rows), file=sys.stderr)
    now = dt.datetime.now(dt.timezone.utc)
    evs = sorted({r[2] for r in rows if dt.datetime.fromisoformat(r[6]) < now - dt.timedelta(hours=5)})
    todo = [e for e in evs if e not in cache or any(v[1] not in ('finalized', 'settled') for v in cache[e].values())]
    print('events', len(evs), 'to fetch', len(todo), file=sys.stderr)
    for i, e in enumerate(todo):
        try: cache[e] = fetch_event(e)
        except Exception as ex: print('fetch fail', e, ex, file=sys.stderr)
        time.sleep(0.12)
        if i % 50 == 0: save_cache(cache)
    save_cache(cache)
    legs = []
    for (lg, tk, ev, mk, pl, line, st, ya, na, ys, ns, fa, eid) in rows:
        res = cache.get(ev, {}).get(tk, ['', ''])[0]
        if res not in ('yes', 'no'): continue
        tmin = (dt.datetime.fromisoformat(st) - dt.datetime.fromisoformat(fa)).total_seconds() / 60
        for side, ask, size in (('YES', ya, ys), ('NO', na, ns)):
            if ask is None or not (0 < ask < 1): continue
            legs.append(dict(league=lg, ticker=tk, event=ev, market=mk, player=pl, line=line, start=st, side=side,
                             ask=ask, size=size, mins_before=round(tmin, 1), hit=int(res == side.lower())))
    json.dump(legs, open(os.path.join(HERE, f'legs_{"_".join(leagues)}.json'), 'w'))
    # summaries
    def band(a):
        for lo, hi in ((0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99)):
            if lo <= a < hi: return f'{int(lo*100)}-{int(hi*100)}'
        return None
    def split(st):
        d = st[:10]
        return 'A_disc(<11-13)' if d < '2026-11-13' else 'B_hold(11-13..)'
    agg = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    for L in legs:
        b = band(L['ask'])
        if not b or L['mins_before'] > 360: continue  # only quotes within 6h of start
        mkt = L['market'].replace('PROP:player_', '')
        for key in ((L['league'], mkt, L['side'], b, split(L['start'])), (L['league'], mkt, L['side'], '75-99', split(L['start'])),
                    (L['league'], 'ALL', L['side'], b, split(L['start'])), (L['league'], 'ALL', L['side'], '75-99', 'ALL')):
            a = agg[key]; a[0] += 1; a[1] += L['hit']; a[2] += L['ask']; a[3] += L['ask'] + FEE_K * L['ask'] * (1 - L['ask'])
    out = []
    for k, (n, h, sa, sc) in sorted(agg.items()):
        hr = h / n; p = hr; se = math.sqrt(max(p * (1 - p), 1e-9) / n)
        roi = (h - sc) / sc
        out.append(dict(league=k[0], market=k[1], side=k[2], band=k[3], split=k[4], n=n, hits=h, hit_rate=round(hr, 4),
                        avg_ask=round(sa / n, 4), roi_at_ask_plus_fee=round(roi, 4), hit_minus_cost_pp=round(100 * (hr - sc / n), 2),
                        z=round((hr - sc / n) / se, 2)))
    json.dump(out, open(os.path.join(HERE, f'summary_{"_".join(leagues)}.json'), 'w'), indent=1)
    md = ['| league | market | side | band | split | n | hit% | avg ask | ROI@ask+fee | z |', '|---|---|---|---|---|---|---|---|---|---|']
    for o in out:
        if o['n'] >= 30:
            md.append(f"| {o['league']} | {o['market']} | {o['side']} | {o['band']} | {o['split']} | {o['n']} | {100*o['hit_rate']:.1f} | {o['avg_ask']:.3f} | {100*o['roi_at_ask_plus_fee']:+.1f}% | {o['z']} |")
    open(os.path.join(HERE, f'summary_{"_".join(leagues)}.md'), 'w').write('\n'.join(md) + '\n')
    print('legs', len(legs), 'summary rows', len(out), file=sys.stderr)

main()
