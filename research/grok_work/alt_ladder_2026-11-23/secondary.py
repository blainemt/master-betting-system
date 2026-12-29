"""Secondary (non-promoting) analyses: expanding weekly walk-forward of the full pipeline; exploratory side-aware blend (M5);
parlay results by sport mix. Reads rungs_scored.parquet from backtest.py."""
import sys, json, math
import numpy as np, pandas as pd
ROOT = '/workspace/master-betting'; sys.path.insert(0, ROOT)
from engine import alt_ladder as AL
E = 1e-6
lg = lambda p: np.log(np.clip(p, E, 1 - E) / (1 - np.clip(p, E, 1 - E))); sg = lambda z: 1 / (1 + np.exp(-z))
def fit_logit(X, y, l2=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(50):
        p = sg(X @ w); g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = (X.T * (p * (1 - p))) @ X + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)]); st = np.linalg.solve(H, g); w -= st
        if np.abs(st).max() < 1e-8: break
    return w
R = pd.read_parquet('rungs_scored.parquet')
base = json.load(open(f'{ROOT}/data/engine/alt_ladder_v1.json'))
def fitP(tr):
    P = dict(blend={}, market_only={}, rho=base['rho'])
    for (s, f), g in tr.groupby(['league', 'family']):
        gm = g[g.has_model]
        if len(gm) >= 100: P['blend'][f'{s}|{f}'] = fit_logit(np.column_stack([np.ones(len(gm)), lg(gm.p_model), lg(gm.ask)]), gm.y.values).tolist()
        if len(g) >= 100: P['market_only'][f'{s}|{f}'] = fit_logit(np.column_stack([np.ones(len(g)), lg(g.ask)]), g.y.values).tolist()
    return P
weeks = [('2026-10-28', '2026-11-02'), ('2026-11-02', '2026-11-09'), ('2026-11-09', '2026-11-16'), ('2026-11-16', '2026-11-24')]
wf = []; legs_all = []; tix = []
for lo, hi in weeks:
    P = fitP(R[R.date < lo])
    te = R[(R.date >= lo) & (R.date < hi)]
    for d, g in te.groupby('date'):
        rows = [dict(sport=r.league, game=r.game, market=r.market, selection=r.selection, line=r.line, ask=r.ask,
                     model_p=None if pd.isna(r.p_model) else r.p_model, player=r.player, y=r.y, date=r.date) for r in g.itertuples()]
        L = AL.qualify(rows, P); legs_all += [dict(l, week=lo) for l in L]
        for t in AL.build(L, P, fill=0.9):
            win = all(l['y'] for l in t['legs'])
            tix.append(dict(week=lo, date=d, n=len(t['legs']), sports='+'.join(sorted({l['sport'] for l in t['legs']})), mult=t['mult'], joint=t['joint'], win=int(win),
                            profit=t['mult'] - 1 if win else -1., legs_hit=sum(l['y'] for l in t['legs'])))
L = pd.DataFrame(legs_all); L['cost'] = L.ask + 0.07 * L.ask * (1 - L.ask); L['pnl'] = L.y - L.cost
legsum = L.groupby(['sport', 'family']).apply(lambda g: pd.Series(dict(n=len(g), games=g.game.nunique(), hit=g.y.mean(), cal=g.cal_p.mean(), ask=g.ask.mean(), roi=g.pnl.sum() / g.cost.sum()))).round(3)
T = pd.DataFrame(tix)
tsum = T.groupby('sports').agg(tickets=('win', 'size'), wins=('win', 'sum'), mean_joint=('joint', 'mean'), mean_mult=('mult', 'mean'), roi=('profit', 'mean')).round(3) if len(T) else None
tall = dict(tickets=len(T), wins=int(T.win.sum()), roi=float(T.profit.mean()), mean_joint=float(T.joint.mean()), legs_hit=f"{int(T.legs_hit.sum())}/{int(T.n.sum())}") if len(T) else None
# M5 exploratory: side dummies (fit train, eval test)
SPLIT = '2026-11-09'; tr = R[R.date < SPLIT]; te = R[R.date >= SPLIT]; m5 = {}
for (s, f), g in tr[tr.family == 'game'].groupby(['league', 'family']):
    def X(df): return np.column_stack([np.ones(len(df)), lg(df.ask), (df.selection == 'away').astype(float), (df.selection == 'over').astype(float), (df.selection == 'under').astype(float)])
    w = fit_logit(X(g), g.y.values); h = te[(te.league == s) & (te.family == f)]
    if len(h) == 0: continue
    p = sg(X(h) @ w); hi = h.assign(p=p)[p >= .75]
    m5[s] = dict(brier_m5=float(np.mean((p - h.y) ** 2)), brier_ask=float(np.mean((h.ask - h.y) ** 2)), n=len(h),
                 p75=dict(n=len(hi), hit=float(hi.y.mean()) if len(hi) else None, cal=float(hi.p.mean()) if len(hi) else None, ask=float(hi.ask.mean()) if len(hi) else None))
out = dict(walk_forward_legs=json.loads(legsum.to_json(orient='index')), walk_forward_tickets_by_sport=json.loads(tsum.to_json(orient='index')) if tsum is not None else None,
           walk_forward_tickets_all=tall, m5_exploratory=m5)
json.dump(out, open('secondary.json', 'w'), indent=1)
print(legsum); print(tsum); print(tall); print(json.dumps(m5, indent=1))
