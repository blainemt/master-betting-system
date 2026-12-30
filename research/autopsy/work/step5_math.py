#!/usr/bin/env python3
import json, collections, os, math, statistics
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
D = json.load(open(f'{W}/dataset.json'))
L = json.load(open(f'{W}/legs_enriched.json'))
byt = collections.defaultdict(list)
for l in L: byt[l['ticket']].append(l)
out = []
def P(*a):
    s = ' '.join(str(x) for x in a); print(s); out.append(s)

closed = [t for t in D['tickets'] if t['ticket_result'] in ('yes', 'no', 'scalar') and byt.get(t['ticker'])]
P('## Ticket math')
def band(p):
    if p is None: return None
    if p < 0.80: return '<80'
    if p < 0.85: return '80-85'
    if p < 0.90: return '85-90'
    if p < 0.92: return '90-92'
    if p < 0.95: return '92-95'
    if p < 0.98: return '95-98'
    return '98+'
seen = {}
for l in L:
    if l['outcome'] in ('hit', 'miss') and l['price'] is not None:
        seen.setdefault((l['market_ticker'], l['side']), l)
rate = collections.defaultdict(lambda: [0, 0])
for l in seen.values():
    b = band(l['price']); rate[b][0] += l['outcome'] == 'hit'; rate[b][1] += 1
brate = {b: h / n for b, (h, n) in rate.items()}
P('distinct-leg hit rate by band:', {b: (round(v, 4), rate[b][1]) for b, v in sorted(brate.items())})

rows = []
for t in closed:
    legs = byt[t['ticker']]
    live_legs = [l for l in legs if l['outcome'] != 'void']
    priced = [l for l in live_legs if l['price'] is not None]
    full = len(priced) == len(live_legs) and len(live_legs) > 0
    imp = math.prod(l['price'] for l in priced) if full else None
    emp = math.prod(brate[band(l['price'])] for l in priced) if full else None
    rows.append({'t': t, 'n': len(live_legs), 'imp': imp, 'emp': emp, 'won': t['ticket_result'] == 'yes', 'full': full,
                 'avg_price': statistics.mean(l['price'] for l in priced) if priced else None,
                 'min_price': min(l['price'] for l in priced) if priced else None,
                 'n_miss': sum(l['outcome'] == 'miss' for l in legs)})
fr = [r for r in rows if r['full']]
P(f'closed tickets {len(rows)}; fully priced {len(fr)}; wins among fully priced {sum(r["won"] for r in fr)}')
P(f'sum of market-implied win prob (fully priced) = {sum(r["imp"] for r in fr):.2f}; sum of empirical-rate win prob (independence) = {sum(r["emp"] for r in fr):.2f}; actual wins = {sum(r["won"] for r in fr)}')
P('')
P('| legs | tickets | wins | avg legs | avg leg price | median market-implied win % | median empirical win % | expected wins (implied) | expected wins (empirical) | median misses |')
P('|---|---|---|---|---|---|---|---|---|---|')
for lo, hi in [(2, 5), (6, 10), (11, 20), (21, 30), (31, 45), (46, 60), (61, 80), (81, 200)]:
    rs = [r for r in fr if lo <= r['n'] <= hi]
    if not rs: continue
    P(f"| {lo}-{hi} | {len(rs)} | {sum(r['won'] for r in rs)} | {statistics.mean(r['n'] for r in rs):.1f} | {100*statistics.mean(r['avg_price'] for r in rs):.1f}% | {100*statistics.median(r['imp'] for r in rs):.3f}% | {100*statistics.median(r['emp'] for r in rs):.3f}% | {sum(r['imp'] for r in rs):.2f} | {sum(r['emp'] for r in rs):.2f} | {statistics.median(r['n_miss'] for r in rs)} |")

