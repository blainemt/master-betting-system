#!/usr/bin/env python3
"""Exp 153 addendum: pair lift by family pair (is it just PTS+3PT mechanics?), YES .55-.75 and NO .80-.90; game-clustered. PAPER/OFFLINE."""
import os, json, collections, numpy as np, importlib.util, sys
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'exp153_idea185_pairpack.py')).read(); cut = src.index('RES = collections.OrderedDict()')
ns = {'__file__': os.path.join(H, 'exp153_idea185_pairpack.py'), '__name__': 'x'}; exec(compile(src[:cut], 'e153', 'exec'), ns)
pick, groups, stat, boot, ci, i56, win = ns['pick'], ns['groups'], ns['stat'], ns['boot'], ns['ci'], ns['i56'], ns['win']
FAM4 = ns['FAM4']; OUT = {}; m = 0
short = {'player_points': 'PTS', 'player_rebounds': 'REB', 'player_assists': 'AST', 'player_threes': '3PT'}
for side, lo, hi in (('yes', 0.55, 0.75), ('no', 0.80, 0.90)):
    x = pick(side, lo, hi, FAM4)
    rows = []
    for (day, pl), g in x.groupby(['day', 'pl']):
        gg = list(g.itertuples())
        for i in range(len(gg)):
            for j in range(i + 1, len(gg)):
                a, b = gg[i], gg[j]
                rows.append(dict(day=day, game=a.game, y=a.y * b.y, a=a.ask * b.ask, legs=[(a.y, a.ask), (b.y, b.ask)], fp='+'.join(sorted([short[a.family], short[b.family]]))))
    rows = [r for r in rows if win(r['day']) != 'BARRED']
    res = {}
    for fp in sorted(set(r['fp'] for r in rows)) + ['ALL_except_PTS+3PT']:
        s = [r for r in rows if (r['fp'] == fp) or (fp == 'ALL_except_PTS+3PT' and r['fp'] != '3PT+PTS')]
        if len(s) < 50: continue
        Rp, R1, L = stat(s, 2); bv = boot(s, 2); m += 1
        late = [r for r in s if win(r['day']) == 'LATE']; bl = boot(late, 2)
        res[fp] = dict(n=len(s), **i56(s), R_pair=round(Rp, 4), R_pair_ci=ci(bv[:, 0]), lift=round(L, 4), lift_ci=ci(bv[:, 2]),
                       LATE_lift=round(stat(late, 2)[2], 4), LATE_lift_ci=ci(bl[:, 2]), LATE_n_days=i56(late)['n_days'])
    OUT[f'{side}_{lo}-{hi}'] = res
OUT['m_cells'] = m
json.dump(OUT, open(os.path.join(H, 'exp153_pairtype_results.json'), 'w'), indent=1)
for k, v in OUT.items():
    print('==', k)
    if isinstance(v, dict):
        for f, r in v.items(): print('  ', f, json.dumps(r))
