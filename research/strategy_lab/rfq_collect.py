#!/usr/bin/env python3
"""Strategy Lab: collect every recorded Kalshi combo RFQ quote observation in the repo (read-only file scan).
ratio = quoted raw multiplier / posted multiplier, where posted = 1/product(leg asks).  This is a PRICE haircut
(what the maker pays relative to the product of the legs' asks), not a size fill.
Output research/strategy_lab/rfq_quotes.json : one row per RFQ with best-quote ratio, all quotes, n_legs, legs-per-game.
"""
import json, glob, os, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/rfq_quotes.json')
DIRS = ['data/real_bets', 'research/grok_work', 'research/live_snipe', 'research/bankroll_scaling', 'data/real_kalshi_combos.jsonl']

def objs_in(path):
    try:
        if path.endswith('.jsonl'):
            for line in open(path):
                line = line.strip()
                if line:
                    try: yield json.loads(line)
                    except Exception: pass
        else:
            yield json.load(open(path))
    except Exception:
        return

def walk(o, parent=None):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v, o)
    elif isinstance(o, list):
        for v in o: yield from walk(v, parent)

def game_key(leg):
    if not isinstance(leg, dict): return None
    t = leg.get('ticker') or leg.get('kalshi_ticker') or leg.get('market_ticker') or ''
    p = t.split('-')
    if len(p) > 1: return p[1][7:] if re.match(r'\d\d[A-Z]{3}\d\d', p[1]) else p[1]
    return leg.get('game')

def legs_info(o, base):
    legs = o.get('legs') if isinstance(o.get('legs'), list) else None
    if legs is None and o.get('legs_file'):
        lf = o['legs_file']; lf = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
        try:
            d = json.load(open(lf)); legs = d if isinstance(d, list) else d.get('legs')
        except Exception: legs = None
    if not isinstance(legs, list) or not legs or not isinstance(legs[0], dict): return None
    g = collections.Counter(game_key(l) for l in legs)
    asks = []
    for l in legs:
        for k in ('price', 'ask_now', 'market_ask', 'ask', 'yes_ask'):
            v = l.get(k)
            if isinstance(v, (int, float)) and 0 < v < 1: asks.append(v); break
    sports = collections.Counter((l.get('sport') or l.get('league') or (l.get('ticker') or '')[:6]) for l in legs)
    return dict(n_legs=len(legs), n_games=len(g), max_per_game=max(g.values()), one_per_game=int(max(g.values()) == 1),
                mean_ask=(sum(asks) / len(asks) if asks else None), n_asks=len(asks),
                log_posted=(-sum(__import__('math').log(a) for a in asks) if len(asks) == len(legs) else None), sports=dict(sports),
                tickers=[(l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker'), (l.get('side') or 'yes').lower()) for l in legs])

def main():
    files = []
    for d in DIRS:
        p = os.path.join(ROOT, d)
        files += [p] if os.path.isfile(p) else glob.glob(p + '/**/*.json', recursive=True) + glob.glob(p + '/**/*.jsonl', recursive=True)
    rfqs = {}
    side = collections.defaultdict(dict)    # (file, tag/rfq) -> legs info from sibling objects
    for f in sorted(set(files)):
        if 'strategy_lab' in f: continue
        for top in objs_in(f):
            for o in walk(top):
                rid = o.get('rfq') or o.get('rfq_id')
                if isinstance(rid, dict): rid = rid.get('id')
                posted = o.get('posted_mult') or o.get('posted')
                quotes = o.get('quotes_seen') or o.get('quotes')
                if not isinstance(quotes, dict): quotes = None
                li = legs_info(o, f)
                tag = o.get('tag')
                if li and (rid or tag): side[(f, rid or tag)] = li; side[(os.path.dirname(f), tag)] = li
                ratio = o.get('fill_pct_of_posted') or o.get('best_quote_ratio')
                if ratio is None and o.get('prod_ask') and (o.get('yes_price') or o.get('mult')):
                    yp = o.get('yes_price') or (1 / o['mult'])
                    try: ratio = float(o['prod_ask']) / float(yp); posted = posted or 1 / float(o['prod_ask'])
                    except Exception: ratio = None
                if not rid or (ratio is None and not quotes): continue
                if quotes:
                    qr = [q.get('ratio') for q in quotes.values() if isinstance(q, dict) and isinstance(q.get('ratio'), (int, float))]
                else: qr = []
                best = max(qr) if qr else None
                r = rfqs.setdefault(rid, dict(rfq=rid, files=set(), tag=tag, posted=None, ratio_filled=None, best_quote_ratio=None, quotes=[], n_quotes=0,
                                              placed=False, legs=None, date=None))
                r['files'].add(os.path.relpath(f, ROOT))
                if posted: r['posted'] = float(posted)
                if o.get('fill_pct_of_posted') is not None or (o.get('prod_ask') and (o.get('yes_price') or o.get('mult'))):
                    if ratio is not None: r['ratio_filled'] = float(ratio)
                if o.get('order_id') or o.get('contracts'): r['placed'] = True
                if qr and len(qr) >= r['n_quotes']: r['quotes'] = sorted(qr, reverse=True); r['n_quotes'] = len(qr); r['best_quote_ratio'] = best
                if li: r['legs'] = li
                if o.get('n_legs') and not r.get('n_legs_field'): r['n_legs_field'] = o['n_legs']
                for k in ('placed_at_pt', 'placed_at', 'rfq_at_pt', 'ts_pt'):
                    if o.get(k) and not r['date']: r['date'] = str(o[k])[:10]
                r['tag'] = r['tag'] or tag
                r['_key'] = (f, rid, os.path.dirname(f), tag)
    out = []
    for r in rfqs.values():
        f, rid, dn, tag = r.pop('_key')
        if not r['legs']: r['legs'] = side.get((f, rid)) or side.get((f, tag)) or side.get((dn, tag))
        r['ratio'] = r['ratio_filled'] if r['ratio_filled'] is not None else r['best_quote_ratio']
        r['files'] = sorted(r['files'])
        if r['ratio'] is None: continue
        out.append(r)
    out.sort(key=lambda r: (r['date'] or '', r['rfq']))
    json.dump(out, open(OUT, 'w'), indent=0, default=list)
    wl = [r for r in out if r['legs'] or r.get('n_legs_field')]
    print('rfqs', len(out), 'with legs info', sum(1 for r in out if r['legs']), 'with n_legs', len(wl), 'placed', sum(r['placed'] for r in out))
    rs = sorted(r['ratio'] for r in out); print('ratio min/median/max', rs[0], rs[len(rs)//2], rs[-1])
    print(collections.Counter(r['date'] for r in out))

if __name__ == '__main__':
    main()
