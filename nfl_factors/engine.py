"""Estimators, bet construction and inference for the nfl_situ round (see research/nfl_factors/PREREG.md)."""
import numpy as np
from edge_lab.stats import clustered

def dec(a):
    a = np.asarray(a, float); return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))

def devig(a, b):
    x, y = 1 / dec(a), 1 / dec(b); return x / (x + y)

def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-z))

class Offset:
    """logit p = logit p0 + b0*[intercept] + z.beta ; ridge penalty/2*||.||^2 ; train standardization; clip +-5."""
    def __init__(self, penalty=20., intercept=False): self.pen = penalty; self.ic = intercept
    def _z(self, X):
        Z = np.clip((X - self.mu) / self.sd, -5, 5); Z = np.where(np.isnan(Z), 0., Z)
        return np.column_stack([np.ones(len(Z)), Z]) if self.ic else Z
    def fit(self, X, y, p0):
        X = np.asarray(X, float).reshape(len(y), -1)
        self.mu = np.nanmean(X, 0); sd = np.nanstd(X, 0); self.sd = np.where(sd < 1e-6, 1e-6, sd)
        Z = self._z(X); off = logit(p0); b = np.zeros(Z.shape[1])
        for _ in range(100):
            p = sig(off + Z @ b); g = Z.T @ (p - y) + self.pen * b
            H = (Z * (p * (1 - p))[:, None]).T @ Z + self.pen * np.eye(len(b))
            step = np.linalg.solve(H, g); b -= step
            if np.max(np.abs(step)) < 1e-9: break
        else:
            raise RuntimeError('no convergence')
        self.b = b; return self
    def predict(self, X, p0):
        X = np.asarray(X, float).reshape(len(p0), -1); return sig(logit(p0) + self._z(X) @ self.b)

LGB = dict(objective='binary', learning_rate=0.03, num_leaves=8, min_data_in_leaf=100, feature_fraction=0.8,
           bagging_fraction=0.8, bagging_freq=1, lambda_l2=10., seed=20261021, verbose=-1, num_threads=4, deterministic=True)

class Boost:
    def fit(self, X, y, p0):
        import lightgbm as lgb
        self.m = lgb.train(LGB, lgb.Dataset(np.asarray(X, float), y, init_score=logit(p0)), num_boost_round=200); return self
    def predict(self, X, p0):
        return sig(logit(p0) + self.m.predict(np.asarray(X, float), raw_score=True))

def choose(p, p0, d_yes, d_no, gate):
    """Return side (+1 yes / -1 no / 0 none), side prob, side implied, side decimal."""
    side = np.where((p - p0 >= gate) & (p * d_yes - 1 > 0), 1, np.where((p0 - p >= gate) & ((1 - p) * d_no - 1 > 0), -1, 0))
    ps = np.where(side == 1, p, 1 - p); qs = np.where(side == 1, p0, 1 - p0); ds = np.where(side == 1, d_yes, d_no)
    return side, ps, qs, ds

def profits(side, yes, push, d):
    """yes: 1 if YES outcome happened (nan for push)."""
    won = np.where(side == 1, yes == 1, yes == 0)
    return np.where((side == 0) | push, 0.0, np.where(won, d - 1, -1.0))

def summarize(bets, split_season=2025):
    """bets: list of dict(event, season, profit, push, hit, implied, p)."""
    if not bets:
        return dict(n=0, games=0, roi=None, ci=[None, None], p=1., n25=0, roi25=None, effect=None, gap=None)
    ev = [b['event'] for b in bets]; v = [b['profit'] for b in bets]
    s = clustered(v, ev)
    if len(set(ev)) < 30 or len(set(v)) < 2: s['p'] = 1.
    late = [b for b in bets if b['season'] >= split_season]
    np_ = [b for b in bets if not b['push']]
    return dict(n=len(bets), games=len(set(ev)), pushes=sum(b['push'] for b in bets), roi=s['roi'], ci=s['ci'], p=s['p'],
                n25=len(late), roi25=float(np.mean([b['profit'] for b in late])) if late else None,
                effect=float(np.mean([b['hit'] - b['implied'] for b in np_])) if np_ else None,
                gap=float(np.mean([b['p'] - b['implied'] for b in bets])),
                hit=float(np.mean([b['hit'] for b in np_])) if np_ else None,
                model_p=float(np.mean([b['p'] for b in np_])) if np_ else None,
                implied=float(np.mean([b['implied'] for b in np_])) if np_ else None,
                seasons={int(k): dict(n=int(sum(1 for b in bets if b['season'] == k)), roi=float(np.mean([b['profit'] for b in bets if b['season'] == k])))
                         for k in sorted({b['season'] for b in bets})})

def hit_ci(bets, reps=2000, seed=21021):
    """Game-clustered bootstrap CI of non-push hit rate."""
    np_ = [b for b in bets if not b['push']]
    if len(np_) < 2: return [None, None]
    ev = np.array([b['event'] for b in np_]); h = np.array([b['hit'] for b in np_], float)
    _, ix = np.unique(ev, return_inverse=True); n = np.bincount(ix); s = np.bincount(ix, weights=h)
    rng = np.random.default_rng(seed); d = rng.integers(0, len(n), (reps, len(n)))
    r = s[d].sum(1) / n[d].sum(1); return np.quantile(r, [.025, .975]).tolist()

def buckets(bets):
    out = []
    for lo, hi in ((0, .05), (.05, .10), (.10, .20), (.20, 1.01)):
        b = [x for x in bets if lo <= x['p'] - x['implied'] < hi]
        s = summarize(b) if b else dict(n=0)
        out.append(dict(bucket=f'{int(lo*100)}-{int(hi*100) if hi < 1 else "+"}', n=len(b), games=s.get('games', 0),
                        model_p=s.get('model_p'), implied=s.get('implied'), hit=s.get('hit'), hit_ci=hit_ci(b), roi=s.get('roi')))
    return out

def reliability(rows):
    """rows: (side_p, side_implied, hit, event). Bins of side prob for model and market."""
    out = []
    for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)):
        m = [r for r in rows if lo <= r[0] < hi]; k = [r for r in rows if lo <= r[1] < hi]
        f = lambda xs, i: dict(n=len(xs), pred=float(np.mean([x[i] for x in xs])) if xs else None, hit=float(np.mean([x[2] for x in xs])) if xs else None,
                               ci=hit_ci([dict(event=x[3], hit=x[2], push=False) for x in xs]) if len(xs) > 1 else [None, None])
        out.append(dict(bin=f'{lo:.1f}-{min(hi,1):.1f}', model=f(m, 0), market=f(k, 1)))
    return out
