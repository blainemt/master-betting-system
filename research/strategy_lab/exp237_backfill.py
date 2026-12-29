#!/usr/bin/env python3
"""Exp 237 (IDEA-309): READ-ONLY backfill of placed tickets lacking a leg list. Spec exp237_SPEC_backfill.md (hash in exp237_SHA256.txt).
Public unauthenticated Kalshi GETs only. Writes ONLY under research/strategy_lab/exp237_backfill/. Does not run or edit scripts/results_grading/append_leg_grades.py.
  python3 exp237_backfill.py list | fetch | score"""
import os, sys, json, glob, time, hashlib, datetime, collections, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp233_placed_veto as P
L, M, F = X.L, X.M, X.F
OUT = os.path.join(H, 'exp237_backfill'); RAW = os.path.join(OUT, 'raw'); API = 'https://api.elections.kalshi.com'; M_BEFORE = None
SERIES_SPORT = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cwbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXWNBA', 'wnba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]
BANDS = [('.50-.80', 0.50, 0.80), ('.80-.86', 0.80, 0.86), ('.86-.92', 0.86, 0.92), ('.92-.99', 0.92, 0.99)]
def sport_of(t):
    s = t.split('-')[0]
    for pre, sp in SERIES_SPORT:
        if s.startswith(pre): return sp
    return 'other'
