#!/usr/bin/env python3
"""Exp 154 variant V-185b: NBA same-TEAM, DIFFERENT-player, same-direction PTS pairs vs one leg per team. PAPER / READ-ONLY / OFFLINE.
k_legs NBA (Exp 144 loader, saturated rows excluded; asks cap at .90). Declared before computing:
 * Team = first 3 letters of the ticker player segment (e.g. DENNJOKIC15 -> DEN); player key as Exp 153. One PTS rung per (day, player, side) nearest the band centre.
 * Pair = two different players, same game, same team, same side (NO primary .80-.90; sensitivities NO .75-.90 and YES .55-.75). Control: opposite-team pairs, same game, same side.
 * L = R_pair / R_1^2 with R_1 over the legs that form the pairs (ask-matched); 18-leg relative ratio = L^9 (cross-team independence), 10-leg L^5.
 * Game-clustered bootstrap B=2000 seed 1851. PRIMARY Nov 6-27, EARLY Nov 6-16, LATE Nov 17-27 (TOO SHORT), BARRED Nov 28-29 show-only. IDEA-56 on every cell.
 * Bar copied from IDEA-185: 18-leg relative >= 1.10 with lower bound > 1.0 in PRIMARY, late lower bound > 1 and n_days >= 14 for a lead."""
import os, json, math, collections, itertools
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'exp144_model_floor_75_vs_80.py')).read(); cut = src.index('def gstats'); e = {'__file__': os.path.join(H, 'exp144_model_floor_75_vs_80.py')}
exec(compile(src[:cut], 'e144', 'exec'), e); K = e['load'](); K = K[K.league == 'nba'].copy()
K['seg'] = K.ticker.str.split('-').str[1]; K['p2'] = K.ticker.str.split('-').str[2]; K['pl'] = K.seg + '|' + K.p2; K['team'] = K.p2.str[:3]
rng = np.random.default_rng(1851); B = 2000
def win(d): return 'BARRED' if d in ('2026-11-28', '2026-11-29') else ('EARLY' if d <= '2026-11-16' else 'LATE')
def pick(side, lo, hi):
    x = K[(K.side == side) & (K.ask >= lo) & (K.ask <= hi) & (K.family == 'player_points')].copy()
    c = (lo + hi) / 2; x['dist'] = (x.ask - c).abs(); return x.sort_values(['dist', 'ticker']).drop_duplicates(['day', 'pl', 'side'])
def pairs(x, same_team):
    rows = []
    for (day, game), g in x.groupby(['day', 'seg']):
        for a, b in itertools.combinations(list(g.itertuples()), 2):
            if (a.team == b.team) != same_team or a.pl == b.pl: continue
            rows.append(dict(day=day, game=game, y=a.y * b.y, a=a.ask * b.ask, l=[(a.y, a.ask), (b.y, b.ask)]))
    return rows
def stat(rs):
    Rp = sum(r['y'] for r in rs) / sum(r['a'] for r in rs); R1 = sum(l[0] for r in rs for l in r['l']) / sum(l[1] for r in rs for l in r['l']); return Rp, R1, Rp / R1 ** 2
def boot(rs):
    g = collections.defaultdict(list)
    for r in rs: g[r['game']].append(r)
    ks = list(g); o = []
    for _ in range(B):
        s = [r for i in rng.integers(0, len(ks), len(ks)) for r in g[ks[i]]]
        try: o.append(stat(s))
        except ZeroDivisionError: pass
    return np.array(o)
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
def i56(rs):
    ds = sorted({r['day'] for r in rs}); return dict(date_min=ds[0], date_max=ds[-1], n_days=len(ds), n_games=len({r['game'] for r in rs}), TOO_SHORT=len(ds) < 14)
OUT = collections.OrderedDict(); cells = 0
for name, side, lo, hi in (('NO_.80-.90', 'no', .80, .90), ('NO_.75-.90', 'no', .75, .90), ('YES_.55-.75', 'yes', .55, .75)):
    x = pick(side, lo, hi)
    for tag, st in (('same_team', True), ('opp_team_control', False)):
        al = pairs(x, st); cell = {}
        for w in ('PRIMARY', 'EARLY', 'LATE', 'BARRED'):
            rs = [r for r in al if (win(r['day']) != 'BARRED') == (w != 'BARRED') and (w in ('PRIMARY', 'BARRED') or win(r['day']) == w)]
            if len(rs) < 30: cell[w] = dict(n=len(rs), note='too few'); continue
            Rp, R1, L = stat(rs); bv = boot(rs); cells += 1
            cell[w] = dict(n_pairs=len(rs), **i56(rs), lift=round(L, 4), lift_ci=ci(bv[:, 2]), rel10=round(L ** 5, 4), rel10_ci=ci(bv[:, 2] ** 5), rel18=round(L ** 9, 4), rel18_ci=ci(bv[:, 2] ** 9), R_pair=round(Rp, 4), R_pair_ci=ci(bv[:, 0]), mean_ask=round(float(np.mean([l[1] for r in rs for l in r['l']])), 4))
        OUT[f'{name}|{tag}'] = cell
OUT['m_cells'] = cells
json.dump(OUT, open(os.path.join(H, 'exp154_v185b_results.json'), 'w'), indent=1)
for k, v in OUT.items():
    if k == 'm_cells': print(k, v); continue
    for w, c in v.items(): print(k, w, {a: c.get(a) for a in ('n_pairs', 'n_days', 'n_games', 'lift', 'lift_ci', 'rel18', 'rel18_ci')} if 'lift' in c else c)
