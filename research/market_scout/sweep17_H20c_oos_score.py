#!/usr/bin/env python3
"""Sweep 17 / H20c OOS forward scorer (Dec 9–22, 2026 PT).
Prereg: research/market_scout/prereg_2026-12-08_sweep17_H20_ncaab_gameline_flb.md (Addendum 1).
Also computes market_anchor.py audit split (anchored-lowered vs unlowered, anch>=ask vs anch<ask).
Read-only inputs + public Kalshi GET /markets for any missing settlements. No orders."""
import json, math, random, os, sys, time, urllib.request, urllib.error, collections, datetime as dt
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
sys.path.insert(0, ROOT)
from research.cbb.market_anchor import implied_lines, anchored_side_p

OUT = ROOT + '/research/market_scout'
LOG = ROOT + '/research/forward_tracker/log.jsonl'
RES = ROOT + '/research/forward_tracker/results.jsonl'
CACHE = OUT + '/sweep17_settlements.jsonl'
D0, D1 = '2026-12-09', '2026-12-22'
PT = ZoneInfo('America/Los_Angeles')

def P(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

# 1. Last pre-tip snapshot per (ticker, side)
last = {}
bad_lines = 0
with open(LOG, errors='replace') as f:
    for l in f:
        if '"ncaab"' not in l:
            continue
        try:
            r = json.loads(l)
        except Exception:
            bad_lines += 1
            continue
        if (r.get('sport') or '').lower() != 'ncaab':
            continue
        if r.get('market') not in ('spread', 'total', 'moneyline'):
            continue
        try:
            tip = P(r['tip'])
            la = P(r['logged_at'])
            a = float(r['ask'])
        except Exception:
            continue
        sd = tip.astimezone(PT).strftime('%Y-%m-%d')
        if not (D0 <= sd <= D1) or la >= tip or not (0 < a < 1):
            continue
        k = (r['ticker'], (r.get('side') or '').lower())
        if k not in last or la > last[k][0]:
            last[k] = (la, sd, r)

# 2. Load settlements from results.jsonl + cache, fetch remaining from public Kalshi API
res = {}
for fn in (RES, CACHE):
    if os.path.exists(fn):
        with open(fn, errors='replace') as f:
            for l in f:
                try:
                    x = json.loads(l)
                    if x.get('result') in ('yes', 'no', 'scalar'):
                        res[x['ticker']] = x.get('result')
                except Exception:
                    pass

need = sorted({t for t, _ in last if res.get(t) not in ('yes', 'no', 'scalar')})
fetched = 0
with open(CACHE, 'a') as cf:
    for i in range(0, len(need), 50):
        b = need[i:i+50]
        u = 'https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers=' + ','.join(b)
        req = urllib.request.Request(u, headers={'User-Agent': 'mb-scout-h20c'})
        js = None
        for att in range(5):
            try:
                if i > 0 or att > 0:
                    time.sleep(0.4 * (2 ** att))
                js = json.load(urllib.request.urlopen(req, timeout=30))
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and att < 4:
                    time.sleep(1.5 * (2 ** att))
                    continue
                print('fetch err', e, file=sys.stderr)
                break
            except Exception as e:
                print('fetch err', e, file=sys.stderr)
                break
        if not js:
            continue
        fetched += 1
        for m in js.get('markets', []):
            r_ = m.get('result')
            res[m['ticker']] = r_
            if r_ in ('yes', 'no', 'scalar'):
                cf.write(json.dumps({'ticker': m['ticker'], 'result': r_, 'status': m.get('status')}) + '\n')

# 3. Compute market_anchor implied lines per game_id from last pre-tip quotes
by_gid = collections.defaultdict(list)
for (t, s), (la, sd, r) in last.items():
    by_gid[str(r.get('game_id') or t.split('-')[1])].append(r)

anchor_map = {}
for gid, rs in by_gid.items():
    teams = next((r.get('teams') for r in rs if r.get('teams') and '@' in str(r.get('teams'))), None)
    if not teams:
        continue
    away, home = teams.split('@', 1)
    seen = {}
    for r in rs:
        b, a = r.get('bid'), r.get('ask')
        if b is None or a is None or not (0 < b <= a < 1):
            continue
        side = (r.get('side') or '').lower()
        yb, ya = (b, a) if side == 'yes' else (1 - a, 1 - b)
        mk = r.get('market')
        if mk == 'total' and r.get('threshold') is not None:
            x = dict(game=gid, bet_side='yes', mkt='TOTAL', side='over', X=r['threshold'], yes_bid=yb, yes_ask=ya)
            seen[(x['mkt'], x['X'], x['side'])] = x
        elif mk in ('spread', 'moneyline'):
            sd_ = 'home' if r.get('team') == home else ('away' if r.get('team') == away else None)
            if sd_ is None:
                continue
            x = dict(game=gid, bet_side='yes', mkt='SPREAD' if mk == 'spread' else 'ML', side=sd_, X=r.get('threshold') if mk == 'spread' else None, yes_bid=yb, yes_ask=ya)
            seen[(x['mkt'], x['X'], x['side'])] = x
    L = implied_lines(list(seen.values())).get(gid, {})
    for r in rs:
        mk = r.get('market')
        if mk not in ('total', 'spread'):
            continue
        sd_ = 'over' if mk == 'total' else ('home' if r.get('team') == home else ('away' if r.get('team') == away else None))
        cp = r.get('cal_p')
        mp = r.get('model_p')
        if sd_ is None or cp is None or mp is None:
            continue
        pa = anchored_side_p(mk.upper(), r.get('threshold'), sd_, (r.get('side') or '').lower(), L.get('total'), L.get('home_margin'), mp)
        if pa is not None:
            anch = min(float(cp), float(pa))
            anchor_map[(r['ticker'], (r.get('side') or '').lower())] = dict(
                cal_p=float(cp), p_anchor=float(pa), anch_p=anch,
                lowered=(anch < float(cp) - 1e-6),
                implied_total=L.get('total'), implied_margin=L.get('home_margin')
            )

fee = lambda p: math.ceil(0.07 * p * (1 - p) * 10000 - 1e-9) / 10000

rows = []
excl_unsettled = 0
excl_scalar = 0
for (t, s), (la, sd, r) in last.items():
    rv = res.get(t)
    if rv == 'scalar':
        excl_scalar += 1
        continue
    if rv not in ('yes', 'no'):
        excl_unsettled += 1
        continue
    a = float(r['ask'])
    win = 1.0 if rv == s else 0.0
    am = anchor_map.get((t, s))
    rows.append(dict(
        g=t.split('-')[1], sd=sd, mk=r['market'], side=s, ask=a, win=win,
        pnl=win - a - fee(a), cost=a + fee(a),
        half='A' if sd <= '2026-12-15' else 'B',
        lowered=(am['lowered'] if am else None),
        anch_ge_ask=(am['anch_p'] >= a if am else None),
        cal_ge_ask=(am['cal_p'] >= a if am else None),
        implied_total=(am['implied_total'] if am else None),
        threshold=r.get('threshold'),
    ))

def stat(rs, boot=True):
    if not rs:
        return None
    n = len(rs)
    G = collections.defaultdict(list)
    for r in rs:
        G[r['g']].append(r)
    roi = sum(r['pnl'] for r in rs) / sum(r['cost'] for r in rs)
    o = dict(
        n=n, games=len(G),
        hit=round(sum(r['win'] for r in rs) / n, 4),
        ask=round(sum(r['ask'] for r in rs) / n, 4),
        roi=round(roi, 4),
    )
    o['hit_minus_ask'] = round(o['hit'] - o['ask'], 4)
    if boot and len(G) >= 5:
        rnd = random.Random(20261208)
        keys = sorted(G)
        bs = []
        agg = {k: (sum(r['pnl'] for r in G[k]), sum(r['cost'] for r in G[k])) for k in keys}
        for _ in range(2000):
            p = c = 0.0
            for k in (rnd.choice(keys) for _ in keys):
                p += agg[k][0]
                c += agg[k][1]
            bs.append(p / c)
        bs.sort()
        o['ci'] = [round(bs[49], 4), round(bs[1949], 4)]
    for h in ('A', 'B'):
        hr = [r for r in rs if r['half'] == h]
        if hr:
            o['roi_half_' + h] = round(sum(r['pnl'] for r in hr) / sum(r['cost'] for r in hr), 4)
    return o

B = [(0.01, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.90), (0.90, 0.95), (0.95, 0.995)]
bk = lambda a: next((f'{lo:.2f}-{hi:.2f}' for lo, hi in B if lo <= a < hi), None)

out = dict(
    window=[D0, D1],
    halves={'A': '2026-12-09..2026-12-15', 'B': '2026-12-16..2026-12-22'},
    legs_pre_tip=len(last),
    scored=len(rows),
    excluded_unsettled=excl_unsettled,
    excluded_scalar=excl_scalar,
    api_batches=fetched,
    bad_log_lines=bad_lines,
    H20a_ask_ge_090=stat([r for r in rows if r['ask'] >= 0.90]),
    H20c_1_total_yes_ge_075=stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'yes' and r['ask'] >= 0.75]),
    H20c_2_total_no_075_090=stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'no' and 0.75 <= r['ask'] < 0.90]),
    H20c_2_total_no_ge_075=stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'no' and r['ask'] >= 0.75]),
    buckets={},
    by_market={},
    anchor_split={},
)

