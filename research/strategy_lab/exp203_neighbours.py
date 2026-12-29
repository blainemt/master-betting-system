"""Exp 203 neighbour check (descriptive, post-hoc): CBB total YES vs NO and spread YES vs NO on chalk_capture report-rule legs (ask>=.88), one rung per (game, mtype, side) seeded random. Read-only."""
import sys, json, numpy as np, collections; sys.path.insert(0, '.')
import exp195_lib as L
df = L.load_legs(0.88); c = df[(df.sport == 'CBB') & df.mtype.isin(['TOTAL', 'SPREAD']) & (df.ask <= .95)].copy()
c['r'] = c.y - c.ask - 0.07 * c.ask * (1 - c.ask)
rng = np.random.default_rng(20261208); keep = []
for k, g in sorted(c.groupby(['game', 'mtype', 'side']), key=lambda x: x[0]): keep.append(g.sort_values('ticker').iloc[int(rng.integers(len(g)))])
P = __import__('pandas').DataFrame(keep); out = {}
def boot(d, seed=20261208):
    s = d.groupby('game').r.agg(['sum', 'size']); r2 = np.random.default_rng(seed); bs = []
    for _ in range(2000):
        i = r2.integers(0, len(s), len(s)); bs.append(s['sum'].values[i].sum() / s['size'].values[i].sum())
    return dict(n=len(d), games=int(d.game.nunique()), days=int(d.gdate.nunique()), hit=round(d.y.mean(), 4), ask=round(d.ask.mean(), 4), r_pp=round(d.r.mean() * 100, 2), ci95=[round(x * 100, 2) for x in np.percentile(bs, [2.5, 97.5])])
for (m, s), g in P.groupby(['mtype', 'side']):
    out[f'{m}_{s}_ALL'] = boot(g); out[f'{m}_{s}_dec02_04'] = boot(g[g.gdate <= '2026-12-04']); out[f'{m}_{s}_dec05_07'] = boot(g[g.gdate >= '2026-12-05'])
json.dump(out, open('exp203_neighbours_results.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)

# --- spread split (added after the arm results above were seen; post-hoc diagnostic) and NO-mirror of total YES at 1 - bid
print('--- spread split, all rungs (game-clustered B1000 seed 1)')
c2 = df[(df.sport == 'CBB') & df.mtype.isin(['TOTAL', 'SPREAD']) & (df.ask <= .95)].copy(); c2['r'] = c2.y - c2.ask - 0.07 * c2.ask * (1 - c2.ask)
for (m, s), g in c2.groupby(['mtype', 'side']):
    for lab, d in [('tight<=.02', g[g.spread <= .02]), ('mid.03-.05', g[(g.spread > .02) & (g.spread <= .05)]), ('wide>.05', g[g.spread > .05])]:
        s_ = d.groupby('game').r.agg(['sum', 'size']); r2 = np.random.default_rng(1); bs = []
        for _ in range(1000):
            i = r2.integers(0, len(s_), len(s_)); bs.append(s_['sum'].values[i].sum() / s_['size'].values[i].sum())
        print(m, s, lab, len(d), d.game.nunique(), 'hit', round(d.y.mean(), 3), 'ask', round(d.ask.mean(), 3), 'r_pp', round(d.r.mean() * 100, 2), [round(x * 100, 2) for x in np.percentile(bs, [2.5, 97.5])])
ty = c2[(c2.mtype == 'TOTAL') & (c2.side == 'yes')].copy(); ty['noask'] = 1 - ty.bid; ty['rno'] = (1 - ty.y) - ty.noask - 0.07 * ty.noask * (1 - ty.noask)
print('NO-mirror of total YES at 1-bid, all rungs: n', len(ty), 'games', ty.game.nunique(), 'noask', round(ty.noask.mean(), 4), 'NO hit', round((1 - ty.y).mean(), 4), 'r_no_pp', round(ty.rno.mean() * 100, 2), 'YES hit', round(ty.y.mean(), 4), 'YES bid', round(ty.bid.mean(), 4))