def gj(path, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(API + path, timeout=60) as r: return 200, json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return 404, None
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(2 * (a + 1))
    return 'err', None
def jl(p, d=None):
    return json.load(open(p)) if os.path.exists(p) else (d if d is not None else {})
def lacking():
    rows = P.jsonl_rows(); placed = {}
    for r in rows:
        if r.get('event') in ('accept_fill', 'accept_fill_reconstructed') or (r.get('event') is None and r.get('order_id')):
            for k in (r.get('ticker'), r.get('market_ticker'), r.get('mve')):
                if k and str(k).startswith('KXMVE'): placed.setdefault(k, r)
    cand = set()
    for f in sorted(glob.glob(os.path.join(P.ROOT, 'data', 'real_bets', '*.json'))) + sorted(glob.glob(os.path.join(P.ROOT, 'research', 'live_snipe', '*', 'placed*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = P.legs_of(d)
        if not legs: continue
        tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None; base = os.path.basename(f)
        if tk is None:
            for k in placed:
                if k.split('-')[-1] in base: tk = k; break
        if tk in placed: cand.add(tk)
    for tk, r in placed.items():
        if P.legs_of(r): cand.add(tk)
    miss = {k: dict(placed_at=r.get('placed_at') or r.get('ts'), stake=r.get('stake'), contracts=r.get('contracts'), yes_price=r.get('yes_price')) for k, r in placed.items() if k not in cand}
    return len(placed), len(cand), miss
def cmd_list():
    n, nc, miss = lacking(); json.dump(dict(n_placed_tickets=n, n_with_leg_list=nc, n_lacking=len(miss), tickets=miss), open(os.path.join(OUT, 'lacking_tickets.json'), 'w'), indent=1)
    print(dict(placed=n, with_legs=nc, lacking=len(miss), no_placed_at=sum(1 for v in miss.values() if not v['placed_at'])))
def tsof(s):
    return int(datetime.datetime.fromisoformat(s).timestamp())
def combo_legs(tk):
    s, d = gj('/trade-api/v2/markets/' + tk); src = 'live'
    if s != 200 or not (d or {}).get('market'): s, d = gj('/trade-api/v2/historical/markets/' + tk); src = 'historical'
    m = (d or {}).get('market')
    if not m: return dict(status=str(s), legs=[], src=None)
    return dict(status='ok', src=src, result=m.get('result'), legs=[dict(market_ticker=l['market_ticker'], event_ticker=l.get('event_ticker'), side=(l.get('side') or 'yes').lower()) for l in (m.get('mve_selected_legs') or [])])
def ask_at(leg, side, ts):
    ser = leg.split('-')[0]
    for per, back in ((1, 6 * 3600), (60, 5 * 86400)):
        s, d = gj(f'/trade-api/v2/series/{ser}/markets/{leg}/candlesticks?start_ts={ts - back}&end_ts={ts + 60}&period_interval={per}')
        cs = [c for c in ((d or {}).get('candlesticks') or []) if c['end_period_ts'] <= ts + (0 if per == 1 else 0)]
        for c in reversed(cs):
            ya = (c.get('yes_ask') or {}).get('close_dollars'); yb = (c.get('yes_bid') or {}).get('close_dollars')
            if side == 'yes' and ya not in (None, ''): return dict(ask=float(ya), candle_end=c['end_period_ts'], period=per)
            if side == 'no' and yb not in (None, ''): return dict(ask=round(1 - float(yb), 4), candle_end=c['end_period_ts'], period=per)
    return dict(ask=None)
def cmd_fetch():
    lk = jl(os.path.join(OUT, 'lacking_tickets.json')); T = lk['tickets']; cp = os.path.join(RAW, 'combo_legs.json'); combos = jl(cp)
    todo = [t for t in T if t not in combos or combos[t].get('status') != 'ok']
    with ThreadPoolExecutor(6) as ex:
        for t, r in zip(todo, ex.map(combo_legs, todo)): combos[t] = r
    json.dump(combos, open(cp, 'w')); print('combos fetched', len(todo), 'ok', sum(1 for v in combos.values() if v.get('status') == 'ok'), 'legs', sum(len(v['legs']) for v in combos.values()))
    kp = os.path.join(RAW, 'candle_asks.json'); cache = jl(kp); jobs = []
    for t, c in combos.items():
        pa = T[t].get('placed_at')
        if not pa: continue
        for l in c['legs']:
            key = f"{t}|{l['market_ticker']}|{l['side']}"
            if key not in cache: jobs.append((key, l['market_ticker'], l['side'], tsof(pa)))
    def one(j): return j[0], ask_at(j[1], j[2], j[3])
    with ThreadPoolExecutor(6) as ex:
        for i, (k, r) in enumerate(ex.map(one, jobs)):
            cache[k] = r
            if i % 300 == 299: json.dump(cache, open(kp, 'w'))
    json.dump(cache, open(kp, 'w')); print('candle jobs', len(jobs), 'priced', sum(1 for v in cache.values() if v.get('ask') is not None), 'of', len(cache))
def C(label, S, Reg):
    Reg.append(label)
    if not S: return dict(label=label, n=0)
    c = X.cell(S)
    c['label'] = label; c['hit_minus_ask_pp'] = X.pp(np.mean([x['y'] - x['ask'] for x in S])); return c
def cl(c):
    if not c.get('n'): return f"{c['label']}: n=0"
    return f"{c['label']}: n {c['n']} games {c['n_games']} dates {c['date_min']}..{c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f}c hit-ask {c['hit_minus_ask_pp']:+.2f}pp e {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}]"
def cmd_score():
    lk = jl(os.path.join(OUT, 'lacking_tickets.json')); T = lk['tickets']; combos = jl(os.path.join(RAW, 'combo_legs.json')); cache = jl(os.path.join(RAW, 'candle_asks.json'))
    known = {(x['ticker'], x['side']): x for x in P.collect()[0]}
    legs = {}; nol = 0
    for t in sorted(T, key=lambda t: T[t].get('placed_at') or ''):
        c = combos.get(t, {})
        if c.get('status') != 'ok' or not c['legs']: nol += 1; continue
        for l in c['legs']:
            k = (l['market_ticker'], l['side']); r = cache.get(f"{t}|{l['market_ticker']}|{l['side']}", {}); e = legs.setdefault(k, dict(ticker=k[0], side=k[1], tickets=[], ask=None, ask_ticket=None))
            e['tickets'].append(t)
            if e['ask'] is None and r.get('ask') is not None: e['ask'] = r['ask']; e['ask_ticket'] = t
    reg = []; res = dict(spec='exp237_SPEC_backfill.md', run_at=F.now_pt())
    res['coverage'] = dict(n_placed_tickets=lk['n_placed_tickets'], n_with_leg_list=lk['n_with_leg_list'], n_lacking=lk['n_lacking'], tickets_with_mve_legs_fetched=sum(1 for t in T if combos.get(t, {}).get('status') == 'ok' and combos[t]['legs']), tickets_no_legs_or_fetch_failed=nol,
                           tickets_no_placed_at=sum(1 for t in T if not T[t].get('placed_at')), leg_slots=sum(len(combos[t]['legs']) for t in T if combos.get(t, {}).get('status') == 'ok'), unique_legs=len(legs))
    unique = list(legs.values()); inknown = [x for x in unique if (x['ticker'], x['side']) in known]; new = [x for x in unique if (x['ticker'], x['side']) not in known]
    res['coverage'].update(unique_legs_already_in_exp233_set=len(inknown), unique_new_legs=len(new), new_legs_priced=sum(1 for x in new if x['ask'] is not None), new_legs_unpriceable=sum(1 for x in new if x['ask'] is None), p_present_via_exp233=sum(1 for x in inknown if known[(x['ticker'], x['side'])]['model_p'] is not None), p_less_new_legs=len(new))
    pr = [x for x in new if x['ask'] is not None and 0 < x['ask'] < 1]; ym, nget = X.settle([dict(ticker=x['ticker'], side=x['side'], tip='2000-01-01T00:00:00+00:00') for x in pr]); S = []
    drop = collections.Counter()
    for x in pr:
        y = ym(x['ticker'], x['side'])
        if y is None: drop['void_scalar_or_unfinalized'] += 1; continue
        z = dict(x); z.update(y=y, mid=x['ask'], e=X.e_leg(y, x['ask']), game=M.gk(x['ticker']), legdate=L.tkdate(x['ticker']), sport=sport_of(x['ticker']), p_less=True); S.append(z)
    res['coverage'].update(settled_priced_new_legs=len(S), dropped=dict(drop), public_GET_needed=nget)
    res['cells'] = {'ALL priced settled new legs (p-less)': C('ALL priced settled new legs (p-less)', S, reg), 'ask>=.80': C('ask>=.80', [x for x in S if x['ask'] >= 0.80], reg)}
    res['by_sport'] = {s: C(f'sport={s}', [x for x in S if x['sport'] == s], reg) for s in sorted({x['sport'] for x in S})}
    res['by_band'] = {}
    for nm, lo, hi in BANDS: res['by_band'][nm] = C(f'ask band {nm}', [x for x in S if lo - 1e-9 <= x['ask'] < hi - 1e-9 or (hi >= 0.99 and lo <= x['ask'] <= hi)], reg)
    res['m'] = dict(cells=len(reg))
    comp = [dict(ticker=z['ticker'], side=z['side'], ask=z['ask'], y=z['y'], sport=z['sport'], legdate=z['legdate'], n_tickets=len(z['tickets']), p_less=True) for z in S]
    json.dump(comp, open(os.path.join(OUT, 'legs_table.json'), 'w'), separators=(',', ':')); json.dump(res, open(os.path.join(OUT, 'exp237_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 237 backfill results ({res['run_at']}); every leg here is p-LESS (no model p), so this is hit-vs-ask only", f"coverage {res['coverage']}", ''] + [cl(c) for c in list(res['cells'].values()) + list(res['by_sport'].values()) + list(res['by_band'].values())]
    open(os.path.join(OUT, 'exp237_results.md'), 'w').write('\n'.join(t) + '\n')
    hs = []
    for f in sorted(glob.glob(os.path.join(RAW, '*'))): hs.append(f"{hashlib.sha256(open(f, 'rb').read()).hexdigest()}  {os.path.relpath(f, H)}  {os.path.getsize(f)} bytes")
    open(os.path.join(OUT, 'RAW_HASHES.txt'), 'w').write('\n'.join(hs) + '\n'); print('\n'.join(t)); print(hs)
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'list': cmd_list, 'fetch': cmd_fetch, 'score': cmd_score}.get(c, lambda: print(__doc__))()
