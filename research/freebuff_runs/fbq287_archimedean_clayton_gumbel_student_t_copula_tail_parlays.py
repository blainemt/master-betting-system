#!/usr/bin/env python3
"""FBQ-287: Asymmetric tail-dependence copulas for K=2..5 same-game NBA/NHL
extreme-tail parlay joint hit probability (Clayton, Gumbel, Student-t vs Gaussian).

Research only. Read-only parquet/JSONL sources, no SQLite writes, no network,
no betting APIs. Writes only under research/freebuff_runs/ (this directory).

Pre-registration (fixed before scoring)
--------------------------------------
Legs: fs_parlay_legs.parquet (multi-season 2023-24..2025-26 derived leg panel).
  p_leg = `fair` (market consensus fair probability), ask = `ask`, outcome = `hit`.
  Date month-day 11-28 and 11-29 excluded everywhere.
  One leg retained per (gid, player_key, market, side): the alt line whose fair is
  closest to the pool boundary (0.80 for NO, 0.45 for YES) so bundles contain
  distinct player-market legs rather than redundant alt lines.
Pools: NO bundles use NO legs with p_leg >= 0.80; YES bundles use YES legs with
  p_leg <= 0.45.
Bundles: same game (gid), K in {2,3,4,5}, sampled up to CAP=4 per
  (sport, season, gid, pool, K, bundle_type). bundle_type in
  {same_player (one player, K markets), teammate (>=2 players all one team),
   opponent (>=2 players, both teams represented)}.
Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
  Strict chronology, zero gid overlap asserted.
Copulas (exchangeable, fitted by pairwise composite likelihood on train bundles,
  stratified by sport x pool x bundle_type):
  indep (product), Gaussian (equicorrelation rho), Student-t (rho, nu grid {3,5,10}),
  Clayton (lower-tail theta, on hit indicators), Gumbel (upper-tail theta, on hit
  indicators = joint-miss clustering), and Gumbel-survival (Gumbel fitted on miss
  indicators, applied to the all-hit event via inclusion-exclusion = joint-hit
  clustering / upper-tail of the YES spike).
Primary metrics: all-hit binary joint log-loss and Brier (the parlay outcome),
  calibration slope, mean predicted vs realised all-hit rate.
EV: per-leg ask, combo cost = prod(ask)/(1-H_K), H_K = empirical K<=5 RFQ haircut
  from real_kalshi_combos derived markup (median fill/fair 0.9694 -> H=0.0306);
  exact taker fee ceil(0.07*c*(1-c)*100)/100; maker stress ceil(0.0175*...).
  ROI = sum(all_hit - cost - fee)/sum(cost + fee). Haircut sensitivity
  H in {0.0306, 0.1727, 0.4146} (the K bands 1-5, 6-15, 16-30 from XRES-021).
Inference: game- and date-clustered 95% bootstrap CIs (B=1000), one-sided p, then
  Benjamini-Hochberg and Holm corrections over every registered test.
Gates:
  EDGE: a tail-dependent copula cell has ROI>0 with 95% CI>0 and BH q<=0.05 in
        BOTH F1 and F2.
  DEPLOYABLE FIX: a tail copula beats both indep and Gaussian on log-loss AND
        Brier with BH q<=0.05 in BOTH folds.
  else NO EDGE.
"""
import datetime as dt
import json
import math
import os
import warnings

warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri, comb
from scipy.stats import chi2, t as tdist

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-287"
SEED = 28720261223
B_BOOT = 1000
KS = [2, 3, 4, 5]
CAP = 4
POOLS = {"NO": 0.80, "YES": 0.45}
SPORTS = ["NBA", "NHL"]
QUICK = False
BTYPES = ["same_player", "teammate", "opponent"]
FAMILIES = ["indep", "gaussian", "student_t", "clayton", "gumbel", "gumbel_surv"]
TAIL = ["student_t", "clayton", "gumbel", "gumbel_surv"]
NUS = [3.0, 5.0, 10.0]
HAIRCUT = 0.0306
HAIRCUT_SENS = [0.0306, 0.1727, 0.4146]
FEE_MODES = {"taker": 0.07, "maker_fee": 0.0175}

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
OUT_JSON = os.path.join(HERE, "fbq287_archimedean_clayton_gumbel_student_t_copula_tail_parlays.json")
OUT_MD = os.path.join(HERE, "fbq287_archimedean_clayton_gumbel_student_t_copula_tail_parlays.md")

