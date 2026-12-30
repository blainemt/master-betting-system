#!/usr/bin/env python3
"""GB-197 step 1: calibration of placed legs by price band, sport, market type, live/pregame."""
import json, collections, math, os
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
D = json.load(open(f'{W}/dataset.json'))
L = D['legs']; T = {t['ticker']: t for t in D['tickets']}
S = json.load(open(f'{W}/spreads.json'))

def band(p):
    if p is None: return 'no price'
    if p < 0.80: return '<80'
    if p < 0.85: return '80-85'
    if p < 0.90: return '85-90'
    if p < 0.92: return '90-92'
    if p < 0.95: return '92-95'
    if p < 0.98: return '95-98'
    return '98+'
BANDS = ['<80','80-85','85-90','90-92','92-95','95-98','98+','no price']

def wilson(h, n, z=1.96):
    if n == 0: return (None, None)
    ph = h / n
    d = 1 + z*z/n
    c = (ph + z*z/(2*n)) / d
    r = z*math.sqrt(ph*(1-ph)/n + z*z/(4*n*n)) / d
    return (c - r, c + r)

for l in L:
    l['band'] = band(l['price'])
    l['decided'] = l['outcome'] in ('hit', 'miss')
    l['slate'] = l['game_key'][:7] if l.get('game_key') else None
    # alt spread: spread leg priced >= 0.85
    mt = l['mtype']
    if mt == 'spread':
        mt = 'alt_spread' if (l['price'] is not None and l['price'] >= 0.85) else 'spread'
    l['mtype2'] = mt
    l['period_flag'] = l['period']
    sp = S.get(str(l.get('game_id')))
    l['abs_spread'] = abs(sp['spread_median']) if sp and sp.get('spread_median') is not None else None
    tk = T.get(l['ticket'], {})
    l['placed_date'] = tk.get('placed_date')
    l['holdout'] = (l['slate'] or '') >= '26DEC28'

def summarize(rows):
    h = sum(r['outcome'] == 'hit' for r in rows); n = len(rows)
    pr = [r['price'] for r in rows if r['price'] is not None]
    mp = [r['model_p'] for r in rows if r['model_p'] is not None]
    lo, hi = wilson(h, n)
    return {'n': n, 'hit': h, 'rate': h/n if n else None, 'avg_price': sum(pr)/len(pr) if pr else None, 'n_price': len(pr),
            'avg_model': sum(mp)/len(mp) if mp else None, 'lo': lo, 'hi': hi}

def distinct(rows):
    seen = {}
    for r in rows:
        k = (r['market_ticker'], r['side'])
        if k not in seen: seen[k] = r
    return list(seen.values())

dec = [l for l in L if l['decided']]
out = []
def table(title, groups, rows, minn=1):
    out.append(f'\n### {title}\n')
    out.append('| group | legs | hits | hit rate | 95% CI | avg price | gap (hit - price) | avg model_p | distinct legs | distinct hit rate | distinct avg price |')
    out.append('|---|---|---|---|---|---|---|---|---|---|---|')
    for g in groups:
        rs = [r for r in rows if g(r)[1]]
        if len(rs) < minn: continue
        s = summarize(rs); ds = summarize(distinct(rs))
        name = g(rs[0])[0]
        f = lambda x, pct=True: ('-' if x is None else (f'{100*x:.1f}%' if pct else f'{x}'))
        gap = (s['rate'] - s['avg_price']) if (s['rate'] is not None and s['avg_price'] is not None) else None
        out.append(f"| {name} | {s['n']} | {s['hit']} | {f(s['rate'])} | [{f(s['lo'])}, {f(s['hi'])}] | {f(s['avg_price'])} | {('-' if gap is None else f'{100*gap:+.1f} pts')} | {f(s['avg_model'])} | {ds['n']} | {f(ds['rate'])} | {f(ds['avg_price'])} |")

out.append('# step1 tables')
out.append(f'decided ticket-legs {len(dec)}; distinct {len(distinct(dec))}')
G = lambda key: [(lambda r, b=b: (b, r[key] == b)) for b in BANDS]
table('All decided ticket-legs by price band', G('band'), dec)
table('90%+ legs by price band, pregame only', G('band'), [r for r in dec if r['live'] is False])
table('90%+ legs by price band, live', G('band'), [r for r in dec if r['live'] is True])
table('legs with unknown live flag', G('band'), [r for r in dec if r['live'] is None])
sports = sorted(set(r['sport'] for r in dec))
for sp in sports:
    table(f'Sport {sp} by band', G('band'), [r for r in dec if r['sport'] == sp])
mts = sorted(set(r['mtype2'] for r in dec))
table('Market type (all prices)', [(lambda r, m=m: (m, r['mtype2'] == m)) for m in mts], dec)
for m in mts:
    table(f'Market {m} by band', G('band'), [r for r in dec if r['mtype2'] == m])
table('Protected vs unprotected props by band', [(lambda r, k=k: (k, (r['mtype'].startswith('prop_')) and r['prot'] == v)) for k, v in [('prop PROT', True), ('prop non-PROT', False)]], dec)
table('YES vs NO side by band', [(lambda r, s=s: (s, r['side'] == s)) for s in ('yes', 'no')], dec)
table('Period markets by band', G('band'), [r for r in dec if r['period'] == 'period'])
# sport x market for 90+
out.append('\n### Sport x market type, legs priced >= 90% (ticket-legs)\n')
out.append('| sport | market | legs | hit rate | avg price | gap | distinct | distinct hit | distinct price |')
out.append('|---|---|---|---|---|---|---|---|---|')
hi90 = [r for r in dec if r['price'] is not None and r['price'] >= 0.90]
for sp in sports:
    for m in mts:
        rs = [r for r in hi90 if r['sport'] == sp and r['mtype2'] == m]
        if len(rs) < 10: continue
        s = summarize(rs); ds = summarize(distinct(rs))
        out.append(f"| {sp} | {m} | {s['n']} | {100*s['rate']:.1f}% | {100*s['avg_price']:.1f}% | {100*(s['rate']-s['avg_price']):+.1f} | {ds['n']} | {100*ds['rate']:.1f}% | {100*ds['avg_price']:.1f}% |")
# model vs price
out.append('\n### Model vs price, legs priced >= 90% with model_p (distinct legs)\n')
mm = [r for r in distinct(hi90) if r['model_p'] is not None]
out.append('| group | distinct legs | hit rate | avg price | avg model_p |')
out.append('|---|---|---|---|---|')
for name, cond in [('model_p >= price', lambda r: r['model_p'] >= r['price']), ('model_p < price', lambda r: r['model_p'] < r['price']),
                   ('model_p < price - 3pts', lambda r: r['model_p'] < r['price'] - 0.03), ('model_p >= price + 3pts', lambda r: r['model_p'] >= r['price'] + 0.03)]:
    rs = [r for r in mm if cond(r)]
    if not rs: continue
    s = summarize(rs)
    out.append(f"| {name} | {s['n']} | {100*s['rate']:.1f}% | {100*s['avg_price']:.1f}% | {100*s['avg_model']:.1f}% |")
# missed legs: share with model < price
missed = distinct([r for r in dec if r['outcome'] == 'miss'])
mm2 = [r for r in missed if r['model_p'] is not None and r['price'] is not None]
out.append(f"\nDistinct missed legs with both model_p and price: {len(mm2)}; model_p < price on {sum(r['model_p'] < r['price'] for r in mm2)}")
json.dump(L, open(f'{W}/legs_enriched.json', 'w'), default=str)
open(f'{W}/step1_tables.md', 'w').write('\n'.join(out))
print('\n'.join(out))
