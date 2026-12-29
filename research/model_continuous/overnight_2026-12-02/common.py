"""Shared helpers for overnight rounds: game-clustered bootstrap (seed 20261203, 2000 draws), metrics, Holm."""
import numpy as np, math
SEED, B = 20261203, 2000
def clip(p): return np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
def brier(p, y): return (np.asarray(p, float) - y) ** 2
def ll(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def fee(a): return 0.07 * a * (1 - a)
def cboot(v, g, b=B, seed=SEED):
    """mean of v with game-clustered percentile CI. v: per-row values, g: cluster ids."""
    v = np.asarray(v, float); g = np.asarray(g)
    if len(v) == 0: return dict(est=None, lo=None, hi=None, p=1.0, n=0, n_games=0)
    u, inv = np.unique(g, return_inverse=True); k = len(u)
    s = np.bincount(inv, weights=v, minlength=k); c = np.bincount(inv, minlength=k).astype(float)
    rng = np.random.default_rng(seed); idx = rng.integers(0, k, (b, k))
    w = np.zeros((b, k));
    for j in range(b): w[j] = np.bincount(idx[j], minlength=k)
    m = (w @ s) / np.maximum(w @ c, 1)
    est = float(s.sum() / c.sum()); lo, hi = np.percentile(m, [2.5, 97.5])
    se = m.std(ddof=1); p = 1.0 if se == 0 else float(2 * (1 - 0.5 * (1 + math.erf(abs(est) / se / math.sqrt(2)))))
    return dict(est=est, lo=float(lo), hi=float(hi), p=min(p, 1.0), n=int(len(v)), n_games=int(k))
def holm(ps):
    ps = np.asarray(ps, float); o = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0
    for r, i in enumerate(o): run = max(run, min(1, (m - r) * ps[i])); adj[i] = run
    return adj
def logit(p): p = clip(p); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-z))
def logfit(X, y, w=None, iters=50, ridge=1e-6):
    """Logistic regression by IRLS. X without intercept column; returns coef incl. intercept first."""
    X = np.column_stack([np.ones(len(y)), np.asarray(X, float).reshape(len(y), -1)]); y = np.asarray(y, float)
    w = np.ones(len(y)) if w is None else np.asarray(w, float); b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = sig(X @ b); W = w * p * (1 - p) + 1e-12
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]); g = X.T @ (w * (y - p))
        step = np.linalg.solve(H, g); b += step
        if np.abs(step).max() < 1e-8: break
    return b
def logpred(b, X): X = np.column_stack([np.ones(len(X)), np.asarray(X, float).reshape(len(X), -1)]); return sig(X @ b)
def boot_coef(X, y, g, idx_coef, b=B, seed=SEED):
    """game-cluster bootstrap refits; returns percentile CI of coefficient idx_coef."""
    X = np.asarray(X, float).reshape(len(y), -1); y = np.asarray(y, float); u, inv = np.unique(np.asarray(g), return_inverse=True); k = len(u)
    rng = np.random.default_rng(seed); out = []
    for _ in range(b):
        w = np.bincount(rng.integers(0, k, k), minlength=k)[inv].astype(float)
        out.append(logfit(X, y, w)[idx_coef])
    lo, hi = np.percentile(out, [2.5, 97.5]); return float(lo), float(hi), float(np.std(out, ddof=1))