GH_FIT = 11
CHI_FIT = 7
GH_EVAL = 15
CHI_EVAL = 9
CHUNK = 8000


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


# ---------------------------------------------------------------------------
# Quadrature
# ---------------------------------------------------------------------------
def gh_normal(m):
    x, w = np.polynomial.hermite_e.hermegauss(m)
    return x, w / w.sum()


def chi2_nodes(nu, m):
    p = (np.arange(m) + 0.5) / m
    x = np.clip(chi2.ppf(p, nu), 1e-6, 1e12)
    return x, np.full(m, 1.0 / m)


Z_FIT, W_FIT = gh_normal(GH_FIT)
Z_EV, W_EV = gh_normal(GH_EVAL)


def fee_vec(c, rate):
    c = np.asarray(c, float)
    if rate <= 0:
        return np.zeros_like(c)
    return np.ceil(rate * c * (1.0 - c) * 100.0 - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Pairwise copula P(hit_i, hit_j)
# ---------------------------------------------------------------------------
def pair_c2_gauss(p1, p2, rho):
    rho = float(np.clip(rho, 0.0, 0.999))
    z1 = ndtri(np.clip(p1, 1e-9, 1 - 1e-9))
    z2 = ndtri(np.clip(p2, 1e-9, 1 - 1e-9))
    s, c = math.sqrt(rho), math.sqrt(max(1.0 - rho, 1e-9))
    h1 = ndtr((z1[:, None] - s * Z_FIT[None, :]) / c)
    h2 = ndtr((z2[:, None] - s * Z_FIT[None, :]) / c)
    return np.sum(W_FIT[None, :] * h1 * h2, axis=1)


def pair_c2_t(p1, p2, rho, nu):
    rho = float(np.clip(rho, 0.0, 0.999))
    a1 = tdist.ppf(np.clip(p1, 1e-9, 1 - 1e-9), nu)
    a2 = tdist.ppf(np.clip(p2, 1e-9, 1 - 1e-9), nu)
    w, ww = chi2_nodes(nu, CHI_FIT)
    sw = np.sqrt(w / nu)
    s, c = math.sqrt(rho), math.sqrt(max(1.0 - rho, 1e-9))
    q1 = (a1[:, None, None] * sw[None, :, None] - s * Z_FIT[None, None, :]) / c
    q2 = (a2[:, None, None] * sw[None, :, None] - s * Z_FIT[None, None, :]) / c
    W = ww[None, :, None] * W_FIT[None, None, :]
    return np.sum(W * ndtr(q1) * ndtr(q2), axis=(1, 2))


def pair_c2_clayton(p1, p2, theta):
    p1 = np.clip(p1, 1e-9, 1 - 1e-9)
    p2 = np.clip(p2, 1e-9, 1 - 1e-9)
    return np.clip(p1 ** (-theta) + p2 ** (-theta) - 1.0, 1e-12, 1e12) ** (-1.0 / theta)


def pair_c2_gumbel(p1, p2, theta):
    p1 = np.clip(p1, 1e-9, 1 - 1e-9)
    p2 = np.clip(p2, 1e-9, 1 - 1e-9)
    s = (-np.log(p1)) ** theta + (-np.log(p2)) ** theta
    return np.exp(-s ** (1.0 / theta))


def pair_p11(p1, p2, family, params):
    if family == "gaussian":
        return pair_c2_gauss(p1, p2, params["rho"])
    if family == "student_t":
        return pair_c2_t(p1, p2, params["rho"], params["nu"])
    if family == "clayton":
        return pair_c2_clayton(p1, p2, params["theta"])
    if family in ("gumbel", "gumbel_surv"):
        return pair_c2_gumbel(p1, p2, params["theta"])
    return p1 * p2


def pair_nll(p1, p2, y1, y2, family, params):
    p11 = np.clip(pair_p11(p1, p2, family, params), 1e-12, 1.0)
    p10 = np.clip(p1 - p11, 1e-12, 1.0)
    p01 = np.clip(p2 - p11, 1e-12, 1.0)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-12, 1.0)
    obs = np.where((y1 > 0.5) & (y2 > 0.5), p11,
                   np.where((y1 > 0.5) & (y2 < 0.5), p10,
                            np.where((y1 < 0.5) & (y2 > 0.5), p01, p00)))
    return float(-np.mean(np.log(np.clip(obs, 1e-12, 1.0))))


