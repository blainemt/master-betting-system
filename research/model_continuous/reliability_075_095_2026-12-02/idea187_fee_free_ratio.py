"""IDEA-187 add-on (Dec 2 ~11:15 PM PT): fee-free hit/ask ratio for the same reliability_075_095 cells (recomputed column, not a new
variant; registered as ONE descriptive look), plus same-player pair cells (NN/YY/YN joint hit / product of asks), descriptive replication of
Strategy Lab Exp 132 on the same CLOSED exposed k_legs sample. Reuses load_universe() and in_bin() unchanged. Bootstrap: game, 2000, seed 20261203."""
import os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import reliability as R
raw, u, notes = R.load_universe()
u = u[(u.day >= '2026-11-06') & (u.day <= '2026-11-27')]
res = pd.read_csv(os.path.join(H, 'results.csv')); res = res[(res.kind == 'served') & (res.window_label == 'main')]
BINS = {'0.75-0.80': (.75, .80, 'b'), '0.80-0.85': (.80, .85, 'b'), '0.85-0.90': (.85, .90, 'b'), '0.90-0.95': (.90, .95, 'b'), '0.75-0.95': (.75, .95, 'b'), '>=0.80': (.80, None, 'lower')}
rng0 = 20261203
def ratio(S):
    g = S.groupby('game').agg(y=('y', 'sum'), a=('ask', 'sum')); k = len(g); rng = np.random.default_rng(rng0); bs = []
    for _ in range(2000):
        i = rng.integers(0, k, k); bs.append(g.y.values[i].sum() / g.a.values[i].sum())
    return g.y.sum() / g.a.sum(), *np.percentile(bs, [2.5, 97.5])
out = []
for r in res.itertuples():
    if r.bin not in BINS: continue
    lo, hi, kind = BINS[r.bin]
    S = u[(u.league == r.league) & (u.family == r.family) & (u.side == r.side) & R.in_bin(u.model_p, lo, hi, kind)]
    if len(S) == 0: continue
    e, l, h = ratio(S); out.append(dict(cell=r.cell, n=len(S), n_games=S.game.nunique(), hit_minus_ask_pts_feefree=r.hit_minus_ask_pts, ci_hit_minus_ask_pts=r.ci_hit_minus_ask_pts, hit_over_ask=e, ci_lo=l, ci_hi=h))
O = pd.DataFrame(out); O.to_csv(os.path.join(H, 'idea187_fee_free_ratio.csv'), index=False)
# same-player pairs (NBA), rung per (player, game, family, side) with ask in [.70,.98] closest to .85
z = u[(u.league == 'nba') & u.ask.between(.70, .98)].copy(); z['pl'] = z.ticker.str.split('-').str[2]; z['dist'] = (z.ask - .85).abs()
z = z.sort_values('dist').drop_duplicates(['pl', 'game', 'family', 'side']); P = []
for (pl, g), q in z.groupby(['pl', 'game']):
    rr = q[['family', 'side', 'y', 'ask']].to_dict('records')
    for i in range(len(rr)):
        for j in range(i + 1, len(rr)):
            a, b = rr[i], rr[j]
            if a['family'] == b['family']: continue
            t = 'YY' if a['side'] == b['side'] == 'yes' else 'NN' if a['side'] == b['side'] == 'no' else 'YN'
            P.append(dict(type=t, game=g, y=a['y'] * b['y'], ask=a['ask'] * b['ask']))
P = pd.DataFrame(P); pr = []
for t, S in P.groupby('type'):
    e, l, h = ratio(S); pr.append(dict(type=t, n_pairs=len(S), n_games=S.game.nunique(), joint_hit=S.y.mean(), ask_product=S.ask.mean(), ratio=e, ci_lo=l, ci_hi=h))
pd.DataFrame(pr).to_csv(os.path.join(H, 'idea187_same_player_pairs.csv'), index=False)
sys.path.insert(0, os.path.dirname(H)); import look_ledger as L
L.register_look('klegs_reliability_075_095_nov6_27', 'idea187_feefree_ratio_20261202', 'descriptive_recomputed_column_hit_over_ask_plus_same_player_pairs', None, None, len(u))
pd.set_option('display.width', 200); print(O.sort_values('hit_over_ask').round(3).to_string()); print(pd.DataFrame(pr).round(3).to_string())
