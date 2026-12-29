#!/usr/bin/env python3
"""GH-023 core: mixed discrete-marginal canonical-vine (C-vine) copula math.

Research only. Read-only inputs. No live wiring, no bets, no API calls.

Discrete count marginals: Poisson, Negative Binomial (NB), Zero-Inflated NB (ZINB).
Pair-copulas: independence, Gaussian, Frank, Clayton (lower tail),
              survival-rotated Clayton (upper tail).
C-vine joint CDF evaluated by exact nested conditional importance sampling
(scipy Sobol QMC): P(U_1<=p_1,...,U_d<=p_d) = E[p_1 * prod_{i>=2} q_i^{(i-1)}],
where q_i^{(j)} = F(p_i | u_order[0..j]) is propagated with h-functions only.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd
from scipy import stats, special
from scipy.stats import qmc

FAMILIES = ("indep", "gauss", "frank", "clayton", "rotclayton")
EPS = 1e-9
_GL_X, _GL_W = np.polynomial.legendre.leggauss(16)


def clip01(x):
    return np.clip(np.asarray(x, dtype=float), 1e-7, 1.0 - 1e-7)


# ---------------------------------------------------------------- pair-copulas
def C_pair(u, v, fam, par):
    """Copula CDF C(u,v) for u,v in [0,1]."""
    u = clip01(u)
    v = clip01(v)
    if fam == "indep" or par == 0.0:
        return u * v
    if fam == "gauss":
        rho = float(np.clip(par, -0.95, 0.95))
        a = stats.norm.ppf(u)
        b = stats.norm.ppf(v)
        t = 0.5 * rho * (_GL_X + 1.0)
        if np.ndim(a) == 0:
            w = (1.0 / (2.0 * math.pi)) * np.exp(-(a * a - 2.0 * t * a * b + b * b) /
                                                  (2.0 * (1.0 - t * t))) / np.sqrt(1.0 - t * t)
            return float(stats.norm.cdf(a) * stats.norm.cdf(b) + 0.5 * rho * np.dot(w, _GL_W))
        w = (1.0 / (2.0 * math.pi)) * np.exp(-(a[:, None] ** 2 - 2.0 * t[None, :] * a[:, None] * b[:, None] +
                                               b[:, None] ** 2) / (2.0 * (1.0 - t[None, :] ** 2))) / \
            np.sqrt(1.0 - t[None, :] ** 2)
        return stats.norm.cdf(a) * stats.norm.cdf(b) + 0.5 * rho * (w @ _GL_W)
    if fam == "frank":
        th = float(par)
        if abs(th) < 1e-6:
            return u * v
        A = np.expm1(-th * u)
        B = np.expm1(-th * v)
        D = np.expm1(-th)
        return -np.log1p(A * B / D) / th
    if fam == "clayton":
        th = float(par)
        S = np.power(u, -th) + np.power(v, -th) - 1.0
        return np.power(np.maximum(S, 1e-12), -1.0 / th)
    if fam == "rotclayton":
        th = float(par)
        a = 1.0 - u
        b = 1.0 - v
        S = np.power(a, -th) + np.power(b, -th) - 1.0
        return u + v - 1.0 + np.power(np.maximum(S, 1e-12), -1.0 / th)
    raise ValueError(fam)


def h_func(v, u, fam, par):
    """Conditional CDF F(V<=v | U=u) = dC(u,v)/du."""
    v = clip01(v)
    u = clip01(u)
    if fam == "indep" or par == 0.0:
        return v
    if fam == "gauss":
        rho = float(np.clip(par, -0.95, 0.95))
        zv = stats.norm.ppf(v)
        zu = stats.norm.ppf(u)
        return stats.norm.cdf((zv - rho * zu) / math.sqrt(1.0 - rho * rho))
    if fam == "frank":
        th = float(par)
        if abs(th) < 1e-6:
            return v
        e_u = np.exp(-th * u)
        A = np.expm1(-th * u)
        B = np.expm1(-th * v)
        D = np.expm1(-th)
        N = D + A * B
        return np.clip(e_u * B / N, 1e-12, 1.0 - 1e-12)
    if fam == "clayton":
        th = float(par)
        S = np.power(u, -th) + np.power(v, -th) - 1.0
        return np.clip(np.power(u, -th - 1.0) * np.power(np.maximum(S, 1e-12), -1.0 - 1.0 / th),
                       1e-12, 1.0 - 1e-12)
    if fam == "rotclayton":
        return 1.0 - h_func(1.0 - v, 1.0 - u, "clayton", par)
    raise ValueError(fam)


def c_dens(v, u, fam, par):
    """Pair-copula density c(v,u) = d^2 C / du dv."""
    v = clip01(v)
    u = clip01(u)
    if fam == "indep" or par == 0.0:
        return np.ones_like(np.broadcast(v, u), dtype=float)
    if fam == "gauss":
        rho = float(np.clip(par, -0.95, 0.95))
        zv = stats.norm.ppf(v)
        zu = stats.norm.ppf(u)
        z = (zv - rho * zu) / math.sqrt(1.0 - rho * rho)
        return np.exp(-0.5 * z * z) / (math.sqrt(1.0 - rho * rho) * np.exp(-0.5 * zv * zv))
    if fam == "frank":
        th = float(par)
        if abs(th) < 1e-6:
            return np.ones_like(np.broadcast(v, u), dtype=float)
        A = np.expm1(-th * u)
        B = np.expm1(-th * v)
        D = np.expm1(-th)
        N = D + A * B
        return np.maximum(-th * D * np.exp(-th * (u + v)) / (N * N), 1e-12)
    if fam == "clayton":
        th = float(par)
        S = np.power(u, -th) + np.power(v, -th) - 1.0
        return np.maximum((1.0 + th) * np.power(u * v, -1.0 - th) *
                          np.power(np.maximum(S, 1e-12), -2.0 - 1.0 / th), 1e-12)
    if fam == "rotclayton":
        return c_dens(1.0 - v, 1.0 - u, "clayton", par)
    raise ValueError(fam)


def param_grid(fam):
    if fam == "indep":
        return [0.0]
    if fam == "gauss":
        return list(np.linspace(-0.85, 0.85, 35))
    if fam == "frank":
        return list(np.r_[-np.geomspace(14.0, 0.25, 18), np.geomspace(0.25, 14.0, 18)])
    if fam in ("clayton", "rotclayton"):
        return list(np.r_[0.15, np.geomspace(0.3, 9.0, 22)])
    raise ValueError(fam)


def fit_pair_bernoulli(p1, p2, y1, y2, families=FAMILIES, penalty_gauss=0.2):
    """Composite MLE of a pair copula from binary threshold outcomes.

    P(Y1=1,Y2=1) = C(p1,p2; theta), no PIT jitter required.
    Returns (fam, par, loglik, all_lls).
    """
    p1 = np.clip(np.asarray(p1, float), 0.002, 0.998)
    p2 = np.clip(np.asarray(p2, float), 0.002, 0.998)
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    c11 = y1 * y2
    c10 = y1 * (1.0 - y2)
    c01 = (1.0 - y1) * y2
    c00 = (1.0 - y1) * (1.0 - y2)
    best = ("indep", 0.0, -np.inf, {})
    for fam in families:
        bl = -np.inf
        bp = 0.0
        for par in param_grid(fam):
            q = np.clip(C_pair(p1, p2, fam, par), 1e-7, np.minimum(p1, p2) - 1e-9)
            ll = float(np.sum(c11 * np.log(q) + c10 * np.log(np.clip(p1 - q, 1e-7, 1.0)) +
                              c01 * np.log(np.clip(p2 - q, 1e-7, 1.0)) +
                              c00 * np.log(np.clip(1.0 - p1 - p2 + q, 1e-7, 1.0))))
            adj = ll - (penalty_gauss if fam != "gauss" and fam != "indep" else 0.0)
            if adj > bl:
                bl, bp = adj, par
        raw_ll = float(np.sum(c11 * np.log(np.clip(C_pair(p1, p2, fam, bp), 1e-7, 1.0)) +
                              c10 * np.log(np.clip(p1 - C_pair(p1, p2, fam, bp), 1e-7, 1.0)) +
                              c01 * np.log(np.clip(p2 - C_pair(p1, p2, fam, bp), 1e-7, 1.0)) +
                              c00 * np.log(np.clip(1.0 - p1 - p2 + C_pair(p1, p2, fam, bp), 1e-7, 1.0))))
        best[3][fam] = (bp, raw_ll)
        if bl > best[2]:
            best = (fam, bp, bl, best[3])
    # shrink toward independence for finite samples
    n = len(p1)
    shrunk = best[1] * n / (n + 100.0)
    return best[0], shrunk, best[2], best[3]


def fit_pair_density(v, u, families=FAMILIES, penalty_gauss=0.2, n_shrink=80.0):
    """Composite MLE of a pair copula on conditional pseudo-uniforms (tree >= 2)."""
    v = clip01(v)
    u = clip01(u)
    best = ("indep", 0.0, -np.inf, {})
    for fam in families:
        bl, bp = -np.inf, 0.0
        for par in param_grid(fam):
            ll = float(np.sum(np.log(c_dens(v, u, fam, par))))
            adj = ll - (penalty_gauss if fam != "gauss" and fam != "indep" else 0.0)
            if adj > bl:
                bl, bp = adj, par
        raw_ll = float(np.sum(np.log(c_dens(v, u, fam, bp))))
        best[3][fam] = (bp, raw_ll)
        if bl > best[2]:
            best = (fam, bp, bl, best[3])
    n = len(v)
    return best[0], best[1] * n / (n + n_shrink), best[2], best[3]


# ------------------------------------------------------------ C-vine joint CDF
_SOBOL_CACHE = {}


def get_sobol(d, n_qmc=256, seed=20261225):
    key = (d, n_qmc, seed)
    if key not in _SOBOL_CACHE:
        m = 2 ** int(math.ceil(math.log2(n_qmc)))
        _SOBOL_CACHE[key] = qmc.Sobol(d=d, scramble=True, seed=seed).random(m)
    return _SOBOL_CACHE[key]


def cvine_joint_cdf(p_vec, order, params, n_qmc=256, seed=20261225, t=None):
    """P(all legs hit) under a C-vine with discrete marginal hit probs p_vec.

    order: tuple/list of positions into p_vec (central first).
    params: dict[(tree_j, pos_i)] = (family, param), j=0..d-2, i=j+1..d-1.
    Uses exact nested conditional importance sampling with Sobol QMC.
    """
    p_vec = np.asarray(p_vec, float)
    d = len(p_vec)
    if d == 1:
        return float(np.clip(p_vec[0], 0.0, 1.0))
    if d == 2:
        fam, par = params.get((0, 1), ("indep", 0.0))
        return float(C_pair(np.clip(p_vec[0], 0.002, 0.998),
                            np.clip(p_vec[1], 0.002, 0.998), fam, par))
    if t is None:
        t = get_sobol(d, n_qmc, seed)
    m = len(t)
    p_ord = np.clip(p_vec[list(order)], 0.002, 0.998)
    q = np.tile(p_ord, (m, 1))
    w = np.zeros((m, d))
    w[:, 0] = q[:, 0] * t[:, 0]
    prod = q[:, 0].copy()
    for j in range(d - 1):
        wj = w[:, j]
        for i in range(j + 1, d):
            fam, par = params.get((j, i), ("indep", 0.0))
            q[:, i] = h_func(q[:, i], wj, fam, par)
        w[:, j + 1] = q[:, j + 1] * t[:, j + 1]
        prod *= q[:, j + 1]
    return float(np.mean(prod))


def cvine_conditional_uniforms(U, order, params):
    """Forward C-vine transform of pseudo-uniform matrix U (n,d) -> v^{(j)} conditional CDFs.

    Returns list of arrays V_j (n, d-j) for j=0..d-2, where V_j[:,i] corresponds to
    variable order[j+1+i] given order[0..j]: V_0 = F(u_i|u_c), V_1 = F(V_0|u_order[1]), ...
    and W_j = V_{j-1}[:,0] is the conditioning uniform F(u_order[j]|order[0..j-1]).
    """
    n, d = U.shape
    cur = np.clip(U[:, list(order)], 1e-7, 1.0 - 1e-7)
    out = []
    for j in range(d - 1):
        w = cur[:, 0] if j == 0 else out[j - 1][:, 0]
        nxt = np.empty((n, d - 1 - j))
        for k in range(d - 1 - j):
            i = j + 1 + k
            fam, par = params.get((j, i), ("indep", 0.0))
            nxt[:, k] = h_func(cur[:, k + 1], w, fam, par)
        out.append(nxt)
        cur = nxt
    return out


# ------------------------------------------------------ discrete count marginals
def count_sf(k, fam, mu, r=None, pi=0.0):
    """P(X >= k) for count X with k integer >=0."""
    mu = np.clip(np.asarray(mu, float), 1e-5, 200.0)
    k = np.asarray(k, float)
    if fam == "poisson":
        return stats.poisson.sf(k - 1.0, mu)
    r = 20.0 if r is None else float(r)
    p = r / (r + mu)
    if fam == "nb":
        return stats.nbinom.sf(k - 1.0, r, p)
    if fam == "zinb":
        pi = float(np.clip(pi, 0.0, 0.9))
        out = (1.0 - pi) * stats.nbinom.sf(k - 1.0, r, p)
        return np.where(k <= 0, 1.0, out)
    raise ValueError(fam)


def invert_count_mu(q_over, line, fam, r=None, pi=0.0):
    """Solve P(X > line) = q_over for mu by vectorized bisection."""
    q = np.clip(np.asarray(q_over, float), 1e-5, 1.0 - 1e-5)
    k = np.floor(np.asarray(line, float)) + 1.0
    lo = np.full_like(q, 1e-4)
    hi = np.full_like(q, 120.0)
    for _ in range(38):
        mid = 0.5 * (lo + hi)
        sf = count_sf(k, fam, mid, r, pi)
        lo = np.where(sf < q, mid, lo)
        hi = np.where(sf >= q, mid, hi)
    return 0.5 * (lo + hi)


def leg_prob_count(q_main, line, fam, r=None, pi=0.0):
    """Leg probability of (count > line) from main-line fair q_main and count shape."""
    mu = invert_count_mu(q_main, line, fam, r, pi)
    return np.clip(count_sf(np.floor(line) + 1.0, fam, mu, r, pi), 0.002, 0.998)


def fit_count_shape(train, sport, market, verbose=False):
    """Calibrate NB/ZINB/Poisson shape (r, pi) on training historical count moments.

    Uses `var_mean` (prior dispersion index) and `prior_zero` (prior zero rate) together
    with main-line fair prices to shape the count distribution; selects family by
    training hit log-loss with BIC penalty. Returns dict of fitted shapes.
    """
    s = train[(train["sport"] == sport) & (train["market"] == market) &
              (train["side"].str.upper() == "YES")].copy()
    s = s[np.isfinite(s["fair"]) & np.isfinite(s["line"]) & np.isfinite(s["hit"])]
    if len(s) < 200:
        return {"family": "poisson", "r": None, "pi": 0.0, "n": len(s), "ll": 0.0, "candidates": {}}
    if len(s) > 6000:
        s = s.sample(6000, random_state=20261225)
    line = s["line"].to_numpy(float)
    q = np.clip(s["fair"].to_numpy(float), 0.01, 0.99)
    y = s["hit"].to_numpy(float)
    k = np.floor(line) + 1.0
    vm = pd.to_numeric(s["var_mean"], errors="coerce").to_numpy(float) if "var_mean" in s else np.full(len(s), np.nan)
    pz = np.nan_to_num(pd.to_numeric(s["prior_zero"], errors="coerce").to_numpy(float)) if "prior_zero" in s else np.zeros(len(s))
    pn = np.nan_to_num(pd.to_numeric(s["prior_n"], errors="coerce").to_numpy(float)) if "prior_n" in s else np.zeros(len(s))
    ok_vm = np.isfinite(vm) & (vm > 1.001)
    ok_pz = np.isfinite(pz) & np.isfinite(pn) & (pn >= 5)
    disp = np.where(ok_vm, np.clip(vm - 1.0, 0.02, 12.0), 1.0)
    zero_w = np.where(ok_pz, np.clip(pn / (pn + 40.0), 0.0, 1.0), 0.0)
    mu_pois = invert_count_mu(q, line, "poisson")

    def solve_nb(r_vec):
        lo = np.full_like(q, 1e-4)
        hi = np.full_like(q, 120.0)
        for _ in range(22):
            mid = 0.5 * (lo + hi)
            sf = stats.nbinom.sf(k - 1.0, r_vec, r_vec / (r_vec + mid))
            lo = np.where(sf < q, mid, lo)
            hi = np.where(sf >= q, mid, hi)
        return 0.5 * (lo + hi)

    def score(p_leg):
        p_leg = np.clip(p_leg, 0.002, 0.998)
        return float(np.sum(y * np.log(p_leg) + (1.0 - y) * np.log(1.0 - p_leg)))

    out = {}
    p_pois = np.clip(count_sf(k, "poisson", mu_pois), 0.002, 0.998)
    out["poisson"] = dict(family="poisson", r=None, pi=0.0, c_disp=None, c_zero=0.0,
                          ll=score(p_pois), bic=-2.0 * score(p_pois), n=int(len(s)))
    for c_disp in (0.5, 1.0, 2.0, 4.0):
        r_vec = np.clip(mu_pois / (c_disp * disp), 0.8, 500.0)
        mu_nb = solve_nb(r_vec)
        p_nb = np.clip(count_sf(k, "nb", mu_nb, None, 0.0), 0.002, 0.998)
        ll_nb = score(p_nb)
        if "nb" not in out or ll_nb > out["nb"]["ll"]:
            out["nb"] = dict(family="nb", r=float(np.median(r_vec)), pi=0.0, c_disp=c_disp, c_zero=0.0,
                             ll=ll_nb, bic=-2.0 * ll_nb + math.log(len(s)), n=int(len(s)))
        for c_zero in (0.0, 0.35, 0.7, 1.0):
            pi_vec = np.clip(c_zero * pz * zero_w, 0.0, 0.7)
            p_z = (1.0 - pi_vec) * p_nb + pi_vec * np.where(k <= 0, 1.0, 0.0)
            ll_z = score(p_z)
            if "zinb" not in out or ll_z > out["zinb"]["ll"]:
                out["zinb"] = dict(family="zinb", r=float(np.median(r_vec)),
                                   pi=float(np.mean(pi_vec)), c_disp=c_disp, c_zero=c_zero,
                                   ll=ll_z, bic=-2.0 * ll_z + 2.0 * math.log(len(s)), n=int(len(s)))
    best_fam = max(out, key=lambda f: out[f]["bic"])
    res = dict(out[best_fam])
    res["candidates"] = out
    if verbose:
        print("count shape", sport, market, best_fam, "r", res["r"], "pi", res["pi"])
    return res