def fit_family(p1, p2, y1, y2, family):
    if family == "indep":
        return {}
    if family == "gaussian":
        r = minimize_scalar(lambda x: pair_nll(p1, p2, y1, y2, "gaussian", {"rho": x}),
                           bounds=(0.0, 0.95), method="bounded", options={"xatol": 1e-4})
        return {"rho": float(r.x)}
    if family == "clayton":
        r = minimize_scalar(lambda x: pair_nll(p1, p2, y1, y2, "clayton", {"theta": x}),
                           bounds=(0.02, 15.0), method="bounded", options={"xatol": 1e-3})
        return {"theta": float(r.x)}
    if family in ("gumbel", "gumbel_surv"):
        r = minimize_scalar(lambda x: pair_nll(p1, p2, y1, y2, "gumbel", {"theta": x}),
                           bounds=(1.0, 10.0), method="bounded", options={"xatol": 1e-3})
        return {"theta": float(r.x)}
    if family == "student_t":
        best = None
        for nu in NUS:
            for rho in (0.02, 0.1, 0.25, 0.45, 0.7):
                v = pair_nll(p1, p2, y1, y2, "student_t", {"rho": rho, "nu": nu})
                if best is None or v < best[0]:
                    best = (v, rho, nu)
        r = minimize_scalar(
            lambda x: pair_nll(p1, p2, y1, y2, "student_t", {"rho": x, "nu": best[2]}),
            bounds=(0.0, 0.95), method="bounded", options={"xatol": 1e-3})
        # re-check other nu at fitted rho
        cand = [(pair_nll(p1, p2, y1, y2, "student_t", {"rho": r.x, "nu": nu}), nu) for nu in NUS]
        nu = min(cand)[1]
        return {"rho": float(r.x), "nu": float(nu)}
    raise ValueError(family)


# ---------------------------------------------------------------------------
# K-dimensional all-hit probability
# ---------------------------------------------------------------------------
def cK_gauss(P, rho):
    rho = float(np.clip(rho, 0.0, 0.999))
    Z = ndtri(np.clip(P, 1e-9, 1 - 1e-9))
    s, c = math.sqrt(rho), math.sqrt(max(1.0 - rho, 1e-9))
    out = np.zeros(P.shape[0])
    for j in range(len(Z_EV)):
        h = ndtr((Z - s * Z_EV[j]) / c)
        out += W_EV[j] * np.prod(h, axis=1)
    return out


def cK_t(P, rho, nu):
    rho = float(np.clip(rho, 0.0, 0.999))
    A = tdist.ppf(np.clip(P, 1e-9, 1 - 1e-9), nu)
    w, ww = chi2_nodes(nu, CHI_EVAL)
    sw = np.sqrt(w / nu)
    s, c = math.sqrt(rho), math.sqrt(max(1.0 - rho, 1e-9))
    out = np.zeros(P.shape[0])
    for a in range(len(w)):
        for j in range(len(Z_EV)):
            h = ndtr((A * sw[a] - s * Z_EV[j]) / c)
            out += ww[a] * W_EV[j] * np.prod(h, axis=1)
    return out


def cK_clayton(P, theta):
    P = np.clip(P, 1e-9, 1 - 1e-9)
    s = np.sum(P ** (-theta) - 1.0, axis=1)
    return np.clip(1.0 + s, 1e-12, 1e12) ** (-1.0 / theta)


def cK_gumbel(P, theta):
    P = np.clip(P, 1e-9, 1 - 1e-9)
    s = np.sum((-np.log(P)) ** theta, axis=1)
    return np.exp(-s ** (1.0 / theta))


