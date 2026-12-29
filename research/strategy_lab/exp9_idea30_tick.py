#!/usr/bin/env python3
"""Strategy Lab Exp 9 (IDEA-30): tick-grid replay on EXISTING RFQ quotes only. No live RFQs.
Quoted YES price p = 1/(posted * best_quote_ratio) where posted = 1/prod(asks at that RFQ) (rfq_collect.py definition).
Near-pairs = two quoted RFQs whose leg sets differ by 1-3 legs (subset pairs = pure leg drops). Same-leg re-quotes = control.
Also a labeled COUNTERFACTUAL (NOT maker behavior): Nov 29 T1-T4 posted product of asks on a 0.0001 grid after dropping
the 3 worst hit/ask legs (hit known only after settle, so here 'worst' = 3 lowest live_ask, the legs with most price impact)."""
import json, os, math, itertools, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
rows = {}
for src in ('c1_rfq_quotes.json', 'rfq_quotes.json'):
    for q in json.load(open(os.path.join(SL, src))):
        t = (q.get('legs') or {}).get('tickers'); r = q.get('best_quote_ratio') if q.get('best_quote_ratio') is not None else q.get('ratio')
        if not t or q['rfq'] in rows or r is None or not q.get('posted'): continue
        rows[q['rfq']] = dict(rfq=q['rfq'], tag=q.get('tag'), date=q.get('date'), posted=q['posted'], ratio=r, legs=frozenset(tuple(x) for x in t),
                              file=(q.get('files') or [''])[0], placed=q.get('placed'))
R = list(rows.values())
for r in R: r['p'] = 1 / (r['posted'] * r['ratio']); r['tick'] = round(r['p'], 4)
out = dict(paper_only=True, idea='IDEA-30', exp='Exp 9', n_rfqs_with_legs_quote_posted=len(R), pairs=[], same_leg_requotes=[])
for a, b in itertools.combinations(R, 2):
    d = len(a['legs'] ^ b['legs'])
    if d == 0:
        out['same_leg_requotes'].append(dict(tags=[a['tag'], b['tag']], date=a['date'], n=len(a['legs']), p=[round(a['p'], 6), round(b['p'], 6)], same_tick=a['tick'] == b['tick'],
                                             posted=[round(a['posted'], 2), round(b['posted'], 2)], ratio=[a['ratio'], b['ratio']]))
        continue
    if d > 3: continue
    s, l = (a, b) if len(a['legs']) < len(b['legs']) else (b, a)
    subset = s['legs'] < l['legs']
    fair = l['posted'] / s['posted']        # fair price move from dropping legs = prod(1/ask_dropped)
    obs = s['p'] / l['p']
    out['pairs'].append(dict(kind='subset_drop' if subset else 'overlap', dropped=len(l['legs']) - len(s['legs']), sym_diff=d, date_short=s['date'], date_long=l['date'],
                             tags=[s['tag'], l['tag']], n=[len(s['legs']), len(l['legs'])], p_short=round(s['p'], 6), p_long=round(l['p'], 6),
                             tick_short=s['tick'], tick_long=l['tick'], same_tick=s['tick'] == l['tick'], fair_move=round(fair, 4), obs_move=round(obs, 4),
                             moved_less_than_half_fair=(math.log(obs) < 0.5 * math.log(fair)) if fair > 1 else None, files=[s['file'], l['file']]))
P = [p for p in out['pairs'] if p['kind'] == 'subset_drop']
out['summary'] = dict(n_subset_drop_pairs=len(P), n_overlap_pairs=len(out['pairs']) - len(P),
                      subset_same_tick=sum(p['same_tick'] for p in P), subset_moved_lt_half_fair=sum(bool(p['moved_less_than_half_fair']) for p in P),
                      subset_pairs_with_p_long_below_0_002=sum(p['p_long'] < 0.002 for p in P),
                      same_leg_requotes=len(out['same_leg_requotes']), same_leg_same_tick=sum(x['same_tick'] for x in out['same_leg_requotes']))
# same-leg re-quote ratio dispersion (ratio = quote/posted as stored; posted may be missing on one side, so ratio only)
grp = collections.defaultdict(list)
for src in ('c1_rfq_quotes.json', 'rfq_quotes.json'):
    for q in json.load(open(os.path.join(SL, src))):
        t = (q.get('legs') or {}).get('tickers'); r = q.get('best_quote_ratio') if q.get('best_quote_ratio') is not None else q.get('ratio')
        if t and r is not None: grp[frozenset(tuple(x) for x in t)].append((q['rfq'], q.get('tag'), q.get('date'), r))
disp = []
for k, v in grp.items():
    v = list({x[0]: x for x in v}.values())
    if len(v) > 1:
        rs = [x[3] for x in v]; disp.append(dict(tag=v[0][1], date=v[0][2], n_legs=len(k), n_quotes=len(v), ratios=sorted(rs), max_over_min=round(max(rs) / min(rs), 3)))
out['same_leg_ratio_dispersion'] = disp
out['broken_rows'] = ['T400 2026-11-27 declined RFQ (36 legs, posted 710.6, ratio 0.261) carries the 68-leg tickers/log_posted of the later placed T400 in c1_rfq_quotes/rfq_quotes (collector join by tag/legs_file). Identical-leg pair is an artifact; Exp 6 used this row with the wrong n/log_posted.']
# Nov 29 confirmation + counterfactual
combos = [json.loads(x) for x in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
cf = []
for r in combos:
    if 'NFL1000x' not in str(r.get('id')): continue
    legs = json.load(open(os.path.join(ROOT, r['legs_file'])))['legs']
    asks = sorted(l['live_ask'] for l in legs)
    prod = math.prod(asks); m = r['yes_price'] / prod
    drop3 = math.prod(asks[3:])
    cf.append(dict(id=r['id'], n_legs=len(legs), yes_price=r['yes_price'], quoted_mult=r['quoted_mult'], posted_mult=r['posted_mult'], one_over_prod_asks=round(1 / prod, 2),
                   filled_pct_of_posted=r['filled_pct_of_posted'], markup=round(m, 3), tick_pct_of_price=round(0.0001 / r['yes_price'], 3),
                   cf_dropped_asks=asks[:3], cf_posted_price_after_drop=round(drop3, 6), cf_posted_tick_after_drop=round(drop3, 4),
                   cf_same_markup_price_after_drop=round(drop3 * m, 6), cf_same_markup_tick=round(drop3 * m, 4),
                   cf_fair_move=round(prod and drop3 / prod, 3)))
out['nov29_T1_T4_and_counterfactual'] = cf
out['counterfactual_label'] = 'COUNTERFACTUAL ONLY: product of asks / same-markup arithmetic on a 0.0001 grid; says nothing about how a maker would requote.'
json.dump(out, open(os.path.join(SL, 'exp9_idea30_results.json'), 'w'), indent=1)
print(json.dumps(out['summary'], indent=1))
for p in out['pairs']: print({k: p[k] for k in ('kind', 'dropped', 'sym_diff', 'tags', 'n', 'date_short', 'p_short', 'p_long', 'same_tick', 'fair_move', 'obs_move', 'moved_less_than_half_fair')})
for x in out['same_leg_requotes']: print(x)
for x in cf: print(x)
for x in disp: print(x)