for lo, hi in B:
    out['buckets'][bk(lo)] = stat([r for r in rows if lo <= r['ask'] < hi])

for mk in ('spread', 'total', 'moneyline'):
    for s in ('yes', 'no'):
        for lo, hi in B:
            st = stat([r for r in rows if r['mk'] == mk and r['side'] == s and lo <= r['ask'] < hi], boot=False)
            if st:
                out['by_market'][f'{mk}|{s}|{bk(lo)}'] = st

# Market anchor audit split (spread & total rows with anchor computed)
out['anchor_split'] = {
    'H20a_lowered_by_anchor': stat([r for r in rows if r['ask'] >= 0.90 and r['lowered'] is True]),
    'H20a_not_lowered_by_anchor': stat([r for r in rows if r['ask'] >= 0.90 and r['lowered'] is False]),
    'all_cal_ge_ask_but_anch_lt_ask': stat([r for r in rows if r['cal_ge_ask'] is True and r['anch_ge_ask'] is False]),
    'all_anch_ge_ask': stat([r for r in rows if r['anch_ge_ask'] is True]),
    'all_anch_lt_ask': stat([r for r in rows if r['anch_ge_ask'] is False]),
    'H20c1_lowered': stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'yes' and r['ask'] >= 0.75 and r['lowered'] is True]),
    'H20c1_not_lowered': stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'yes' and r['ask'] >= 0.75 and r['lowered'] is False]),
    'H20c2_lowered': stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'no' and 0.75 <= r['ask'] < 0.90 and r['lowered'] is True]),
    'H20c2_not_lowered': stat([r for r in rows if r['mk'] == 'total' and r['side'] == 'no' and 0.75 <= r['ask'] < 0.90 and r['lowered'] is False]),
}

out_path = OUT + f'/sweep17_H20c_results_{D0}_{D1}.json'
json.dump(out, open(out_path, 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'by_market'}, indent=1))
