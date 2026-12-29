#!/usr/bin/env python3
"""FBQ-665 probe2: monotone ladder PMF fit + adjacent-rung staleness flag counts."""
import time, glob
import numpy as np, pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm, nbinom

T0 = time.time()
P = "/workspace/master-betting/research/freebuff_runs/fbq665_work/panel.parquet"
df = pd.read_parquet(P)
print("rows", len(df), "t", round(time.time()-T0,1), flush=True)
df["line"] = df["line"].astype(float)
df["q"] = df["q"].astype(float)

# ---- fit monotone PMF on a ladder-snapshot (all rungs) ----
def fit_normal(lines, qs):
    """Normal survival SF(line)=1-Phi((line-mu)/sig). LS fit on qs."""
    lines = np.asarray(lines, float); qs = np.clip(np.asarray(qs, float), 1e-4, 1-1e-4)
    n = len(lines)
    if n < 3:
        return None
    # init
    mu0 = float(np.sum(lines * (1 - qs)) / max(np.sum(1 - qs), 1e-9))
    sp = np.maximum(np.std(lines), 1.0)
    def sse(th):
        mu, ls = th[0], th[1]
        s = np.exp(ls)
        p = 1.0 - norm.cdf((lines - mu) / s)
        return float(np.sum((p - qs) ** 2))
    best = None
    for ls0 in np.log(np.array([sp * 0.5, sp, sp * 2.0])):
        from scipy.optimize import minimize
        r = minimize(sse, [mu0, ls0], method="Nelder-Mead",
                     options=dict(maxiter=400, xatol=1e-4, fatol=1e-8))
        if best is None or r.fun < best.fun:
            best = r
    mu, ls = best.x
    s = float(np.exp(ls))
    if not np.isfinite(s) or s <= 1e-6:
        return None
    return dict(fam="normal", mu=float(mu), shape=s, rms=float(np.sqrt(best.fun / n)))


def fit_nb2(lines, qs):
    """NB2 survival P(Y>line)=1-nbinom.cdf(floor(line), k, k/(k+mu))."""
    lines = np.asarray(lines, float); qs = np.clip(np.asarray(qs, float), 1e-4, 1-1e-4)
    n = len(lines)
    if n < 3:
        return None
    k0 = 8.0
    mu0 = max(float(np.sum(np.maximum(lines,0) * (1 - qs)) / max(np.sum(1 - qs), 1e-9)), 0.5)
    def sse(th):
        mu = np.exp(th[0]); k = np.exp(th[1])
        if mu <= 1e-6 or k <= 1e-6:
            return 1e6
        p = 1.0 - nbinom.cdf(np.floor(lines), k, k / (k + mu))
        return float(np.sum((p - qs) ** 2))
    from scipy.optimize import minimize
    best = None
    for th0 in ([np.log(mu0), np.log(k0)], [np.log(mu0), np.log(3.0)], [np.log(mu0), np.log(20.0)]):
        r = minimize(sse, th0, method="Nelder-Mead",
                     options=dict(maxiter=400, xatol=1e-4, fatol=1e-8))
        if best is None or r.fun < best.fun:
            best = r
    mu = float(np.exp(best.x[0])); k = float(np.exp(best.x[1]))
    if not (np.isfinite(mu) and np.isfinite(k)) or k <= 1e-6 or mu <= 1e-6:
        return None
    return dict(fam="nb2", mu=mu, shape=k, rms=float(np.sqrt(best.fun / n)))


def sf(fam, line, mu, shape):
    if fam == "normal":
        return float(1.0 - norm.cdf((line - mu) / shape))
    if mu <= 0:
        return 0.0
    return float(1.0 - nbinom.cdf(np.floor(line), shape, shape / (shape + mu)))


def anchor_mu(fam, line_k, q_target, shape):
    """solve SF(line_k; mu, shape) = q_target for mu."""
    if fam == "normal":
        z = norm.ppf(1.0 - q_target)
        return float(line_k - shape * z)
    lo, hi = -12.0, 12.0
    def f(x):
        m = float(np.exp(x))
        v = sf(fam, line_k, m, shape) - q_target
        if not np.isfinite(v):
            return 1e6
        return v
    try:
        fl, fh = f(lo), f(hi)
        if fl * fh > 0:
            return None
        return float(np.exp(brentq(f, lo, hi, xtol=1e-8, maxiter=300)))
    except Exception:
        return None


# pick a family per series: props -> nb2, game lines -> normal
PROP = {"KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS"}
df["fam"] = np.where(df["series"].isin(PROP), "nb2", "normal")

