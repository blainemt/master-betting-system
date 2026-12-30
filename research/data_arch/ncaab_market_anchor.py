"""NCAAB market-anchored leg probability, walk-forward by date, pre-holdout only.
logit(p) = b0 + b1*logit(ask) + b2*logit(model)   (per family group, refit each test date on strictly earlier dates)
Baselines: raw ask, raw model.
Train/eval source: research/ncaab/calibration/oos_legs.parquet (Nov 1 - Dec 16 2026).
Test dates: Dec 1 - Dec 16 (walk-forward). Holdout >= Dec 28 never read.
Then apply the final fit (all pre-Dec-17 data) to placed CBB legs Dec 17-27 as a second check.
"""
import duckdb, json, math, sys, collections
import numpy as np
sys.path.insert(0, 'research/data_arch')
from leg_universe import load, mp

def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(x): return 1 / (1 + np.exp(-x))

def fit_logistic(X, y, l2=1.0, iters=50):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = sig(X @ w)
        g = X.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.diag(np.r_[0, np.ones(X.shape[1]-1)])
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8: break
    return w

c = duckdb.connect()
df = c.sql("select * from 'research/ncaab/calibration/oos_legs.parquet' where date < '2026-12-28' and y is not null and a is not null and p is not null").df()
df = df.drop_duplicates(['ticker', 'side'])
df['d'] = df['date'].astype(str)
test_dates = sorted(d for d in df['d'].unique() if d >= '2026-12-01')
preds = []
for td in test_dates:
    tr = df[df['d'] < td]; te = df[df['d'] == td]
    for g in te['group'].unique():
        trg = tr[tr['group'] == g]; teg = te[te['group'] == g]
        if len(trg) < 200: continue
        X = np.c_[np.ones(len(trg)), logit(trg['a'].values), logit(trg['p'].values)]
        w = fit_logistic(X, trg['y'].values.astype(float))
        Xt = np.c_[np.ones(len(teg)), logit(teg['a'].values), logit(teg['p'].values)]
        for (idx, r), pc in zip(teg.iterrows(), sig(Xt @ w)):
            preds.append(dict(group=g, a=r['a'], p=r['p'], y=int(r['y']), pc=float(pc), d=td, game=r['game_id']))
P = preds
def brier(ps, ys): return float(np.mean((np.array(ps) - np.array(ys))**2))
def ll(ps, ys):
    ps = np.clip(np.array(ps), 1e-6, 1-1e-6); ys = np.array(ys)
    return float(-np.mean(ys*np.log(ps) + (1-ys)*np.log(1-ps)))
ys = [r['y'] for r in P]
summary = {'n_test_legs': len(P), 'test_dates': [test_dates[0], test_dates[-1]],
           'brier_ask': round(brier([r['a'] for r in P], ys), 5), 'brier_model': round(brier([r['p'] for r in P], ys), 5), 'brier_anchor': round(brier([r['pc'] for r in P], ys), 5),
           'll_ask': round(ll([r['a'] for r in P], ys), 5), 'll_model': round(ll([r['p'] for r in P], ys), 5), 'll_anchor': round(ll([r['pc'] for r in P], ys), 5)}
# reliability in 80-95 bands by each probability
bands = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
rel = {}
for key in ['a', 'p', 'pc']:
    for lo, hi in bands:
        s = [r for r in P if lo <= r[key] < hi]
        if s:
            rel[f'{key}|{lo}-{hi}'] = dict(n=len(s), mean_pred=round(float(np.mean([r[key] for r in s])), 4), hit=round(float(np.mean([r['y'] for r in s])), 4))
summary['reliability'] = rel
# by group brier
bg = {}
for g in sorted(set(r['group'] for r in P)):
    s = [r for r in P if r['group'] == g]
    bg[g] = dict(n=len(s), brier_ask=round(brier([r['a'] for r in s], [r['y'] for r in s]), 5), brier_model=round(brier([r['p'] for r in s], [r['y'] for r in s]), 5), brier_anchor=round(brier([r['pc'] for r in s], [r['y'] for r in s]), 5))
summary['by_group'] = bg
# final coefficients on all data through Dec 16
final = {}
for g in sorted(df['group'].unique()):
    trg = df[df['group'] == g]
    X = np.c_[np.ones(len(trg)), logit(trg['a'].values), logit(trg['p'].values)]
    final[g] = [round(float(x), 4) for x in fit_logistic(X, trg['y'].values.astype(float))]
summary['final_coefs_b0_bask_bmodel'] = final

# second check: placed CBB legs Dec 17-27
L = [d for d in load() if d['sport'] == 'cbb' and d.get('ask') is not None and mp(d) is not None and '2026-12-17' <= d['slate_date'] <= '2026-12-27']
def grp(d):
    m = d['market']; side = d['side'].upper()
    fam = 'SPREAD' if 'SPREAD' in m else 'TOTAL' if 'TOTAL' in m else 'GAME'
    return f'{fam}_{side}'
chk = []
for d in L:
    g = grp(d)
    if g not in final: continue
    b0, b1, b2 = final[g]
    pc = float(sig(b0 + b1*logit(d['ask']) + b2*logit(mp(d))))
    chk.append(dict(a=d['ask'], p=mp(d), pc=pc, y=1 if d['result'] == 'hit' else 0, g=g))
if chk:
    y2 = [r['y'] for r in chk]
    summary['placed_cbb_dec17_27'] = dict(n=len(chk), brier_ask=round(brier([r['a'] for r in chk], y2), 5), brier_model=round(brier([r['p'] for r in chk], y2), 5), brier_anchor=round(brier([r['pc'] for r in chk], y2), 5),
        bands={f'{k}|{lo}-{hi}': dict(n=len(s), mean_pred=round(float(np.mean([r[k] for r in s])), 4), hit=round(float(np.mean([r['y'] for r in s])), 4))
               for k in ['a', 'p', 'pc'] for lo, hi in bands for s in [[r for r in chk if lo <= r[k] < hi]] if s})
json.dump(summary, open('research/data_arch/ncaab_market_anchor.json', 'w'), indent=1)
print(json.dumps(summary, indent=1))