P('')
P('| ticket min leg price | tickets | wins | avg legs | median implied win % | expected wins implied | expected wins empirical |')
P('|---|---|---|---|---|---|---|')
for lo, hi, name in [(0, 0.8, '<80'), (0.8, 0.85, '80-85'), (0.85, 0.9, '85-90'), (0.9, 0.92, '90-92'), (0.92, 1.01, '92+')]:
    rs = [r for r in fr if r['min_price'] is not None and lo <= r['min_price'] < hi]
    if not rs: continue
    P(f"| {name} | {len(rs)} | {sum(r['won'] for r in rs)} | {statistics.mean(r['n'] for r in rs):.1f} | {100*statistics.median(r['imp'] for r in rs):.3f}% | {sum(r['imp'] for r in rs):.2f} | {sum(r['emp'] for r in rs):.2f} |")

P('')
for name, cond in [('placed before Dec 25', lambda d: d and d < '2026-12-25'), ('Dec 25-27', lambda d: d and '2026-12-25' <= d <= '2026-12-27'), ('Dec 28-29 (holdout)', lambda d: d and d >= '2026-12-28')]:
    rs = [r for r in rows if cond(r['t'].get('placed_date'))]
    frs = [r for r in rs if r['full']]
    dl = [l for r in rs for l in byt[r['t']['ticker']] if l['outcome'] in ('hit', 'miss')]
    P(f"{name}: tickets {len(rs)}, wins {sum(r['won'] for r in rs)}, avg legs {statistics.mean(r['n'] for r in rs):.1f}, leg hit rate {100*sum(l['outcome']=='hit' for l in dl)/len(dl):.1f}%, avg misses/ticket {statistics.mean(r['n_miss'] for r in rs):.2f}, stake ${sum(r['t']['stake'] or 0 for r in rs):.2f}, expected wins implied {sum(r['imp'] for r in frs):.2f} (fully priced {len(frs)})")

P('')
P('## Tier math')
P('| per-leg hit rate | 50x legs | P(win) | 100x legs | P(win) | 250x legs | P(win) | 500x legs | P(win) | 1000x legs | P(win) |')
P('|---|---|---|---|---|---|---|---|---|---|---|')
for h, label in [(0.85, '85%'), (0.90, '90%'), (0.915, '91.5% (observed 90-92 band)'), (0.92, '92% (observed 92-95 band)'), (0.953, '95.3% (observed 95-98 band)'), (0.973, '97.3% (observed 98+ band)'), (0.96, '96%'), (0.98, '98%')]:
    cells = []
    for M in (50, 100, 250, 500, 1000):
        n = math.ceil(math.log(M) / -math.log(h))
        cells += [str(n), f'{100*h**n:.2f}%']
    P(f'| {label} | ' + ' | '.join(cells) + ' |')
P('')
P('| legs | 90% legs | 92% legs | 95% legs | 97% legs | 98% legs |')
P('|---|---|---|---|---|---|')
for n in (5, 10, 15, 20, 30, 40, 50, 60, 80):
    P(f'| {n} | ' + ' | '.join(f'{100*h**n:.2f}%' for h in (0.90, 0.92, 0.95, 0.97, 0.98)) + ' |')

P('')
bp = collections.defaultdict(list)
for l in seen.values(): bp[band(l['price'])].append(l['price'])
for b in sorted(brate):
    p = statistics.mean(bp[b]); h = brate[b]
    P(f"  {b}: hit {100*h:.1f}% vs price {100*p:.1f}% -> ratio {h/p:.3f}; 40-leg ticket EV {100*((h/p)**40 - 1):+.0f}%")

P('')
for name, cond in [('all fully priced', lambda r: True), ('avg price >= 0.90', lambda r: r['avg_price'] >= 0.90)]:
    rs = [r for r in fr if cond(r)]
    P(f"  {name}: tickets {len(rs)}, actual wins {sum(r['won'] for r in rs)}, expected under independence using empirical leg rates {sum(r['emp'] for r in rs):.2f}, market-implied {sum(r['imp'] for r in rs):.2f}")
open(f'{W}/step5_math.md', 'w').write('\n'.join(out))
