#!/usr/bin/env python3
"""Exp 35 = IDEA-54 / IDEA-01 tick analysis (Nov 30 2026). PAPER ONLY, READ-ONLY, no network, no RFQs.
Source: research/bankroll_scaling/safe_leg_requote_log.jsonl, matched exactly as exp31_scout70_active_leg.py (same pair rule:
variant = base + exactly one leg, same log `source`, every (base record, variant record) pair counted once).
Combo YES price per quote record: best_yes rounded to 4 dp when present, else round(1/quoted_mult, 4).
YES tick = $0.0001: Kalshi RFQ quote objects in this log carry yes_bid_dollars / no_bid_dollars as 4-dp strings
(checked below: share of best_yes values within 1e-9 of a 0.0001 grid). Tick move = round((yes_base - yes_variant)/0.0001)
(positive = variant cheaper = higher multiple). Also verifies Ideas Bot's IDEA-54 claims.
"""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
L = [json.loads(l) for l in open(os.path.join(R, 'research/bankroll_scaling/safe_leg_requote_log.jsonl'))]
recs = []; grid = []
for i, r in enumerate(L):
    for s in (r['sets'] if isinstance(r.get('sets'), list) else [r]):
        if 'legs' not in s or not s.get('quoted_mult'): continue
        keys = []; asks = {}; ps = {}
        for l in s['legs']:
            if isinstance(l, str): t, sd = l, ''
            elif isinstance(l, dict):
                t = l.get('ticker'); sd = str(l.get('side', '')).lower()
                for k in ('live_ask', 'ask', 'entry_ask'):
                    if l.get(k) is not None: asks[t] = float(l[k]); break
                for k in ('model_p', 'paper_model_p'):
                    if l.get(k) is not None: ps[t] = float(l[k]); break
            else: t, sd = l[0], str(l[1]).lower()
            keys.append((t, sd))
        for t, a in (s.get('asks') or {}).items(): asks[t] = float(a)
        q = float(s['quoted_mult']); by = s.get('best_yes')
        if by is not None: grid.append(abs(by * 1e4 - round(by * 1e4)) < 1e-6)
        yes = round(float(by), 4) if by is not None else round(1 / q, 4)
        recs.append(dict(i=i, src=r.get('source'), tag=s.get('tag'), legs=frozenset(keys), q=q, yes=yes, yes_from='best_yes' if by is not None else '1/quoted_mult',
                         asks=asks, ps=ps))
pairs = []; noise = []
for a in recs:
    for b in recs:
        if a is b or a['src'] != b['src']: continue
        if a['legs'] < b['legs'] and len(b['legs'] - a['legs']) == 1:
            (t, sd), = tuple(b['legs'] - a['legs']); ai = b['asks'].get(t); m = b['q'] / a['q']
            pairs.append(dict(src=a['src'], base=a['tag'], var=b['tag'], added=t, a=ai, p=b['ps'].get(t), m=m, yes_b=a['yes'], yes_v=b['yes'],
                              ticks=int(round((a['yes'] - b['yes']) / 1e-4)), m_from_yes=a['yes'] / b['yes'],
                              U=None if ai is None else math.log(m) + math.log(ai)))
        if a['legs'] == b['legs'] and a['i'] < b['i']:
            noise.append(dict(src=a['src'], tag1=a['tag'], tag2=b['tag'], q1=a['q'], q2=b['q'], N=math.log(b['q'] / a['q']), ticks=int(round((a['yes'] - b['yes']) / 1e-4)), yes1=a['yes'], yes2=b['yes']))
P49 = [p for p in pairs if p['a'] is not None]
def dist(v): return dict(sorted(collections.Counter(v).items()))
def share(ps):
    t = [p['ticks'] for p in ps]; n = len(t)
    return dict(n=n, zero=sum(x == 0 for x in t), one=sum(abs(x) == 1 for x in t), two_plus=sum(abs(x) >= 2 for x in t),
                negative=sum(x < 0 for x in t), share_zero=round(sum(x == 0 for x in t) / n, 3), share_one=round(sum(abs(x) == 1 for x in t) / n, 3),
                share_two_plus=round(sum(abs(x) >= 2 for x in t) / n, 3), tick_dist=dist(t))
