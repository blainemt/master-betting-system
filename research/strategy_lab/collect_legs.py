#!/usr/bin/env python3
"""Strategy Lab: build a graded leg table for ALL real Kalshi ticket legs (Oct 21 - Nov 28 2026).
Read-only.  Outcomes come from (1) research/rules_eval_2026-11-12 graded files, (2) leg 'result' fields
already stored in data/real_bets, (3) PUBLIC unauthenticated Kalshi GET /trade-api/v2/markets/{ticker}
(no keys, no orders), cached in research/strategy_lab/cache/kalshi_markets.json.
Output: research/strategy_lab/real_legs_graded.json
"""
import json, glob, os, re, time, urllib.request, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(ROOT, 'research/strategy_lab/cache/kalshi_markets.json')
OUT = os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json')
MON = dict(OCT='10', NOV='11', DEC='12')

def fdate(path):
    b = os.path.basename(path).lower()
    m = re.search(r'2026-(\d\d)-(\d\d)', b) or re.search(r'2026(\d\d)(\d\d)', b)
    if m: return f'2026-{m.group(1)}-{m.group(2)}'
    m = re.search(r'(oct|nov)(\d{1,2})', b)
    if m: return f"2026-{MON[m.group(1).upper()]}-{int(m.group(2)):02d}"
    return None

def tdate(ticker):
    m = re.search(r'-26(OCT|NOV|DEC)(\d\d)', ticker or '')
    return f"2026-{MON[m.group(1)]}-{m.group(2)}" if m else None

def num(*vals):
    for v in vals:
        if v is None: continue
        try:
            x = float(v)
            if x > 1.0 and x <= 100: x /= 100.0
            if 0 < x < 1: return x
        except Exception: pass
    return None

def sport_of(t):
    t = t or ''
    for k, s in (('KXNBA', 'nba'), ('KXNFL', 'nfl'), ('KXNHL', 'nhl'), ('KXNCAAMB', 'cbb'), ('KXNCAAB', 'cbb'), ('KXNCAAF', 'cfb'), ('KXMLB', 'mlb'), ('KXNCAAW', 'cbbw')):
        if t.startswith(k): return s
    return 'other'

def legs_from(path):
    try: d = json.load(open(path))
    except Exception: return []
    L = d if isinstance(d, list) else (d.get('legs') if isinstance(d, dict) else None)
    if not isinstance(L, list): return []
    out = []
    for l in L:
        if not isinstance(l, dict): continue
        t = l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker')
        if not t or 'MVE' in t: continue
        side = (l.get('side') or 'yes').lower()
        p = num(l.get('p'), l.get('model_p'), l.get('hit_prob'), l.get('calibrated'), l.get('model'))
        ask = num(l.get('price'), l.get('ask_now'), l.get('market_ask'), l.get('ask'), l.get('yes_ask'))
        live = bool(l.get('live') or l.get('in_game') or l.get('placed_in_game'))
        out.append(dict(ticker=t, side=side, p=p, ask=ask, live=live, res=l.get('result'), file=os.path.basename(path)))
    return out

def fetch(t, cache):
    # cycle 1 (Nov 28): re-fetch cached markets that were not yet finalized/settled
    if t in cache and (cache[t] or {}).get('result') in ('yes', 'no', 'scalar') or (cache.get(t) or {}).get('status') == '404': return cache[t]
    url = f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}'
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15) as r:
                m = json.load(r)['market']
            cache[t] = dict(result=m.get('result'), status=m.get('status'), close=m.get('close_time'))
            return cache[t]
        except urllib.error.HTTPError as e:
            if e.code == 404: cache[t] = dict(result=None, status='404'); return cache[t]
            time.sleep(1 + i)
        except Exception:
            time.sleep(1 + i)
    return None

def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    rows = {}
    # 1) existing graded research files
    for src, f, key in (('rules_eval_hist', 'research/rules_eval_2026-11-12/history_legs.json', None),
                        ('rules_eval_final', 'research/rules_eval_2026-11-12/legs_graded_final.json', None)):
        for l in json.load(open(os.path.join(ROOT, f)))['legs']:
            if l.get('hit') is None: continue
            d = '2026-' + l['date']
            k = (d, l['ticker'], l['side'])
            rows.setdefault(k, dict(date=d, ticker=l['ticker'], side=l['side'], p=l.get('p'), ask=l.get('ask'), hit=int(l['hit']), live=False, src=src, file=l.get('ticket')))
    # 2) every legs/receipt file in data/real_bets
    files = sorted(glob.glob(os.path.join(ROOT, 'data/real_bets/*.json')))
    need = []
    for f in files:
        fd = fdate(f)
        for l in legs_from(f):
            d = fd or tdate(l['ticker'])
            k = (d, l['ticker'], l['side'])
            if k in rows:
                r = rows[k]
                if r.get('p') is None and l['p'] is not None: r['p'] = l['p']
                if r.get('ask') is None and l['ask'] is not None: r['ask'] = l['ask']
                continue
            rows[k] = dict(date=d, ticker=l['ticker'], side=l['side'], p=l['p'], ask=l['ask'], hit=None, live=l['live'], src='real_bets', file=l['file'], res=l['res'])
    todo = sorted({r['ticker'] for r in rows.values() if r.get('hit') is None and r.get('res') not in ('yes', 'no')})
    print('fetching', len(todo), 'tickers (public GET, cached', len(cache), ')')
    for i, t in enumerate(todo):
        if t not in cache or (cache[t] or {}).get('result') not in ('yes', 'no', 'scalar') and (cache[t] or {}).get('status') != '404':
            fetch(t, cache); time.sleep(0.08)
        if i % 200 == 0:
            json.dump(cache, open(CACHE, 'w')); print(i)
    json.dump(cache, open(CACHE, 'w'))
    for r in rows.values():
        if r.get('hit') is not None: continue
        res = r.pop('res', None)
        if res not in ('yes', 'no'):
            m = cache.get(r['ticker']) or {}
            res = m.get('result')
        if res in ('yes', 'no'): r['hit'] = int(res == r['side'])
        r['result_raw'] = res
    for r in rows.values(): r.pop('res', None); r['sport'] = sport_of(r['ticker'])
    out = sorted(rows.values(), key=lambda r: (r['date'] or '', r['ticker']))
    json.dump(out, open(OUT, 'w'), indent=0)
    g = [r for r in out if r.get('hit') is not None]
    print('rows', len(out), 'graded', len(g), 'graded w/ p&ask', sum(1 for r in g if r.get('p') and r.get('ask')))
    print('by date graded', sorted(collections.Counter(r['date'] for r in g).items()))
    print('ungraded result_raw', collections.Counter(str(r.get('result_raw')) for r in out if r.get('hit') is None))

if __name__ == '__main__':
    main()
