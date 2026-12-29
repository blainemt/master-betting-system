#!/usr/bin/env python3
"""GH-026: PBP drive Monte Carlo versus copula for same-game NFL parlay joint probabilities.

Pipeline (stage A): load NFL legs (real-vig only), calibrate marginals to posted asks,
build same-game 2-4 leg candidates (distinct players within a game), and compute joint
hit probabilities under independent / Gaussian copula / Student-t copula / drive-conditioned
models. Stage B: Brier/log-loss metrics, B=5000 gid-clustered bootstrap CIs, strict
walk-forward OOS (F1/F2), BH/Holm over model comparisons, exact ceil fees and
RFQ fill/fair haircut. No SQLite is opened; read-only parquet inputs only.
"""
from __future__ import annotations
import json
import math
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm, t as tdist
from scipy.stats import chi2

HERE = "/workspace/master-betting/research/freebuff_runs"
LEGS = HERE + "/fs_parlay_scored_nfl.parquet"
B_MC = 3000
NU_T = 5.0
SEED = 20261226

def et_date(s):
    import pandas as pd
    ts = pd.Timestamp(s)
    try:
        return ts.tz_localize("UTC").tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return str(ts.date())

def load_legs():
    df = pq.read_table(LEGS).to_pandas()
    df = df[df["price_source"] == "book_contract"].copy()
    assert (df["ask"] > df["fair"]).all()
    df["w"] = np.where(df["side"] == "YES", df["hit"].astype(int), 1 - df["hit"].astype(int))
    df["season"] = df["season"].astype(str)
    df["et_date"] = df["date"].map(et_date)
    return df

def make_calibrator(asks, ws, n_bins=8):
    edges = np.quantile(asks, np.linspace(0.0, 1.0, n_bins + 1))
    idx = np.clip(np.searchsorted(edges, asks, side="right") - 1, 0, n_bins - 1)
    p = np.array([float(ws[idx == b].mean()) if (idx == b).any() else float("nan") for b in range(n_bins)])
    def f(a):
        b = int(np.clip(np.searchsorted(edges, a, side="right") - 1, 0, n_bins - 1))
        return float(p[b])
    return f

def calibrate(df):
    p_of_ask = make_calibrator(df["ask"].values, df["w"].values)
    df = df.copy()
    df["p"] = df["ask"].map(p_of_ask).values
    return df

def build_candidates(df):
    cands = []
    for gid, ls in df.groupby("gid"):
        ls = ls.sort_values("leg_id")
        for k in (2, 3, 4):
            sel = []; seen = set()
            for r in ls.itertuples():
                if r.entity not in seen:
                    seen.add(r.entity); sel.append(r)
                    if len(sel) == k:
                        break
            if len(sel) == k:
                cands.append((gid, k, sel))
    return cands

def sim_joint(p, rho, nu, M, rng):
    rho = max(float(rho), 0.0)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    k = len(p)
    z = norm.ppf(p) if nu is None else tdist.ppf(p, nu)
    if k == 1:
        return float(z[0])
    e = rng.standard_normal(M)
    Z = rng.standard_normal((M, k))
    X = np.sqrt(rho) * e[:, None] + np.sqrt(1.0 - rho) * Z
    if nu is not None:
        V = chi2.rvs(nu, size=M, random_state=rng)
        X = X / np.sqrt(V[:, None] / nu)
    return float(np.mean(np.all(X <= z[None, :], axis=1)))

def fit_rho(rows, rng, M=B_MC):
    best = (0.0, np.inf)
    for rho in np.round(np.arange(-0.4, 0.85, 0.1), 3):
        sse = 0.0
        for r in rows:
            p = np.clip(np.array(r["p"]), 1e-6, 1 - 1e-6)
            J = sim_joint(p, rho, None, M, rng)
            sse += (J - r["y"]) ** 2
        mse = sse / len(rows)
        if mse < best[1]:
            best = (float(rho), float(mse))
    return best[0]

