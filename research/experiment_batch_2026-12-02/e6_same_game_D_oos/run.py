"""E6 same-game dependence D, OOS. Own definitions (labelled D_pair_E6, D_var_E6), NOT numerically the same as the 1.1787 / 1.482 figures."""
import sys, itertools; sys.path.insert(0, '../'); from common import *
SEED = 20261202 + 6; rng = np.random.default_rng(SEED); K = load()
Y = K[(K.side == 'yes') & (K.ask >= .15) & (K.ask <= .90) & (K.player != '')].copy()
Y['dist'] = (Y.ask - .5).abs(); Y = Y.sort_values(['game', 'player', 'dist', 'threshold', 'family']).drop_duplicates(['game', 'player'])
edges = [.15, .30, .45, .60, .75, .901]; Y['bin'] = pd.cut(Y.ask, edges, right=False).astype(str)
cal = Y[Y.win == 'train'].groupby(['league', 'bin']).y.mean().to_dict()      # train-fitted calibration of ask -> hit rate
Y['ps'] = [cal.get((l, b), a) for l, b, a in zip(Y.league, Y.bin, Y.ask)]
def D_stats(T, B=3000, seed=SEED):
    """ratio of sums per game; D_pair = sum_{i<j} y_i y_j / sum_{i<j} ps_i ps_j ; D_var = sum_g (S_g - sum ps)^2 / sum_g sum ps(1-ps)"""
    G = []
    for g, W in T.groupby('game'):
        y = W.y.values; p = W.ps.values; n = len(y)
        if n < 2: continue
        sy, sp = y.sum(), p.sum(); G.append((((sy * sy - (y * y).sum()) / 2), ((sp * sp - (p * p).sum()) / 2), (sy - sp) ** 2, (p * (1 - p)).sum()))
    G = np.array(G); rng_ = np.random.default_rng(seed); idx = rng_.integers(0, len(G), (B, len(G)))
    f1 = lambda i: G[i, 0].sum(-1) / G[i, 1].sum(-1); f2 = lambda i: G[i, 2].sum(-1) / G[i, 3].sum(-1)
    full = np.arange(len(G)); r = {}
    for nm, f in (('D_pair_E6', f1), ('D_var_E6', f2)):
        bs = np.array([f(ix) for ix in idx]); r[nm] = dict(est=rnd(f(full)), ci=[rnd(np.percentile(bs, 2.5)), rnd(np.percentile(bs, 97.5))], games=len(G))
    return r
out = dict(seed=SEED, note='one leg per (game,player): the leg with ask closest to .5; ask->hit calibration fitted on train only'); Dtrain = {}
for lg in ('nba', 'nhl'):
    for w in ('train', 'check', 'barred'):
        T = Y[(Y.league == lg) & (Y.win == w)]
        if T.game.nunique() < 5: continue
        r = D_stats(T); out[f'D|{lg}|{w}'] = r
        if w == 'train': Dtrain[lg] = r['D_pair_E6']['est']
# OOS ticket scoring on CHECK (and barred apart): random same-game k-tuples of distinct players, event = all legs hit
def tickets(T, k, per_game=40):
    rows = []
    for g, W in T.groupby('game'):
        if len(W) < k: continue
        combos = list(itertools.combinations(range(len(W)), k))
        pick = combos if len(combos) <= per_game else [combos[i] for i in rng.choice(len(combos), per_game, replace=False)]
        y = W.y.values; p = W.ps.values
        for c in pick: rows.append((g, y[list(c)].min(), p[list(c)].prod(), p[list(c)].min()))
    return pd.DataFrame(rows, columns=['game', 'hit', 'pind', 'pmin'])
def ll(h, p): p = np.clip(p, 1e-4, 1 - 1e-4); return -(h * np.log(p) + (1 - h) * np.log(1 - p))
tests = []
for lg in ('nba', 'nhl'):
    for w in ('check', 'barred'):
        T = Y[(Y.league == lg) & (Y.win == w)]
        for k in (2, 3, 4):
            tk = tickets(T, k)
            if len(tk) < 30: continue
            tk['pD'] = np.minimum(tk.pind * Dtrain[lg] ** (k * (k - 1) / 2), .95 * tk.pmin)
            tk['dll'] = ll(tk.hit, tk.pind) - ll(tk.hit, tk.pD)   # >0 means the D adjustment scored better
            b = boot(tk, 'dll', seed=SEED); rec = dict(league=lg, window=w, k=k, tickets=len(tk), games=b['clusters'], realized_allhit=rnd(tk.hit.mean(), 5), mean_pind=rnd(tk.pind.mean(), 5), mean_pD=rnd(tk.pD.mean(), 5),
                       D_train_used=Dtrain[lg], dll_mean=rnd(b['mean'], 5), dll_ci=[rnd(b['lo'], 5), rnd(b['hi'], 5)], p=b['p']); tests.append(rec)
prim = [t for t in tests if t['window'] == 'check']; hp = holm([t['p'] for t in prim])
for t, h in zip(prim, hp):
    t['holm_p'] = rnd(h); t['verdict'] = 'D-ADJUSTMENT HELPS OOS (CI>0, Holm)' if t['dll_ci'][0] > 0 and h < .05 else 'D-ADJUSTMENT HURTS OOS (CI<0, Holm)' if t['dll_ci'][1] < 0 and h < .05 else 'NO CLEAR DIFFERENCE'
    ledger('klegs_samegame_D_nov6_27', 'eb1202_E6', f"check_logloss_gain_{t['league']}_k{t['k']}", t['dll_mean'], t['dll_ci'][0], t['dll_ci'][1], t['tickets'])
out['tickets'] = tests; dump('results.json', out)
for k, v in out.items():
    if k != 'tickets': print(k, v)
for t in tests: print(t)
