#!/usr/bin/env python3
"""Exp 63: IDEA-100 forward look, frozen in PREREG_IDEA100_LPG_MARKUP.md (read it first). Modes: count (counts only, no prices or
residuals printed) | score (refuses until trigger; one look -> exp63_idea100_score.json; refuses if that file exists). PAPER / READ-ONLY."""
import os, sys, json, collections
H = os.path.dirname(os.path.abspath(__file__)); CUT = '2026-12-01T03:12:00-08:00'
src = open(os.path.join(H, 'exp57_idea95_combo_corr_pricing.py')).read(); src = src[:src.index('seen = set()')]
g = {'__file__': os.path.join(H, 'exp57_idea95_combo_corr_pricing.py'), '__name__': 'exp57_loader'}
head, loop = src.split("rows, cov = [], collections.Counter()")
exec(compile(head, 'h', 'exec'), g)
import datetime as dt
def row2(legs, p, night, s, ident):
    r = g['_r'](legs, p, night, s, ident); c = collections.Counter(t.split('-')[1] for t, _ in legs if t.count('-') >= 1)
    r['games'] = sorted(c); return r
g['_r'] = g['row']; g['row'] = row2
cutoff = dt.datetime.fromisoformat(CUT)
loop = loop.replace("    if not r.get('legs_file'): continue", "    if not r.get('legs_file'): continue\n    pa = str(r.get('placed_at', ''))\n    if not pa or dt.datetime.fromisoformat(pa.replace('Z', '+00:00')) <= cutoff: continue")
g['dt'] = dt; g['cutoff'] = cutoff
exec(compile("rows, cov = [], collections.Counter()" + loop, 'l', 'exec'), g)
pd, np = g['pd'], g['np']; D = pd.DataFrame(g['rows'])
B = ['2-9', '10-19', '20-39', '40+']
if len(D):
    D['lpg'] = D.n_legs / D.n_games; D['grp'] = np.where(D.lpg <= 3, 'SPARSE', np.where(D.lpg >= 8, 'DENSE', 'MID'))
    D['bucket'] = pd.cut(D.n_legs, [1, 9, 19, 39, 10**6], labels=B).astype(str)
nn = int(D.night.nunique()) if len(D) else 0
cnt = {b: {k: int(((D.bucket == b) & (D.grp == k)).sum()) for k in ('SPARSE', 'MID', 'DENSE')} for b in B} if len(D) else {}
trig = len(D) >= 40 and nn >= 10 and any(v['SPARSE'] >= 10 and v['DENSE'] >= 10 for v in cnt.values())
C = dict(cutoff=CUT, fills=len(D), nights=nn, date_min=D.night.min() if len(D) else None, date_max=D.night.max() if len(D) else None,
         n_games=len({x for L in D.games for x in L}) if len(D) else 0, per_bucket=cnt, trigger_met=trig)
if sys.argv[1:] == ['count']: print(json.dumps(C, indent=1)); sys.exit()
if sys.argv[1:] != ['score']: sys.exit('usage: count | score')
OUT = os.path.join(H, 'exp63_idea100_score.json')
if not trig: sys.exit('trigger not met; no look. ' + json.dumps(C))
if os.path.exists(OUT): sys.exit('already looked: ' + OUT)
D['r'] = D.y - D.logU
def delta(x):
    num = den = 0.0
    for b in B:
        s, d = x[(x.bucket == b) & (x.grp == 'SPARSE')].r, x[(x.bucket == b) & (x.grp == 'DENSE')].r
        if len(s) >= 3 and len(d) >= 3: w = min(len(s), len(d)); num += w * (d.median() - s.median()); den += w
    return num / den if den else float('nan')
est = delta(D); rng = np.random.default_rng(100); nights = D.night.unique(); bs = []
for _ in range(2000):
    v = delta(pd.concat([D[D.night == n] for n in rng.choice(nights, len(nights))]))
    if v == v: bs.append(v)
lo, hi = np.percentile(bs, [2.5, 97.5])
v = 'TOO SHORT (IDEA-56)' if nn < 14 else ('CONFIRMED' if lo > 0 else ('OPPOSITE (dense cheaper)' if hi < 0 else 'NOT CONFIRMED'))
C.update(delta=round(float(est), 4), ci95=[round(float(lo), 4), round(float(hi), 4)], verdict=v)
json.dump(C, open(OUT, 'w'), indent=1); print(json.dumps(C, indent=1))
