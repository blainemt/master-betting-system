#!/usr/bin/env python3
"""Build RFQ-quote dataset with graded legs for Exp 94. Sources (read-only, already on disk): c1_rfq_quotes.json, bankroll_scaling/safe_leg_requote_log.jsonl.
Leg outcomes: research/strategy_lab/cache/kalshi_markets.json + PUBLIC unauthenticated GET /markets/{ticker} (no keys, no orders, no RFQs); own cache lpe_market_cache.json."""
import json, os, sys, time, urllib.request, urllib.error, collections
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
H = os.path.dirname(__file__)
cache = {}
for f in ['cache/kalshi_markets.json', 'lpe_market_cache.json']:
    p = os.path.join(H, f)
    if os.path.exists(p): cache.update(json.load(open(p)))
recs = {}
for x in json.load(open(os.path.join(H, 'c1_rfq_quotes.json'))):
    if not x.get('legs') or not x['legs'].get('tickers') or not x.get('posted') or not x.get('quotes'): continue
    recs[x['rfq']] = dict(rfq=x['rfq'], src='c1_rfq_quotes', date=x['date'], posted=x['posted'], ratios=sorted(x['quotes'], reverse=True),
                          legs=[(t, s) for t, s in x['legs']['tickers']], placed=x['placed'], n_legs=x['legs']['n_legs'], filled_ratio=x.get('ratio_filled'))
for l in open(os.path.join(ROOT, 'research/bankroll_scaling/safe_leg_requote_log.jsonl')):
    x = json.loads(l); lg = x.get('legs')
    if not (isinstance(lg, list) and lg and isinstance(lg[0], dict)) or not x.get('posted_mult') or not x.get('quoted_mult'): continue
    ts = x.get('ts_pt') or x.get('ts_rfq') or ''
    rid = x.get('rfq') or ((x.get('tag') or '') + ts)
    if not ts: continue
    ratios = None
    if x.get('yes_quotes'): ratios = sorted([(1 / q) / x['posted_mult'] for q in x['yes_quotes'] if q], reverse=True)
    legs = [(g['ticker'], (g.get('side') or 'yes').lower()) for g in lg if g.get('ticker')]
    if len(legs) < len(lg): continue
    r = dict(rfq=rid, src='requote_log:' + str(x.get('source')), date=ts[:10], posted=x['posted_mult'], ratios=ratios or [x['quoted_mult'] / x['posted_mult']],
             legs=legs, placed=bool(x.get('order_id') or x.get('placed')), n_legs=len(legs), filled_ratio=x.get('filled_pct_of_posted'), tag=x.get('tag'))
    if rid in recs and recs[rid]['src'] == 'c1_rfq_quotes': continue
    recs[rid] = r
print('rfq records', len(recs))
need = sorted({t for r in recs.values() for t, s in r['legs']})
print('unique tickers', len(need))
def settled(t):
    c = cache.get(t); return c and (c.get('result') in ('yes', 'no', 'scalar') or c.get('status') == '404')
todo = [t for t in need if not settled(t)]
print('to fetch', len(todo)); t0 = time.time()
for i, t in enumerate(todo):
    if time.time() - t0 > 600: print('time cap at', i); break
    url = f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}'
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15) as rr:
                m = json.load(rr)['market']
            cache[t] = dict(result=m.get('result'), status=m.get('status'), close=m.get('close_time')); break
        except urllib.error.HTTPError as e:
            if e.code == 404: cache[t] = dict(result=None, status='404'); break
            time.sleep(1 + k)
        except Exception: time.sleep(1 + k)
    time.sleep(0.05)
json.dump({t: cache[t] for t in need if t in cache}, open(os.path.join(H, 'lpe_market_cache.json'), 'w'))
out = []
for r in recs.values():
    res = [(cache.get(t) or {}).get('result') for t, s in r['legs']]
    hit = [None if x not in ('yes', 'no') else int(x == s) for x, (t, s) in zip(res, r['legs'])]
    r['n_resolved'] = sum(h is not None for h in hit); r['n_hit'] = sum(1 for h in hit if h == 1)
    if any(h == 0 for h in hit): r['Y'] = 0
    elif all(h == 1 for h in hit): r['Y'] = 1
    else: r['Y'] = None
    out.append(r)
json.dump(out, open(os.path.join(H, 'lpe_rfq_dataset.json'), 'w'), default=str)
print('graded', sum(r['Y'] is not None for r in out), 'wins', sum(r['Y'] == 1 for r in out))