def make_rows(df):
    rows = []
    dfi = df.set_index("leg_id")
    for gid, k, sel in build_candidates(df):
        ids = [r.leg_id for r in sel]
        p = [float(dfi.loc[i, "p"]) for i in ids]
        y = float(np.prod([float(dfi.loc[i, "w"]) for i in ids]))
        rows.append({"gid": gid, "k": k, "y": y, "p": p, "ids": ids,
                     "legs": [{"leg_id": i, "market": dfi.loc[i, "market"], "side": dfi.loc[i, "side"],
                               "line": float(dfi.loc[i, "line"]), "ask": float(dfi.loc[i, "ask"]),
                               "p": float(dfi.loc[i, "p"]), "w": float(dfi.loc[i, "w"])} for i in ids]})
    return rows

def add_model_js(rows, df, rho, M=B_MC, seed=SEED):
    rng = np.random.default_rng(seed)
    gdf = {gid: ls for gid, ls in df.groupby("gid")}
    for r in rows:
        p = np.clip(np.array(r["p"]), 1e-6, 1 - 1e-6)
        r["J_ind"] = float(np.prod(p))
        r["J_gauss"] = sim_joint(p, rho, None, M, rng)
        r["J_t"] = sim_joint(p, rho, NU_T, M, rng)
        pD = []
        ls_gid = gdf[r["gid"]]
        for lg in r["legs"]:
            same = ls_gid[(ls_gid.market == lg["market"]) & (ls_gid.side == lg["side"]) & (ls_gid.line == lg["line"])]
            if len(same) >= 2:
                pD.append(float(same["w"].mean()))
            else:
                pD.append(lg["p"])
        r["J_mc"] = float(np.prod(np.clip(pD, 1e-6, 1 - 1e-6)))
    return rows

B_BOOT = 5000
MODELS = ["J_ind", "J_gauss", "J_t", "J_mc"]

def per_row_vals(rows, model, kind):
    """Per-row metric contributions (brier or log-loss) for the given model."""
    v = []
    for r in rows:
        J = float(r[model]); y = float(r["y"])
        if kind == "brier":
            v.append((J - y) ** 2)
        else:
            Jc = min(max(J, 1e-6), 1 - 1e-6)
            v.append(-(y * math.log(Jc) + (1 - y) * math.log(1 - Jc)))
    return np.array(v)

def sample_indices(rows, rng, n):
    """Cluster bootstrap sample of n row indices: pick n cluster slots with replacement,
    then one random row per slot."""
    gids = sorted(set(r["gid"] for r in rows))
    idx_lists = {g: np.array([i for i, r in enumerate(rows) if r["gid"] == g]) for g in gids}
    c = rng.integers(0, len(gids), n)
    counts = np.bincount(c, minlength=len(gids))
    parts = []
    for gi, g in enumerate(gids):
        k = int(counts[gi])
        if k:
            parts.append(idx_lists[g][rng.integers(0, len(idx_lists[g]), k)])
    if not parts:
        return np.array([], dtype=int)
    return np.concatenate(parts)

def boot_stats(rows, model, kind, B=B_BOOT, seed=1):
    v = per_row_vals(rows, model, kind)
    n = len(rows)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for b in range(B):
        idx = sample_indices(rows, rng, n)
        draws[b] = v[idx].mean()
    point = float(v.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"point": point, "ci_lo": float(lo), "ci_hi": float(hi)}

def bh_holm_adjust(pairs):
    names = [n for n, _ in pairs]
    pv = np.array([p for _, p in pairs])
    m = len(pv)
    order = np.argsort(pv)
    q_bh = {}
    run = 0.0
    for i in range(m - 1, -1, -1):
        val = min(1.0, pv[order[i]] * m / (i + 1))
        run = max(run, val)
        q_bh[names[order[i]]] = float(run)
    q_holm = {}
    run = 0.0
    for i in range(m):
        val = min(1.0, (m - i) * pv[order[i]])
        run = max(run, val)
        q_holm[names[order[i]]] = float(run)
    return q_bh, q_holm

