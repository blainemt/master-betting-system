#!/usr/bin/env python3
"""GB-221: period comparisons (unique legs), cluster bootstrap by game, mix decomposition."""
import json, re, collections, math
import numpy as np
from pathlib import Path
OUT = Path('/workspace/master-betting/research/accel')
L = json.load(open(OUT/'legs.json'))
rng = np.random.default_rng(7)
GAME = re.compile(r"-(\d\d[A-Z]{3}\d\d(?:\d{4})?[A-Z]+)")
def game(tk):
    m = GAME.search(tk or ''); return m.group(1) if m else tk
def manual(l):
    t = str(l['tag'] or '').lower(); return any(x in t for x in ('blaine', 'untracked', 'rinser'))
def P(l):
    for k in ('p_cal', 'model_p'):
        if isinstance(l[k], (int, float)): return l[k]
def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(c-h, 3), round(c+h, 3)]

ls = [l for l in L if l['outcome'] in ('hit', 'miss') and l['placed_at']]
ls.sort(key=lambda l: str(l['placed_at']))
U = {};
for l in ls:
    k = (l['market_ticker'], l['side'])
    if k not in U: U[k] = l
U = list(U.values())
for l in U:
    l['hit'] = int(l['outcome'] == 'hit'); l['p'] = P(l); l['g'] = game(l['market_ticker']); l['manual'] = manual(l)
    l['pt'] = str(l['placed_at'])[:16]

def sel(a, b, bot=True, ge85=False, f=None):
    r = [l for l in U if a <= l['pt'] < b and (not bot or not l['manual'])]
    if ge85: r = [l for l in r if l['p'] is not None and l['p'] >= 0.85]
    if f: r = [l for l in r if f(l)]
    return r

def rate(r):
    n = len(r); h = sum(l['hit'] for l in r)
    return n, h, (h/n if n else None)

def boot_diff(A, B, Bn=3000):
    def by(r):
        d = collections.defaultdict(list)
        for l in r: d[l['g']].append(l['hit'])
        return list(d.values())
    ga, gb = by(A), by(B); out = []
    for _ in range(Bn):
        a = [x for j in rng.integers(0, len(ga), len(ga)) for x in ga[j]]
        b = [x for j in rng.integers(0, len(gb), len(gb)) for x in gb[j]]
        out.append(np.mean(b) - np.mean(a))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)], round(float(np.mean(np.array(out) <= 0)), 4)

periods = {
 'P0 Dec15-Dec27 12:22': ('2026-12-15', '2026-12-27T12:22'),
 'P1 Dec27 12:22-Dec30 04:41': ('2026-12-27T12:22', '2026-12-30T04:41'),
 'P2a Dec30 AM 04:41': ('2026-12-30T04:41', '2026-12-30T08:00'),
 'P2b Dec30 08:45+': ('2026-12-30T08:00', '2026-12-31'),
 'P2 Dec30 all': ('2026-12-30T00:00', '2026-12-31'),
 'Dec27-28': ('2026-12-27T12:22', '2026-12-29T00:00'),
 'Dec29': ('2026-12-29T00:00', '2026-12-30T00:00'),
}
R = {}
for nm, (a, b) in periods.items():
    row = {}
    for lab, kw in [('all', {}), ('ge85', dict(ge85=True)), ('all_incl_manual', dict(bot=False))]:
        r = sel(a, b, **kw); n, h, p = rate(r)
        pp = [l['p'] for l in r if l['p'] is not None]
        aa = [l['side_ask'] for l in r if isinstance(l['side_ask'], (int, float))]
        row[lab] = dict(n=n, hits=h, hit=round(p, 4) if p is not None else None, ci=wilson(h, n),
            pred=round(float(np.mean(pp)), 4) if pp else None, ask=round(float(np.mean(aa)), 4) if aa else None,
            games=len(set(l['g'] for l in r)),
            real=round(np.mean([l['src_class'] in ('real_model', 'model_p_unlabeled') for l in r]), 3) if r else None,
            mkt=round(np.mean([l['src_class'] == 'market_derived' for l in r]), 3) if r else None,
            none=round(np.mean([l['src_class'] == 'none' for l in r]), 3) if r else None,
            no=round(np.mean([l['side'] == 'no' for l in r]), 3) if r else None)
    R[nm] = row
    print(nm, json.dumps(row))

comps = [('P0 Dec15-Dec27 12:22', 'P1 Dec27 12:22-Dec30 04:41'), ('P0 Dec15-Dec27 12:22', 'P2 Dec30 all'),
         ('P0 Dec15-Dec27 12:22', 'P2b Dec30 08:45+'), ('P1 Dec27 12:22-Dec30 04:41', 'P2b Dec30 08:45+'),
         ('Dec27-28', 'Dec29'), ('Dec29', 'P2 Dec30 all')]
C = []
for a, b in comps:
    for lab, kw in [('all', {}), ('ge85', dict(ge85=True))]:
        A = sel(*periods[a], **kw); B = sel(*periods[b], **kw)
        if not A or not B: continue
        ci, pneg = boot_diff(A, B)
        d = rate(B)[2] - rate(A)[2]
        C.append(dict(a=a, b=b, subset=lab, diff=round(d, 4), ci=ci, boot_p_le0=pneg, na=len(A), nb=len(B)))
        print(a, '->', b, lab, 'diff', round(d, 4), 'CI', ci, 'p(diff<=0)', pneg, len(A), len(B))

# mix by period
M = {}
for nm, (a, b) in periods.items():
    r = sel(a, b)
    mm = {}
    for key in ('sport', 'market', 'side', 'src_class'):
        c = collections.defaultdict(lambda: [0, 0])
        for l in r: c[l[key]][0] += 1; c[l[key]][1] += l['hit']
        mm[key] = {k: dict(n=v[0], share=round(v[0]/len(r), 3), hit=round(v[1]/v[0], 3)) for k, v in sorted(c.items(), key=lambda kv: -kv[1][0])}
    # price bands by ask
    c = collections.defaultdict(lambda: [0, 0])
    for l in r:
        a_ = l['side_ask']
        band = 'noask' if not isinstance(a_, (int, float)) else ('<0.80' if a_ < .8 else '0.80-0.85' if a_ < .85 else '0.85-0.90' if a_ < .9 else '0.90-0.95' if a_ < .95 else '0.95+')
        c[band][0] += 1; c[band][1] += l['hit']
    mm['ask_band'] = {k: dict(n=v[0], share=round(v[0]/len(r), 3), hit=round(v[1]/v[0], 3)) for k, v in sorted(c.items())}
    M[nm] = mm
json.dump(dict(periods=R, comparisons=C, mix=M), open(OUT/'periods.json', 'w'), indent=1, default=str)
for nm in M:
    print('##', nm)
    for key in ('sport', 'market', 'side', 'src_class', 'ask_band'):
        print('  ', key, {k: (v['share'], v['hit'], v['n']) for k, v in M[nm][key].items()})
