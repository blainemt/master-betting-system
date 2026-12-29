import sys; sys.path.insert(0, '../'); from common import *
SEED = 20261202 + 7; rng = np.random.default_rng(SEED); K = load()
Y = K[(K.side == 'yes') & (K.ask >= .55) & (K.ask <= .90) & (K.player != '')].copy()
Y['cost'] = Y.ask + Y.fee; Y['conv'] = Y.model_p - Y.ask
Y = Y.sort_values(['game', 'player', 'ask', 'threshold', 'family']).drop_duplicates(['game', 'player'])   # one leg per (game,player): the lowest-ask eligible leg
KS = (2, 3, 5, 10, 20); M = 1500
def draw(day_df, arm, k):
    if arm == 'A_random_cross_game':
        P = day_df
    elif arm == 'B_conviction_cross_game':
        P = day_df[day_df.conv >= 0]
    else:  # C: same-game legs allowed, distinct players
        P = day_df
    if arm.endswith('cross_game'):
        games = P.game.unique()
        if len(games) < k: return None
        G = {g: W for g, W in P.groupby('game')}; out = np.empty((M, 2))
        for m in range(M):
            gs = rng.choice(len(games), k, replace=False); hit = 1.; cost = 1.
            for gi in gs:
                W = G[games[gi]]; j = rng.integers(len(W)); hit *= W.y.values[j]; cost *= W.cost.values[j]
            out[m] = (hit, cost)
        return out
    if len(P) < k: return None
    y = P.y.values; c = P.cost.values; out = np.empty((M, 2))
    for m in range(M):
        ii = rng.choice(len(P), k, replace=False); out[m] = (y[ii].prod(), c[ii].prod())
    return out
rows = []
for day, D in Y.groupby('day'):
    win = D.win.iloc[0]
    for arm in ('A_random_cross_game', 'B_conviction_cross_game', 'C_random_same_game_allowed'):
        for k in KS:
            o = draw(D, arm, k)
            if o is None: continue
            rows.append(dict(day=day, win=win, arm=arm, k=k, n=len(o), roi_sum=float((o[:, 0] / o[:, 1]).sum()), hit_sum=float(o[:, 0].sum()), pind_cost_sum=float((1 / o[:, 1]).sum())))
R_ = pd.DataFrame(rows)
def agg(T, B=3000):
    g = T.groupby('day')[['roi_sum', 'hit_sum', 'n']].sum(); s, n = g.roi_sum.values, g.n.values
    idx = np.random.default_rng(SEED).integers(0, len(g), (B, len(g))); bs = s[idx].sum(1) / n[idx].sum(1) - 1; est = s.sum() / n.sum() - 1
    return dict(roi=rnd(est), ci=[rnd(np.percentile(bs, 2.5)), rnd(np.percentile(bs, 97.5))], p=max(2 * min(float((bs >= 0).mean()), float((bs <= 0).mean())), 1 / B), days=len(g), tickets=int(n.sum()), allhit_rate=rnd(g.hit_sum.sum() / n.sum(), 5))
out = dict(seed=SEED, tickets_per_day_arm_k=M, table=[]); tests = []
for (arm, k), T in R_.groupby(['arm', 'k']):
    rec = dict(arm=arm, k=int(k))
    for w in ('train', 'check', 'barred'):
        W = T[T.win == w]; rec[w] = agg(W) if len(W) else None
    out['table'].append(rec)
    if k in (3, 10) and arm != 'C_random_same_game_allowed' and rec['check']: tests.append((f'{arm}_k{k}', rec['check']))
# C - A difference at k=3,10 on check (paired by day)
for k in (3, 10):
    a = R_[(R_.arm == 'A_random_cross_game') & (R_.k == k) & (R_.win == 'check')].set_index('day'); c = R_[(R_.arm == 'C_random_same_game_allowed') & (R_.k == k) & (R_.win == 'check')].set_index('day')
    days = a.index.intersection(c.index)
    if len(days) < 3: continue
    d = (c.loc[days, 'roi_sum'] / c.loc[days, 'n']) - (a.loc[days, 'roi_sum'] / a.loc[days, 'n']); idx = np.random.default_rng(SEED).integers(0, len(d), (3000, len(d))); bs = d.values[idx].mean(1)
    rec = dict(est=rnd(d.mean()), ci=[rnd(np.percentile(bs, 2.5)), rnd(np.percentile(bs, 97.5))], p=max(2 * min(float((bs >= 0).mean()), float((bs <= 0).mean())), 1 / 3000), days=len(days))
    out[f'check_C_minus_A_roi_k{k}'] = rec; tests.append((f'C_minus_A_k{k}', dict(roi=rec['est'], ci=rec['ci'], p=rec['p'], tickets=int(c.loc[days, 'n'].sum()))))
hp = holm([t[1]['p'] for t in tests]); out['primary_check'] = []
for (nm, t), h in zip(tests, hp):
    v = 'CANDIDATE (TOO SHORT)' if t['ci'][0] > 0 and h < .05 and not nm.startswith('C_minus') else 'DEAD (ROI CI not above 0 / not Holm)'
    out['primary_check'].append(dict(test=nm, roi_or_diff=t['roi'], ci=t['ci'], holm_p=rnd(h), verdict=v))
    ledger('klegs_parlay_legcount_nov6_27', 'eb1202_E7', 'check_' + nm, t['roi'], t['ci'][0], t['ci'][1], t['tickets'])
dump('results.json', out)
for r in out['table']: print(r['arm'], r['k'], 'train', r['train'] and (r['train']['roi'], r['train']['ci']), 'check', r['check'] and (r['check']['roi'], r['check']['ci'], r['check']['allhit_rate']), 'barred', r['barred'] and r['barred']['roi'])
for k, v in out.items():
    if k not in ('table',): print(k, v)