def all_hit_prob(P, K, family, params):
    if family == "indep":
        return np.prod(P, axis=1)
    if family == "gaussian":
        return cK_gauss(P, params["rho"])
    if family == "student_t":
        return cK_t(P, params["rho"], params["nu"])
    if family == "clayton":
        return cK_clayton(P, params["theta"])
    if family == "gumbel":
        return cK_gumbel(P, params["theta"])
    if family == "gumbel_surv":
        # P(all hit) = P(all W'_i >= q_i) where W' has Gumbel copula and q = 1-p.
        # = sum_{S subset legs} (-1)^|S| C_|S|(q_i, i in S), with C_0 = 1.
        Q = 1.0 - P
        th = params["theta"]
        n = P.shape[0]
        out = np.ones(n)
        for bits in range(1, 1 << K):
            idx = [i for i in range(K) if (bits >> i) & 1]
            sign = -1.0 if (len(idx) % 2 == 1) else 1.0
            out += sign * cK_gumbel(Q[:, idx], th)
        return np.clip(out, 1e-12, 1.0)
    raise ValueError(family)


def tail_dep(family, params):
    if family == "gaussian":
        return {"lambda_L": 0.0, "lambda_U": 0.0}
    if family == "student_t":
        rho, nu = params["rho"], params["nu"]
        lam = 2.0 * tdist.cdf(-math.sqrt((nu + 1.0) * (1.0 - rho) / (1.0 + rho)), nu + 1.0)
        return {"lambda_L": float(lam), "lambda_U": float(lam)}
    if family == "clayton":
        th = params["theta"]
        return {"lambda_L": float(2.0 ** (-1.0 / th)), "lambda_U": 0.0}
    if family in ("gumbel", "gumbel_surv"):
        th = params["theta"]
        return {"lambda_L": 0.0, "lambda_U": float(2.0 - 2.0 ** (1.0 / th))}
    return {"lambda_L": 0.0, "lambda_U": 0.0}


