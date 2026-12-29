#!/usr/bin/env python3
"""Exp 79 = IDEA-114: EXPLORATORY, UNREGISTERED secondary readout to run alongside the IDEA-105 look. NOT part of PREREG_IDEA105_PROP_VS_GAMELINE.md
(frozen, untouched) and never feeds its verdict. PAPER / READ-ONLY.
 - Split: 'GL-MID' = GAME-LINE legs with 0.50 <= a < 0.85 vs 'REST' = every other asked leg (props at any ask + game lines outside 0.50-0.85).
   Motivated post hoc by Exp 73 (5-50x game lines at 0.50-0.85 lost about 5-6.5 pts per leg), so a positive readout here is hypothesis-generating only.
 - Cohort, ask, outcome and r are taken from the FROZEN IDEA-105 grader exp68_idea105_forward.py, executed unmodified as a module (its sha256 is
   checked against the frozen copy, commit 0a643265b): its cohort section (everything before its mode dispatch) and its res() outcome function are
   exec'd verbatim, so legs, asks, outcomes and r are byte-identical to the primary; exp68's own score/write code is never executed. This script writes only
   exp79_idea114_secondary.json and NEVER writes or edits the primary output.
 - Modes: count -> legs / games / days per arm (no prices, no outcomes); score -> refuses unless the PRIMARY look file exp68_idea105_score.json
   already exists (the primary is fixed first, so this readout cannot influence it) and refuses a second run.
 - Readout: r = (y - a - 0.07a(1-a))*100 per arm, game-clustered bootstrap B 2000 seed 114, 95% CI; gap GL-MID - REST with game-clustered CI
   (seed 1140); IDEA-56 window per arm; signal hit - ask (pp) separately. Label every number EXPLORATORY / UNREGISTERED.
"""
import os, sys, json, hashlib
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); G68 = os.path.join(H, 'exp68_idea105_forward.py')
FROZEN_SHA = 'fb254ccd63f08a06e2123ef77be43739c26cd42c9cfe02d9c563bd9c27b5702b'
PRIMARY = os.path.join(H, 'exp68_idea105_score.json'); OUT = os.path.join(H, 'exp79_idea114_secondary.json')
if hashlib.sha256(open(G68, 'rb').read()).hexdigest() != FROZEN_SHA: sys.exit('exp68 grader differs from the frozen copy; refusing.')
def arm(df): return df.assign(arm=np.where((df.type == 'GAME-LINE') & (df.a >= .5) & (df.a < .85), 'GL-MID', 'REST'))
mode = sys.argv[1:]
if mode == ['count']:
    src = open(G68).read().split("if sys.argv[1:] == ['count']")[0]   # cohort section only (no outcomes in it)
    ns = {'__file__': G68, '__name__': 'exp68_cohort'}; exec(compile(src, G68, 'exec'), ns); A = arm(ns['A'])
    c = {k: dict(legs=int(len(g)), games=int(g.game.nunique()), n_days=int(g.day.nunique()), date_min=g.day.min() if len(g) else None, date_max=g.day.max() if len(g) else None)
         for k, g in A.groupby('arm')} if len(A) else {}
    o = dict(label='EXPLORATORY / UNREGISTERED', cutoff=str(ns['CUT']), arms=c, primary_look_done=os.path.exists(PRIMARY))
    json.dump(o, open(os.path.join(H, 'exp79_idea114_count.json'), 'w'), indent=1, default=str); print(json.dumps(o, indent=1, default=str)); sys.exit()
if mode != ['score']: sys.exit('usage: count | score')
if not os.path.exists(PRIMARY): sys.exit('primary IDEA-105 look (exp68_idea105_score.json) not done yet; this exploratory readout runs only after it.')
if os.path.exists(OUT): sys.exit('already run: ' + OUT)
src = open(G68).read()
cohort = src.split("if sys.argv[1:] == ['count']")[0]; resfn = 'def res(t):' + src.split('def res(t):')[1].split('ys = []')[0]
ns = {'__file__': G68, '__name__': 'exp68_cohort'}; exec(compile(cohort + '\n' + resfn, G68, 'exec'), ns); A = ns['A'].copy(); res = ns['res']
ys = []
for t, s in zip(A.ticker, A.side):   # identical outcome rule to exp68 score
    m = res(t); r_ = m.get('result')
    if r_ in ('yes', 'no'): ys.append(1.0 if r_ == s else 0.0)
    elif r_ == 'scalar' and m.get('settlement_value_dollars') is not None: v = float(m['settlement_value_dollars']); ys.append(v if s == 'yes' else 1 - v)
    else: ys.append(np.nan)
A = arm(A.assign(y=ys).dropna(subset=['y'])); A['r'] = (A.y - A.a - 0.07 * A.a * (1 - A.a)) * 100
def boot(x, seed=114):
    g = x.groupby('game').r.agg(['sum', 'size']); rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); return [round(float(q), 3) for q in np.percentile(v, [2.5, 97.5])]
def cell(x): return dict(legs=len(x), games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), TOO_SHORT_IDEA56=bool(x.day.nunique() < 14),
                         hit=round(float(x.y.mean()), 4), ask=round(float(x.a.mean()), 4), signal_pp=round(float((x.y - x.a).mean() * 100), 2), r=round(float(x.r.mean()), 3), ci=boot(x)) if len(x) else dict(legs=0)
M, Rr = A[A.arm == 'GL-MID'], A[A.arm == 'REST']; rng = np.random.default_rng(1140); gm, gr = M.game.unique(), Rr.game.unique(); gap = []
for _ in range(2000):
    gap.append(pd.concat([M[M.game == g] for g in rng.choice(gm, len(gm))]).r.mean() - pd.concat([Rr[Rr.game == g] for g in rng.choice(gr, len(gr))]).r.mean())
o = dict(label='EXPLORATORY / UNREGISTERED (post hoc from Exp 73; not part of IDEA-105)', gl_mid=cell(M), rest=cell(Rr),
         gap=round(float(M.r.mean() - Rr.r.mean()), 3), gap_ci=[round(float(q), 3) for q in np.percentile(gap, [2.5, 97.5])])
json.dump(o, open(OUT, 'w'), indent=1, default=str); print(json.dumps(o, indent=1, default=str))