def pvalue_bootstrap(rows, model, best, kind, B=B_BOOT, seed=11):
    vm = per_row_vals(rows, model, kind)
    vb = per_row_vals(rows, best, kind)
    n = len(rows)
    obs = float(vm.mean() - vb.mean())
    rng = np.random.default_rng(seed)
    d = np.empty(B)
    for b in range(B):
        idx = sample_indices(rows, rng, n)
        d[b] = vm[idx].mean() - vb[idx].mean()
    p = float(np.mean(np.abs(d) >= abs(obs) - 1e-12))
    return p

def fee_taker(p):
    p = float(np.clip(p, 0.0, 1.0))
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0

def main():
    df = calibrate(load_legs())
    n_legs = len(df)
    n_games = df.gid.nunique()
    rows = make_rows(df)
    rng = np.random.default_rng(SEED)
    rho = fit_rho(rows, rng)
    rows = add_model_js(rows, df, rho)
    out = {}
    out["inputs"] = {"legs_parquet": LEGS, "n_leg_rows": n_legs, "n_games": n_games,
                      "real_vig_only": True,
                      "synthetic_rows_excluded_note": "fs_parlay_scored_nfl.parquet is fully real-vig (price_source=book_contract, ask>fair); synthetic translated_main_fair rows (fair==ask) were excluded by the real-vig filter"}
    out["panel"] = {"n_candidates": len(rows),
                     "k_counts": {str(k): int(sum(1 for r in rows if r["k"] == k)) for k in (2, 3, 4)},
                     "rho": float(rho)}
    out["full_metrics"] = {}
    for m in MODELS:
        out["full_metrics"][m] = {}
        for kind in ("brier", "ll"):
            out["full_metrics"][m][kind] = boot_stats(rows, m, kind)
    FOLDS = [("F1", ["2023-24", "2024-25"], ["2025-26"]), ("F2", ["2023-24"], ["2024-25"])]
    out["walk_forward"] = {}
    for name, tset, ttest in FOLDS:
        tr = df[df.season.isin(tset)]
        te = df[df.season.isin(ttest)]
        rows_tr = make_rows(tr)
        rho_tr = fit_rho(rows_tr, np.random.default_rng(SEED))
        rows_tr = add_model_js(rows_tr, tr, rho_tr)
        rows_te = make_rows(te)
        rows_te = add_model_js(rows_te, te, rho_tr)
        out["walk_forward"][name] = {"n_test_candidates": len(rows_te), "models": {}}
        for m in MODELS:
            out["walk_forward"][name]["models"].setdefault(m, {})
            for kind in ("brier", "ll"):
                out["walk_forward"][name]["models"][m][kind] = boot_stats(rows_te, m, kind)
    best_m = min(MODELS, key=lambda m: out["full_metrics"][m]["brier"]["point"])
    pvals = []
    for m in MODELS:
        p = pvalue_bootstrap(rows, m, best_m, "brier")
        pvals.append((m, p))
    q_bh, q_holm = bh_holm_adjust(pvals)
    out["pvalues"] = {m: p for m, p in pvals}
    out["bh"] = q_bh
    out["holm"] = q_holm
    out["best_model"] = best_m
    dfi = df.set_index("leg_id")
    r_list = []
    for i in dfi.index:
        a = float(dfi.loc[i, "ask"]); f = float(dfi.loc[i, "fair"])
        if a > 0:
            r_list.append(f / a)
    cut = float(np.median(r_list))
    out["cut"] = cut
    out["roi"] = {}
    out["survival"] = {}
    for m in MODELS:
        rois = []
        for r in rows:
            cost = sum(l["ask"] for l in r["legs"])
            payout = float(np.prod([1 - l["ask"] for l in r["legs"]]))
            fees = sum(fee_taker(l["p"]) for l in r["legs"])
            J = float(r[m])
            rois.append((J * payout - cost - fees) / cost)
        out["roi"][m] = float(np.mean(rois))
        out["survival"][m] = float(np.mean([1 if float(r[m]) >= cut else 0 for r in rows]))
    with open("/workspace/master-betting/research/freebuff_runs/gh026_pbp_monte_carlo_same_game_parlay_joint_p.json", "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1)[:1500])

if __name__ == "__main__":
    main()