O = dict(best_yes_on_0p0001_grid=f"{sum(grid)}/{len(grid)}", pairs_all=len(pairs), pairs_with_ask=len(P49))
asks = [p['a'] for p in P49]
O['ask'] = dict(min=min(asks), max=max(asks), mean=round(float(np.mean(asks)), 4), median=float(np.median(asks)), p05=round(float(np.percentile(asks, 5)), 3), p95=round(float(np.percentile(asks, 95)), 3),
                unique_added_tickers_49=len(set(p['added'] for p in P49)), unique_added_tickers_70=len(set(p['added'] for p in pairs)), n_ge_090=sum(a >= .9 for a in asks))
x = -np.log(asks); y = np.log([p['m'] for p in P49]); A = np.vstack([x, np.ones_like(x)]).T
sl, ic = np.linalg.lstsq(A, y, rcond=None)[0]; O['ols_lnm_on_neglnask'] = dict(slope=round(float(sl), 3), intercept=round(float(ic), 3), through_origin=round(float((x @ y) / (x @ x)), 3), n=len(x))
O['m_values_4dp_49'] = dict(sorted(collections.Counter(round(p['m'], 4) for p in P49).items(), key=lambda kv: -kv[1]))
O['m_from_yes_matches_m_4dp'] = sum(abs(p['m_from_yes'] - p['m']) < 5e-4 for p in pairs)
O['m_eq_1'] = [dict(base=p['base'], var=p['var'], a=p['a'], ticks=p['ticks'], yes_b=p['yes_b'], yes_v=p['yes_v']) for p in P49 if abs(p['m'] - 1) < 1e-9]
U = [p['U'] for p in P49]; O['U'] = dict(mean=round(float(np.mean(U)), 4), n_pos=sum(u > 0 for u in U),
     pos=[dict(src=p['src'], base=p['base'], var=p['var'], a=p['a'], m=round(p['m'], 4), U=round(p['U'], 4)) for p in P49 if p['U'] > 0],
     same_logical_pairs=[dict(src=p['src'], a=p['a'], m=round(p['m'], 4), U=round(p['U'], 4)) for p in P49 if p['base'] == 'F_lowerNO_rr_1600' and p['var'] == 'F_lowerNO_rr_1800'],
     ask_088_089=[dict(a=p['a'], m=round(p['m'], 4), U=round(p['U'], 4)) for p in P49 if p['a'] >= .88])
Nv = [z['N'] for z in noise]
O['noise'] = dict(n=len(Nv), unchanged=sum(abs(v) < 1e-12 for v in Nv), sd=round(float(np.std(Nv)), 4), sd_ddof1=round(float(np.std(Nv, ddof=1)), 4), min=round(min(Nv), 4), max=round(max(Nv), 4),
                  abs_ge_009=sum(abs(v) >= .09 for v in Nv), moved_lt_009=sum(0 < abs(v) < .09 for v in Nv), tick_dist=dist(z['ticks'] for z in noise), rows=noise)
O['ticks_49'] = share(P49); O['ticks_70'] = share(pairs)
O['yes_variant_range_49'] = [min(p['yes_v'] for p in P49), max(p['yes_v'] for p in P49)]
O['m1_is_zero_ticks'] = all(p['ticks'] == 0 for p in pairs if abs(p['m'] - 1) < 1e-9) and all(abs(p['m'] - 1) < 1e-9 for p in pairs if p['ticks'] == 0)
O['pairs'] = pairs
json.dump(O, open(os.path.join(H, 'exp35_idea54_tick_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in O.items() if k not in ('pairs',)}, indent=1, default=str))