# group ladder-snapshots
df = df.sort_values(["ladder_id", "line"], kind="mergesort").reset_index(drop=True)
df["rung"] = df.groupby("ladder_id").cumcount()
df["n_rungs"] = df.groupby("ladder_id")["line"].transform("size")

# pre-shock ladder = previous snapshot of same (series,ladder_key)
df = df.sort_values(["series", "ladder_key", "snap_epoch", "line"], kind="mergesort").reset_index(drop=True)
df["prev_lid"] = df.groupby(["series", "ladder_key"])["ladder_id"].shift(1)

# cache fits by ladder_id
fit_cache = {}
def get_fit(lid, sub):
    if lid in fit_cache:
        return fit_cache[lid]
    fam = sub["fam"].iloc[0]
    f = fit_nb2(sub["line"].to_numpy(), sub["q"].to_numpy()) if fam == "nb2" \
        else fit_normal(sub["line"].to_numpy(), sub["q"].to_numpy())
    fit_cache[lid] = f
    return f

lid_idx = {lid: g.index.to_numpy() for lid, g in df.groupby("ladder_id", sort=False)}

sweeps = df[(df["sweep"] == True) & (df["n_rungs"] >= 3)].copy()
print("sweeps", len(sweeps), "t", round(time.time()-T0,1), flush=True)

# index by (ladder_id, line) for adjacency
by_lid_line = df.set_index(["ladder_id", "line"])

flags = []
for i, r in enumerate(sweeps.itertuples(index=False)):
    lid = r.ladder_id
    prev_lid = r.prev_lid
    rung_k = r.rung
    if not isinstance(prev_lid, str) or not prev_lid:
        continue
    if prev_lid not in lid_idx:
        continue
    pre = df.loc[lid_idx[prev_lid]]
    if len(pre) < 3:
        continue
    fam = r.fam
    fit = get_fit(prev_lid, pre)
    if fit is None:
        continue
    # anchor on swept rung new mid
    mu1 = anchor_mu(fam, r.line, r.q, fit["shape"])
    if mu1 is None or not np.isfinite(mu1):
        continue
    cur = df.loc[lid_idx[lid]]
    # pre-shock implied fair for current rungs using mu0/shape from pre fit
    for j, a in cur.iterrows():
        if abs(a["line"] - r.line) < 1e-9:
            continue
        dist = int(a["rung"] - rung_k)
        if abs(dist) not in (1, 2):
            continue
        p_post = sf(fam, a["line"], mu1, fit["shape"])
        p_pre = sf(fam, a["line"], fit["mu"], fit["shape"])
        ya = a["ya"]; na = a["na"]
        flags.append((r.series, ya, na, p_pre, p_post, a["q"], a["mtt"], r.mtt, a["ticker"], r.ticker, a["snap_epoch"], r.snap_epoch, a["game_key"], a["sd"], dist, a["rung"], r.n_rungs))
    if i % 2000 == 0:
        print("  i", i, "t", round(time.time()-T0,1), flush=True)

print("candidate adjacent rows", len(flags), "t", round(time.time()-T0,1), flush=True)
F = pd.DataFrame(flags, columns=["series","ya","na","p_pre","p_post","adj_q","adj_mtt","sw_mtt","adj_ticker","sw_ticker","adj_ts","sw_ts","gid","sd","dist","rung","n_rungs"])
F["thr"] = 0.03
for thr in (0.03, 0.04, 0.05):
    yes_stale = (F["ya"] <= F["p_post"] - thr) & (np.abs(F["ya"] - F["p_pre"]) <= 0.02) & F["ya"].between(0.35, 0.70)
    no_stale = (F["na"] <= (1 - F["p_post"]) - thr) & (np.abs(F["na"] - (1 - F["p_pre"])) <= 0.02) & F["na"].between(0.35, 0.70)
    print(f"thr={thr}: yes_stale={int(yes_stale.sum())} no_stale={int(no_stale.sum())} any={int((yes_stale|no_stale).sum())}", flush=True)
    # relaxed: no pre-staleness requirement
    yes2 = (F["ya"] <= F["p_post"] - thr) & F["ya"].between(0.35, 0.70)
    no2 = (F["na"] <= (1 - F["p_post"]) - thr) & F["na"].between(0.35, 0.70)
    print(f"   relaxed yes={int(yes2.sum())} no={int(no2.sum())} any={int((yes2|no2).sum())}", flush=True)
print("done", round(time.time()-T0,1))

F.to_parquet("/workspace/master-betting/research/freebuff_runs/fbq665_work/cand.parquet", index=False)
print("saved cand", len(F))
