#!/usr/bin/env python3
"""Exp 147 addendum (declared after reading the main results, so EXPLORATORY): (a) momentum filter difference CIs (rose>=2c minus flat,
chalk .85-.99 and .40-.85, game-clustered, halves); (b) EV by target multiplier x leg ask from the angle-2 PCT regression
(log PCT = a + b1 log_posted + b2 n + b3 sg_frac at sg_frac=0) x pooled ticket-leg h^n, night-cluster bootstrap. PAPER / OFFLINE."""
import os, json, math, collections, importlib.util, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'exp147_struct_analyze.py')).read()
cut = src.index('# ---------------------------------------------------------------- ANGLE 4')
ns = {'__file__': os.path.join(H, 'exp147_struct_analyze.py')}
exec(compile(src[:cut], 'exp147_main_part', 'exec'), ns)   # re-runs angles 1-3 deterministically (seed 147); results not re-written
prim, half3, cboot, ci, i56 = ns['prim'], ns['half3'], ns['cboot'], ns['ci'], ns['i56']
rng = np.random.default_rng(1471); OUT = {}; m = 0
for name, lo, hi in (('chalk_.85-.99', 0.85, 0.99), ('mid_.40-.85', 0.40, 0.85)):
    rs = [dict(r, grp=('rose' if r['al'] - r['ae'] >= 0.02 else 'fell' if r['al'] - r['ae'] <= -0.02 else 'flat')) for r in prim if lo <= r['al'] <= hi]
    def diff(s, a='rose', b='flat'):
        A = [x['rl'] for x in s if x['grp'] == a]; Bb = [x['rl'] for x in s if x['grp'] == b]
        return 100 * (np.mean(A) - np.mean(Bb)) if A and Bb else None
    row = {}
    for a, b in (('rose', 'flat'), ('fell', 'flat')):
        m += 1; v = cboot(rs, lambda r: r['gm'], lambda s: diff(s, a, b))
        row[f'{a}_minus_{b}'] = dict(diff_cents=round(diff(rs, a, b), 3), ci=ci(v), p_two_sided=round(2 * min(np.mean(v <= 0), np.mean(v >= 0)), 4), **i56(rs))
        for per, f2 in (('EARLY', lambda r: r['day'] < half3), ('LATE', lambda r: r['day'] >= half3)):
            s = [r for r in rs if f2(r)]; vv = cboot(s, lambda r: r['gm'], lambda q: diff(q, a, b))
            row[f'{a}_minus_{b}'][per] = dict(diff_cents=round(diff(s, a, b), 3), ci=ci(vv), **i56(s))
    # skip-rose filter: r of kept legs (flat+fell) vs all
    kept = [r for r in rs if r['grp'] != 'rose']
    row['kept_after_skipping_rose_r_cents'] = round(100 * float(np.mean([r['rl'] for r in kept])), 3)
    row['all_r_cents'] = round(100 * float(np.mean([r['rl'] for r in rs])), 3); row['share_rose'] = round(float(np.mean([r['grp'] == 'rose' for r in rs])), 4)
    OUT['momentum_' + name] = row
P, g, fit2, h_of = ns['P'], ns['g'], ns['fit2'], ns['h_of']
c2 = fit2(P); ks = list(g); boots = []
for _ in range(2000):
    s = [t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]
    boots.append((*fit2(s), h_of(s)))
boots = np.array(boots); h = h_of(P)
tab = {}
obs_posted = sorted(math.exp(t['log_posted']) for t in P)
for M_ in (20, 50, 100, 250, 1000):
    row = {}
    for a in (0.55, 0.70, 0.80, 0.90):
        n = math.log(M_) / math.log(1 / a)
        lp = math.log(M_); ev = math.exp(c2[0] + c2[1] * lp + c2[2] * n) * h ** n
        evb = np.exp(boots[:, 0] + boots[:, 1] * lp + boots[:, 2] * n) * boots[:, 4] ** n
        row[a] = dict(legs=round(n, 1), EV=round(ev, 4), ci=ci(evb))
    tab[M_] = row
OUT['EV_by_target_posted_x_leg_ask'] = dict(table=tab, h=round(h, 4), note='EV per $1 all-in = fitted after-fee PCT(posted, n, sg=0) x h^n; posted in data: median %.1f, 90th pct %.1f, max %.1f; same h for every ask band (ticket-leg pooled) -- band h from Exp 143 would lower the .85+ rows further' % (np.median(obs_posted), np.percentile(obs_posted, 90), max(obs_posted)))
OUT['m_cells_addendum'] = m
json.dump(OUT, open(os.path.join(H, 'exp147_struct_addendum_results.json'), 'w'), indent=1)
print(json.dumps(OUT, indent=1))
