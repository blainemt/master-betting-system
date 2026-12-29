#!/usr/bin/env python3
"""Exp 44: scout-2026-11-30-93. Prereg: exp44_PREREG.md (written before candles were fetched).
READ-ONLY public Kalshi GETs (hourly candlesticks). Paper/research only.
  python3 exp44_scout93_nfl_horizon.py fetch    -> exp44_cache/c_<ticker>.json
  python3 exp44_scout93_nfl_horizon.py analyze  -> exp44_scout93_results.json"""
import json, os, sys, time, math, random, collections, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp37_fetch as F
C = os.path.join(H, 'exp44_cache')
iso = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
PT = dt.timezone(dt.timedelta(hours=-8))
def universe():
    live = json.load(open(os.path.join(H, 'exp37_cache/mk_KXNFLGAME.json')))
    hist = json.load(open(os.path.join(C, 'hist_mk_KXNFLGAME.json')))
    by = {}
    for m in hist: by[m['ticker']] = dict(m, _src='hist')
    for m in live: by[m['ticker']] = dict(m, _src='live')
    ev = collections.defaultdict(list)
    for m in by.values(): ev[m['event_ticker']].append(m)
    out, drop = [], collections.Counter()
    for e, ms in ev.items():
        d = e.split('-')[1]
        if d[2:5] in ('JUL', 'AUG'): drop['preseason'] += 1; continue
        if len(ms) != 2: drop['n_mk'] += 1; continue
        if sorted(m.get('result') for m in ms) != ['no', 'yes']: drop['result'] += 1; continue
        ms.sort(key=lambda m: m['ticker']); m = ms[0]
        S = iso(m['expected_expiration_time']) - dt.timedelta(hours=3)
        season = '2025' if (d[:2] == '25' or d[:5] in ('26JAN', '26FEB')) else '2026'
        out.append(dict(event=e, t=m['ticker'], src=m['_src'], open=int(iso(m['open_time']).timestamp()), S=int(S.timestamp()),
                        y=1 if m['result'] == 'yes' else 0, season=season, occ=m.get('occurrence_datetime')))
    return out, drop
def candles(u):
    f = os.path.join(C, f"c_{u.get('t_file', u['t'])}.json")
    if os.path.exists(f): return json.load(open(f))
    a, b = u['open'], u['S']
    url = (f"{F.B}/historical/markets/{u['t']}/candlesticks" if u['src'] == 'hist' else f"{F.B}/series/KXNFLGAME/markets/{u['t']}/candlesticks") + f"?start_ts={a}&end_ts={b}&period_interval=60"
    d = F.get(url); v = []
    for c in d.get('candlesticks', []):
        g = lambda k: (c.get(k) or {}).get('close_dollars', (c.get(k) or {}).get('close'))
        v.append(dict(ts=c['end_period_ts'], bid=g('yes_bid'), ask=g('yes_ask')))
    json.dump(v, open(f, 'w')); time.sleep(0.12); return v
HZ = {'T5d': (120, 12), 'T3d': (72, 12), 'T1d': (24, 3), 'S1h': (1, 2)}
def price(cs, S, h, stale):
    best = None
    for c in cs:
        if c['ts'] > S - h * 3600: break
        if c['bid'] is None or c['ask'] is None: continue
        b, a = float(c['bid']), float(c['ask'])
        if b <= 0 or a >= 1 or a < b or a - b > 0.05: continue
        best = c
    if best is None or (S - h * 3600) - best['ts'] > stale * 3600: return None
    return (float(best['bid']) + float(best['ask'])) / 2
def week(S):
    t = dt.datetime.fromtimestamp(S, PT); return (t - dt.timedelta(days=(t.weekday() - 3) % 7)).date().isoformat()  # Thu-Wed block
brier = lambda p, y: (p - y) ** 2
ll = lambda p, y: -math.log(min(max(p, .01), .99) if y else 1 - min(max(p, .01), .99))
def boot(rows, key, B=2000, seed=93):
    by = collections.defaultdict(list)
    for r in rows: by[r['wk']].append(r[key])
    ks = list(by); rng = random.Random(seed); ms = []
    for _ in range(B):
        xs = [x for k in (rng.choice(ks) for _ in ks) for x in by[k]]; ms.append(sum(xs) / len(xs))
    ms.sort(); m = sum(r[key] for r in rows) / len(rows)
    return [round(m, 5), round(ms[int(.025 * B)], 5), round(ms[int(.975 * B) - 1], 5)]
if __name__ == '__main__':
    U, drop = universe()
    if sys.argv[1] == 'analyze':  # ESPN kickoff (exp44_espn_start.py; deviation documented there, decided before any Brier)
        ES = json.load(open(os.path.join(C, 'espn_starts.json')))['S']; drop['no_espn_start'] = sum(1 for u in U if u['event'] not in ES)
        U2 = []
        for u in U:
            if u['event'] not in ES: continue
            old = u['S']; u = dict(u, S=ES[u['event']], S_shift_min=round((old - ES[u['event']]) / 60))
            if old < u['S']: u['t_file'] = u['t'] + '_espnS'  # candles ended early: refetch to the ESPN kickoff
            U2.append(u)
        U = U2
    print(len(U), dict(drop), collections.Counter(u['season'] for u in U), file=sys.stderr)
    if sys.argv[1] == 'fetch':
        for i, u in enumerate(U):
            candles(u)
            if i % 50 == 0: print(i, file=sys.stderr)
        sys.exit()
    rows = []
    for u in U:
        cs = candles(u); r = dict(u, wk=week(u['S']))
        for k, (h, st) in HZ.items(): r[k] = price(cs, u['S'], h, st)
        rows.append(r)
    res = dict(prereg='exp44_PREREG.md', drops=dict(drop), n_events=len(rows), splits={})
    for sp in ('2025', '2026'):
        R = [r for r in rows if r['season'] == sp]; o = dict(n=len(R), weeks=len({r['wk'] for r in R}),
             missing={k: sum(1 for r in R if r[k] is None) for k in HZ})
        for k in HZ:
            q = [r for r in R if r[k] is not None]
            o[f'brier_{k}'] = round(sum(brier(r[k], r['y']) for r in q) / len(q), 5) if q else None
        for k in ('T5d', 'T3d', 'T1d'):
            q = [dict(wk=r['wk'], dB=brier(r['S1h'], r['y']) - brier(r[k], r['y']), dL=ll(r['S1h'], r['y']) - ll(r[k], r['y']),
                      bS=brier(r['S1h'], r['y']), bK=brier(r[k], r['y'])) for r in R if r[k] is not None and r['S1h'] is not None]
            o[f'D_{k}'] = dict(n=len(q), brier_S1h=round(sum(x['bS'] for x in q) / len(q), 5), brier_h=round(sum(x['bK'] for x in q) / len(q), 5),
                               dBrier=boot(q, 'dB'), dLogLoss=boot(q, 'dL'))
        res['splits'][sp] = o
    h = res['splits']['2026']['D_T5d']['dBrier']
    res['verdict'] = 'CONFIRM' if h[0] > 0 and h[1] > 0 else ('KILL' if h[0] <= 0 else 'NOT CONFIRMED')
    json.dump(res, open(os.path.join(H, 'exp44_scout93_results.json'), 'w'), indent=1); print(json.dumps(res, indent=1))