# ---------------------------------------------------------------------------
# Bootstrap + multiplicity
# ---------------------------------------------------------------------------
def boot_mean_cluster(delta, clusters, B=B_BOOT, seed=SEED):
    delta = np.asarray(delta, float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2 or len(delta) < 2:
        return {"mean": float(np.mean(delta)) if len(delta) else 0.0,
                "ci95": [0.0, 0.0], "p_one_sided": 1.0, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=delta, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, (B, C))
    stats = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    # one-sided p that delta >= 0 (no improvement for loss metrics)
    p = float((np.sum(stats >= 0) + 1) / (B + 1))
    return {"mean": float(np.mean(delta)), "ci95": [float(lo), float(hi)],
            "p_one_sided": p, "n_clusters": int(C)}


def boot_roi_cluster(prof, cost, clusters, B=B_BOOT, seed=SEED):
    prof = np.asarray(prof, float)
    cost = np.asarray(cost, float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    if C < 2 or len(prof) < 2:
        return {"roi": roi, "ci95": [0.0, 0.0], "p_one_sided": 1.0, "n_clusters": int(C)}
    ps = np.bincount(codes, weights=prof, minlength=C)
    cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, (B, C))
    den = cs[idx].sum(axis=1)
    stats = np.where(den > 0, ps[idx].sum(axis=1) / den, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return {"roi": roi, "ci95": [0.0, 0.0], "p_one_sided": 1.0, "n_clusters": int(C)}
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return {"roi": roi, "ci95": [float(lo), float(hi)], "p_one_sided": p, "n_clusters": int(C)}


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def calib_slope(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if len(p) < 20 or y.min() == y.max():
        return float("nan")
    x = np.log(p / (1 - p))

    def nll(b):
        a = b[0] + b[1] * x
        pr = 1.0 / (1.0 + np.exp(-np.clip(a, -30, 30)))
        pr = np.clip(pr, 1e-9, 1 - 1e-9)
        return float(-np.mean(y * np.log(pr) + (1 - y) * np.log(1 - pr)))
    from scipy.optimize import minimize
    r = minimize(nll, [0.0, 1.0], method="Nelder-Mead",
                 options={"xatol": 1e-4, "fatol": 1e-7, "maxiter": 400})
    return float(r.x[1])


# ---------------------------------------------------------------------------
# Data + bundle construction
# ---------------------------------------------------------------------------
def team_maps():
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                          columns=["gid", "player", "team"])
    nba["player_key"] = nba["player"].astype(str).str.lower().str.strip()
    nba["gid"] = nba["gid"].astype(str)
    nba = nba.drop_duplicates(["gid", "player_key"])[["gid", "player_key", "team"]]
    nhl = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"),
                         columns=["gid", "name", "team"])
    nhl["player_key"] = nhl["name"].astype(str).str.lower().str.strip()
    nhl["gid"] = nhl["gid"].astype(str)
    nhl = nhl.drop_duplicates(["gid", "player_key"])[["gid", "player_key", "team"]]
    m = pd.concat([nba, nhl], ignore_index=True).drop_duplicates(["gid", "player_key"])
    return {(r.gid, r.player_key): r.team for r in m.itertuples()}


def load_legs(tmap):
    df = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity",
                                       "player_key", "market", "side", "line", "ask",
                                       "fair", "hit"])
    df = df[df["sport"].isin(SPORTS)].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["date"].notna()]
    md = df["date"].dt.strftime("%m-%d")
    df = df[~md.isin(["11-28", "11-29"])].copy()
    df["gid"] = df["gid"].astype(str)
    df["player_key"] = df["player_key"].astype(str).str.lower().str.strip()
    df["market"] = df["market"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    df["hit"] = df["hit"].astype(float)
    df["fair"] = df["fair"].astype(float)
    df["ask"] = df["ask"].astype(float)
    df["team"] = [tmap.get((g, k), None) for g, k in zip(df["gid"], df["player_key"])]
    df["date_s"] = df["date"].dt.strftime("%Y-%m-%d")
    return df


def build_bundles(legs):
    rng = np.random.default_rng(SEED)
    rows = []
    groups = legs.groupby(["sport", "season", "gid", "side"], sort=False)
    for (sport, season, gid, side), g in groups:
        pool = "NO" if side == "NO" else "YES"
        thr = POOLS[pool]
        if pool == "NO":
            g = g[g["fair"] >= thr]
        else:
            g = g[g["fair"] <= thr]
        if len(g) < 2:
            continue
        # dedup: one leg per (player, market), closest to boundary
        g = g.assign(_d=(g["fair"] - thr).abs())
        g = g.sort_values("_d").drop_duplicates(["player_key", "market"], keep="first")
        if len(g) < 2:
            continue
        legs_arr = g[["player_key", "market", "fair", "ask", "hit", "team"]].to_records(index=False)
        n = len(legs_arr)
        for K in KS:
            if n < K:
                continue
            per_bt = {b: 0 for b in BTYPES}
            seen = {b: set() for b in BTYPES}
            attempts = 0
            max_attempts = 60 * CAP * len(BTYPES)
            while attempts < max_attempts and any(per_bt[b] < CAP for b in BTYPES):
                attempts += 1
                idx = rng.choice(n, size=K, replace=False)
                sub = [legs_arr[i] for i in idx]
                pl = [s[0] for s in sub]
                tm = [s[5] for s in sub]
                if len(set(pl)) == 1:
                    bt = "same_player"
                    if len({s[1] for s in sub}) < K:
                        continue
                else:
                    tms = set(t for t in tm if t is not None)
                    if len(tms) == 1 and None not in tm:
                        bt = "teammate"
                    elif len(tms) >= 2:
                        bt = "opponent"
                    else:
                        continue
                if per_bt[bt] >= CAP:
                    continue
                key = tuple(sorted((int(i) for i in idx)))
                if key in seen[bt]:
                    continue
                seen[bt].add(key)
                per_bt[bt] += 1
                p = [float(s[2]) for s in sub]
                a = [float(s[3]) for s in sub]
                h = [float(s[4]) for s in sub]
                rows.append((sport, season, gid, pool, bt, K,
                             *[p[k] if k < K else np.nan for k in range(5)],
                             *[a[k] if k < K else np.nan for k in range(5)],
                             *[h[k] if k < K else np.nan for k in range(5)]))
    cols = (["sport", "season", "gid", "pool", "btype", "K"]
            + [f"p{k}" for k in range(1, 6)]
            + [f"a{k}" for k in range(1, 6)]
            + [f"h{k}" for k in range(1, 6)])
    bdf = pd.DataFrame(rows, columns=cols)
    return bdf


def bundle_arrays(b):
    K = int(b["K"].iloc[0])
    P = b[[f"p{k}" for k in range(1, K + 1)]].to_numpy(float)
    A = b[[f"a{k}" for k in range(1, K + 1)]].to_numpy(float)
    H = b[[f"h{k}" for k in range(1, K + 1)]].to_numpy(float)
    y = (H.min(axis=1) > 0.5).astype(float)
    return P, A, H, y


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t0 = dt.datetime.now()
    log("loading legs")
    tmap = team_maps()
    legs = load_legs(tmap)
    log("legs", legs.shape, "sports", legs.groupby("sport").size().to_dict())

    cache = os.path.join(HERE, "fbq287_bundles_quick.parquet" if QUICK else "fbq287_bundles.parquet")
    if os.path.exists(cache):
        bundles = pd.read_parquet(cache)
        log("loaded bundle cache", bundles.shape)
    else:
        log("building bundles")
        bundles = build_bundles(legs)
        bundles.to_parquet(cache, index=False)
        log("bundles", bundles.shape)

    folds = {"F1": (["2023-24"], ["2024-25"]), "F2": (["2023-24", "2024-25"], ["2025-26"])}
    if QUICK:
        folds = {"F1": folds["F1"]}
    for fname, (tr, te) in folds.items():
        gtr = set(bundles[bundles.season.isin(tr)].gid)
        gte = set(bundles[bundles.season.isin(te)].gid)
        assert len(gtr & gte) == 0, f"gid overlap in {fname}"
    log("folds verified zero gid overlap")

    # date per bundle: use legs date map
    gid_date = legs.drop_duplicates("gid").set_index("gid")["date_s"].to_dict()
    bundles["date"] = bundles["gid"].map(gid_date)

    cells = [(sp, pool, bt) for sp in SPORTS for pool in POOLS for bt in BTYPES]
    records = []
    fit_params = {}
    for fi, (fname, (tr, te)) in enumerate(folds.items()):
        train = bundles[bundles.season.isin(tr)]
        test = bundles[bundles.season.isin(te)]
        log(f"=== {fname}: train {len(train)} test {len(test)}")
        for (sp, pool, bt) in cells:
            trc = train[(train.sport == sp) & (train.pool == pool) & (train.btype == bt)]
            tec = test[(test.sport == sp) & (test.pool == pool) & (test.btype == bt)]
            if len(trc) < 50 or len(tec) < 20:
                continue
            # pairs for fitting
            pp, qq, yy1, yy2 = [], [], [], []
            for K in KS:
                sub = trc[trc.K == K]
                if len(sub) == 0:
                    continue
                P = sub[[f"p{k}" for k in range(1, K + 1)]].to_numpy(float)
                H = sub[[f"h{k}" for k in range(1, K + 1)]].to_numpy(float)
                for i in range(K):
                    for j in range(i + 1, K):
                        pp.append(P[:, i]); qq.append(P[:, j])
                        yy1.append(H[:, i]); yy2.append(H[:, j])
            if not pp:
                continue
            p1 = np.concatenate(pp); p2 = np.concatenate(qq)
            y1 = np.concatenate(yy1); y2 = np.concatenate(yy2)
            # subsample pairs for t fit speed
            rs = np.random.default_rng(SEED + fi)
            if len(p1) > 150000:
                sel = rs.choice(len(p1), 150000, replace=False)
                p1s, p2s, y1s, y2s = p1[sel], p2[sel], y1[sel], y2[sel]
            else:
                p1s, p2s, y1s, y2s = p1, p2, y1, y2
            params = {}
            params["indep"] = {}
            params["gaussian"] = fit_family(p1s, p2s, y1s, y2s, "gaussian")
            params["clayton"] = fit_family(p1s, p2s, y1s, y2s, "clayton")
            params["gumbel"] = fit_family(p1s, p2s, y1s, y2s, "gumbel")
            params["student_t"] = fit_family(p1s, p2s, y1s, y2s, "student_t")
            params["gumbel_surv"] = fit_family(1 - p1s, 1 - p2s, 1 - y1s, 1 - y2s, "gumbel")
            fit_params[f"{fname}|{sp}|{pool}|{bt}"] = {
                "n_train_bundles": int(len(trc)), "n_pairs": int(len(p1)),
                "params": {k: v for k, v in params.items()},
                "tail_dependence": {k: tail_dep(k, v) for k, v in params.items()},
            }
            for K in KS:
                sub = tec[tec.K == K]
                if len(sub) < 10:
                    continue
                P, A, H, y = bundle_arrays(sub)
                gid = sub["gid"].to_numpy()
                date = sub["date"].to_numpy()
                base_ll = None
                base_br = None
                for fam in FAMILIES:
                    pa = np.clip(all_hit_prob(P, K, fam, params[fam]), 1e-6, 1 - 1e-6)
                    ll_each = -(y * np.log(pa) + (1 - y) * np.log(1 - pa))
                    br_each = (pa - y) ** 2
                    if fam == "indep":
                        base_ll = ll_each
                        base_br = br_each
                    cost = np.prod(A, axis=1) / (1.0 - HAIRCUT)
                    fee = fee_vec(cost, FEE_MODES["taker"])
                    fee_mk = fee_vec(cost, FEE_MODES["maker_fee"])
                    cf = cost + fee
                    prof = y - cf
                    prof_mk = y - cost - fee_mk
                    dll_each = ll_each - base_ll
                    dbr_each = br_each - base_br
                    sel = pa > cf
                    n_sel = int(sel.sum())
                    roi_sens = {}
                    for hh in HAIRCUT_SENS:
                        c2 = np.prod(A, axis=1) / (1.0 - hh)
                        cf2 = c2 + fee_vec(c2, FEE_MODES["taker"])
                        s2 = pa > cf2
                        roi_sens[f"{hh:.4f}"] = (
                            float((y[s2] - cf2[s2]).sum() / cf2[s2].sum())
                            if s2.sum() >= 10 else None)
                    rec = {
                        "fold": fname, "sport": sp, "pool": pool, "btype": bt, "K": K,
                        "family": fam, "n": int(len(sub)),
                        "mean_p": float(pa.mean()), "hit_rate": float(y.mean()),
                        "logloss": float(ll_each.mean()), "brier": float(br_each.mean()),
                        "calib_slope": calib_slope(pa, y),
                        "delta_logloss": float(dll_each.mean()),
                        "delta_brier": float(dbr_each.mean()),
                        "roi": float(prof.sum() / cf.sum()),
                        "roi_maker": float(prof_mk.sum() / (cost + fee_mk).sum()),
                        "mean_cost": float(cost.mean()),
                        "n_sel": n_sel,
                        "roi_sel": float(prof[sel].sum() / cf[sel].sum()) if n_sel >= 10 else float("nan"),
                        "roi_sel_by_haircut": roi_sens,
                        "dll_each": dll_each, "dbr_each": dbr_each,
                        "prof_sel": prof[sel] if n_sel >= 10 else np.array([]),
                        "cf_sel": cf[sel] if n_sel >= 10 else np.array([]),
                        "gid_sel": gid[sel] if n_sel >= 10 else np.array([]),
                        "date_sel": date[sel] if n_sel >= 10 else np.array([]),
                        "gid": gid, "date": date,
                    }
                    records.append(rec)
            log(f"  {sp:3s} {pool:3s} {bt:11s} train={len(trc):6d} params="
                f"gauss rho={params['gaussian'].get('rho', float('nan')):.3f} "
                f"clay={params['clayton'].get('theta', float('nan')):.2f} "
                f"gumb={params['gumbel'].get('theta', float('nan')):.2f} "
                f"t=({params['student_t'].get('rho', float('nan')):.2f},"
                f"{params['student_t'].get('nu', float('nan')):.0f})")

    # bootstrap deltas and ROIs
    log("bootstrapping", len(records), "cells")
    for rec in records:
        for cl, key in (("gid", rec["gid"]), ("date", rec["date"])):
            rec[f"boot_ll_{cl}"] = boot_mean_cluster(rec["dll_each"], key)
            rec[f"boot_br_{cl}"] = boot_mean_cluster(rec["dbr_each"], key)
        for cl in ("gid", "date"):
            rec[f"boot_roi_{cl}"] = boot_roi_cluster(
                rec["prof_sel"], rec["cf_sel"], rec[f"{cl}_sel"])

    # multiplicity over registered tests: delta ll, delta brier (tail families), roi (all)
    tests = []
    for rec in records:
        if rec["family"] in TAIL:
            for cl in ("gid", "date"):
                tests.append((rec, "ll", cl))
                tests.append((rec, "br", cl))
        for cl in ("gid", "date"):
            tests.append((rec, "roi", cl))
    pv = []
    for rec, kind, cl in tests:
        if kind == "ll":
            pv.append(rec[f"boot_ll_{cl}"]["p_one_sided"])
        elif kind == "br":
            pv.append(rec[f"boot_br_{cl}"]["p_one_sided"])
        else:
            pv.append(rec[f"boot_roi_{cl}"]["p_one_sided"])
    pv = np.asarray(pv, float)
    qbh = bh(pv)
    qho = holm(pv)
    for (rec, kind, cl), p, qb, qh in zip(tests, pv, qbh, qho):
        rec.setdefault("mult", {})[f"{kind}_{cl}"] = {
            "p": float(p), "q_bh": float(qb), "q_holm": float(qh)}

    # gates
    def cellid(r):
        return (r["sport"], r["pool"], r["btype"], r["K"], r["family"])

    bycell = {}
    for r in records:
        bycell.setdefault(cellid(r), {})[r["fold"]] = r

    edge_cells = []
    for cid, d in bycell.items():
        if cid[4] not in TAIL or "F1" not in d or "F2" not in d:
            continue
        ok = True
        for f in ("F1", "F2"):
            r = d[f]
            b = r["boot_roi_gid"]
            if not (np.isfinite(r["roi_sel"]) and r["roi_sel"] > 0 and b["ci95"][0] > 0
                    and r["mult"]["roi_gid"]["q_bh"] <= 0.05):
                ok = False
        if ok:
            edge_cells.append(cid)

    deploy_cells = []
    for cid, d in bycell.items():
        if cid[4] not in TAIL or "F1" not in d or "F2" not in d:
            continue
        ok = True
        for f in ("F1", "F2"):
            r = d[f]
            indep = bycell.get((cid[0], cid[1], cid[2], cid[3], "indep"), {}).get(f)
            gauss = bycell.get((cid[0], cid[1], cid[2], cid[3], "gaussian"), {}).get(f)
            if indep is None or gauss is None:
                ok = False
                break
            for kind in ("ll", "br"):
                q = r["mult"][f"{kind}_gid"]["q_bh"]
                dind = r[f"delta_{'logloss' if kind == 'll' else 'brier'}"]
                dg = r[f"{'logloss' if kind == 'll' else 'brier'}"] - gauss[f"{'logloss' if kind == 'll' else 'brier'}"]
                if not (q <= 0.05 and dind < 0 and dg < 0):
                    ok = False
        if ok:
            deploy_cells.append(cid)

    if edge_cells:
        verdict = "EDGE"
    elif deploy_cells:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # compact records for JSON
    slim = []
    for r in records:
        s = {k: v for k, v in r.items()
             if k not in ("dll_each", "dbr_each", "prof_sel", "cf_sel", "gid_sel",
                          "date_sel", "gid", "date")}
        slim.append(s)

    out = {
        "study": STUDY, "seed": SEED, "B": B_BOOT, "verdict": verdict,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Clayton (NO lower-tail), Gumbel (YES upper-tail) and Student-t copulas "
                       "fit on train PITs beat independent product and Gaussian copula on OOS "
                       "joint log-loss/Brier for K=2..5 same-game bundles, and identify where "
                       "Kalshi RFQ pricing underprices tail-dependent joint hit probability."),
        "data": {
            "leg_source": "fs_parlay_legs.parquet",
            "n_bundles": int(len(bundles)),
            "by_sport_pool": {f"{k[0]}|{k[1]}": int(v) for k, v in
                              bundles.groupby(["sport", "pool"]).size().items()},
            "seasons": sorted(bundles.season.unique().tolist()),
            "excluded_dates": ["11-28", "11-29"],
            "folds": {"F1": "train 2023-24 -> test 2024-25",
                      "F2": "train 2023-24..2024-25 -> test 2025-26"},
            "haircut_primary": HAIRCUT,
            "haircut_source": ("real_kalshi_combos derived XRES-021 K<=5 band median "
                               "fill/fair 0.9694 -> 3.06% markup; sensitivity uses 6-15 and "
                               "16-30 bands"),
            "haircut_sensitivity": HAIRCUT_SENS,
        },
        "fit_params": fit_params,
        "n_cells": len(records),
        "edge_cells": [list(c) for c in edge_cells],
        "deploy_cells": [list(c) for c in deploy_cells],
        "records": slim,
    }
    write_json(out, OUT_JSON)
    log("verdict", verdict, "edge", len(edge_cells), "deploy", len(deploy_cells))
    log("done in", (dt.datetime.now() - t0).total_seconds(), "s")


if __name__ == "__main__":
    main()
