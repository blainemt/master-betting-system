"""Walk-forward OOS: fit on slates before the holdout slate, score holdout. Candidates vs v1 raw Model % and market no-vig."""
import math, json, sys
from collections import defaultdict
from dataset import load
E = 1e-6
lg = lambda p: math.log(max(E, min(1 - E, p)) / (1 - max(E, min(1 - E, p))))
sg = lambda z: 1 / (1 + math.exp(-z))

def metr(ps, ys):
    n = len(ps)
    if not n: return {}
    return dict(n=n, hit=sum(ys) / n, mean_p=sum(ps) / n, brier=sum((p - y) ** 2 for p, y in zip(ps, ys)) / n,
                logloss=-sum(y * math.log(max(E, p)) + (1 - y) * math.log(max(E, 1 - p)) for p, y in zip(ps, ys)) / n)

def fit_logit(X, Y, l2=1.0, iters=400, lr=0.5):
    w = [0.0] * len(X[0])
    for _ in range(iters):
        g = [0.0] * len(w)
        for x, y in zip(X, Y):
            e = sg(sum(a * b for a, b in zip(w, x))) - y
            for j, xj in enumerate(x): g[j] += e * xj
        for j in range(len(w)): g[j] = g[j] / len(X) + l2 * w[j] / len(X) * (j > 0)
        w = [a - lr * b for a, b in zip(w, g)]
    return w

def grp(r): return (r['side'],)
def grp2(r): return (r['side'], r['league'])

def iso_fit(ps, ys):
    pts = sorted(zip(ps, ys)); blocks = [[p, y, 1] for p, y in pts]
    out = []
    for b in blocks:
        out.append(b)
        while len(out) > 1 and out[-2][1] / out[-2][2] > out[-1][1] / out[-1][2]:
            a = out.pop(); out[-1] = [a[0], out[-1][1] + a[1], out[-1][2] + a[2]]
    xs = [b[0] for b in out]; vs = [b[1] / b[2] for b in out]
    def f(p):
        import bisect
        i = bisect.bisect_left(xs, p); i = min(i, len(xs) - 1)
        return min(.98, max(.02, vs[i]))
    return f

def candidates(train):
    C = {}
    C['v1_model'] = lambda r: r['p']
    C['market_nv'] = lambda r: r['m'] if r['m'] is not None else r['p']
    for name, gf in (('platt_side', grp), ('platt_side_league', grp2)):
        W = {}
        for g in {gf(r) for r in train}:
            rs = [r for r in train if gf(r) == g]
            if len(rs) >= 60: W[g] = fit_logit([[1, lg(r['p'])] for r in rs], [r['y'] for r in rs])
        C[name] = (lambda W, gf: lambda r: sg(W[gf(r)][0] + W[gf(r)][1] * lg(r['p'])) if gf(r) in W else r['p'])(W, gf)
    for name, gf in (('blend_side', grp), ('blend_side_league', grp2)):
        W = {}
        for g in {gf(r) for r in train}:
            rs = [r for r in train if gf(r) == g and r['m'] is not None]
            if len(rs) >= 60: W[g] = fit_logit([[1, lg(r['p']), lg(r['m'])] for r in rs], [r['y'] for r in rs])
        C[name] = (lambda W, gf: lambda r: sg(W[gf(r)][0] + W[gf(r)][1] * lg(r['p']) + W[gf(r)][2] * lg(r['m'])) if gf(r) in W and r['m'] is not None else (r['m'] if r['m'] is not None else r['p']))(W, gf)
    F = {}
    for g in {grp(r) for r in train}:
        rs = [r for r in train if grp(r) == g]
        F[g] = iso_fit([r['p'] for r in rs], [r['y'] for r in rs])
    C['isotonic_side'] = lambda r: F[grp(r)](r['p']) if grp(r) in F else r['p']
    C['_weights'] = None
    return C

def run(rows, holdouts):
    res = {}
    for h in holdouts:
        train = [r for r in rows if r['slate'] < h]; test = [r for r in rows if r['slate'] == h]
        C = candidates(train); C.pop('_weights')
        res[h] = {}
        for side in ('all', 'under', 'over'):
            t = [r for r in test if side == 'all' or r['side'] == side]
            res[h][side] = {k: metr([f(r) for r in t], [r['y'] for r in t]) for k, f in C.items()}
    return res

def buckets(rows, f=lambda r: r['p']):
    B = [(0, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)]
    out = []
    for lo, hi in B:
        b = [r for r in rows if lo <= f(r) < hi]
        if b: out.append(dict(bucket=f'{lo:.0%}-{min(hi,1):.0%}', n=len(b), mean_model=sum(f(r) for r in b) / len(b), hit=sum(r['y'] for r in b) / len(b),
                              mean_market=sum((r['m'] or 0) for r in b) / len(b)))
    return out

if __name__ == '__main__':
    rows = load()
    slates = sorted({r['slate'] for r in rows}); print(slates)
    res = run(rows, slates[1:])
    json.dump(res, open('oos.json', 'w'), indent=1)
    for h, v in res.items():
        for side, d in v.items():
            print(h, side, ' | '.join(f"{k}: B{m['brier']:.4f} LL{m['logloss']:.3f} p{m['mean_p']:.3f}/hit{m['hit']:.3f} n{m['n']}" for k, m in d.items() if m))
    for side in ('under', 'over'):
        for s in slates:
            print('CAL', s, side, [(b['bucket'], b['n'], round(b['mean_model'], 3), round(b['hit'], 3), round(b['mean_market'], 3)) for b in buckets([r for r in rows if r['slate'] == s and r['side'] == side])])
