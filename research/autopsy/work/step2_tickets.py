#!/usr/bin/env python3
import json, collections, math, os
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
D = json.load(open(f'{W}/dataset.json'))
L = json.load(open(f'{W}/legs_enriched.json'))
T = D['tickets']
byt = collections.defaultdict(list)
for l in L: byt[l['ticket']].append(l)

def realized(t):
    return t.get('pnl')

rows = []
for t in T:
    legs = byt.get(t['ticker'], [])
    if not legs: continue
    dec = [l for l in legs if l['outcome'] in ('hit', 'miss')]
    miss = [l for l in legs if l['outcome'] == 'miss']
    prices = [l['price'] for l in legs if l['price'] is not None]
    rows.append({'ticker': t['ticker'], 'tag': t['tag'], 'res': t['ticket_result'], 'stake': t['stake'], 'pnl': t['pnl'],
                 'cashed': t['cashed_out'], 'date': t['placed_date'], 'n': len(legs), 'n_dec': len(dec), 'n_miss': len(miss),
                 'n_unfin': sum(l['outcome'] == 'unfinalized' for l in legs),
                 'avg_price': sum(prices)/len(prices) if prices else None, 'min_price': min(prices) if prices else None,
                 'share_priced': len(prices)/len(legs),
                 'sports': dict(collections.Counter(l['sport'] for l in legs)),
                 'props': sum(l['mtype'].startswith('prop_') for l in legs),
                 'live': sum(l['live'] is True for l in legs),
                 'miss_types': dict(collections.Counter(f"{l['sport']}:{l['mtype2']}" for l in miss)),
                 'payout': t.get('payout')})
json.dump(rows, open(f'{W}/tickets_summary.json', 'w'))
closed = [r for r in rows if r['res'] in ('yes', 'no', 'scalar')]
print('tickets with legs', len(rows), 'closed', len(closed), collections.Counter(r['res'] for r in closed))
print('stake closed', round(sum(r['stake'] or 0 for r in closed), 2))
# by placed date
byd = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0])
for r in closed:
    d = r['date'] or '?'
    b = byd[d]; b[0] += 1; b[1] += r['res'] == 'yes'; b[2] += r['stake'] or 0; b[3] += r['pnl'] or 0
    b[4] += r['n_miss']
for d in sorted(byd):
    b = byd[d]
    print(d, 'tickets', b[0], 'won', b[1], 'stake', round(b[2], 2), 'pnl', round(b[3], 2), 'avg miss/ticket', round(b[4]/b[0], 2), 'avg legs', round(sum(r['n'] for r in closed if (r['date'] or '?') == d)/b[0], 1))
# miss count distribution for losing tickets
lost = [r for r in closed if r['res'] == 'no']
print('losing tickets miss-count distribution', sorted(collections.Counter(r['n_miss'] for r in lost).items()))
print('losing tickets with 0 recorded misses (incomplete?)', sum(r['n_miss'] == 0 for r in lost))
won = [r for r in closed if r['res'] == 'yes']
for r in won: print('WON', r['tag'], r['date'], r['n'], r['stake'], r['pnl'], r['avg_price'], r['sports'])
# leg count vs outcome
print('leg count buckets')
for lo, hi in [(1, 5), (6, 10), (11, 20), (21, 30), (31, 45), (46, 60), (61, 80), (81, 200)]:
    rs = [r for r in closed if lo <= r['n'] <= hi]
    if not rs: continue
    dl = sum(r['n_dec'] for r in rs); ml = sum(r['n_miss'] for r in rs)
    print(f'{lo}-{hi}: tickets {len(rs)} won {sum(r["res"]=="yes" for r in rs)} leg hit {1-ml/dl:.3f} avg misses {sum(r["n_miss"] for r in rs)/len(rs):.2f} stake {sum(r["stake"] or 0 for r in rs):.2f} pnl {sum(r["pnl"] or 0 for r in rs):.2f}')
