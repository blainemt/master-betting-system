"""Pass 185 repro: D29_RETRY_500X/1000X leg quality vs Blaine's 90% floor.
Read-only; uses data/real_bets receipts and fast_parlay_placer.standing_rule_problems."""
import json, math, sys, collections
sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import fast_parlay_placer as fp
for t in ('D29_RETRY_500X', 'D29_RETRY_1000X'):
    d = json.load(open('/workspace/master-betting/data/real_bets/2026-12-29_%s.json' % t))
    legs = d['legs']; asks = [l['side_ask'] for l in legs]; bids = [l['side_bid'] for l in legs]
    mids = [(a + b) / 2 for a, b in zip(asks, bids)]
    drag = math.prod(m / a for m, a in zip(mids, asks))
    wide = [l for l in legs if l['side_ask'] - l['side_bid'] >= 0.05]
    wdrag = math.prod(((l['side_ask'] + l['side_bid']) / 2) / l['side_ask'] for l in wide)
    f2f = float(d['fill_to_fair'])
    fails = collections.Counter(); nfail = 0
    for l in legs:
        x = dict(l, spread=round(l['side_ask'] - l['side_bid'], 4), fetch_ok=True, status='active')
        x.setdefault('rules_secondary', 'designated as protected')
        p = fp.standing_rule_problems(x, min_price=0.90, max_price=0.99, max_spread=0.08, date_token='26DEC29')
        nfail += bool(p); fails.update(w.split(' (')[0][:45] for w in p)
    print(t, 'n', len(legs), 'stake', d['stake'], 'posted %.0f' % math.prod(1 / a for a in asks), 'fill', d['fill_multiple'], 'f2f', f2f)
    print('  prod(mid/ask) %.3f  EV/$ at mid %.3f  mid<0.90: %d  ask==0.90: %d' % (drag, drag * f2f, sum(m < 0.9 - 1e-9 for m in mids), sum(abs(a - 0.9) < 1e-9 for a in asks)))
    print('  wide(>=5c) legs %d: mult %.2f, drag %.3f' % (len(wide), math.prod(1 / l['side_ask'] for l in wide), wdrag))
    for l in wide: print('    %s %s ask %.2f bid %.2f mid %.3f' % (l['ticker'], l['side'], l['side_ask'], l['side_bid'], (l['side_ask'] + l['side_bid']) / 2))
    print('  legs failing >=1 fast_parlay_placer standing rule: %d' % nfail, dict(fails))
