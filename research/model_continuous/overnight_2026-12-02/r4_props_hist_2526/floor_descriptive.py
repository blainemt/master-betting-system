"""R4 descriptive add-on (registered as looks, not in the Holm family): pooled TEST hit-ask near the floor and the quoted spread, to translate into the 80% floor."""
import json, os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from common import *
U = {u['ticker']: u for u in json.load(open(os.path.join(H, 'cache', 'universe.json')))}; rows = []
for l in open(os.path.join(H, 'cache', 'candles.jsonl')):
    d = json.loads(l); u = U.get(d['ticker'])
    if u is None or u['result'] not in ('yes', 'no'): continue
    cs = [c for c in d['c'] if c['ts'] <= u['start_ts'] and c['bid'] is not None and c['ask'] is not None]
    if not cs: continue
    c = max(cs, key=lambda c: c['ts']); bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1): continue
    y = 1 if u['result'] == 'yes' else 0
    for side, a, yy in (('YES', ask, y), ('NO', 1 - bid, 1 - y)):
        if 0.02 <= a <= 0.98: rows.append(dict(fam=u['series'], side=side, g=u['event'].split('-')[1], test=u['date'] >= '2026-03-01', a=a, y=yy, spr=ask - bid))
D = pd.DataFrame(rows); D['ha'] = (D.y - D.a) * 100; te = D[D.test & ~D.fam.eq('KXNHLPTS')]; out = []
for lo, hi in ((.80, .825), (.825, .85), (.85, .875), (.875, .90), (.90, .95)):
    x = te[(te.a >= lo) & (te.a < hi)]; r = cboot(x.ha, x.g)
    out.append(dict(test=f'NBA_props_TEST_ask_{lo:.3f}-{hi:.3f}', hit_minus_ask=r['est'], lo=r['lo'], hi=r['hi'], n=r['n'], n_games=r['n_games'], hit=x.y.mean(), ask=x.a.mean(), median_spread_c=x.spr.median() * 100))
O = pd.DataFrame(out); O.to_csv(os.path.join(H, 'out', 'floor_descriptive.csv'), index=False); print(O.round(3).to_string())
