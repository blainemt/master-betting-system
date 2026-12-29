#!/usr/bin/env python3
"""Exp 153 addendum: does the maker's QUOTE react to same-player pairs? Quote-only (no outcomes), 190 logged RFQs normalised by
Ideas Bot run 56 (research/ideas/run56_precheck/quotes_norm.json, read-only). log(best/posted) = a + b1 log posted + b2 n_legs
+ b3 same-player-pair legs share + b4 PTS+3PT pair legs share + day FE; day-clustered bootstrap. Mostly Nov 29 (barred window):
descriptive of maker pricing only, never used to pick a rule. PAPER/OFFLINE."""
import os, json, collections, math, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
Q = [q for q in json.load(open(os.path.join(R, 'research/ideas/run56_precheck/quotes_norm.json'))) if q['legs'] and q['best_mult'] and q['posted'] and q['posted'] > 1.5]
rows = []
for q in Q:
    c = collections.defaultdict(set)
    for t, s, a in q['legs']:
        p = t.split('-')
        if len(p) >= 4 and p[0].startswith(('KXNBA', 'KXNHL', 'KXNFL')) and not any(x in p[0] for x in ('SPREAD', 'TOTAL', 'GAME')): c[(p[1], p[2], s)].add(p[0])
    n = len(q['legs']); spl = sum(len(v) for v in c.values() if len(v) >= 2); p3 = sum(2 for v in c.values() if {'KXNBAPTS', 'KXNBA3PT'} <= v)
    rows.append(dict(day=(q['ts'] or '')[:10], y=math.log(q['best_mult'] / q['posted']), lp=math.log(q['posted']), n=n, sp=spl / n, p3=p3 / n))
days = sorted(set(r['day'] for r in rows))
def fit(rs):
    ds = sorted(set(r['day'] for r in rs))
    X = np.array([[r['lp'], r['n'], r['sp'], r['p3']] + [1.0 * (r['day'] == d) for d in ds] for r in rs]); y = np.array([r['y'] for r in rs])
    return np.linalg.lstsq(X, y, rcond=None)[0][:4]
c = fit(rows); g = collections.defaultdict(list)
for r in rows: g[r['day']].append(r)
rng = np.random.default_rng(1853); bs = []
for _ in range(2000):
    s = [r for i in rng.integers(0, len(days), len(days)) for r in g[days[i]]]
    try: bs.append(fit(s))
    except Exception: pass
bs = np.array(bs); ci = lambda v: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
# within-day only (Nov 29), no bootstrap over days possible -> row-bootstrap shown
n29 = [r for r in rows if r['day'] == '2026-11-29']
c29 = fit(n29); b29 = np.array([fit([n29[i] for i in rng.integers(0, len(n29), len(n29))]) for _ in range(2000)])
OUT = dict(n_rfq=len(rows), days=dict(collections.Counter(r['day'] for r in rows)), with_sp=sum(r['sp'] > 0 for r in rows), with_p3=sum(r['p3'] > 0 for r in rows),
           coef=dict(log_posted=round(float(c[0]), 4), n_legs=round(float(c[1]), 4), sp_share=round(float(c[2]), 4), p3_share=round(float(c[3]), 4)),
           ci_dayboot=dict(log_posted=ci(bs[:, 0]), n_legs=ci(bs[:, 1]), sp_share=ci(bs[:, 2]), p3_share=ci(bs[:, 3])),
           nov29_only=dict(n=len(n29), coef=[round(float(v), 4) for v in c29], ci_rowboot=dict(sp_share=ci(b29[:, 2]), p3_share=ci(b29[:, 3]))),
           note='positive sp/p3 coefficient = maker pays MORE (does not charge) for same-player pairs; negative = charges. Barred-window quotes, descriptive only.')
json.dump(OUT, open(os.path.join(H, 'exp153_maker_sameplayer_rfq_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
